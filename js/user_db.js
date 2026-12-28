/* Origin-local flower ledgers. The application scopes every transaction to one reader. */
FF.userDB = (() => {
  const tables = ["history", "discoveries", "notes", "favorites", "meta"];
  const personal = tables.slice(0, -1);
  const maxHistory = 200;
  const maxPhotos = 12 * 1024 ** 2;
  const maxPhoto = 256 * 1024;
  const empty = () => Object.fromEntries(tables.map(table => [table, new Map()]));
  let opening;

  function open() {
    if (!opening) opening = new Promise((resolve, reject) => {
      const request = indexedDB.open("floralia-reader", 1);
      request.onupgradeneeded = () => {
        for (const table of tables) {
          const store = request.result.objectStoreNames.contains(table)
            ? request.transaction.objectStore(table)
            : request.result.createObjectStore(table, {keyPath: ["owner", "id"]});
          if (!store.indexNames.contains("owner")) store.createIndex("owner", "owner");
        }
      };
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error("Storage upgrade blocked"));
      request.onsuccess = () => {
        const db = request.result;
        db.onversionchange = () => { db.close(); opening = null; };
        resolve(db);
      };
    }).catch(error => { opening = null; throw error; });
    return opening;
  }

  async function snapshot(owner, edit) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(tables, edit ? "readwrite" : "readonly");
      const data = empty();
      let pending = tables.length;
      let editError;
      tx.oncomplete = () => resolve(data);
      tx.onabort = () => reject(editError || tx.error || new Error("Storage transaction aborted"));
      for (const table of tables) {
        const store = tx.objectStore(table);
        const request = store.index("owner").getAll(owner);
        request.onsuccess = () => {
          for (const {owner: ignored, ...record} of request.result) data[table].set(record.id, record);
          if (--pending || !edit) return;
          try {
            const before = Object.fromEntries(tables.map(name => [name, new Map(data[name])]));
            edit(data);
            for (const name of tables) {
              const destination = tx.objectStore(name);
              for (const id of before[name].keys()) if (!data[name].has(id)) destination.delete([owner, id]);
              for (const [id, item] of data[name]) {
                if (before[name].get(id) !== item) destination.put({...item, owner, id});
              }
            }
          } catch (error) { editError = error; tx.abort(); }
        };
      }
    });
  }

  function prune(history) {
    const recent = [...history.values()].sort((a, b) => b.time - a.time);
    let bytes = 0;
    recent.forEach((entry, index) => {
      if (index >= maxHistory) history.delete(entry.id);
      else if (entry.thumbnail) {
        bytes += entry.thumbnail.size;
        if (bytes > maxPhotos || entry.thumbnail.size > maxPhoto) history.set(entry.id, {...entry, thumbnail: null});
      }
    });
  }

  const readPhoto = blob => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

  async function backup(owner) {
    const data = await snapshot(owner);
    const history = await Promise.all([...data.history.values()].map(async ({thumbnail, ...row}) =>
      ({...row, jpeg: thumbnail ? await readPhoto(thumbnail) : null})));
    return {format: "floralia-flower-ledger", version: 1, history,
      ...Object.fromEntries(personal.slice(1).map(name => [name, [...data[name].values()]]))};
  }

  const identifier = value => typeof value === "string" && /^[a-z0-9][a-z0-9_-]{0,100}$/i.test(value);
  const word = (value, size = 240) => typeof value === "string" && value.length <= size;
  const timestamp = value => Number.isSafeInteger(value) && value > 0 && value <= 8.64e15;
  const optionalId = value => value == null || identifier(value);

  async function restore(owner, file) {
    if (file.size > 24 * 1024 ** 2) throw new Error("Invalid backup size");
    const input = JSON.parse(await file.text());
    if (input?.format !== "floralia-flower-ledger" || input.version !== 1 ||
        personal.some(name => !Array.isArray(input[name]) || input[name].length > (name === "history" ? maxHistory : 3000))) {
      throw new Error("Invalid backup format");
    }
    const restored = empty();
    for (const name of personal) {
      for (const row of input[name]) {
        if (!row || !identifier(row.id) || restored[name].has(row.id) || !timestamp(row.time)) throw new Error("Invalid backup entry");
        const {id, time, key, zh, en} = row;
        let record = {id, time};
        if (name === "discoveries") {
          if (!optionalId(row.speciesId) || !optionalId(row.folioKey) || !(row.speciesId || row.folioKey)) throw new Error("Invalid discovery");
          record = {...record, speciesId: row.speciesId || null, folioKey: row.folioKey || null};
        } else {
          if (!optionalId(key) || !word(zh) || !word(en) || (name !== "history" && !key)) throw new Error("Invalid backup label");
          record = {...record, key, zh, en};
        }
        if (name === "notes") {
          if (!word(row.text, 4000) || !timestamp(row.created)) throw new Error("Invalid note");
          record = {...record, text: row.text, created: row.created};
        }
        if (name === "history") {
          if (!["identify", "library"].includes(row.source) || !word(row.route || "", 40) || !word(row.status || "", 40)) throw new Error("Invalid history");
          let thumbnail = null;
          if (row.jpeg != null) {
            if (!word(row.jpeg, Math.ceil(maxPhoto / 3) * 4)) throw new Error("Invalid thumbnail size");
            const binary = atob(row.jpeg);
            if (binary.length < 4 || binary.length > maxPhoto || binary.charCodeAt(0) !== 255 || binary.charCodeAt(1) !== 216) throw new Error("Invalid JPEG");
            thumbnail = new Blob([Uint8Array.from(binary, char => char.charCodeAt(0))], {type: "image/jpeg"});
            const image = await createImageBitmap(thumbnail);
            const valid = image.width <= 320 && image.height <= 1280;
            image.close();
            if (!valid) throw new Error("Invalid thumbnail dimensions");
          }
          const candidates = row.candidates || [];
          if (!Array.isArray(candidates) || candidates.length > 3 || candidates.some(item => !item || !identifier(item.key)
              || !word(item.zh) || !word(item.en) || !Number.isFinite(item.score) || item.score < -1 || item.score > 1)) throw new Error("Invalid candidate list");
          record = {...record, source: row.source, route: row.route, status: row.status, thumbnail,
            candidates: candidates.map(({key: candidateKey, zh: name, en: english, score}) => ({key: candidateKey, zh: name, en: english, score}))};
        }
        restored[name].set(id, record);
      }
    }
    return snapshot(owner, data => {
      for (const name of personal) for (const [id, record] of restored[name]) {
        const existing = data[name].get(id);
        if (!existing || (name === "notes" && existing.time < record.time)) data[name].set(id, record);
      }
      prune(data.history);
    });
  }

  return {empty, snapshot, prune, backup, restore};
})();
