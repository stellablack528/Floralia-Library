/* Cache the public atlas and UI. Local APIs and reader data stay outside this cache. */
importScripts("js/runtime-store.js");
const base = self.registration.scope;
const cachePrefix = `floralia-offline:${base}:`;
const version = "v1.0.0-beta.1";
const cacheName = cachePrefix + version;
const runtime = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/";
const runtimeFiles = new Set(["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"]);
const runtimeCache = `floralia-ort:${base}:1.31.1`;
const address = path => new URL(path, base).href;
const localRuntime = address("models/browser-trial/runtime/dist/");
const shell = ["", "index.html", "manifest.webmanifest", "assets/app/icon-192.png", "assets/app/icon-512.png",
  "css/style.css", "assets/library-bg.webp", "assets/plant-placeholder.svg", "js/site.js",
  "js/data.js", "js/sample.js", "js/runtime-store.js", "js/browser-inference.js", "js/local-service.js", "js/language.js", "js/photo.js",
  "js/flower-letter.js", "js/user_db.js", "js/store.js", "js/views/login.js", "js/views/identify.js",
  "js/views/library.js", "js/views/document_import.js", "js/views/history.js", "js/router.js", "js/app.js",
  "assets/bloom25.json", "assets/floral-header.webp", "assets/botany/lotus.webp", "assets/botany/peach-blossom.webp",
  "assets/botany/plum-blossom.webp", "assets/samples/lily-of-the-valley/photo.jpg",
  "assets/samples/lily-of-the-valley/model-input.png", "assets/samples/lily-of-the-valley/grad-cam.png"];

self.addEventListener("install", event => event.waitUntil((async () => {
  const cache = await caches.open(cacheName);
  const index = await fetch(address("js/taxa/index.json"), {cache: "reload"});
  if (!index.ok) throw new Error("Atlas is unavailable");
  const manifest = await index.clone().json();
  const shards = manifest.buckets;
  if (manifest.index?.length !== 1000 || shards?.length !== 32 || new Set(shards).size !== 32 ||
      shards.some(name => !/^detail-\d{2}-[a-f0-9]{16}\.json$/.test(name))) throw new Error("Invalid offline atlas");
  await cache.addAll([...shell, ...shards.map(name => `js/taxa/${name}`)].map(path => new Request(address(path), {cache: "reload"})));
  await cache.put(address("js/taxa/index.json"), index);
})()));

self.addEventListener("message", event => {
  if (event.data?.type === "FLORALIA_VERSION") event.ports[0]?.postMessage(version);
  if (event.data?.type === "FLORALIA_ACTIVATE") event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", event => event.waitUntil((async () => {
  for (const key of await caches.keys()) if (key.startsWith(cachePrefix) && key !== cacheName) await caches.delete(key);
  await self.clients.claim();
})()));

self.addEventListener("fetch", event => {
  const request = event.request;
  const runtimeBase = request.url.startsWith(runtime) ? runtime : request.url.startsWith(localRuntime) ? localRuntime : null;
  if (request.method === "GET" && runtimeBase && runtimeFiles.has(request.url.slice(runtimeBase.length))) {
    event.respondWith((async () => {
      const cache = await caches.open(runtimeCache);
      const saved = await cache.match(request.url, {ignoreVary: true});
      if (saved) return saved;
      const contents = await FloraliaRuntime.get(request.url);
      if (contents) {
        const type = request.url.endsWith(".wasm") ? "application/wasm" : "text/javascript";
        return new Response(contents, {headers: {"Content-Type": type}});
      }
      const response = await fetch(request);
      if (response.ok) { try { await cache.put(request.url, response.clone()); } catch { /* Cache is optional. */ } }
      return response;
    })());
    return;
  }
  if (!request.url.startsWith(base)) return;
  const path = new URL(request.url).pathname.slice(new URL(base).pathname.length);
  const navigation = request.mode === "navigate" && (path === "" || path === "index.html");
  const model = path.startsWith("models/browser-trial/");
  if (request.method === "HEAD" && model) {
    event.respondWith(fetch(request).catch(async () => {
      const cache = await caches.open(cacheName);
      const cached = await cache.match(request.url);
      return cached ? new Response(null, {headers: cached.headers}) : new Response(null, {status: 404});
    }));
    return;
  }
  if (request.method !== "GET" || !(navigation || shell.includes(path) ||
      /^(?:js\/taxa\/|assets\/|models\/browser-trial\/)/.test(path))) return;
  event.respondWith((async () => {
    const cache = await caches.open(cacheName);
    const entry = navigation ? address("index.html") : request.url;
    const immutable = /^js\/taxa\/detail-/.test(path);
    if (immutable) {
      const saved = await cache.match(entry);
      if (saved) return saved;
    }
    try {
      const response = await fetch(request);
      if (response.ok && response.status === 200 && path !== "js/taxa/index.json" &&
          (!model || !response.headers.get("Content-Type")?.includes("text/html"))) {
        try { await cache.put(entry, response.clone()); } catch { /* The live response is usable even if the cache is full. */ }
      }
      return response;
    } catch {
      return await cache.match(entry) || new Response("Offline resource unavailable", {status: 503});
    }
  })());
});
