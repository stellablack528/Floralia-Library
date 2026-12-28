FF.photo = (() => {
  const placeholder = new URL("assets/plant-placeholder.svg", document.baseURI).href;
  const highEfficiency = file => /(?:^image\/(?:heic|heif)(?:-sequence)?$)/i.test(file.type) || /\.hei[cf]$/i.test(file.name || "");
  const portable = file => /^image\/(jpeg|png|webp)$/i.test(file.type) || (!file.type && /\.(?:jpe?g|png|webp)$/i.test(file.name || ""));

  async function decode(file, options) {
    if (typeof createImageBitmap === "function") {
      try {
        const bitmap = await createImageBitmap(file, options);
        return {element: bitmap, width: bitmap.width, height: bitmap.height, close: () => bitmap.close()};
      } catch { /* Some engines decode more photo formats through an image element. */ }
    }
    const url = URL.createObjectURL(file);
    const image = new Image();
    try {
      await new Promise((resolve, reject) => {
        image.onload = resolve;
        image.onerror = () => reject(new Error("Unsupported photo"));
        image.src = url;
      });
      return {element: image, width: image.naturalWidth, height: image.naturalHeight, close: () => URL.revokeObjectURL(url)};
    } catch (error) { URL.revokeObjectURL(url); throw error; }
  }

  async function jpeg(file, maxEdge = 1280, maxWidth = maxEdge, quality = 0.88, preserveSmall = false) {
    // Both decode paths apply the file orientation. The canvas bakes it into any resized JPEG.
    const photo = await decode(file, {imageOrientation: "from-image"});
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
      ctx.drawImage(photo.element, 0, 0, canvas.width, canvas.height);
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

  return {jpeg, decode, highEfficiency, portable, dataUrl, placeholder, comparisonImages};
})();
