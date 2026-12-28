/* ============================================================
   Florentia · 花与书页 — 应用入口
   导航栏渲染 + 全局 Toast + 路由启动。
   ============================================================ */
window.FF = window.FF || {};

(function () {
  const {text: t} = FF.language;

  /* ---- Toast ---- */
  let toastTimer = null;
  FF.toast = function (msg, isErr) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.className = "toast" + (isErr ? " err" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
  };

  /* ---- 导航栏 ---- */
  function renderNavbar(routePath) {
    const nav = document.getElementById("navbar");
    const session = FF.store.session();
    if (!session) { nav.classList.add("hidden"); return; }
    nav.classList.remove("hidden");

    const links = [
      { href: "#/identify", label: t("识花台", "Identify") },
      { href: "#/library", label: t("花卉资料馆", "Flower Library") },
      { href: "#/history", label: t("我的足迹", "History") }
    ];
    /* 路由高亮：#/library/xxx 也算资料馆 */
    const active = (l) => routePath === l.href || (l.href === "#/library" && routePath.startsWith("#/library/"));

    nav.innerHTML = `
      <a class="nav-brand" href="#/identify">
        <span class="badge"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M12 5.2C10.4 3.9 8.2 3.2 5.6 3.2v13.2c2.6 0 4.8.7 6.4 2 1.6-1.3 3.8-2 6.4-2V3.2c-2.6 0-4.8.7-6.4 2z"/><path d="M12 5.2v13.2"/></svg></span>
        <span><span class="name">Florentia</span><br><span class="sub">Flower &amp; Folio</span></span>
      </a>
      <nav class="nav-links">
        ${links.map((l) => `<a href="${l.href}" class="${active(l) ? "active" : ""}">${l.label}</a>`).join("")}
      </nav>
      <div class="nav-user">
        <div class="who"><strong></strong><small></small></div>
        ${FF.language.button()}
        <button class="nav-exit" id="nav-exit">${t("退出", "Sign out")}</button>
      </div>`;

    nav.querySelector(".who strong").textContent = session.guest ? t("游客", "Guest") : session.nickname;
    nav.querySelector(".who small").textContent = session.guest ? t("本机花谱", "Local ledger") : session.account;
    document.getElementById("nav-exit").addEventListener("click", () => {
      FF.flowerLetter.remember([], null);
      FF.store.logout();
      FF.toast(t("已退出阅览室。", "Signed out."));
      location.hash = "#/login";
    });
  }

  /* 每次路由渲染后同步导航栏状态 */
  window.addEventListener("ff:route", (e) => {
    const h = e.detail.hash.split("?")[0];
    if (h !== "#/login") renderNavbar(h);
    FF.site?.render();
    showConnection();
  });

  document.addEventListener("click", event => {
    if (event.target.closest("[data-language-toggle]")) {
      FF.language.toggle();
      FF.router.render();
      document.querySelector("[data-language-toggle]")?.focus();
    }
  });

  let offlineReady = false;
  async function showConnection() {
    const bar = document.getElementById("connection-status");
    const signedIn = Boolean(FF.store.session());
    bar.hidden = !signedIn;
    if (!signedIn) return;
    const online = navigator.onLine ? t("网络已连接", "Network connected") : t("已离线", "Offline");
    const atlas = offlineReady ? t("图鉴、个人花谱和本地花笺可离线使用", "Atlas, ledger and local flower letters are available offline")
      : t("个人花谱和本地花笺可离线使用，图鉴缓存尚未就绪", "Ledger and local flower letters work offline; the atlas cache is not ready");
    const model = FF.browserInference.enabled ? t("浏览器已启用 Bloom 25，模型及运行时缓存后可离线", "Bloom 25 is enabled and works offline once the model and runtime are cached")
      : t("公开版未附送 Bloom 25 模型，仍可试用样例", "Try the samples, or load a Bloom 25 file you already have");
    const service = FF.localService.health?.modules.open_taxa ? t("本机广谱识花服务已连接", "Local atlas recognition connected")
      : t("广谱识花需启动本机服务", "Atlas recognition requires the local service");
    bar.textContent = [online, atlas, model, service, t("首次加载外部对照图需联网", "New comparison photos require internet")].join(" · ");
  }

  for (const event of ["online", "offline"]) window.addEventListener(event, showConnection);
  FF.site?.render();
  if ("serviceWorker" in navigator && isSecureContext) {
    navigator.serviceWorker.register(new URL("sw.js", document.baseURI), {updateViaCache: "none"}).then(registration => {
      FF.site?.watchUpdates(registration);
      return navigator.serviceWorker.ready;
    }).then(() => {
      offlineReady = true;
      showConnection();
    }).catch(() => {});
  }
  Promise.all([FF.localService.probe(), FF.browserInference.probe()]).then(() => FF.router.start());
})();
