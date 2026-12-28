/* ============================================================
   视图：我的足迹（查花记录 + 收藏）
   每个账号独立：记录来源 identify=识别 / library=浏览书页。
   ============================================================ */
window.FF = window.FF || {};
FF.views = FF.views || {};

FF.views.history = (function () {
  const {text: t} = FF.language;
  const escape = value => String(value).replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);

  function fmtTime(ts) {
    const d = new Date(ts);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getMonth() + 1}/${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  function render({restore} = {}) {
    const records = FF.store.history();
    const favs = FF.store.favorites();
    const favList = Object.entries(favs).sort((a, b) => b[1].time - a[1].time);

    document.getElementById("view").innerHTML = `
      <div class="page">
        <div class="page-kicker">${t("READER'S LEDGER · 我的足迹", "READER'S LEDGER")}</div>
        <h2>${t("你在这本图鉴里留下的痕迹", "Your history and bookmarks")}</h2>
        <p class="lede">${t("识别记录、笔记和收藏保存在当前浏览器的个人花谱。", "History, notes and bookmarks are stored in this browser's personal ledger.")}</p>
        <p class="demo-note">${t("Safari 和部分移动浏览器可能清理长期未使用的网站数据。建议定期导出 JSON 备份。", "Safari and some mobile browsers may clear site data after a period of inactivity. Export a JSON backup periodically.")}</p>
        <div class="folio-actions">
          <button class="btn-ghost" type="button" id="ledger-export">${t("导出我的花谱备份（.json）", "Export my ledger (.json)")}</button>
          <button class="btn-ghost" type="button" id="ledger-import">${t("导入 JSON 备份", "Import a JSON backup")}</button>
          <input id="ledger-file" type="file" accept=".json,application/json" hidden>
        </div>
        <p id="ledger-status" role="status">${FF.store.ledgerStatus() ? t("个人花谱暂不可用，请检查浏览器存储设置。", "The ledger is unavailable. Check your browser's storage settings.") : ""}</p>

        <div class="stat-row">
          <div class="stat-box"><b>${new Set(records.map((r) => r.key)).size}</b><span>${t("查过的花（去重）", "Distinct flowers")}</span></div>
          <div class="stat-box"><b>${records.length}</b><span>${t("累计查询次数", "History entries")}</span></div>
          <div class="stat-box"><b>${favList.length}</b><span>${t("收藏的书页", "Bookmarked folios")}</span></div>
        </div>

        <div class="hist-grid">
          <div class="panel">
            <div class="panel-kicker">${t("TIMELINE · 查花记录", "TIMELINE")}</div>
            <h3>${t("最近翻过的花", "Recently viewed")}</h3>
            <div id="hist-list">
              ${records.length ? records.slice(0, 30).map((r) => `
                <div class="hist-item">
                  ${r.thumbnail ? `<img class="ledger-thumbnail" data-thumbnail="${escape(r.id)}" alt="">` : ""}
                  <span class="when">${fmtTime(r.time)}</span>
                  <span class="what"><strong>${escape(t(r.zh,r.en))}</strong>${FF.language.english ? "" : `<small>${escape(r.en)}</small>`}</span>
                  <span class="hist-tag ${r.source === "identify" ? "" : "look"}">${r.source === "identify" ?
                    r.status === "uncertain" || r.status === "unrecognized" ? t("未确认", "Unconfirmed") : t("识别", "Prediction") : t("翻阅", "Visit")}</span>
                  ${r.key ? `<a class="go" href="#/library/${encodeURIComponent(r.key)}">${t("书页", "Folio")} &#8594;</a>` : ""}
                </div>`).join("")
              : `<div class="empty-hint"><div class="mark">&#10047;</div><p><a href="#/identify">${t("去识花台上传第一张照片", "Upload your first flower photo")}</a></p></div>`}
            </div>
          </div>
          <div class="panel">
            <div class="panel-kicker">${t("BLOOMMARKS · 收藏夹", "BOOKMARKS")}</div>
            <h3>${t("夹在书里的花", "Bookmarked flowers")}</h3>
            <div id="fav-list">
              ${favList.length ? favList.map(([key, v]) => `
                <div class="fav-mini">
                  <a class="nm" href="#/library/${encodeURIComponent(key)}" style="text-decoration:none;">${escape(t(v.zh,v.en))}${FF.language.english ? "" : `<small>${escape(v.en)}</small>`}</a>
                  <button data-key="${escape(key)}" title="${t("取消收藏", "Remove bookmark")}">&#10007;</button>
                </div>`).join("")
              : `<div class="empty-hint"><div class="mark">&#9825;</div><p>${t("收藏夹还空着。在书页底部按下「收藏这页书」。", "Bookmark a folio to see it here.")}</p></div>`}
            </div>
          </div>
        </div>
        <section class="panel ledger-notes"><h3>${t("我的赏花笔记", "My flower notes")}</h3>
          ${FF.store.notes().map(note => `<article><a href="#/library/${encodeURIComponent(note.key)}">${escape(t(note.zh, note.en))}</a>
            <p>${escape(note.text)}</p><button class="btn-ghost" type="button" data-delete-note="${escape(note.id)}">${t("删除笔记", "Delete note")}</button></article>`).join("") ||
            `<p>${t("在任一植物详情页写下第一条笔记。", "Write your first note on a plant page.")}</p>`}
        </section>
      </div>`;

    const view = document.getElementById("view");
    const thumbnails = new Map(records.map(row => [row.id, row.thumbnail]));
    for (const img of view.querySelectorAll("[data-thumbnail]")) {
      const url = URL.createObjectURL(thumbnails.get(img.dataset.thumbnail));
      img.addEventListener("load", () => URL.revokeObjectURL(url), {once:true});
      img.addEventListener("error", () => URL.revokeObjectURL(url), {once:true});
      img.src = url;
    }
    const feedback = view.querySelector("#ledger-status");
    const input = view.querySelector("#ledger-file");
    const failure = () => FF.toast(t("个人花谱操作失败，请检查文件或浏览器存储设置。", "Could not update the ledger. Check the file or browser storage."), true);
    view.querySelector("#ledger-export").addEventListener("click", async () => {
      try {
        const data = await FF.store.backup();
        if (!feedback.isConnected) return;
        const url = URL.createObjectURL(new Blob([JSON.stringify(data)], {type:"application/json"}));
        const link = document.createElement("a");
        link.href = url;
        link.download = "floralia-flower-ledger.json";
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        feedback.textContent = t("已生成个人花谱备份。", "Your ledger backup is ready.");
      } catch { failure(); }
    });
    const importButton = view.querySelector("#ledger-import");
    importButton.addEventListener("click", () => input.click());
    if (restore === "1") requestAnimationFrame(() => {
      if (!importButton.isConnected) return;
      importButton.focus();
      importButton.scrollIntoView({block: "center"});
    });
    input.addEventListener("change", async () => {
      if (!input.files[0]) return;
      try {
        await FF.store.restore(input.files[0]);
        if (input.isConnected) render();
        FF.toast(t("备份已合并到当前花谱。", "The backup was merged into your ledger."));
      } catch { failure(); }
      finally { input.value = ""; }
    });
    for (const btn of view.querySelectorAll("[data-delete-note]")) btn.addEventListener("click", async () => {
      try { await FF.store.deleteNote(btn.dataset.deleteNote); if (btn.isConnected) render(); }
      catch { failure(); }
    });
    document.querySelectorAll("#fav-list button").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const key = btn.dataset.key;
        try {
          const f = favs[key];
          await FF.store.toggleFavorite(key, f.zh, f.en);
          FF.toast(t("已从收藏夹移出。", "Bookmark removed."));
          if (btn.isConnected) render();
        } catch { failure(); }
      });
    });
  }

  function bindPersonal(container, flower) {
    const favorite = container.querySelector("[data-personal-favorite]");
    const form = container.querySelector("[data-note-form]");
    const list = container.querySelector("[data-plant-notes]");
    const feedback = container.querySelector("[data-personal-status]");
    const update = () => {
      if (favorite) {
        const saved = FF.store.isFavorite(flower.key);
        favorite.setAttribute("aria-pressed", saved);
        favorite.textContent = saved ? t("取消收藏", "Remove bookmark") : t("收藏这株植物", "Bookmark this plant");
      }
      const notes = FF.store.notes().filter(row => row.key === flower.key);
      list.replaceChildren(...notes.map(note => {
        const item = document.createElement("li");
        const edit = document.createElement("button");
        edit.type = "button";
        edit.className = "btn-ghost";
        edit.textContent = t("编辑", "Edit");
        edit.addEventListener("click", () => {
          form.dataset.noteId = note.id;
          form.elements.note.value = note.text;
          form.elements.note.focus();
        });
        item.append(note.text, " ", edit);
        return item;
      }));
    };
    const failure = () => { feedback.textContent = t("个人花谱暂不可写入。", "Could not save to the ledger."); };
    favorite?.addEventListener("click", async () => {
      try { await FF.store.toggleFavorite(flower.key, flower.zh, flower.en); update(); }
      catch { failure(); }
    });
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!form.elements.note.value.trim()) return;
      try {
        await FF.store.saveNote(flower.key, flower.zh, flower.en, form.elements.note.value, form.dataset.noteId);
        form.reset();
        delete form.dataset.noteId;
        feedback.textContent = t("笔记已保存。", "Note saved.");
        update();
      } catch { failure(); }
    });
    update();
  }

  function personalSection(bookmark = false) {
    return `<section class="folio-section ledger-notes" data-personal>
      <h3>${t("我的赏花笔记", "My flower notes")}</h3>
      ${bookmark ? '<button class="btn-ghost" type="button" data-personal-favorite></button>' : ""}
      <ul data-plant-notes></ul>
      <form data-note-form><label>${t("笔记", "Note")}<textarea name="note" maxlength="4000" rows="3" required></textarea></label>
        <button class="btn-primary" type="submit">${t("保存笔记", "Save note")}</button></form>
      <p role="status" data-personal-status></p>
    </section>`;
  }

  return { render, personalSection, bindPersonal };
})();
