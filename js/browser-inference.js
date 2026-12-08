/* FP32 ONNX inference on the device. */
FF.browserInference = (() => {
  const loopback = ["127.0.0.1", "localhost", "[::1]"].includes(location.hostname);
  let enabled = loopback && (window.FF_LOCAL_MODEL?.browserOnnx || new URLSearchParams(location.search).get("inference") === "browser");
  const modelName = "Floralia Bloom 25 · ONNX";
  const maxBytes = 10 * 1024 * 1024;
  const coefficientScale = 2 ** 22;
  const categories = FF.data.flowers.filter(flower => flower.class_id !== null && flower.class_id < 25)
    .sort((a, b) => a.class_id - b.class_id).map(flower => flower.key);
  const asset = path => new URL(`models/browser-trial/${path}`, document.baseURI).href;
  let loading;

  async function probe() {
    if (!loopback || enabled) return;
    try {
      const response = await fetch(asset("bloom25.json"), {method: "HEAD", signal: AbortSignal.timeout(1000)});
      enabled = response.ok && response.headers.get("Content-Type")?.includes("application/json");
    } catch {
      enabled = false;
    }
  }

  async function fetchAsset(path) {
    const response = await fetch(asset(path));
    if (!response.ok) throw new Error(`Could not load ${path} (HTTP ${response.status})`);
    return response;
  }

  async function openModel() {
    const [metaResponse, modelResponse, ort] = await Promise.all([
      fetchAsset("bloom25.json"), fetchAsset("bloom25.onnx"),
      import(asset("runtime/dist/ort.wasm.min.mjs"))
    ]);
    const meta = await metaResponse.json();
    if (JSON.stringify(meta.classes) !== JSON.stringify(categories)) throw new Error("Bloom 25 class order mismatch");
    const model = await modelResponse.arrayBuffer();
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", model));
    const actual = [...digest].map(byte => byte.toString(16).padStart(2, "0")).join("");
    if (actual !== meta.sha256) throw new Error("Bloom 25 ONNX checksum mismatch");
    ort.env.wasm.numThreads = 1;
    ort.env.wasm.wasmPaths = asset("runtime/dist/");
    const session = await ort.InferenceSession.create(model, {executionProviders: ["wasm"]});
    return {meta, ort, session};
  }

  function ready() {
    if (!loading) loading = openModel().catch(error => { loading = undefined; throw error; });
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
    const bitmap = await createImageBitmap(photo, {imageOrientation: "from-image", colorSpaceConversion: "none"});
    try {
      const {width, height} = bitmap;
      if (width * height > meta.maxPixels) throw new Error("Photo exceeds the supported pixel count");
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const context = canvas.getContext("2d", {willReadFrequently: true});
      context.drawImage(bitmap, 0, 0);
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

  return {get enabled() { return enabled; }, probe, modelName, maxBytes, categories, ready, preprocess, logits, recognize};
})();
