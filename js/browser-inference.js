/* FP32 ONNX inference on the device. */
FF.browserInference = (() => {
  let enabled = Boolean(window.FF_LOCAL_MODEL?.browserOnnx);
  let imported;
  let bundled = enabled;
  const modelCache = `floralia-model:${document.baseURI.split(/[?#]/)[0]}`;
  const runtimeCache = `floralia-ort:${new URL("./", document.baseURI).href}:1.31.1`;
  const publicMeta = new URL("assets/bloom25.json", document.baseURI).href;
  const cdnRuntime = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/";
  const runtimeFiles = ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"];
  const modelName = "Floralia Bloom 25 · ONNX";
  const maxBytes = 10 * 1024 * 1024;
  const coefficientScale = 2 ** 22;
  const categories = FF.data.flowers.filter(flower => flower.class_id !== null && flower.class_id < 25)
    .sort((a, b) => a.class_id - b.class_id).map(flower => flower.key);
  const asset = path => new URL(`models/browser-trial/${path}`, document.baseURI).href;
  let loading;
  let probing;

  function probe() {
    probing ??= detectModel();
    return probing;
  }

  async function detectModel() {
    if (location.protocol === "file:" || !globalThis.crypto?.subtle) return;
    try {
      const saved = await globalThis.caches?.match(asset("bloom25.onnx"), {cacheName: modelCache});
      if (saved) imported = await saved.blob();
    } catch { /* Browser storage can be disabled. */ }
    if (!bundled) {
      try {
        const response = await fetch(asset("bloom25.json"), {method: "HEAD", signal: AbortSignal.timeout(4000)});
        bundled = response.ok && Boolean(response.headers.get("Content-Type")?.includes("application/json"));
      } catch { /* A static checkout can still use demo assets. */ }
    }
    enabled = Boolean(imported || bundled);
  }

  async function fetchAsset(path) {
    const response = await fetch(asset(path));
    if (!response.ok) throw new Error(`Could not load ${path} (HTTP ${response.status})`);
    return response;
  }

  async function openModel() {
    const [metaResponse, model, runtime] = await Promise.all([
      imported ? fetch(publicMeta) : fetchAsset("bloom25.json"),
      imported ? imported.arrayBuffer() : fetchAsset("bloom25.onnx").then(response => response.arrayBuffer()),
      bundled ? Promise.resolve(asset("runtime/dist/")) : Promise.resolve(cdnRuntime)
    ]);
    if (!metaResponse.ok) throw new Error("Bloom 25 metadata is unavailable");
    const meta = await metaResponse.json();
    await verifyModel(model, meta);
    // Fetch and store the exact runtime URLs before importing them so a reload can run offline.
    const cache = await globalThis.caches?.open(runtimeCache).catch(() => null);
    await Promise.all(runtimeFiles.map(async name => {
      const address = runtime + name;
      if (await FloraliaRuntime.get(address)) return;
      const response = await cache?.match(address, {ignoreVary: true}) || await fetch(address);
      if (!response.ok) throw new Error(`Browser runtime asset ${name} is unavailable`);
      const contents = await response.arrayBuffer();
      await FloraliaRuntime.put(address, contents);
      if (cache) {
        const type = name.endsWith(".wasm") ? "application/wasm" : "text/javascript";
        try { await cache.put(address, new Response(contents, {headers: {"Content-Type": type}})); }
        catch (error) { console.warn("Could not store the browser runtime for offline use", error); }
      }
    }));
    const ort = await import(runtime + "ort.wasm.min.mjs");
    ort.env.wasm.numThreads = 1;
    ort.env.wasm.wasmPaths = runtime;
    const session = await ort.InferenceSession.create(model, {executionProviders: ["wasm"]});
    return {meta, ort, session};
  }

  async function verifyModel(model, meta) {
    if (JSON.stringify(meta.classes) !== JSON.stringify(categories)) throw new Error("Bloom 25 class order mismatch");
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", model));
    const actual = [...digest].map(byte => byte.toString(16).padStart(2, "0")).join("");
    if (actual !== meta.sha256) throw new Error("Bloom 25 ONNX checksum mismatch");
  }

  async function importModel(file) {
    if (!file || file.size !== 6183539) throw new Error("Invalid Bloom 25 model size");
    const response = await fetch(publicMeta);
    if (!response.ok) throw new Error("Bloom 25 metadata is unavailable");
    await verifyModel(await file.arrayBuffer(), await response.json());
    await probe();
    imported = file;
    loading = undefined;
    await ready();
    enabled = true;
    try {
      const cache = await caches.open(modelCache);
      await cache.put(asset("bloom25.onnx"), new Response(file));
    } catch { /* The model is usable for this tab even if storage is full. */ }
  }

  function ready() {
    if (!loading) loading = probe().then(openModel).catch(error => { loading = undefined; throw error; });
    return loading;
  }

  // Pillow centers each filter on the output pixel and broadens it when downsampling.
  function coefficients(length, target, crop) {
    const margin = (target - crop) / 2;
    // torchvision CenterCrop uses Python's round-to-even for half pixels.
    const rounded = margin % 1 === 0.5 ? Math.floor(margin / 2 + 0.5) * 2 : margin;
    const scale = length / target;
    const support = Math.max(1, scale);
    return Array.from({length: crop}, (_, position) => {
      const center = (rounded + position + 0.5) * scale;
      const first = Math.max(0, Math.floor(center - support + 0.5));
      const stop = Math.min(length, Math.floor(center + support + 0.5));
      const weights = Array.from({length: stop - first}, (_, index) =>
        Math.max(0, 1 - Math.abs(first + index + 0.5 - center) / support));
      const total = weights.reduce((sum, weight) => sum + weight, 0);
      return {first, weights: weights.map(weight => Math.round(weight / total * coefficientScale))};
    });
  }

  async function preprocess(photo, meta) {
    if (!photo.size || photo.size > meta.maxBytes) throw new Error("Photo exceeds the supported size");
    const bitmap = await FF.photo.decode(photo, {imageOrientation: "from-image", colorSpaceConversion: "none"});
    try {
      const {width, height} = bitmap;
      if (width * height > meta.maxPixels) throw new Error("Photo exceeds the supported pixel count");
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const context = canvas.getContext("2d", {willReadFrequently: true});
      context.drawImage(bitmap.element, 0, 0);
      const {data} = context.getImageData(0, 0, width, height);
      const {resize, crop, mean, std} = meta;
      const xFilters = coefficients(width, width <= height ? resize : Math.floor(resize * width / height), crop);
      const yFilters = coefficients(height, height <= width ? resize : Math.floor(resize * height / width), crop);
      const firstY = yFilters[0].first;
      const last = yFilters[crop - 1];
      const horizontal = new Uint8ClampedArray((last.first + last.weights.length - firstY) * crop * 3);
      for (let row = 0; row < horizontal.length / (crop * 3); row++) {
        for (const [x, {first, weights}] of xFilters.entries()) {
          const output = (row * crop + x) * 3;
          const pixel = ((row + firstY) * width + first) * 4;
          for (let channel = 0; channel < 3; channel++) {
            let sum = coefficientScale / 2;
            for (let k = 0; k < weights.length; k++) sum += weights[k] * data[pixel + k * 4 + channel];
            horizontal[output + channel] = Math.floor(sum / coefficientScale);
          }
        }
      }
      const tensor = new Float32Array(3 * crop * crop);
      const normalization = mean.map((m, c) => Array.from({length: 256}, (_, v) =>
        Math.fround(Math.fround(Math.fround(v / 255) - Math.fround(m)) / Math.fround(std[c]))));
      for (const [y, {first, weights}] of yFilters.entries()) {
        for (let x = 0; x < crop; x++) {
          for (let channel = 0; channel < 3; channel++) {
            const start = ((first - firstY) * crop + x) * 3 + channel;
            let sum = coefficientScale / 2;
            for (let k = 0; k < weights.length; k++) sum += weights[k] * horizontal[start + k * crop * 3];
            const value = Math.min(255, Math.floor(sum / coefficientScale));
            tensor[(channel * crop + y) * crop + x] = normalization[channel][value];
          }
        }
      }
      return tensor;
    } finally { bitmap.close(); }
  }

  async function logits(input, {meta, ort, session}) {
    const {logits: output} = await session.run({pixels: new ort.Tensor("float32", input, [1, 3, meta.crop, meta.crop])});
    const values = Array.from(output.data);
    if (values.length !== meta.classes.length || !values.every(Number.isFinite)) throw new Error("Invalid model output");
    return values;
  }

  async function recognize(photo) {
    const model = await ready();
    const values = await logits(await preprocess(photo, model.meta), model);
    const peak = Math.max(...values);
    const weights = values.map(value => Math.exp(value - peak));
    const total = weights.reduce((sum, value) => sum + value, 0);
    const classes = model.meta.classes;
    const candidates = weights.map((value, id) => ({class_id: id, key: classes[id], score: value / total}))
      .sort((a, b) => b.score - a.score).slice(0, 3);
    return {model_name: modelName, class_count: classes.length, low_score: candidates[0].score < model.meta.lowScore, candidates};
  }

  return {get enabled() { return enabled; }, probe, importModel, modelName, maxBytes, categories, ready, preprocess, logits, recognize};
})();
