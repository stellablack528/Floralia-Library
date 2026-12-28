/* Share the pinned ONNX runtime between the page and its service worker. */
globalThis.FloraliaRuntime = (() => {
  function transaction(mode, operation) {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open("floralia-onnx-runtime-1.31.1", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("files");
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const db = open.result;
        const tx = db.transaction("files", mode);
        const request = operation(tx.objectStore("files"));
        tx.oncomplete = () => { db.close(); resolve(request.result); };
        tx.onabort = () => { db.close(); reject(tx.error); };
      };
    });
  }

  function get(url) { return transaction("readonly", files => files.get(url)).catch(() => undefined); }
  function put(url, contents) { return transaction("readwrite", files => files.put(contents, url)).catch(() => {}); }
  return {get, put};
})();
