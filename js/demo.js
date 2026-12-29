(() => {
  "use strict";
  const words = {
    eyebrow: ["A BOTANICAL & LITERARY LIBRARY", "一座植物与文学的图书馆"], title: ["Behind every flower, there is a story.", "每一朵花，都有一个故事。"], lead: ["Identify a flower, explore its botanical profile, and preserve a little of nature in your own flower ledger.", "从一张花卉照片开始，阅读植物档案，把自然的片刻珍藏在自己的花谱里。"], open: ["Open interactive app", "打开在线应用"], sample: ["See a recorded sample", "查看实测样例"], guest: ["Free beta · Continue as a guest in the app, no account required.", "免费测试版 · 进入应用后选择游客身份，无需注册。"], atlas: ["Plant atlas entries", "种植物图鉴"], folios: ["Curated bilingual folios", "页精选双语书页"], bloom: ["Bloom model categories", "类 Bloom 模型花卉"], sampleHeading: ["From photograph to prediction", "从花卉照片到识别结果"], sampleSub: ["A real inference record from Floralia Bloom 25, replayed without running model weights.", "复现 Floralia Bloom 25 的真实推理记录，无需加载模型权重。"], recorded: ["Recorded sample", "实测回放"], photo: ["Original photo", "原始照片"], cam: ["Grad-CAM", "Grad-CAM 热力图"], photoCaption: ["Input photograph used for the recorded sample.", "本次实测样例使用的原始照片。"], camCaption: ["Class-specific Grad-CAM on the model's actual cropped input.", "模型实际裁剪输入上的类别相关 Grad-CAM 可视化。"], top: ["TOP 1 · PREDICTED CATEGORY", "TOP 1 · 预测类别"], lily: ["Lily of the valley", "铃兰"], scoreNote: ["Scores describe the model's recorded output, not independently verified certainty. Grad-CAM highlights class-related image regions.", "分数为模型输出，并非经独立验证的确定性。Grad-CAM 展示类别相关的图像区域。"], readFolio: ["Read the botanical folio", "阅读铃兰书页"], moreHeading: ["Keep exploring", "继续探索"], moreSub: ["Follow the same paths in the working application.", "在实际应用中体验下面的功能。"], browse: ["Explore the atlas", "浏览植物图鉴"], browseText: ["Search plant names, scientific names and family information. Curated folios also contain sourced literary notes.", "搜索花名、学名和科属。精选书页还收录了有出处的文学典故。"], browseLink: ["Browse plant atlas →", "打开植物图鉴 →"], letter: ["Make a flower letter", "制作今日花笺"], letterText: ["Choose a lotus sample or a local photograph, preview a keepsake, and save it as a PNG.", "使用荷花样例或本地照片生成花笺，预览并保存为 PNG。"], letterLink: ["Open the identification desk →", "打开识花台 →"], scopeTitle: ["What can the online demo do?", "在线演示版的功能范围"], scopeText: ["The public edition includes recorded examples, atlas browsing, flower letters and a local reader ledger. Upload inference requires an existing compatible Bloom 25 ONNX model. Full BioCLIP identification and the SQLite knowledge workflow require the local edition. Try the demo without downloading model weights.", "公开版支持样例回放、图鉴浏览、花笺和本地个人花谱。上传识花需要已有的兼容 Bloom 25 ONNX 模型；完整 BioCLIP 识别和 SQLite 知识管理需在本机运行。无需下载权重即可体验演示。"], setup: ["Read installation and evaluation details →", "查看安装及模型评估说明 →"], feedback: ["Report an issue", "反馈问题"]
  };
  const labels = {"lily-of-the-valley":["Lily of the valley","铃兰"],lotus:["Lotus","荷花"],osmanthus:["Osmanthus","桂花"]};
  let zh = new URLSearchParams(location.search).get("lang") === "zh-CN";
  let view = "photo";
  const translate = key => words[key][zh ? 1 : 0];
  function drawPhoto() {
    const isCam = view === "cam";
    const image = document.getElementById("sample-image");
    image.src = `${FF.lilyReplay.assets}/${isCam ? "grad-cam.png" : "photo.jpg"}`;
    image.alt = zh ? (isCam ? "铃兰 Grad-CAM 可视化" : "铃兰实拍") : (isCam ? "Lily-of-the-valley Grad-CAM visualization" : "Lily-of-the-valley flowers");
    document.getElementById("sample-caption").textContent = translate(isCam ? "camCaption" : "photoCaption");
    document.querySelectorAll("[data-view]").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.view === view)));
  }
  function render() {
    document.documentElement.lang = zh ? "zh-CN" : "en";
    document.title = zh ? "花与书页 · 在线演示" : "Floralia Library — Live Demo";
    document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = translate(el.dataset.i18n); });
    const toggle = document.getElementById("language");
    toggle.textContent = zh ? "English" : "简体中文";
    toggle.lang = zh ? "en" : "zh-CN";
    document.getElementById("setup-link").href = `https://github.com/stellablack528/Floralia-Library/blob/main/${zh ? "README.md" : "README.en.md"}`;
    const scores = document.getElementById("scores");
    scores.replaceChildren(...FF.lilyReplay.candidates.map(row => {
      const card = document.createElement("div"), line = document.createElement("div"), name = document.createElement("span"), value = document.createElement("strong"), bar = document.createElement("div"), fill = document.createElement("span");
      card.className = "score"; name.textContent = labels[row.key]?.[zh ? 1 : 0] || row.key;
      const percent = Math.max(0, Math.min(100, Number(row.score) * 100));
      value.textContent = `${percent.toFixed(1)}%`; line.append(name, value); bar.className = "bar"; fill.style.width = `${percent}%`; bar.append(fill); card.append(line, bar); return card;
    }));
    drawPhoto();
  }
  document.getElementById("language").addEventListener("click", () => { zh = !zh; const url = new URL(location.href); url.searchParams.set("lang", zh ? "zh-CN" : "en"); history.replaceState(null, "", url); render(); });
  document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", () => { view = button.dataset.view; drawPhoto(); }));
  render();
})();
