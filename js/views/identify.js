/* ============================================================
   视图：识花台
   上传图片 → 预览 → 本机模型预测 →
   结果卡 → 自动写入查花记录 → 可跳转书页详情。
   ============================================================ */
window.FF = window.FF || {};
FF.views = FF.views || {};

FF.views.identify = (function () {
  let browserModel, localModel, canUpload, canSearchGallery;
  const {text: t} = FF.language;
  const flowerName = flower => t(`${flower.zh} · ${flower.en}`, flower.en);
  let requestVersion = 0;

  function escapeText(value) {
    return String(value).replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  }

  function waitingState() {
    if (!canUpload) return `<p class="demo-note">${t("试用铃兰样例，查看 Bloom 25 预先记录的 Top-3 和热力图。", "Try the lily-of-the-valley sample to see its recorded Bloom 25 predictions and heatmap.")}</p>`;
    const mode = browserModel ? escapeText(browserModel.modelName) + t(" · 浏览器本地识别", " · Browser inference")
      : escapeText(localModel.name) + t(" · 本机识别", " · Local recognition");
    return `<div class="demo-note">${mode}</div>
      <div class="result-top"><div class="rk">${t("TOP 1 · 等待照片", "TOP 1 · WAITING FOR A PHOTO")}</div><div class="flower">${t("尚未识别", "No prediction yet")}</div></div>`;
  }

  function shell() {
    const health = FF.localService.health;
    const status = canSearchGallery ? t(`本机全花谱引擎已连接（${health.scope_count} 种）`, `Local flower engine connected (${health.scope_count} flowers)`)
      : localModel ? t("本机 Bloom 已连接，参考图库暂不可用", "Local Bloom connected · reference gallery unavailable")
      : browserModel ? t("本机服务未连接 · 浏览器 Bloom 25", "Local service offline · Browser Bloom 25")
      : t("本机服务未连接 · 铃兰样例回放", "Local service offline · Recorded lily sample");
    return `
      <div class="page">
        <img class="hero-vine" src="assets/floral-header.webp" alt="">
        <div class="hero-copy">
          <div class="page-kicker">${t("FLOWER &amp; FOLIO · 识花台", "FLOWER &amp; FOLIO · IDENTIFY")}</div>
          <h2>${canUpload ? t("从一张花的照片开始", "Identify a flower from a photo") : t("从一张铃兰照片开始", "Explore a lily-of-the-valley photo")}</h2>
          <p class="lede">${canUpload ? t(`拍照或上传照片，查看候选和书页。当前花谱覆盖 ${FF.recognition.count} 种。`, `Take or upload a photo to find candidates and their folios. Current scope: ${FF.recognition.count} flowers.`) : t("公开版提供这张样例的实测回放。识别自己的照片请使用本机版。", "This public preview replays a recorded result. Use the local app to identify your own photo.")}</p>
          <p class="engine-status" role="status">${status}${health?.taxa_species_count ? t(` · 广谱词典 ${health.taxa_species_count} 种`, ` · Plant dictionary: ${health.taxa_species_count} species`) : ""}</p>
        </div>
        <div class="identify-grid">
          <div class="panel">
            <h3>${canUpload ? t("上传／拍照识花", "Upload or take a flower photo") : t("铃兰样例", "Lily-of-the-valley sample")}</h3>
            <div id="upload-area"></div>
          </div>
          <div class="panel">
            <h3>${t("识别结果", "Predictions")}</h3>
            <div id="result-area" aria-live="polite" tabindex="-1">${waitingState()}</div>
          </div>
        </div>
      </div>`;
  }

  function emptyUpload() {
    return `
      <div class="dropzone" id="dropzone" tabindex="0">
        <div class="dz-mark">&#10047;</div>
        <strong>${t("点击或拖拽照片到这里", "Choose or drop a photo here")}</strong>
        <span>JPG, PNG, WebP · ${t("原图最多 32 MB · 自动缩放", "Original up to 32 MB · Resized automatically")}</span>
      </div>
      <input type="file" id="file-input" accept="image/jpeg,image/png,image/webp" class="hidden">
      <input type="file" id="camera-input" accept="image/*" capture="environment" class="hidden">
      <div class="preview-actions"><button class="btn-ghost" type="button" id="open-camera">${t("拍照", "Take a photo")}</button></div>`;
  }

  function previewState(dataUrl, filename) {
    return `
      <div class="preview-frame">
        <img id="preview-img" src="${dataUrl}" alt="${t("预览", "Photo preview")}">
        <div class="filename">${escapeText(filename)}</div>
      </div>
      ${canSearchGallery ? `<label class="deep-gallery-option"><input type="checkbox" id="deep-gallery"> ${t("深度图库检索", "Deep reference search")}</label>` : ""}
      <div class="preview-actions">
        <button class="btn-ghost" id="rechoose">${t("换一张", "Choose another photo")}</button>
        <button class="btn-primary" id="start-identify">${t("开始识别", "Identify flower")}<span class="arrow">&#8594;</span></button>
      </div>`;
  }

  function analyzingState() {
    return `
      <div class="analyzing">
        <div class="spin"></div>
        <p>${t("正在识别花卉…", "Identifying your flower…")}</p>
      </div>`;
  }

  function referencePanel(result, uploadSrc) {
    if (result.source === "open_taxa") return taxaPanel(result, uploadSrc);
    if (result.taxa_status === "unrecognized") {
      return `<p class="demo-note" data-reference-rejected>${t(`暂未识别到常见植物。当前 ${result.scope_count} 种馆藏和广谱词典都没有找到足够接近的候选。可以尝试靠近花朵重新拍照。`, `No common plant identified. Neither the ${result.scope_count}-species collection nor the plant dictionary found a close enough match. Try a closer photo.`)}</p>`;
    }
    if (result.reference_unavailable) {
      return `<p class="demo-note">${t("参考图库暂时无法读取，Bloom 预测如下。", "The reference gallery is temporarily unavailable. Bloom predictions are shown below.")}</p>`;
    }
    const candidates = result.reference_candidates;
    if (!candidates?.length || !uploadSrc) return "";
    return `<section class="reference-panel" aria-labelledby="reference-heading">
      <h4 id="reference-heading">${result.reference_rejected ? t("暂未确认物种", "Species unconfirmed") : t("BioCLIP 参考图库候选", "BioCLIP reference matches")}</h4>
      ${result.reference_rejected ? `<p class="demo-note" data-reference-rejected>${t(`暂未在当前 ${result.scope_count || FF.recognition.count} 种花谱中确认。以下为形态最接近的参考。`, `No confirmed match in the current ${result.scope_count || FF.recognition.count}-flower collection. These are the closest visual references.`)}</p>` : ""}
      ${result.ambiguous_pair ? `<p class="demo-note" data-reference-ambiguous>${t("前两名形态相近。请对照下方两张参考图和辨识特征。", "The first two candidates are close. Compare both reference photos and their field marks.")}</p>` : ""}
      <p class="cam-caption">${t("按图库内照片相似度排序，请对照花瓣、花蕊和叶片核验。", "Ranked by image similarity within the gallery. Compare the petals, flower centers and leaves.")}</p>
      ${candidates.map((candidate, index) => {
        const name = t(candidate.zh_name, candidate.en_name || candidate.zh_name);
        const folio = candidate.page_slug && FF.data.byKey(candidate.page_slug);
        const source = candidate.ref_source_url;
        const fieldMarks = folio && result.ambiguous_pair && index < 2
          ? t(folio.traits, folio.english.traits).slice(0, 2).join(" · ") : "";
        return `<details class="reference-match" data-species="${escapeText(candidate.species_id)}"${index === 0 || (index === 1 && result.ambiguous_pair) ? " open" : ""}>
          <summary><strong>${escapeText(name)}</strong> <i>${escapeText(candidate.scientific_name)}</i>
            <span class="reference-score">${t("图库匹配分数", "Gallery score")} ${Number(candidate.score).toFixed(3)}</span></summary>
          <div class="reference-photos">
            <figure><img src="${escapeText(uploadSrc)}" alt="${t("你上传的照片", "Your uploaded photo")}"><figcaption>${t("你的照片", "Your photo")}</figcaption></figure>
            <figure><img data-reference-photo src="${escapeText(candidate.ref_image_url)}" alt="${escapeText(t(`${name}参考图`, `Reference photo of ${name}`))}"><figcaption>${t("核对对照图", "Reference photo")}</figcaption></figure>
          </div>
          ${fieldMarks ? `<p class="cam-caption" data-reference-traits>${escapeText(fieldMarks)}</p>` : ""}
          <p class="cam-caption">${escapeText(candidate.ref_credit)} · ${escapeText(candidate.ref_license.toUpperCase())}
            <a href="${escapeText(source)}" target="_blank" rel="noopener noreferrer">${t("原图出处", "Photo source")}</a></p>
          <p class="cam-caption">${folio ? `<a href="#/library/${encodeURIComponent(folio.key)}">${t("查看书页", "Open folio")}</a>` : t("此花种暂未收录完整书页。", "A full folio is not available for this species yet.")}</p>
          ${folio && !result.reference_rejected && !result.ambiguous_pair && index === 0 ? `<button class="btn-ghost letter-result" type="button" data-letter-key="${escapeText(folio.key)}">${t("生成今日花笺", "Make a flower letter")}</button>` : ""}
        </details>`;
      }).join("")}
    </section>`;
  }

  function taxaPanel(result, uploadSrc) {
    const high = result.taxa_status === "high_match";
    return `<section class="reference-panel" aria-labelledby="taxa-heading">
      <h4 id="taxa-heading">${t("植物学识别卡片", "Botanical identification")}</h4>
      <p class="demo-note">${high
        ? t("广谱词典找到高匹配候选。请对照花与叶确认。", "The plant dictionary found a strong match. Compare the flowers and leaves to confirm.")
        : t("以下是形态相近的候选，物种仍待核对。", "These are visually similar candidates. The species is still uncertain.")}</p>
      ${result.taxa_candidates.map((row, index) => `<details class="reference-match" data-taxon="${escapeText(row.species_id)}"${index === 0 ? " open" : ""}>
        <summary>${escapeText(t(row.zh_name, row.en_name))} · <i>${escapeText(row.latin_name)}</i>
          <span class="reference-score">${t("匹配分数", "Similarity score")} ${Number(row.score).toFixed(3)}</span></summary>
        <dl class="taxon-fields">
          <div><dt>${t("中文名", "Chinese name")}</dt><dd>${escapeText(row.zh_name)}</dd></div>
          <div><dt>${t("英文名", "English name")}</dt><dd>${escapeText(row.en_name)}</dd></div>
          <div><dt>${t("科", "Family")}</dt><dd>${escapeText(row.family)}</dd></div>
          <div><dt>${t("属", "Genus")}</dt><dd>${escapeText(row.genus)}</dd></div>
        </dl>
        <div class="reference-photos">
          ${uploadSrc ? `<figure><img src="${escapeText(uploadSrc)}" alt="${t("上传照片", "Uploaded photo")}"><figcaption>${t("你的照片", "Your photo")}</figcaption></figure>` : ""}
          <div class="taxon-previews" data-taxon-preview aria-live="polite"></div>
        </div>
        <a class="btn-ghost" href="#/library/${encodeURIComponent(row.species_id)}">${t("打开植物详情", "Open plant profile")}</a>
        ${row.page_slug && FF.data.byKey(row.page_slug) ? ""
          : `<button type="button" class="btn-ghost" data-taxon-draft>${t("收录为馆藏草稿", "Save as a collection draft")}</button>`}
        <p class="cam-caption" data-taxon-feedback role="status"></p>
      </details>`).join("")}
      <button class="btn-ghost" type="button" id="rechoose2">${t("重新上传", "Upload another photo")}</button>
    </section>`;
  }

  function bindTaxa() {
    for (const card of document.querySelectorAll("[data-taxon]")) {
      const speciesId = card.dataset.taxon;
      const preview = card.querySelector("[data-taxon-preview]");
      const load = async () => {
        if (!card.open || preview.dataset.requested) return;
        preview.dataset.requested = "true";
        preview.textContent = t("正在查找对照图…", "Looking for comparison photos…");
        try {
          const {photos} = await FF.localService.request(`/api/taxon/preview?species_id=${encodeURIComponent(speciesId)}`, {signal: AbortSignal.timeout(3000)});
          if (!preview.isConnected) return;
          if (photos.length) {
            preview.innerHTML = photos.map(photo => `<figure>
              <img data-reference-photo src="${escapeText(photo.url)}" alt="${t("iNaturalist 对照图", "iNaturalist comparison photo")}">
              <figcaption>${escapeText(photo.attribution)} · <a href="${escapeText(photo.source)}" target="_blank" rel="noopener noreferrer">iNaturalist</a>
                · <a href="${escapeText(photo.license_url)}" target="_blank" rel="noopener noreferrer">${escapeText(photo.license)}</a></figcaption>
            </figure>`).join("");
            FF.photo.comparisonImages(preview);
            return;
          }
        } catch { /* A missing preview does not affect recognition or draft creation. */ }
        if (preview.isConnected) preview.innerHTML = `<img src="${FF.photo.placeholder}" alt=""><p>${t("暂无可用对照图。", "No comparison photos available.")}</p>`;
      };
      card.addEventListener("toggle", load);
      load();
      const button = card.querySelector("[data-taxon-draft]");
      if (!button) continue;
      const feedback = card.querySelector("[data-taxon-feedback]");
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          const draft = await FF.localService.request("/api/taxon/drafts", {method: "POST",
            headers: {"Content-Type": "application/json"}, body: JSON.stringify({species_id: speciesId})});
          feedback.textContent = draft.status === "published" ? t("馆藏已有这张书页。", "This folio is already published.")
            : t(`已存为待审核草稿 #${draft.draft_id}。`, `Saved for review as draft #${draft.draft_id}.`);
        } catch {
          feedback.textContent = t("草稿保存失败，请重试。", "The draft could not be saved. Try again.");
          button.disabled = false;
        }
      });
    }
  }

  function atlasAlternative(candidate) {
    if (!candidate) return "";
    return `<section class="reference-panel atlas-alternative" aria-labelledby="atlas-alternative-heading">
      <h4 id="atlas-alternative-heading">${t("广谱词典候选", "Plant atlas candidate")}</h4>
      <p class="atlas-alternative-name"><strong>${escapeText(t(candidate.zh_name, candidate.en_name))}</strong>
        <i lang="la">${escapeText(candidate.latin_name)}</i></p>
      <p class="cam-caption">${t("两路首选不同，可打开图鉴对照植物特征。", "The two routes suggest different species. Open the atlas to compare their features.")}</p>
      <a class="btn-ghost" href="#/library/${encodeURIComponent(candidate.species_id)}">${t("查看图鉴并制作花笺", "Open plant profile and make a flower letter")} →</a>
    </section>`;
  }

  function resultState(ranked, result, replay = false, uploadSrc = null) {
    const [first, ...otherCandidates] = ranked;
    const label = escapeText(result.model_name) + t(" · 模型预测分数", " · Model scores");
    const bloom = `
      <div class="result-top">
        <div class="rk">${result.reference_candidates?.length ? "Bloom · " : ""}${t("TOP 1 · 预测类别", "TOP 1 · PREDICTED CATEGORY")}</div>
        <div class="flower">${escapeText(flowerName(first.flower))}</div>
        <div class="latin">${t("代表植物", "Representative species")} · ${escapeText(first.flower.latin)}</div>
        <div class="conf">
          <div class="bar"><i style="width:0%"></i></div>
          <b>${first.score.toFixed(1)}%</b>
        </div>
      </div>
      ${otherCandidates.map(({flower, score}, index) => `
        <a class="rank-row" href="#/library/${encodeURIComponent(flower.key)}">
          <span class="no">0${index + 2}</span><span class="nm">${escapeText(flowerName(flower))}</span>
          <span class="pc">${score.toFixed(1)}%</span><span class="rank-link">${t("书页", "Folio")} →</span>
        </a>`).join("")}
      <div class="result-links">
        ${replay || result.source === "open_taxa" ? "" : `<button class="btn-ghost" id="rechoose2">${t("重新上传", "Upload another photo")}</button>`}
        <button class="btn-primary" id="open-folio" data-key="${first.flower.key}">${escapeText(t(`查看${first.flower.zh}书页`, `Open ${first.flower.en} folio`))}<span class="arrow">&#8594;</span></button>
      </div>
      ${!result.low_score && !result.taxa_status && (!result.reference_candidates?.length || result.reference_rejected) ? `<button class="btn-ghost letter-result" type="button" data-letter-key="${escapeText(first.flower.key)}">${t("生成今日花笺", "Make a flower letter")}</button>` : ""}
      <div class="demo-note" style="margin-top:1rem;">${label}${t(` · 支持 ${result.class_count} 类。`, ` · ${result.class_count} supported categories.`)}${result.low_score ? t(" 第一候选分数较低，请核对候选或换一张照片。", " The leading score is low. Check the candidates or try another photo.") : ""}</div>
      ${replay ? replayHeatmap() : FF.localService.health?.modules.grad_cam ? camPanel(ranked) : ""}`;
    const showFolded = result.taxa_status || result.reference_candidates?.length && (result.low_score || !result.reference_rejected);
    return `${replay ? `<p class="demo-note">${t("实测结果回放 · 已预先用 Bloom 25 计算", "Recorded result · Computed in advance with Bloom 25")}</p>` : ""}
      ${atlasAlternative(result.atlas_alternative)}
      ${referencePanel(result, uploadSrc)}
      ${showFolded ? `<details class="bloom-alternatives"><summary>${t("查看 Bloom 候选与识别线索", "View Bloom candidates and clues")}</summary>${bloom}</details>` : bloom}`;
  }

  function heatmapImages(images) {
    return `<div class="cam-images">${images.map(([src, title]) =>
      `<figure><img src="${escapeText(src)}" alt="${escapeText(title)}" width="224" height="224"><figcaption>${escapeText(title)}</figcaption></figure>`).join("")}</div>`;
  }

  function replayHeatmap() {
    const {assets} = FF.lilyReplay;
    return `<section class="cam-panel" aria-labelledby="cam-heading">
      <h4 id="cam-heading">${t("Grad-CAM 热力图 · 铃兰", "Grad-CAM heatmap · Lily of the valley")}</h4>
      ${heatmapImages([[`${assets}/model-input.png`, t("模型输入", "Model input")],
        [`${assets}/grad-cam.png`, t("铃兰的热力图", "Heatmap for lily of the valley")]])}
      <p class="cam-caption">${t("高亮显示这次预测中支持铃兰类别的区域线索。左图是模型使用的裁剪视图。", "The highlights show regions that supported lily of the valley. The left image shows the crop seen by the model.")}</p>
    </section>`;
  }

  function renderReplay() {
    const sample = FF.lilyReplay;
    document.getElementById("upload-area").innerHTML = `
      <div class="preview-frame"><img src="${sample.assets}/photo.jpg" alt="${t("垂着白色钟形花的铃兰", "Lily of the valley with hanging white bell-shaped flowers")}"></div>
      <p class="cam-caption">${escapeText(sample.photoCredit)} · <a href="${sample.photoSource}" target="_blank" rel="noopener noreferrer">iNaturalist</a> · <a href="${sample.photoLicense}" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></p>
      <div class="preview-actions"><button class="btn-primary" type="button" id="replay-lily">${t("试用铃兰样例", "Try the lily-of-the-valley sample")}<span class="arrow">&#8594;</span></button></div>`;
    document.getElementById("replay-lily").addEventListener("click", () => {
      const ranked = sample.candidates.map(({key, score}) => ({flower: FF.data.byKey(key), score: score * 100}));
      const area = document.getElementById("result-area");
      area.innerHTML = resultState(ranked, {model_name: sample.modelName, class_count: sample.classCount}, true);
      bindResult(ranked);
      area.focus();
    });
  }

  function camPanel(ranked) {
    return `<section class="cam-panel" aria-labelledby="cam-heading">
      <h4 id="cam-heading">${t("Grad-CAM 热力图", "Grad-CAM heatmap")}</h4>
      <div class="cam-choices" role="group" aria-label="${t("选择解释类别", "Choose a flower to explain")}">
        ${ranked.map(row => `<button type="button" class="btn-ghost" data-class-id="${row.classId}" aria-pressed="false">${escapeText(t(row.flower.zh,row.flower.en))}</button>`).join("")}
      </div>
      <div class="cam-output" aria-live="polite">${t("选择一种候选花卉，查看模型为它打分时关注的区域。", "Choose a candidate to see which regions contributed to its score.")}</div>
      <p class="cam-caption">${t("高亮表示支持该类别的区域线索。热力图对应模型实际使用的裁剪视图，识别正确性需结合照片核对。", "Highlights show regions that supported the candidate in the model's crop. Check the photo to confirm the identification.")}</p>
    </section>`;
  }

  function bindCam(file, version) {
    const output = document.querySelector(".cam-output");
    const buttons = [...document.querySelectorAll(".cam-choices button")];
    let request = 0;
    for (const button of buttons) {
      button.addEventListener("click", async () => {
        const current = ++request;
        const classId = Number(button.dataset.classId);
        const active = () => output.isConnected && requestVersion === version && current === request;
        for (const choice of buttons) choice.setAttribute("aria-pressed", String(choice === button));
        output.textContent = t(`正在生成「${button.textContent}」的热力图…`, `Generating the heatmap for ${button.textContent}…`);
        try {
          const result = await FF.localService.request(`/api/grad-cam?class_id=${classId}`, {
            method: "POST", headers: { "Content-Type": file.type }, body: file
          });
          if (!active()) return;
          if (result.class_id !== classId || ![result.input_image, result.overlay_image].every(value =>
            typeof value === "string" && value.startsWith("data:image/png;base64,"))) {
            throw new Error(t("热力图结果不完整，请重试。", "The heatmap is incomplete. Please retry."));
          }
          const images = [[result.input_image, t("模型输入", "Model input")], [result.overlay_image, t(`${result.name_zh}的热力图`, `Heatmap for ${button.textContent}`)]];
          output.innerHTML = heatmapImages(images);
        } catch (error) {
          if (active()) output.textContent = error instanceof TypeError ? t("无法连接本机识别服务。", "Cannot reach the local recognition service.") : error.message;
        }
      });
    }
  }

  function bindResult(ranked, file, version, upload) {
    const bar = document.querySelector("#result-area .bar i");
    if (bar) requestAnimationFrame(() => { bar.style.width = ranked[0].score + "%"; });

    document.getElementById("open-folio").addEventListener("click", (e) => {
      const key = e.currentTarget.dataset.key;
      location.hash = "#/library/" + key;
    });
    document.getElementById("rechoose2")?.addEventListener("click", () => renderUploadArea());
    for (const button of document.querySelectorAll("[data-letter-key]")) {
      button.addEventListener("click", () => FF.flowerLetter.show(FF.data.byKey(button.dataset.letterKey), {upload}));
    }
    if (file && FF.localService.health?.modules.grad_cam) bindCam(file, version);
    bindTaxa();
  }

  async function handleFile(file) {
    if (!file) return;
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
      FF.toast(t("请选择 JPG、PNG 或 WEBP 图片。", "Choose a JPG, PNG, or WebP photo."), true);
      return;
    }
    if (file.size > 32 * 1024 ** 2) {
      FF.toast(t("请选择一张不超过 32 MB 的原图。", "Choose an original photo up to 32 MB."), true);
      return;
    }
    const version = ++requestVersion;
    const area = document.getElementById("upload-area");
    try {
      const prepared = await FF.photo.jpeg(file, 1280, 1280, 0.88, file.size <= canUpload.maxBytes);
      const preview = await FF.photo.dataUrl(prepared);
      if (!area.isConnected || version !== requestVersion) return;
      if (prepared.size > canUpload.maxBytes) throw new Error("Compressed photo too large");
      area.innerHTML = previewState(preview, file.name);
      document.getElementById("result-area").innerHTML = waitingState();
      document.getElementById("rechoose").addEventListener("click", () => renderUploadArea());
      document.getElementById("start-identify").addEventListener("click", () => runIdentify(prepared));
    } catch {
      if (area.isConnected && version === requestVersion) FF.toast(t("照片无法处理，请选择较小的有效照片。", "Could not process that photo. Choose a smaller, valid image."), true);
    }
  }

  async function rememberResult(result, ranked, file, save) {
    const broad = result.source === "open_taxa";
    const curated = result.source === "curated_gallery" || (result.reference_candidates?.length && !result.taxa_status);
    const reference = result.reference_candidates?.[0];
    const taxon = broad ? result.taxa_candidates[0] : null;
    const flower = curated && !broad ? FF.data.byKey(reference?.page_slug) : ranked[0].flower;
    const unknown = result.taxa_status === "unrecognized";
    const confirmed = broad ? result.taxa_status === "high_match"
      : !unknown && (curated ? !result.reference_rejected && !result.ambiguous_pair : !result.low_score && !result.reference_unavailable);
    const key = unknown ? null : taxon?.species_id || flower?.key || null;
    const candidates = broad ? result.taxa_candidates.map(row => ({key: row.species_id, zh: row.zh_name, en: row.en_name, score: row.score}))
      : curated ? result.reference_candidates.filter(row => row.page_slug).map(row => ({key: row.page_slug, zh: row.zh_name, en: row.en_name, score: row.score}))
      : ranked.map(row => ({key: row.flower.key, zh: row.flower.zh, en: row.flower.en, score: row.score / 100}));
    const thumbnail = await FF.photo.jpeg(file, 1280, 320, 0.78).catch(() => null);
    await save({key, zh: unknown ? "暂未识别" : taxon?.zh_name || flower?.zh || "暂未确认",
      en: unknown ? "Unrecognized" : taxon?.en_name || flower?.en || "Unconfirmed",
      source: "identify", route: broad ? "open_taxa" : curated ? "curated_gallery" : "bloom25",
      status: confirmed ? "confirmed" : unknown ? "unrecognized" : "uncertain", candidates, thumbnail,
      speciesId: taxon?.species_id, folioKey: unknown ? null : broad ? taxon?.page_slug : flower?.key});
  }

  async function runIdentify(file) {
    const area = document.getElementById("result-area");
    const button = document.getElementById("start-identify");
    const version = ++requestVersion;
    const active = () => area.isConnected && version === requestVersion;
    const deep = document.getElementById("deep-gallery")?.checked;
    const upload = document.getElementById("preview-img")?.src;
    area.innerHTML = analyzingState();
    button.disabled = true;
    try {
      const post = path => FF.localService.request(path, {method: "POST", headers: {"Content-Type": file.type}, body: file});
      const predictOnService = () => post("/api/identify?bloom_only=1");
      let result;
      try { result = browserModel ? await browserModel.recognize(file) : await predictOnService(); }
      catch (error) {
        if (!browserModel || !localModel) throw error;
        if (!active()) return;
        result = await predictOnService();
      }
      if (!active()) return;
      if (canSearchGallery) result.low_score = result.candidates[0]?.score < localModel.bloomRouteMin;
      if (canSearchGallery && (deep || result.low_score)) {
        area.querySelector(".analyzing p").textContent = t("正在核对参考图库…", "Checking the reference gallery…");
        try {
          Object.assign(result, await post("/api/bioclip"));
        } catch {
          result.reference_unavailable = true;
        }
      }
      const ranked = result.candidates.map(candidate => ({ flower: FF.data.byKey(candidate.key), score: candidate.score * 100, classId: candidate.class_id }));
      if (ranked.length !== 3 || ranked.some(row => !row.flower || !Number.isFinite(row.score) || !Number.isInteger(row.classId))) {
        throw new Error(t("识别结果和花卉书页无法对应，请检查本机资料。", "The prediction does not match the local flower library."));
      }
      if (!active()) return;
      area.innerHTML = resultState(ranked, result, false, upload);
      FF.photo.comparisonImages(area);
      const references = result.source === "open_taxa" || result.reference_rejected || result.ambiguous_pair ? [] : (result.reference_candidates || []);
      const useBloom = !result.low_score && !result.taxa_status;
      const alternativeId = result.atlas_alternative?.species_id;
      FF.flowerLetter.remember([...references.map(row => row.page_slug),
        ...(result.taxa_candidates || []).map(row => row.species_id),
        ...(alternativeId ? [alternativeId] : []),
        ...(useBloom ? ranked.map(row => row.flower.key) : [])], upload);
      bindResult(ranked, file, version, upload);
      rememberResult(result, ranked, file, FF.store.historyWriter()).catch(() => {
        if (active()) FF.toast(t("识别已完成，个人记录暂未保存。", "Identification finished. History could not be saved."), true);
      });
    } catch (error) {
      if (!active()) return;
      area.innerHTML = waitingState();
      const message = browserModel ? t(`浏览器识别失败。${error.message}`, `Browser recognition failed. ${error.message}`)
        : error instanceof TypeError ? t("无法连接识别服务，请检查本机服务后重试。", "Cannot reach the local recognition service.") : error.message;
      FF.toast(message, true);
    } finally {
      if (active()) button.disabled = false;
    }
  }

  function renderUploadArea() {
    requestVersion++;
    FF.flowerLetter.remember([], null);
    document.getElementById("result-area").innerHTML = waitingState();
    document.getElementById("upload-area").innerHTML = emptyUpload();
    const dz = document.getElementById("dropzone");
    const input = document.getElementById("file-input");
    const camera = document.getElementById("camera-input");
    document.getElementById("open-camera").addEventListener("click", () => camera.click());
    camera.addEventListener("change", () => handleFile(camera.files[0]));
    dz.addEventListener("click", () => input.click());
    dz.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") input.click(); });
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("drag"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("drag"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("drag");
      handleFile(e.dataTransfer.files[0]);
    });
    input.addEventListener("change", () => handleFile(input.files[0]));
  }

  function render() {
    browserModel = FF.browserInference.enabled ? FF.browserInference : null;
    localModel = FF.localService.model;
    canUpload = browserModel || localModel;
    canSearchGallery = localModel?.referenceGallery;
    document.getElementById("view").innerHTML = shell();
    if (canUpload) renderUploadArea();
    else renderReplay();
  }

  return { render };
})();
