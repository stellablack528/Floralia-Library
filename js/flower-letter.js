window.FF = window.FF || {};

FF.flowerLetter = (() => {
  const {text: t} = FF.language;
  const width = 1080;
  const height = 1560;
  const serif = 'Georgia, "Noto Serif CJK SC", SimSun, "Microsoft YaHei", serif';
  const ink = "#274435";
  const muted = "#586b5d";
  let selection = null;

  function remember(keys, photo) {
    selection = photo ? {keys: new Set(keys), photo} : null;
  }

  function reading(flower, chosen) {
    const approved = chosen?.review_status === "approved" ? chosen
      : flower.taxon?.literary_records.find(record => record.review_status === "approved");
    if (approved) {
      const locator = approved.review_details?.source_locator || approved.locator;
      return {text: approved.excerpt, citation: `${approved.author} · ${approved.title} · ${locator}`,
        url: approved.review_details?.source_url || approved.url, quote: true};
    }
    if (flower.taxon) {
      const {taxon} = flower;
      const trait = taxon.morphology[0] || taxon.biological_traits[0];
      if (trait) return {text: t(trait.zh, trait.en), citation: trait.source_title, url: trait.source_url};
      return {text: t(`科 ${taxon.family} · 属 ${taxon.genus}`, `Family ${taxon.family} · Genus ${taxon.genus}`),
        citation: "iNaturalist", url: taxon.source};
    }
    const first = flower.culture.findIndex(row => row.excerpt);
    if (first !== -1) {
      const original = flower.culture[first];
      const [, , , title = original.title, creator = original.creator] = flower.english.culture[first];
      return {text: original.excerpt, citation: t(`${original.creator} · ${original.title}`, `${creator} · ${title}`),
        url: original.url, quote: true};
    }
    const published = flower.published_excerpts?.[0];
    if (published) return {text: published.excerpt, citation: `${published.author} · ${published.title} · PDF p. ${published.page_number}`,
      url: published.source_url, quote: true};
    const summary = flower.culture[0];
    if (summary) {
      const english = flower.english.culture[0];
      return {text: t(summary.our_summary, english[2]), citation: t(`${summary.creator} · ${summary.title}`,
        `${english[4] || summary.creator} · ${english[3] || summary.title}`), url: summary.url};
    }
    return {text: t(flower.flower_language.note?.zh || flower.note, flower.flower_language.note?.en || flower.english.note),
      citation: flower.flower_language.source.title, url: flower.flower_language.source.url};
  }

  function loadPhoto(source) {
    return new Promise((resolve, reject) => {
      const photo = new Image();
      const address = new URL(source, document.baseURI);
      if (!["http:", "https:", "data:", "blob:"].includes(address.protocol)) { reject(new Error("Invalid photo source")); return; }
      const timer = setTimeout(() => { reject(new Error("Photo timed out")); photo.removeAttribute("src"); }, 2500);
      photo.onload = () => { clearTimeout(timer); resolve(photo); };
      photo.onerror = () => { clearTimeout(timer); reject(new Error("Photo unavailable")); };
      if (/^https?:$/.test(address.protocol) && address.origin !== location.origin) photo.crossOrigin = "anonymous";
      photo.src = address.href;
    });
  }

  function png(canvas) {
    return new Promise((resolve, reject) => canvas.toBlob(blob => {
      if (blob) resolve(blob);
      else reject(new Error("PNG encoding failed"));
    }, "image/png"));
  }

  function lines(ctx, text, max, limit) {
    const segmenter = new Intl.Segmenter("zh", {granularity: "word"});
    const output = [];
    for (const paragraph of String(text).trim().split(/\r?\n/)) {
      let line = "";
      for (const {segment} of segmenter.segment(paragraph)) {
        const pieces = ctx.measureText(segment).width > max ? [...segment] : [segment];
        for (const piece of pieces) {
          if (line && ctx.measureText(line + piece).width > max) {
            output.push(line.trimEnd());
            line = "";
          }
          line += line ? piece : piece.trimStart();
        }
      }
      if (line) output.push(line.trimEnd());
    }
    if (output.length > limit) {
      output.length = limit;
      let last = output.at(-1);
      while (last && ctx.measureText(last + "…").width > max) last = [...last].slice(0, -1).join("");
      output[limit - 1] = last + "…";
    }
    return output;
  }

  function draw(canvas, flower, photo, citation, source) {
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#faf5e8";
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "#b1a88d";
    ctx.lineWidth = 2;
    ctx.strokeRect(34, 34, 1012, 1492);
    ctx.textBaseline = "top";
    const x = 82;
    const content = 916;

    function text(value, y, size, color = ink, limit = 1, style = "") {
      ctx.font = `${style}${size}px ${serif}`;
      ctx.fillStyle = color;
      const wrapped = lines(ctx, value, content, limit);
      const lineHeight = size * 1.28;
      wrapped.forEach((line, index) => ctx.fillText(line, x, y + index * lineHeight));
      return y + wrapped.length * lineHeight;
    }

    text("今日花笺  /  TODAY'S FLOWER LETTER", 80, 25, muted);
    text(flower.zh, 128, 65);
    text(flower.en, 216, 37);
    text(flower.latin, 269, 34, muted, 1, "italic ");
    const frame = {x, y: 334, w: content, h: 560};
    if (photo) {
      const scale = Math.max(frame.w / photo.naturalWidth, frame.h / photo.naturalHeight);
      const cropW = frame.w / scale, cropH = frame.h / scale;
      ctx.drawImage(photo, (photo.naturalWidth - cropW) / 2, (photo.naturalHeight - cropH) / 2, cropW, cropH,
        frame.x, frame.y, frame.w, frame.h);
    } else {
      ctx.fillStyle = "#ece9dc";
      ctx.fillRect(frame.x, frame.y, frame.w, frame.h);
      ctx.textAlign = "center";
      ctx.fillStyle = muted;
      ctx.font = `italic 44px ${serif}`;
      ctx.fillText(flower.latin, width / 2, 579, content - 80);
      ctx.textAlign = "left";
    }
    if (source) {
      text(`${source.credit} · ${source.license} · ${t("裁切", "cropped")}`, 910, 19, muted);
      text(source.source, 937, 18, muted);
    }
    const meaning = flower.flower_language;
    const category = meaning ? (meaning.editorial ? t("花语 · 编者题句", "Flower meaning · Editorial") : t("花语", "Flower meaning"))
      : t("植物分类", "Plant taxonomy");
    text(category, 976, 24, muted);
    text(meaning ? t(meaning.zh, meaning.en) : `${flower.taxon.family} · ${flower.taxon.genus}`, 1010, 38, ink, 2);
    ctx.beginPath();
    ctx.moveTo(x, 1117);
    ctx.lineTo(x + content, 1117);
    ctx.stroke();
    text(citation.quote ? t("原文摘录", "From the source") : t("资料导读", "Reading note"), 1140, 24, muted);
    const readingEnd = text(citation.text, 1177, 33, ink, 4);
    text(citation.citation, readingEnd + 15, 24, muted, 2);
    text("Floralia Library · 花与书页", 1460, 23, muted);
  }

  function link(text, address) {
    const anchor = document.createElement("a");
    anchor.href = address;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = text;
    return anchor;
  }

  async function show(flower, options = {}) {
    if (!flower || document.getElementById("flower-letter-dialog")) return;
    const remembered = selection?.keys.has(flower.key) ? selection.photo : null;
    const source = options.upload || remembered ? null : (options.reference || flower.profile_photo);
    const citation = reading(flower, options.literaryRecord);
    const dialog = document.createElement("dialog");
    dialog.id = "flower-letter-dialog";
    dialog.className = "flower-letter-dialog";
    dialog.setAttribute("aria-labelledby", "letter-heading");
    dialog.innerHTML = `<div class="letter-header"><h3 id="letter-heading">${t("今日花笺", "Today's flower letter")}</h3>
      <form method="dialog"><button class="btn-ghost" autofocus>${t("关闭", "Close")}</button></form></div>
      <div class="letter-preview"><p role="status">${t("正在生成花笺…", "Preparing your flower letter…")}</p>
      <canvas hidden></canvas><img class="letter-image" hidden alt="${t("花笺预览", "Flower letter preview")}"></div>
      <div class="letter-controls"><a class="btn-primary letter-download" hidden>${t("下载 PNG", "Download PNG")}</a>
        <button class="btn-ghost" type="button" id="letter-choose-photo">${t("使用我的照片", "Use my photo")}</button>
        <input type="file" accept="image/*,.heic,.heif" id="letter-photo-file" hidden>
        <p class="cam-caption letter-save-tip" hidden>${t("也可长按上方图片，选择「保存到照片」或「保存图片」。", "You can also touch and hold the image and choose Save to Photos or Save Image.")}</p>
        <div class="letter-sources"></div></div>`;
    document.body.append(dialog);
    dialog.showModal();
    let url;
    let replacement;
    const closeOnNavigate = () => dialog.close();
    window.addEventListener("hashchange", closeOnNavigate);
    dialog.addEventListener("close", () => {
      window.removeEventListener("hashchange", closeOnNavigate);
      if (url) URL.revokeObjectURL(url);
      dialog.remove();
      if (replacement) show(flower, {...options, upload: replacement});
    }, {once: true});

    const status = dialog.querySelector("[role=status]");
    const input = dialog.querySelector("#letter-photo-file");
    dialog.querySelector("#letter-choose-photo").addEventListener("click", () => input.click());
    input.addEventListener("change", async () => {
      const file = input.files[0];
      if (!file) return;
      try {
        if (file.size > 32 * 1024 ** 2 || !(FF.photo.portable(file) || FF.photo.highEfficiency(file))) throw new Error();
        const photo = await FF.photo.dataUrl(await FF.photo.jpeg(file));
        if (dialog.isConnected) { replacement = photo; dialog.close(); }
      } catch {
        status.hidden = false;
        status.textContent = t("无法读取照片。请尝试 32 MB 以内的 JPEG 或 PNG。", "Could not read this photo. Try a JPEG or PNG up to 32 MB.");
      } finally { input.value = ""; }
    });
    try {
      let credit = source;
      let image;
      const imagePath = options.upload || remembered || source?.path;
      try { if (imagePath) image = await loadPhoto(imagePath); }
      catch {
        credit = flower.profile_photo?.path !== imagePath ? flower.profile_photo : null;
        if (credit) image = await loadPhoto(credit.path).catch(() => null);
      }
      if (!image) credit = null;
      if (!dialog.isConnected) return;
      let canvas = dialog.querySelector("canvas");
      let blob;
      try {
        draw(canvas, flower, image, citation, credit);
        blob = await png(canvas);
      } catch (error) {
        if (!image) throw error;
        const clean = canvas.cloneNode(false);
        canvas.replaceWith(clean);
        canvas = clean;
        credit = null;
        draw(canvas, flower, null, citation, null);
        blob = await png(canvas);
      }
      if (!dialog.isConnected) return;
      const download = dialog.querySelector(".letter-download");
      url = URL.createObjectURL(blob);
      download.href = url;
      download.download = `floralia-${flower.key}.png`;
      const preview = dialog.querySelector(".letter-image");
      preview.src = url;
      preview.hidden = false;
      dialog.querySelector(".letter-save-tip").hidden = false;
      const sources = dialog.querySelector(".letter-sources");
      if (citation.url) sources.append(link(t("文字出处", "Text source"), citation.url));
      if (credit?.source) sources.append(link(t("照片出处", "Photo source"), credit.source));
      if (credit?.license_url) sources.append(link(credit.license, credit.license_url));
      status.hidden = true;
      download.hidden = false;
    } catch {
      status.textContent = t("花笺生成失败，请重试。", "The flower letter could not be generated. Please try again.");
    }
  }

  return {remember, show};
})();
