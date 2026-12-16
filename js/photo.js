FF.photo = (() => {
  const placeholder = new URL("assets/plant-placeholder.svg", document.baseURI).href;

  async function jpeg(file, maxEdge = 1280, maxWidth = maxEdge, quality = 0.88, preserveSmall = false) {
    const photo = await createImageBitmap(file);
    try {
      if (!photo.width || !photo.height || photo.width * photo.height > 48_000_000) throw new Error("Invalid photo dimensions");
      const ratio = Math.min(1, maxWidth / photo.width, maxEdge / Math.max(photo.width, photo.height));
      if (ratio === 1 && preserveSmall) return file;
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(photo.width * ratio));
      canvas.height = Math.max(1, Math.round(photo.height * ratio));
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(photo, 0, 0, canvas.width, canvas.height);
      return await new Promise((resolve, reject) => canvas.toBlob(blob => {
        if (blob?.type === "image/jpeg") resolve(blob);
        else reject(new Error("JPEG encoding failed"));
      }, "image/jpeg", quality));
    } finally { photo.close(); }
  }

  function dataUrl(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });
  }

  function comparisonImages(scope) {
    for (const img of scope.querySelectorAll("img[data-reference-photo]")) {
      const fallback = () => {
        if (!img.isConnected || img.src === placeholder) return;
        img.src = placeholder;
        img.alt = FF.language.text("暂无植物对照图", "No comparison photo available");
        const caption = img.nextElementSibling;
        if (caption?.tagName === "FIGCAPTION") caption.textContent = img.alt;
      };
      const timer = setTimeout(fallback, 3000);
      img.addEventListener("load", () => clearTimeout(timer), {once: true});
      img.addEventListener("error", () => { clearTimeout(timer); fallback(); }, {once: true});
      if (img.complete) { clearTimeout(timer); if (!img.naturalWidth) fallback(); }
    }
  }

  return {jpeg, dataUrl, placeholder, comparisonImages};
})();
