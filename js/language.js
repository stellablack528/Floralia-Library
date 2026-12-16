window.FF = window.FF || {};

FF.language = (() => {
  const storageKey = "floralia-language";
  let english = false;
  try { english = localStorage.getItem(storageKey) === "en"; } catch { /* Use the page default. */ }

  function sync() {
    document.documentElement.lang = english ? "en" : "zh-CN";
    document.title = english ? "Florentia · Flower & Folio" : "Florentia · 花与书页";
  }

  sync();
  return {
    get english() { return english; },
    text: (zh, en) => english ? en : zh,
    button: () => `<button type="button" class="nav-exit language-toggle" data-language-toggle lang="${english ? "zh-CN" : "en"}">${english ? "简体中文" : "English"}</button>`,
    toggle() {
      english = !english;
      try { localStorage.setItem(storageKey, english ? "en" : "zh-CN"); } catch { /* Keep the choice for this page. */ }
      sync();
    }
  };
})();

FF.recognition = (() => {
  function keys() {
    const local = FF.localService.model;
    const bloom = FF.browserInference.enabled ? FF.browserInference.categories : local?.classKeys || [];
    return new Set([...bloom, ...(local?.referenceGallery ? local.referenceKeys : [])]);
  }
  return {supports: key => keys().has(key), get count() { return keys().size; }};
})();
