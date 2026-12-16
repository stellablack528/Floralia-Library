/* Cache the public atlas and UI. Local APIs and reader data stay outside this cache. */
const base = self.registration.scope;
const cachePrefix = `floralia-offline:${base}:`;
const cacheName = `${cachePrefix}v1`;
const address = path => new URL(path, base).href;
const shell = ["", "index.html", "css/style.css", "assets/library-bg.webp", "assets/plant-placeholder.svg",
  "js/data.js", "js/sample.js", "js/browser-inference.js", "js/local-service.js", "js/language.js", "js/photo.js",
  "js/flower-letter.js", "js/user_db.js", "js/store.js", "js/views/login.js", "js/views/identify.js",
  "js/views/library.js", "js/views/document_import.js", "js/views/history.js", "js/router.js", "js/app.js"];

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
  await self.skipWaiting();
})()));

self.addEventListener("activate", event => event.waitUntil((async () => {
  for (const key of await caches.keys()) if (key.startsWith(cachePrefix) && key !== cacheName) await caches.delete(key);
  await self.clients.claim();
})()));

self.addEventListener("fetch", event => {
  const request = event.request;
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
