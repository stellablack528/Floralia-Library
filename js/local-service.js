FF.localService = (() => {
  let health = null;

  async function request(path, options) {
    const address = new URL(path.replace(/^\//, ""), document.baseURI);
    const response = await fetch(address, options);
    const packet = await response.json().catch(() => null);
    if (!response.ok || packet?.ok !== true || !packet.data) {
      const error = new Error(packet?.error?.message || "本机服务暂时无法处理请求。");
      error.status = response.status;
      throw error;
    }
    return packet.data;
  }

  async function probe() {
    try {
      const status = await request("api/health", {
        signal: AbortSignal.timeout(1400), cache: "no-store"
      });
      health = status.modules && status.routing && Number.isInteger(status.scope_count) ? status : null;
    } catch {
      health = null;
    }
  }

  return {
    request, probe,
    get health() { return health; },
    get model() {
      const injected = window.FF_LOCAL_MODEL;
      return health && injected ? {...injected, referenceGallery: health.modules.bioclip,
        bloomRouteMin: health.routing.bloom_route_min} : null;
    }
  };
})();
