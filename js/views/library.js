/* ============================================================
   视图：花卉资料馆（列表 + 详情书页）
   列表支持搜索；进入详情会记入「我的足迹」。
   ============================================================ */
window.FF = window.FF || {};
FF.views = FF.views || {};

FF.views.library = (function () {
  const {text: t} = FF.language;
  const statusLabel = () => t("可查阅 · 暂未纳入拍照识别", "Library entry · Photo identification unavailable");
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const escapeHTML = (value) => String(value).replace(/[&<>"']/g, char => entities[char]);
  const traitLabels = {
    life_form: ["生活型", "Life form"], flowering_period: ["花期", "Flowering period"],
    native_range: ["原产地", "Native range"], growth_habit: ["生境与生长习性", "Habitat and growth"],
    light: ["光照", "Light"], cold_hardiness: ["耐寒性", "Cold hardiness"],
    flower_shape: ["花朵形态", "Flower shape"], flower_color: ["花色", "Flower colour"],
    petals: ["花瓣", "Petals"], inflorescence: ["花序", "Inflorescence"],
    leaf_shape: ["叶形", "Leaf shape"], height: ["株高", "Plant height"], field_marks: ["辨识特征", "Field marks"],
  };

  function traitList(section, values) {
    const fields = section === "biological_traits"
      ? ["life_form", "flowering_period", "native_range", "growth_habit", "light", "cold_hardiness"]
      : ["flower_shape", "flower_color", "petals", "inflorescence", "leaf_shape", "height", "field_marks"];
    const known = new Map((values || []).map(value => [value.field, value]));
    if (!known.size) return `<p class="folio-text">${t("资料待补充。", "Source-backed details are pending.")}</p>`;
    return `<dl class="folio-traits-list">${fields.filter(field => known.has(field)).map(field => {
      const row = known.get(field);
      const [zh, en] = traitLabels[field];
      return `<div><dt>${t(zh, en)}</dt><dd>${escapeHTML(t(row.zh, row.en))}
        ${row.source_url ? `<small>${sourceLink({url: row.source_url, title: row.source_title,
          publisher: row.status === "automatic" && !row.source_title.includes(" · ") ? "Wikipedia" : null})}
          ${row.status === "automatic" ? `<span class="source-status">${t("自动采集 · 待核对", "Collected · Awaiting review")}</span>` : ""}
          </small>` : ""}</dd></div>`;
    }).join("")}</dl>`;
  }

  function sourceLink(source) {
    const linkTitle = source.publisher ? t(`${source.publisher} · ${source.title}`, source.title) : source.title;
    return `<a href="${escapeHTML(source.url)}" target="_blank" rel="noopener noreferrer">${escapeHTML(linkTitle)}</a>`;
  }

  function mergedTraits(curated, taxon, section) {
    const entries = new Map((curated?.[section] || []).map(value => [value.field, value]));
    for (const value of taxon?.[section] || []) {
      if (!entries.has(value.field) || value.status === "reviewed") entries.set(value.field, value);
    }
    return [...entries.values()];
  }

  function localCulture(flower) {
    if (!FF.language.english) return flower.culture;
    return flower.culture.map((record, index) => {
      const [kind, theme, summary, title = record.title, creator = record.creator] = flower.english.culture[index];
      return {...record, kind, theme, title, creator, our_summary: summary, scope: ""};
    });
  }

  function flowerLanguageHTML(meaning) {
    const note = meaning.note && t(meaning.note.zh, meaning.note.en);
    return `
      <aside class="folio-meaning" aria-label="${t("花语", "Flower meaning")}">
        <span>${meaning.editorial ? t("花语 · 编者题句", "Flower meaning · Editorial") : t("花语", "Flower meaning")}</span>
        <p>${escapeHTML(t(meaning.zh, meaning.en))}</p>
        <details>
          <summary>${t("花语出处", "Source")}</summary>
          <div>${sourceLink(meaning.source)} · ${escapeHTML(meaning.locator)}</div>
          ${note ? `<div>${escapeHTML(note)}</div>` : ""}
        </details>
      </aside>`;
  }

  function profilePhotoHTML(flower) {
    const photo = flower.profile_photo;
    const alt = t(`${flower.zh}开花实拍`, `${flower.en} in flower`);
    return `<figure class="folio-profile-photo">
      <img src="${escapeHTML(photo.path)}" alt="${escapeHTML(alt)}" width="${photo.width}" height="${photo.height}" loading="lazy" decoding="async">
      <figcaption>
        <a href="${escapeHTML(photo.source)}" target="_blank" rel="noopener noreferrer">${escapeHTML(t(`摄影：${photo.credit}`, `Photo by ${photo.credit}`))}</a>
        <span aria-hidden="true"> · </span>
        <a href="${escapeHTML(photo.license_url)}" target="_blank" rel="noopener noreferrer">${escapeHTML(photo.license)}</a>
        <span class="folio-photo-edits">${t("图像经缩放与格式转换", "Resized and converted to WebP")}</span>
      </figcaption>
    </figure>`;
  }

  function cultureHTML(record) {
    const original = record.provenance_type ? record.provenance_type === "original_quote" : Boolean(record.excerpt);
    return `
      <article class="folio-culture">
        <h4>${escapeHTML(record.theme)}</h4>
        <p class="folio-text">${escapeHTML(record.kind)} · ${escapeHTML(record.creator)} · ${escapeHTML(record.title)}</p>
        ${original ? `
          <p class="folio-evidence-label">${t("原典原文", "Original source quotation")}</p>
          <blockquote class="folio-excerpt" lang="${escapeHTML(record.excerpt_language || "zh-CN")}">${escapeHTML(record.excerpt)}</blockquote>` : ""}
        <p class="folio-evidence-label">${t("项目整理", "Editorial summary")}</p>
        <p class="folio-text">${escapeHTML(record.our_summary)}</p>
        ${record.scope ? `<p class="folio-text">${escapeHTML(record.scope)}</p>` : ""}
        <p class="folio-text">${sourceLink(record)}${record.locator ? ` · ${escapeHTML(record.locator)}` : ""}</p>
      </article>`;
  }

  function evidenceHTML(record, status) {
    const citation = [record.author, record.title || record.original_name, record.publication_year,
      t(`PDF 第 ${record.page_number} 页`, `PDF page ${record.page_number}`)].filter(Boolean).map(escapeHTML).join(" · ");
    let link = "";
    if (record.source_url) {
      try {
        const url = new URL(record.source_url);
        if (url.protocol === "https:" || url.protocol === "http:") {
          if (/\.pdf$/i.test(url.pathname)) url.hash = `page=${record.page_number}`;
          link = ` · <a href="${escapeHTML(url.href)}" target="_blank" rel="noopener noreferrer">${t("查看原文", "Open source")}</a>`;
        }
      } catch {
        // Keep the written citation if the source address is unavailable.
      }
    }
    return `
      <article class="folio-culture folio-evidence">
        <h3>${escapeHTML(record.topic)}</h3>
        <p class="folio-evidence-label">${record.provenance_type === "editorial_summary"
          ? t("项目整理", "Editorial summary") : t("原典原文", "Original source quotation")}</p>
        <blockquote>${escapeHTML(record.excerpt)}</blockquote>
        <p class="folio-evidence-label">${t("中文整理", "Chinese notes")}</p>
        <p class="folio-text">${escapeHTML(record.content)}</p>
        <p class="folio-text">${citation}${link}</p>
        ${status === "translations" ? `
          <form class="translation-review" data-evidence-id="${escapeHTML(record.evidence_id)}" data-version="${escapeHTML(record.version)}">
            <label for="translation-${escapeHTML(record.evidence_id)}">${t("中文译文初稿", "Draft Chinese translation")} · ${escapeHTML(record.translation_model)}</label>
            <textarea id="translation-${escapeHTML(record.evidence_id)}" name="translation" rows="4" maxlength="4000" required>${escapeHTML(record.translation)}</textarea>
            <div class="evidence-actions">
              <button class="btn-primary" type="submit" value="verified">${t("通过译文", "Approve translation")}</button>
              <button class="btn-ghost" type="submit" value="rejected" formnovalidate>${t("退回译文", "Reject translation")}</button>
            </div>
          </form>` : record.translation ? `
          <p class="folio-evidence-label">${t("中文译文", "Chinese translation")}</p>
          <p class="folio-text evidence-translation">${escapeHTML(record.translation)}</p>` : status === "published" ? "" : `
          <button class="btn-ghost translate-evidence" type="button" data-evidence-id="${escapeHTML(record.evidence_id)}">${t("生成中文译文", "Generate Chinese translation")}</button>`}
        ${status === "pending" ? `<form class="evidence-actions" data-evidence-id="${escapeHTML(record.evidence_id)}" data-version="${escapeHTML(record.version)}">
          ${!record.title?.trim() ? `<label>${t("来源作品名（通过审核时必填）", "Source title (required for approval)")}
            <input name="title" type="text" maxlength="300" /></label>` : ""}
          <button class="btn-primary" type="submit" value="approved">${t("通过摘录", "Approve excerpt")}</button>
          <button class="btn-ghost" type="submit" value="rejected">${t("不通过", "Reject excerpt")}</button>
        </form>` : ""}
      </article>`;
  }

  function bindEvidence(classKey) {
    const published = document.getElementById("evidence-published");
    const review = document.getElementById("evidence-review");
    const pending = document.getElementById("evidence-pending");
    const feedback = document.getElementById("evidence-feedback");
    const translations = document.getElementById("translation-pending");
    const url = `/api/evidence/${encodeURIComponent(classKey)}`;
    const reads = new WeakMap();

    async function loadRecords(container, status = "approved") {
      const request = {};
      reads.set(container, request);
      const latest = () => container.isConnected && reads.get(container) === request;
      try {
        const {records} = await FF.localService.request(url + "?status=" + status);
        if (latest()) {
          const emptyMessages = { approved: t("暂无已审核的文献摘录。", "No approved excerpts yet."), pending: t("暂无待审核的摘录。", "No excerpts await review."),
            translations: t("暂无待审核的译文。", "No translations await review.") };
          container.innerHTML = records.length ? records.map(record => evidenceHTML(record, status)).join("") : emptyMessages[status];
        }
      } catch {
        if (latest()) container.textContent = t("暂时无法读取文献摘录。", "Excerpts could not be loaded.");
      }
    }

    function refreshReview() {
      return Promise.all([loadRecords(pending, "pending"), loadRecords(translations, "translations")]);
    }

    async function post(action, data) {
      try {
        return await FF.localService.request(url + action, {
          method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
        });
      } catch (error) {
        if (error.status === 409) await refreshReview();
        throw new Error(t(error.message, "The local service could not save the changes."));
      }
    }

    review.addEventListener("toggle", () => {
      if (review.open) {
        loadRecords(published);
        refreshReview();
      }
    });
    async function generate(event) {
      const button = event.target.closest(".translate-evidence");
      if (!button) return;
      button.disabled = true;
      review.open = true;
      feedback.textContent = t("正在本机生成中文译文…", "Generating a Chinese draft locally…");
      feedback.scrollIntoView({ block: "nearest" });
      try {
        const result = await post("/translate", { evidence_id: Number(button.dataset.evidenceId) });
        await refreshReview();
        feedback.textContent = result.status === "verified" ? t("这条译文已通过审核。", "This translation is already approved.") : t("译文初稿已保存，请对照原文审核。", "Draft saved. Compare it with the original before approval.");
      } catch (error) {
        feedback.textContent = error instanceof TypeError ? t("无法连接本机服务，请重试。", "Cannot reach the local service.") : error.message;
      } finally {
        button.disabled = false;
      }
    }
    published.addEventListener("click", generate);
    pending.addEventListener("click", generate);

    async function submitReview(event) {
      event.preventDefault();
      const form = event.target;
      const decision = event.submitter?.value;
      if (!decision) return;
      const isTranslation = form.classList.contains("translation-review");
      const buttons = [...form.querySelectorAll("button")];
      buttons.forEach(button => { button.disabled = true; });
      feedback.textContent = t("正在保存审核结果…", "Saving the review…");
      try {
        await post(isTranslation ? "/review-translation" : "", {
          evidence_id: Number(form.dataset.evidenceId), version: form.dataset.version, decision,
          title: isTranslation ? undefined : form.elements.title?.value,
          translation: isTranslation ? form.elements.translation.value : undefined
        });
        const item = isTranslation ? "译文" : "摘录";
        feedback.textContent = decision !== "rejected" ? t(`${item}已通过审核。`, "Review approved.") : t(`${item}已退回。`, "Review rejected.");
        await Promise.all([loadRecords(published), refreshReview()]);
      } catch (error) {
        feedback.textContent = error instanceof TypeError ? t("无法连接本机服务，请重试。", "Cannot reach the local service.") : error.message;
        buttons.forEach(button => { button.disabled = false; });
      }
    }
    pending.addEventListener("submit", submitReview);
    translations.addEventListener("submit", submitReview);

    document.getElementById("publish-catalog").addEventListener("click", async event => {
      const button = event.currentTarget;
      button.disabled = true;
      feedback.textContent = t("正在发布书页…", "Publishing the folios…");
      try {
        const result = await FF.localService.request("/api/admin/publish", {method: "POST"});
        const {folios, culture, published_excerpts: excerpts, locator_warnings: warnings} = result;
        feedback.textContent = t(
          `已发布 ${folios} 张书页、${culture} 条文化资料和 ${excerpts} 条已审核摘录。${warnings.length ? `另有 ${warnings.length} 条旧资料定位待核对。` : ""}刷新页面即可查看。`,
          `Published ${folios} folios, ${culture} cultural records and ${excerpts} approved excerpts.${warnings.length ? ` ${warnings.length} legacy citations still need a locator check.` : ""} Reload to see the updated pages.`
        );
      } catch (error) {
        feedback.textContent = error.message;
      } finally {
        button.disabled = false;
      }
    });
  }

  /* ---------- 列表 ---------- */
  function cardHTML(f, lit) {
    const fav = FF.store.isFavorite(f.key) ? '<span class="fav">&#10084;</span>' : "";
    const [record] = localCulture(f);
    return `
      <a class="lib-card${f.profile_photo?.path ? " lib-card-illustrated" : ""}" data-lit="${lit}" href="#/library/${encodeURIComponent(f.key)}">
        ${f.profile_photo?.path ? `<div class="lib-card-photo"><img src="${escapeHTML(f.profile_photo.path)}" alt="" loading="lazy" decoding="async"><span class="lib-photo-credit">${escapeHTML(f.profile_photo.credit)} · ${escapeHTML(f.profile_photo.license)}</span></div>` : ""}
        ${fav}
        <div class="lib-card-body">
        <div class="zh">${escapeHTML(t(f.zh, f.en))}</div>
        <div class="en">${escapeHTML(t(f.en, f.latin))}</div>
        ${record ? `<div class="speak">${escapeHTML(record.kind)} · ${escapeHTML(record.theme)}</div>` : ""}
        ${FF.localService.model && !FF.recognition.supports(f.key) ? `<div class="speak">${statusLabel()}</div>` : ""}
        <span class="folio-collection">${lit ? t("已点亮", "Discovered") : t("未点亮", "Undiscovered")}</span>
        </div>
      </a>`;
  }

  function taxonCard(row) {
    const profileText = {
      collected: t("两类植物资料可查", "Both botanical sections available"),
      partial: t("已有部分植物资料", "Partial botanical profile"),
      missing: t("植物资料待补充", "Botanical profile pending"),
      pending: t("植物资料待采集", "Botanical profile pending"),
    }[row.botany_status];
    return `<a class="lib-card" href="#/library/${encodeURIComponent(row.species_id)}">
      <div class="zh">${escapeHTML(t(row.zh_name, row.en_name))}</div>
      <div class="en">${escapeHTML(row.latin_name)}</div>
      <div class="speak">${escapeHTML(row.family)}</div>
      <span class="folio-collection">${profileText || ""}</span>
    </a>`;
  }

  let atlasRequest;
  const atlasBuckets = new Map();

  async function atlasJSON(name) {
    const response = await fetch(new URL(`js/taxa/${name}`, document.baseURI));
    if (!response.ok) throw new Error(`Atlas HTTP ${response.status}`);
    return response.json();
  }

  function atlasIndex() {
    atlasRequest ||= atlasJSON("index.json").then(data => {
      if (data.schema !== 1 || !Array.isArray(data.index) || !data.buckets?.length) throw new Error("Invalid atlas index");
      return data;
    }).catch(error => { atlasRequest = null; throw error; });
    return atlasRequest;
  }

  async function taxonDetails(index, row) {
    const number = Number(row.species_id.slice(5));
    const filename = index.buckets[number % index.buckets.length];
    if (!/^detail-\d{2}-[a-f0-9]{16}\.json$/.test(filename)) throw new Error("Invalid atlas detail file");
    if (!atlasBuckets.has(filename)) {
      atlasBuckets.set(filename, atlasJSON(filename).catch(error => { atlasBuckets.delete(filename); throw error; }));
    }
    const bucket = await atlasBuckets.get(filename);
    if (!Object.hasOwn(bucket, row.species_id)) throw new Error("Plant is missing from the atlas detail file");
    return {...row, ...bucket[row.species_id]};
  }

  function atlasFailure() {
    return location.protocol === "file:"
      ? t("当前通过 file:// 直接打开。请使用 Floralia 本机服务或 HTTP 静态服务浏览完整详情。",
          "This page was opened through file://. Use the local Floralia service or an HTTP static server for full plant details.")
      : t("暂时无法加载图鉴资料。", "Atlas data is temporarily unavailable.");
  }

  function renderList() {
    const local = FF.localService.model;
    const cards = FF.data.flowers;
    const lit = FF.store.litFlowers();
    const discovered = new Set(FF.store.discoveries().map(row => row.speciesId).filter(Boolean));
    const countLit = cards.filter(flower => lit.has(flower.key)).length;
    document.getElementById("view").innerHTML = `
      <div class="page">
        <div class="page-kicker">${t("THE HERBARIUM · 花卉资料馆", "THE HERBARIUM")}</div>
        <h2>${t("花之书", "Flower Library")}</h2>
        <p class="lede">${t(`资料馆收录 ${FF.data.flowers.length} 页。${local ? `其中 ${FF.recognition.count} 类可拍照识别。` : ""}`, `${FF.data.flowers.length} flower folios. ${local ? `${FF.recognition.count} categories supported by photo identification.` : "Browse plant profiles, literature and historical uses."}`)}</p>
        <div class="catalog-progress">
          <label for="folio-progress">${t(`已点亮 ${countLit} / ${cards.length} 种花谱`, `Discovered ${countLit} / ${cards.length} flowers`)}</label>
          <progress id="folio-progress" value="${countLit}" max="${cards.length || 1}"></progress>
        </div>
        <div class="catalog-progress">
          <label id="atlas-progress-label" for="atlas-progress">${t(`已点亮 ${discovered.size} / 1,000 种图鉴植物`, `Discovered ${discovered.size} / 1,000 atlas plants`)}</label>
          <progress id="atlas-progress" value="${discovered.size}" max="1000"></progress>
        </div>
        ${local ? `<p><a class="btn-ghost import-link" href="#/documents/import">${t("导入 PDF 文献", "Import a PDF")}</a></p>` : ""}
        <div class="lib-toolbar">
          <div class="lib-search">
            <span class="glyph">&#9906;</span>
            <input id="lib-q" type="search" aria-label="${t("搜索花卉资料", "Search flower folios")}" placeholder="${t("搜索花名、学名、作品或关键词…", "Search names, species, works or keywords…")}">
          </div>
          <label class="lib-lit-filter"><input type="checkbox" id="lib-lit-only"> ${t("只看已点亮", "Discovered only")}</label>
          <label class="lib-lit-filter"><input type="checkbox" id="lib-taxa"> ${t("浏览广谱图鉴", "Browse the plant atlas")}</label>
          <div class="lib-count" id="lib-count"></div>
        </div>
        <div class="lib-grid" id="lib-grid"></div>
        <button class="btn-ghost" id="lib-more" type="button" hidden>${t("查看更多植物", "Show more plants")}</button>
      </div>`;

    const input = document.getElementById("lib-q");
    const litOnly = document.getElementById("lib-lit-only");
    const grid = document.getElementById("lib-grid");
    const count = document.getElementById("lib-count");
    const taxaToggle = document.getElementById("lib-taxa");
    const more = document.getElementById("lib-more");
    let limit = 48;
    let atlasRows;

    function indexReady(rows) {
      atlasRows = rows;
      for (const row of rows) {
        if (row.page_slug && lit.has(row.page_slug)) discovered.add(row.species_id);
      }
      document.getElementById("atlas-progress").value = discovered.size;
      document.getElementById("atlas-progress-label").textContent =
        t(`已点亮 ${discovered.size} / 1,000 种图鉴植物`, `Discovered ${discovered.size} / 1,000 atlas plants`);
    }

    function drawList() {
      const q = input.value.trim().toLowerCase();
      more.hidden = true;
      if (taxaToggle?.checked) {
        if (!atlasRows) {
          grid.textContent = t("正在加载图鉴索引…", "Loading the plant index…");
          count.textContent = "";
          atlasIndex().then(index => {
            if (!grid.isConnected) return;
            indexReady(index.index);
            drawList();
          }).catch(() => {
            if (grid.isConnected && taxaToggle.checked) grid.textContent = atlasFailure();
          });
          return;
        }
        const matches = atlasRows.filter(row => (!litOnly.checked || discovered.has(row.species_id)) && [row.zh_name, row.en_name, row.latin_name, row.family, row.genus]
          .some(value => value.toLowerCase().includes(q)));
        grid.innerHTML = matches.slice(0, limit).map(taxonCard).join("") || `<p>${t("未找到对应植物。", "No matching plants.")}</p>`;
        count.textContent = t(`共 ${matches.length} 种植物`, `${matches.length} plants`);
        more.hidden = matches.length <= limit;
        return;
      }
      const list = cards.filter((f) => {
        if (litOnly.checked && !lit.has(f.key)) return false;
        const topics = [...f.culture, ...localCulture(f)].flatMap(record => [record.kind, record.theme, record.creator, record.title, record.our_summary]);
        return !q || [f.zh, f.en, f.latin, f.family, f.genus, ...(f.aliases || []), ...f.traits, ...topics].join(" ").toLowerCase().includes(q);
      });
      grid.innerHTML = list.length
        ? list.map(f => cardHTML(f, lit.has(f.key))).join("")
        : `<div class="lib-empty" style="grid-column:1/-1;">${litOnly.checked && !q
          ? t("拍照识别一朵花，就能点亮它的书页。", "Identify a flower photo to discover its folio.")
          : t(`找不到「${escapeHTML(input.value)}」，换个关键词试试。`, `No folios match “${escapeHTML(input.value)}”. Try another search.`)}</div>`;
      count.textContent = t(`共 ${list.length} 页 · 全 ${FF.data.flowers.length} 页`, `${list.length} of ${FF.data.flowers.length} folios`);
    }

    input.addEventListener("input", () => { limit = 48; drawList(); });
    litOnly.addEventListener("change", drawList);
    taxaToggle?.addEventListener("change", () => { limit = 48; drawList(); });
    more.addEventListener("click", () => { limit += 48; drawList(); });
    if (lit.size) atlasIndex().then(index => {
      if (grid.isConnected) { indexReady(index.index); drawList(); }
    }).catch(() => {});
    drawList();
  }

  function corpusRecord(record, index) {
    const review = record.review_details;
    return `<article class="folio-culture"><h4>${escapeHTML(record.title)}</h4>
      <p class="folio-evidence-label">${t("语料检索", "Corpus match")}
      ${record.review_status === "pending" ? `<span class="source-status">${t("语料命中 · 待审", "Corpus match · Pending review")}</span>` : ""}</p>
      <blockquote class="folio-excerpt" lang="${escapeHTML(record.language)}">${escapeHTML(record.excerpt)}</blockquote>
      <p class="folio-text">${escapeHTML(record.author)} · ${sourceLink({url: record.url, title: record.title, publisher: t("语料出处", "Corpus source")})}
        · ${escapeHTML(record.locator)} · ${escapeHTML(t(`命中词：${record.matched_term}`, `Matched term: ${record.matched_term}`))}</p>
      ${review ? `<p class="folio-text">${escapeHTML(t(review.note_zh, review.note_en))} ·
        ${sourceLink({url: review.source_url, title: review.source_locator})}</p>` : ""}
      ${record.review_status === "approved" ? `<button class="btn-ghost" type="button" data-letter-corpus="${index}">
        ${t("用这段生成花笺", "Use this excerpt in a flower letter")}</button>` : ""}
    </article>`;
  }

  function relatedLiterature(context) {
    if (!context) return "";
    const title = context.relation === "genus" ? t("同属文化延伸", "Literature from the same genus")
      : t("同科文化延伸", "Literature from the same family");
    return `<h4 class="folio-label">${title}</h4><p class="folio-text">${t("以下文字的出处对应所列近缘植物。", "These sources describe the related plants shown below.")}</p>
      ${context.origins.map(origin => {
        const flower = FF.data.byKey(origin.folio_key);
        const entry = flower && (localCulture(flower).find(row => row.excerpt) || localCulture(flower)[0]);
        if (!entry) return "";
        return `<article class="folio-culture"><p class="folio-text"><a href="#/library/${encodeURIComponent(origin.folio_key)}">${escapeHTML(t(origin.zh_name, origin.en_name))}</a>
          · <i>${escapeHTML(origin.latin_name)}</i></p>${cultureHTML(entry)}</article>`;
      }).join("")}`;
  }

  function renderTaxon(taxon) {
    const title = t(taxon.zh_name, taxon.en_name);
    const curated = FF.data.byKey(taxon.page_slug);
    const traits = section => mergedTraits(curated, taxon, section);
    const candidates = taxon.literary_records.filter(row => row.review_status === "pending");
    const approved = taxon.literary_records.filter(row => row.review_status === "approved");
    const view = document.getElementById("view");
    view.innerHTML = `<div class="page"><div class="folio-wrap"><article class="folio-card">
      <a class="back" href="#/library">&#8592; ${t("返回资料馆", "Back to the library")}</a>
      <h2 class="folio-name">${escapeHTML(title)}</h2>
      <div class="folio-latin">${escapeHTML(taxon.latin_name)}</div>
      <div class="folio-en">${escapeHTML(t(taxon.en_name, taxon.zh_name))} · ${escapeHTML(taxon.family)} · ${escapeHTML(taxon.genus)}</div>
      ${curated ? `<p><a href="#/library/${encodeURIComponent(curated.key)}">${t("打开馆藏书页", "Open the collection folio")}</a></p>` : ""}
      <section class="folio-section" aria-label="${t("对照图", "Comparison photos")}">
        <div class="reference-photos atlas-photos" id="taxon-photos" aria-live="polite">
          ${curated ? profilePhotoHTML(curated) : ""}
        </div>
        <p class="folio-text" id="taxon-photo-status" aria-live="polite"></p>
      </section>
      <section class="folio-section"><h3>${t("生物属性", "Biological traits")}</h3>${traitList("biological_traits", traits("biological_traits"))}</section>
      <section class="folio-section"><h3>${t("外形特征", "Morphology")}</h3>${traitList("morphology", traits("morphology"))}</section>
      <p class="folio-text">${sourceLink({url: taxon.source, title: taxon.latin_name, publisher: "iNaturalist"})}
        ${curated ? ` · ${curated.sources.map(sourceLink).join(" · ")}` : ""}</p>
      <section class="folio-section"><h3>${t("文学与文化资料", "Literature and culture")}</h3>
        ${curated ? localCulture(curated).map(cultureHTML).join("") : ""}
        ${approved.map(corpusRecord).join("")}
        ${relatedLiterature(taxon.literary_context)}
        ${candidates.length ? `<details><summary>${t("查看待审语料候选", "View unreviewed corpus matches")}</summary>${candidates.map(corpusRecord).join("")}</details>` : ""}
        ${!curated && !approved.length && !taxon.literary_context && !candidates.length ? `<p class="folio-text">${t("文学资料待补充。", "Literary sources are pending.")}</p>` : ""}
      </section>
      <div class="folio-actions"><button class="btn-ghost" type="button" id="folio-letter">${t("生成今日花笺", "Make a flower letter")}</button></div>
      ${FF.views.history.personalSection(true)}
    </article></div></div>`;
    const photos = view.querySelector("#taxon-photos");
    const status = view.querySelector("#taxon-photo-status");
    let reference = curated?.profile_photo;
    if (FF.localService.model) {
      status.textContent = t("正在查找 iNaturalist 对照图…", "Looking for iNaturalist comparison photos…");
      FF.localService.request(`/api/taxon/preview?species_id=${encodeURIComponent(taxon.species_id)}`, {signal: AbortSignal.timeout(3000)}).then(result => {
        if (!photos.isConnected) return;
        if (!result.photos.length) throw new Error();
        status.textContent = "";
        if (!reference) {
          const first = result.photos[0];
          reference = {...first, path: first.url, credit: first.attribution};
        }
        photos.insertAdjacentHTML("beforeend", result.photos.map(photo => `<figure>
          <img data-reference-photo src="${escapeHTML(photo.url)}" alt="${escapeHTML(title)}">
          <figcaption>${escapeHTML(photo.attribution)} · ${sourceLink({url: photo.source, publisher: "iNaturalist", title: "iNaturalist"})}
            · ${sourceLink({url: photo.license_url, title: photo.license, publisher: t("许可", "License")})}</figcaption>
        </figure>`).join(""));
        FF.photo.comparisonImages(photos);
      }).catch(() => {
        if (!photos.isConnected) return;
        if (!curated) photos.innerHTML = `<img src="${FF.photo.placeholder}" alt="">`;
        status.textContent = t("暂无 iNaturalist 对照图。", "No iNaturalist comparison photo available.");
      });
    } else if (!curated) {
      photos.innerHTML = `<img src="${FF.photo.placeholder}" alt="">`;
      status.textContent = t("接入本机服务可查找对照图。", "Connect the local service to look up photos.");
    }
    const flower = {
      key: taxon.species_id, zh: taxon.zh_name, en: taxon.en_name, latin: taxon.latin_name, taxon
    };
    FF.views.history.bindPersonal(view.querySelector("[data-personal]"), flower);
    view.querySelector("#folio-letter").addEventListener("click", () => FF.flowerLetter.show(flower, {reference}));
    for (const button of view.querySelectorAll("[data-letter-corpus]")) {
      button.addEventListener("click", () => FF.flowerLetter.show(flower,
        {reference, literaryRecord: approved[Number(button.dataset.letterCorpus)]}));
    }
  }

  /* ---------- 详情书页 ---------- */
  function renderDetail(params) {
    const f = FF.data.byKey(params.key);
    if (f) {
      renderFolio(f);
      const marker = document.getElementById("folio-botany");
      atlasIndex().then(async index => {
        const row = index.index.find(entry => entry.page_slug === f.key);
        if (row && marker?.isConnected) {
          const taxon = await taxonDetails(index, row);
          if (marker.isConnected) {
            for (const section of ["biological_traits", "morphology"]) {
              marker.querySelector(`[data-atlas-field="${section}"]`).innerHTML = traitList(section, mergedTraits(f, taxon, section));
            }
            const literature = marker.closest(".folio-card").querySelector("[data-atlas-literature]");
            const approved = taxon.literary_records.filter(record => record.review_status === "approved");
            literature.innerHTML = approved.map(corpusRecord).join("");
            for (const button of literature.querySelectorAll("[data-letter-corpus]")) {
              button.addEventListener("click", () => FF.flowerLetter.show(f,
                {literaryRecord: approved[Number(button.dataset.letterCorpus)]}));
            }
          }
        }
      }).catch(() => { if (marker?.isConnected) marker.querySelector("[data-atlas-status]").textContent = atlasFailure(); });
      return;
    }
    if (!/^inat-[1-9]\d*$/.test(params.key)) { location.hash = "#/library"; return; }
    const view = document.getElementById("view");
    const holder = document.createElement("div");
    holder.className = "page";
    view.replaceChildren(holder);
    holder.innerHTML = `<p class="folio-text" role="status"></p><button class="btn-ghost" type="button" hidden>${t("重试", "Retry")}</button>`;
    const status = holder.querySelector("p");
    const retry = holder.querySelector("button");
    const load = async () => {
      status.textContent = t("正在加载植物详情…", "Loading plant details…");
      retry.hidden = true;
      try {
        const index = await atlasIndex();
        const row = index.index.find(entry => entry.species_id === params.key);
        if (!row) {
          status.textContent = t("图鉴里未找到这个物种。", "This species is absent from the atlas.");
          return;
        }
        const taxon = await taxonDetails(index, row);
        if (holder.isConnected) renderTaxon(taxon);
      } catch {
        status.textContent = atlasFailure();
        retry.hidden = location.protocol === "file:";
      }
    };
    retry.addEventListener("click", load);
    load();
  }

  function renderFolio(f) {
    const recognizable = FF.recognition.supports(f.key);
    const evidenceAvailable = Boolean(FF.localService.model);

    /* 浏览记录：同一朵花 10 分钟内不重复记录 */
    const hist = FF.store.history();
    const last = hist.find((h) => h.key === f.key);
    if (!last || Date.now() - last.time > 10 * 60 * 1000) {
      FF.store.addHistory({ key: f.key, zh: f.zh, en: f.en, source: "library" }).catch(() => {});
    }

    const favOn = FF.store.isFavorite(f.key);
    const culture = localCulture(f);
    const profile = t(f, f.english);
    const name = t(f.zh, f.en);
    const [botany, literatureLabel] = t(["植物档案", "文学典故与用物史"], ["Plant profile", "Literature & history of use"]);
    const favorite = on => on ? t("&#10084; 已收藏 · 点击取消", "&#10084; Remove bookmark") : t("&#9825; 收藏这页书", "&#9825; Bookmark this folio");
    document.getElementById("view").innerHTML = `
      <div class="page">
        <div class="folio-wrap">
          <div class="folio-card">
            <a class="back" href="#/library">&#8592; ${t("返回资料馆", "Back to the library")}</a>
            <h2 class="folio-name">${escapeHTML(name)}</h2>
            <div class="folio-latin">${t("代表植物", "Representative species")} · ${escapeHTML(f.latin)}</div>
            <div class="folio-en">${escapeHTML(t(`${f.en} · ${f.family} · ${f.genus}`, `${profile.family} · ${f.latin.split(" ")[0]}`))}</div>
            ${FF.localService.model && !recognizable ? `<p class="folio-text">${statusLabel()}</p>` : ""}
            ${flowerLanguageHTML(f.flower_language)}
            <nav class="folio-jump" aria-label="${t("书页目录", "Folio sections")}">
              <button type="button" data-section="folio-botany">${botany}</button>
              <button type="button" data-section="folio-literature">${literatureLabel}</button>
            </nav>
            <section class="folio-section" id="folio-botany" tabindex="-1" aria-labelledby="folio-botany-heading">
              <h3 id="folio-botany-heading">${botany}</h3>
              <div class="folio-profile">
                ${profilePhotoHTML(f)}
                <div class="folio-profile-notes">
                  <h4 class="folio-label">${t("生物属性", "Biological traits")}</h4>
                  <div data-atlas-field="biological_traits">${traitList("biological_traits", f.biological_traits)}</div>
                  <h4 class="folio-label">${t("外形特征", "Morphology")}</h4>
                  <div data-atlas-field="morphology">${traitList("morphology", f.morphology)}</div>
                  <p class="folio-text" data-atlas-status aria-live="polite"></p>
                  <div class="folio-label">${t("类别说明", "Species notes")}</div>
                  <div class="folio-text">${escapeHTML(profile.note)}</div>
                  ${profile.comparison ? `<h4 class="folio-label">${t("容易混淆的花", "Look-alikes")}</h4><p class="folio-text">${escapeHTML(profile.comparison)}</p>` : ""}
                  <div class="folio-label">${t("植物资料来源", "Botanical sources")}</div>
                  <div class="folio-text">${f.sources.map(sourceLink).join("<br>")}</div>
                </div>
              </div>
            </section>
            <section class="folio-section" id="folio-literature" tabindex="-1" aria-labelledby="folio-literature-heading">
              <h3 id="folio-literature-heading">${literatureLabel}</h3>
              ${culture.length ? culture.map(cultureHTML).join("") : `<p class="folio-text">${t("文学典故与用物史待补充。", "Literary references and historical uses are pending.")}</p>`}
              <div data-atlas-literature></div>
            </section>
            ${f.published_excerpts?.length ? `
              <section class="folio-section" aria-labelledby="folio-published-excerpts">
                <h3 id="folio-published-excerpts">${t("文献摘录", "Source excerpts")}</h3>
                ${f.published_excerpts.map(record => evidenceHTML(record, "published")).join("")}
              </section>` : ""}
            ${evidenceAvailable ? `
              <details id="evidence-review" class="evidence-review">
                <summary>${t("审核文献摘录", "Review excerpts")}</summary>
                <p class="folio-text">${t("打开原文，核对摘录、页码和中文整理后再提交。", "Open the source and check the excerpt, page number and notes before approving.")}</p>
                <button id="publish-catalog" class="btn-primary" type="button">${t("发布更新到书页", "Publish folio updates")}</button>
                <p id="evidence-feedback" class="folio-text" role="status"></p>
                <div id="evidence-pending" class="folio-text">${t("正在读取待审核的摘录…", "Loading excerpts for review…")}</div>
                <div class="folio-label">${t("待审核译文", "Translations for review")}</div>
                <div id="translation-pending" class="folio-text">${t("正在读取待审核的译文…", "Loading translations for review…")}</div>
                <div class="folio-label">${t("已审核摘录", "Approved excerpts")}</div>
                <div id="evidence-published" class="folio-text" aria-live="polite">${t("正在读取已审核的摘录…", "Loading approved excerpts…")}</div>
              </details>` : ""}
            ${FF.views.history.personalSection()}
            <div class="folio-actions">
              <button class="fav-toggle ${favOn ? "on" : ""}" id="fav-btn">${favorite(favOn)}</button>
              <button class="btn-ghost" type="button" id="folio-letter">${t("生成今日花笺", "Make a flower letter")}</button>
              ${recognizable ? `<button class="btn-primary" id="identify-again">${t("上传照片识别", "Identify a photo")}<span class="arrow">&#8594;</span></button>` : ""}
            </div>
          </div>
        </div>
      </div>`;

    for (const button of document.querySelectorAll(".folio-jump button")) {
      button.addEventListener("click", () => {
        const section = document.getElementById(button.dataset.section);
        section.focus({preventScroll: true});
        section.scrollIntoView({block: "start"});
      });
    }

    FF.views.history.bindPersonal(document.querySelector("[data-personal]"), f);
    document.getElementById("fav-btn").addEventListener("click", async (e) => {
      const button = e.currentTarget;
      button.disabled = true;
      try {
        const on = await FF.store.toggleFavorite(f.key, f.zh, f.en);
        button.className = "fav-toggle " + (on ? "on" : "");
        button.innerHTML = favorite(on);
        FF.toast(on ? t(`「${name}」已加入收藏。`, `Bookmarked ${name}.`) : t(`已取消收藏「${name}」。`, `Removed the bookmark for ${name}.`));
      } catch { FF.toast(t("收藏暂未保存。", "Bookmark could not be saved."), true); }
      finally { button.disabled = false; }
    });
    document.getElementById("identify-again")?.addEventListener("click", () => {
      location.hash = "#/identify";
    });
    document.getElementById("folio-letter").addEventListener("click", () => FF.flowerLetter.show(f));
    if (evidenceAvailable) bindEvidence(f.key);
    window.scrollTo(0, 0);
  }

  return { renderList, renderDetail };
})();
