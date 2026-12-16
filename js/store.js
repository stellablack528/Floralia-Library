/* ============================================================
   Florentia · 花与书页 — 本地存储层
   登录设置沿用浏览器存储，个人花谱由 IndexedDB 管理。
   这是纯前端演示方案；接入后端后改为调用 API，接口签名保持一致。
   注意：密码哈希仅为本地演示，不可用于真实密码存储。
   ============================================================ */
window.FF = window.FF || {};

FF.store = (function () {
  const USERS_KEY = "ff.users";
  const SESSION_KEY = "ff.session";
  const GUEST_KEY = "ff.guest";
  const HISTORY_KEY = "ff.history";
  const FAVS_KEY = "ff.favorites";
  const LIT_KEY = "ff.lit";

  let temporaryGuest = false;
  let temporaryReader = null;

  function read(key, fallback, storage = "localStorage") {
    try {
      const raw = window[storage].getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function write(key, value, storage = "localStorage") {
    try { window[storage].setItem(key, JSON.stringify(value)); return true; }
    catch { return false; }
  }

  function remove(key, storage = "localStorage") {
    try { window[storage].removeItem(key); } catch { /* The tab's session can still end. */ }
  }

  /* 极简字符串哈希（djb2 变体），仅作演示，
     正式系统必须由服务端做安全的密码散列与校验。 */
  function demoHash(text) {
    let h = 5381;
    for (let i = 0; i < text.length; i++) {
      h = ((h << 5) + h + text.charCodeAt(i)) >>> 0;
    }
    return "h" + h.toString(16);
  }

  function users() { return read(USERS_KEY, {}); }

  /* ---- 账号 ---- */
  function register(account, nickname, password) {
    account = account.trim();
    nickname = nickname.trim();
    if (!/^[A-Za-z0-9_\u4e00-\u9fa5]{2,20}$/.test(account)) {
      return { ok: false, msg: FF.language.text("账号需为 2—20 位字母、数字、下划线或中文。", "Use 2–20 letters, digits, underscores, or Chinese characters for your account.") };
    }
    if (!nickname) return { ok: false, msg: FF.language.text("请填写昵称，它会出现在书页的扉页。", "Enter a display name.") };
    if (password.length < 6) return { ok: false, msg: FF.language.text("密码至少 6 位。", "Choose a password with at least six characters.") };
    const map = users();
    if (map[account]) return { ok: false, msg: FF.language.text("这个账号已被注册，换一个试试。", "That account name is already taken.") };
    map[account] = { nickname, hash: demoHash(password), created: Date.now() };
    if (!write(USERS_KEY, map)) return {ok: false, msg: FF.language.text("浏览器暂不可保存账号，可以先以游客进入。", "Could not save the account. You can continue as a guest.")};
    return { ok: true };
  }

  function login(account, password) {
    const map = users();
    const u = map[account && account.trim()];
    if (!u || u.hash !== demoHash(password)) {
      return { ok: false, msg: FF.language.text("账号或密码不正确。还记得你的借书证吗？", "The account name or password is incorrect.") };
    }
    return { ok: true, user: { account: account.trim(), nickname: u.nickname } };
  }

  /* ---- 会话 ---- */
  function startGuest() {
    temporaryGuest = !write(GUEST_KEY, true, "sessionStorage");
  }

  function clearGuest() {
    temporaryGuest = false;
    for (const key of [GUEST_KEY, HISTORY_KEY, FAVS_KEY, LIT_KEY]) remove(key, "sessionStorage");
  }

  function setSession(user, remember) {
    clearGuest();
    const reader = {...user, remember: !!remember, at: Date.now()};
    temporaryReader = write(SESSION_KEY, reader) ? null : reader;
  }

  function session() {
    return temporaryGuest || read(GUEST_KEY, false, "sessionStorage") ? { guest: true, nickname: "游客" }
      : temporaryReader || read(SESSION_KEY, null);
  }

  function logout() {
    if (session()?.guest) clearGuest();
    else { temporaryReader = null; remove(SESSION_KEY); }
  }

  let owner;
  let ledger = FF.userDB.empty();
  let storageError = false;

  function currentOwner() {
    const reader = session();
    return reader ? reader.guest ? "guest" : "reader:" + reader.account : null;
  }

  function ledgerStatus() { return storageError; }
  const ordered = table => [...ledger[table].values()].sort((a, b) => b.time - a.time);

  function migrate(oldOwner, data) {
    if (data.meta.has("legacy-v1")) return;
    const guest = oldOwner === "guest";
    const storage = guest ? "sessionStorage" : "localStorage";
    const legacy = (key, fallback) => read(guest ? key : key + "." + oldOwner.slice(7), fallback, storage);
    const hist = legacy(HISTORY_KEY, []);
    const oldLit = legacy(LIT_KEY, []);
    if (Array.isArray(hist)) hist.forEach((entry, index) => {
      if (!entry || !FF.data.byKey(entry.key) || !Number.isSafeInteger(entry.time) || entry.time <= 0) return;
      const row = FF.data.byKey(entry.key);
      const id = "legacy-" + entry.time + "-" + index;
      const source = entry.source === "library" ? "library" : "identify";
      data.history.set(id, {id, key: entry.key, time: entry.time, zh: row.zh, en: row.en, source, status: "legacy"});
      if (source === "identify") discover(data, null, entry.key, entry.time);
    });
    if (Array.isArray(oldLit)) for (const key of oldLit) if (FF.data.byKey(key)) discover(data, null, key, Date.now());
    for (const [key, item] of Object.entries(legacy(FAVS_KEY, {}) || {})) {
      const row = FF.data.byKey(key);
      if (row) data.favorites.set(key, {id: key, key, zh: row.zh, en: row.en, time: item?.time || Date.now()});
    }
    FF.userDB.prune(data.history);
    data.meta.set("legacy-v1", {id: "legacy-v1"});
  }

  async function ready() {
    const reader = currentOwner();
    if (!reader) { owner = null; ledger = FF.userDB.empty(); return; }
    if (reader !== owner) { owner = reader; ledger = FF.userDB.empty(); }
    try {
      let data = await FF.userDB.snapshot(reader);
      if (!data.meta.has("legacy-v1")) data = await FF.userDB.snapshot(reader, state => migrate(reader, state));
      if (currentOwner() === reader) { ledger = data; storageError = false; }
    } catch {
      if (currentOwner() === reader) storageError = true;
    }
  }

  async function update(edit, reader = currentOwner()) {
    if (!reader) return;
    try {
      const data = await FF.userDB.snapshot(reader, state => { migrate(reader, state); edit(state); });
      if (currentOwner() === reader) { ledger = data; storageError = false; }
    } catch (error) {
      if (currentOwner() === reader) storageError = true;
      throw error;
    }
  }

  function discover(data, speciesId, folioKey, time) {
    const id = speciesId || folioKey;
    if (!id) return;
    const known = data.discoveries.get(id);
    if (known) {
      if (folioKey && !known.folioKey) data.discoveries.set(id, {...known, folioKey});
      return;
    }
    data.discoveries.set(id, {id, speciesId, folioKey, time});
  }

  function uid() {
    return Array.from(crypto.getRandomValues(new Uint8Array(16)), value => value.toString(16).padStart(2, "0")).join("");
  }

  function history() { return ordered("history"); }
  function discoveries() { return ordered("discoveries"); }
  function litFlowers() { return new Set(discoveries().map(row => row.folioKey).filter(Boolean)); }
  function favorites() { return Object.fromEntries(ledger.favorites); }
  function isFavorite(key) { return ledger.favorites.has(key); }
  function notes() { return ordered("notes"); }

  async function addHistory(entry, reader = currentOwner()) {
    const id = uid();
    const time = entry.time || Date.now();
    await update(data => {
      data.history.set(id, {id, ...entry, time, source: entry.source || "identify"});
      if (entry.status === "confirmed") discover(data, entry.speciesId || null, entry.folioKey || null, time);
      FF.userDB.prune(data.history);
    }, reader);
  }

  function historyWriter() {
    const reader = currentOwner();
    return entry => addHistory(entry, reader);
  }

  async function toggleFavorite(key, zh, en) {
    let added = false;
    await update(data => {
      if (data.favorites.has(key)) data.favorites.delete(key);
      else {
        data.favorites.set(key, {id: key, key, zh, en, time: Date.now()});
        added = true;
      }
    });
    return added;
  }

  function saveNote(key, zh, en, text, id = uid()) {
    if (!text.trim() || text.length > 4000) throw new Error("Invalid note");
    return update(data => {
      const time = Date.now();
      data.notes.set(id, {id, key, zh, en, text: text.trim(), time, created: data.notes.get(id)?.created || time});
    });
  }

  function deleteNote(id) { return update(data => data.notes.delete(id)); }
  function backup() { return FF.userDB.backup(currentOwner()); }
  async function restore(file) {
    const reader = currentOwner();
    const data = await FF.userDB.restore(reader, file);
    if (currentOwner() === reader) ledger = data;
  }

  return {
    register, login, startGuest, setSession, session, logout, ready, ledgerStatus,
    history, addHistory, historyWriter, litFlowers, discoveries, favorites, isFavorite, toggleFavorite,
    notes, saveNote, deleteNote, backup, restore
  };
})();
