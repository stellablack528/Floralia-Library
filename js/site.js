/* Installation notices and a local, opt-in diagnostics report. */
window.FF = window.FF || {};

FF.site = (() => {
  const ua = navigator.userAgent;
  const version = document.querySelector('meta[name="floralia-version"]').content;
  const limitedBrowser = /MicroMessenger|\bQQ\/|XiaoHongShu|\bXHS(?:Discover|Discovery)?\/|RedNote/i.test(ua);
  const notice = document.getElementById("site-update");
  const updateText = notice.querySelector("span");
  const updateButton = notice.querySelector("button");
  const feedback = document.getElementById("site-feedback");
  const dialog = document.getElementById("diagnostics");
  const allowedErrors = new Set(["Error", "TypeError", "SyntaxError", "ReferenceError", "RangeError",
    "SecurityError", "QuotaExceededError", "NotAllowedError", "NetworkError"]);
  let lastError = "none";
  let waiting;
  let refreshReady = false;
  let applying = false;
  let activationTimer;

  function capture(kind, error) {
    // Error messages and stacks can contain local paths, text input or data URLs.
    lastError = allowedErrors.has(error?.name) ? `${kind} (${error.name})` : kind;
  }
  addEventListener("error", event => capture("script error", event.error));
  addEventListener("unhandledrejection", event => capture("unhandled rejection", event.reason));

  // Let the system fonts render the first screen even when the font provider stalls.
  addEventListener("load", () => {
    if (!navigator.onLine) return;
    const fonts = document.createElement("link");
    fonts.rel = "stylesheet";
    fonts.href = "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500&family=Noto+Serif+SC:wght@400;600;700&family=DM+Sans:wght@400;500;600;700&display=swap";
    document.head.append(fonts);
  }, {once: true});

  function render() {
    const {text: t} = FF.language;
    const webview = document.getElementById("in-app-notice");
    webview.hidden = !limitedBrowser;
    if (limitedBrowser) webview.textContent = t(
      "正在使用应用内浏览器。若要下载花笺或保存个人花谱，建议点右上角菜单，选择「在浏览器打开」。",
      "You are using an in-app browser. For flower-letter downloads and your local ledger, use the top-right menu to open this page in your browser.");
    feedback.textContent = t("反馈与诊断", "Feedback & diagnostics");
    notice.hidden = !waiting && !refreshReady;
    updateText.textContent = t("发现新版本。请先保存当前编辑内容。", "An update is ready. Save any edits before refreshing.");
    updateButton.textContent = t("点击刷新", "Refresh");
    updateButton.disabled = applying;
  }

  function watchUpdates(registration) {
    const workers = navigator.serviceWorker;
    let controller = workers.controller;
    const showWaiting = () => {
      waiting = registration.waiting;
      render();
    };
    const observe = worker => worker?.addEventListener("statechange", () => {
      if (worker.state === "installed" && (workers.controller || registration.active)) showWaiting();
    });
    if (registration.waiting) showWaiting();
    observe(registration.installing);
    registration.addEventListener("updatefound", () => observe(registration.installing));
    workers.addEventListener("controllerchange", () => {
      const previouslyControlled = controller;
      controller = workers.controller;
      if (!previouslyControlled) return;
      clearTimeout(activationTimer);
      if (applying) { location.reload(); return; }
      waiting = null;
      refreshReady = true;
      render();
    });
  }

  updateButton.addEventListener("click", () => {
    if (refreshReady || !waiting) { location.reload(); return; }
    applying = true;
    waiting.postMessage({type: "FLORALIA_ACTIVATE"});
    render();
    activationTimer = setTimeout(() => { applying = false; render(); }, 8000);
  });

  function workerVersion() {
    const worker = navigator.serviceWorker?.controller;
    if (!worker) return Promise.resolve("uncontrolled");
    return new Promise(resolve => {
      const channel = new MessageChannel();
      const finish = value => { clearTimeout(timer); channel.port1.close(); resolve(value); };
      const timer = setTimeout(() => finish("unknown"), 800);
      channel.port1.onmessage = ({data}) => finish(/^v[0-9a-z.-]{1,50}$/i.test(data) ? data : "unknown");
      try { worker.postMessage({type: "FLORALIA_VERSION"}, [channel.port2]); }
      catch { finish("unknown"); }
    });
  }

  function mode() {
    if (FF.localService.health?.modules.open_taxa) return "local-atlas";
    if (FF.localService.health?.modules.bioclip || FF.localService.model) return "local";
    return FF.browserInference.enabled ? "browser-bloom25" : "browser-atlas-and-samples";
  }

  async function diagnosticText() {
    const activeWorker = await workerVersion();
    return [
      `Floralia: ${version}`,
      `Mode: ${mode()}`,
      `Browser: ${ua.replace(/[\r\n]/g, " ").slice(0, 400)}`,
      `Service Worker: ${activeWorker}`,
      `Last JS error: ${lastError}`
    ].join("\n");
  }

  feedback.addEventListener("click", () => {
    const {text: t} = FF.language;
    dialog.innerHTML = `
      <h2 id="diagnostic-title">${t("反馈与诊断", "Feedback & diagnostics")}</h2>
      <p>${t("只复制版本、运行模式与浏览器信息。错误仅记录类型。", "Copies version, mode and browser information. Only the error type is recorded.")}</p>
      <textarea id="diagnostic-text" aria-label="${t("诊断文本", "Diagnostics report")}" rows="7" readonly></textarea>
      <div class="diagnostic-actions">
        <button type="button" id="diagnostic-copy" class="btn-primary">${t("复制诊断", "Copy diagnostics")}</button>
        <a href="https://github.com/stellablack528/Floralia-Library/issues/new/choose" target="_blank" rel="noopener noreferrer">${t("到 GitHub 反馈", "Report on GitHub")}</a>
        <button id="diagnostic-close" type="button" class="btn-ghost">${t("关闭", "Close")}</button>
      </div><p id="diagnostic-status" role="status"></p>`;
    const area = dialog.querySelector("textarea");
    const copy = dialog.querySelector("#diagnostic-copy");
    const status = dialog.querySelector("#diagnostic-status");
    copy.disabled = true;
    diagnosticText().then(value => { area.value = value; copy.disabled = false; });
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(area.value);
        status.textContent = t("诊断已复制。", "Diagnostics copied.");
      } catch {
        area.focus();
        area.select();
        status.textContent = t("当前浏览器限制了复制。请长按诊断文本手动复制。", "Clipboard access is restricted. Select and copy the report manually.");
      }
    });
    dialog.querySelector("#diagnostic-close").addEventListener("click", () => {
      if (dialog.close) dialog.close();
      else dialog.removeAttribute("open");
      feedback.focus();
    });
    dialog.setAttribute("aria-labelledby", "diagnostic-title");
    if (dialog.showModal) dialog.showModal();
    else dialog.setAttribute("open", "");
  });

  return {render, watchUpdates};
})();
