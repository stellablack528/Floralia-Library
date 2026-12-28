const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium, firefox } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const base = process.argv[2] || "http://127.0.0.1:8519";

async function main() {
  const channel = process.env.FLORALIA_BROWSER_CHANNEL || "msedge";
  const browser = channel === "firefox" ? await firefox.launch() : await chromium.launch({channel});
  try {
    const context = await browser.newContext({acceptDownloads: true});
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.addInitScript(() => {
      if (!localStorage.getItem("migration-seeded")) {
        localStorage.setItem("migration-seeded", "yes");
        sessionStorage.setItem("ff.history", JSON.stringify([{key: "lotus", time: 1000, source: "identify"}]));
        sessionStorage.setItem("ff.favorites", JSON.stringify({lotus: {time: 1000}}));
      }
    });
    await page.goto(base);
    await page.locator("#guest-btn").click();
    await page.locator("#navbar a[href='#/history']").click();
    await page.locator("#hist-list a[href='#/library/lotus']").waitFor();
    await page.locator("#fav-list a[href='#/library/lotus']").waitFor();
    await page.evaluate(async () => {
      const canvas = document.createElement("canvas");
      canvas.width = 2000;
      canvas.height = 1000;
      const original = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
      const prepared = await FF.photo.jpeg(original);
      const thumb = await FF.photo.jpeg(prepared, 1280, 320, 0.78);
      const sizes = await Promise.all([prepared, thumb].map(file => createImageBitmap(file)));
      if (sizes[0].width !== 1280 || sizes[1].width !== 320 || sizes[1].height !== 160) throw new Error("Incorrect resize");
      sizes.forEach(image => image.close());
      await FF.store.addHistory({key:"inat-78631", zh:"蓝雪花", en:"Cape leadwort", source:"identify",
        route:"open_taxa", status:"confirmed", speciesId:"inat-78631", thumbnail:thumb});
    });
    await page.locator("#navbar a[href='#/library']").click();
    await page.waitForFunction(() => document.querySelector("#atlas-progress")?.value === 2);
    assert.equal(await page.locator("#folio-progress").getAttribute("value"), "1");
    await page.locator("#lib-taxa").check();
    await page.locator("#lib-q").fill("Plumbago auriculata");
    await page.locator("a[href='#/library/inat-78631']").click();
    await page.locator("[data-personal-favorite]").click();
    await page.locator("[data-personal-favorite][aria-pressed=true]").waitFor();
    await page.locator("textarea[name=note]").fill("蓝雪花的淡蓝色花冠。");
    await page.locator("[data-note-form] button").click();
    await page.locator("[data-plant-notes] li").waitFor();

    await page.evaluate(async () => {
      const native = HTMLCanvasElement.prototype.toBlob;
      let first = true;
      HTMLCanvasElement.prototype.toBlob = function(...args) {
        if (first) { first = false; throw new DOMException("Tainted canvas", "SecurityError"); }
        return native.apply(this, args);
      };
      FF.flowerLetter.show({key:"lotus", ...FF.data.byKey("lotus")}, {upload:"data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"});
    });
    const png = page.waitForEvent("download");
    await page.locator(".letter-download").click();
    const pngFile = await fs.readFile(await (await png).path());
    assert.equal(pngFile.subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
    await page.locator("#flower-letter-dialog form button").click();

    await page.locator("#navbar a[href='#/history']").click();
    await page.locator("[data-thumbnail]").waitFor();
    const saved = page.waitForEvent("download");
    await page.locator("#ledger-export").click();
    const backup = await fs.readFile(await (await saved).path());
    const payload = JSON.parse(backup);
    assert.equal(payload.history.length, 2);
    assert.equal(payload.notes.length, 1);
    assert.equal(payload.favorites.length, 2);
    assert.equal(payload.history.filter(row => row.jpeg).length, 1);

    await page.evaluate(() => {
      FF.store.register("local_test", "Second reader", "lookup-test");
      FF.store.setSession({account:"local_test", nickname:"Second reader"}, false);
      return FF.router.render();
    });
    assert.equal(await page.locator("[data-thumbnail]").count(), 0);
    assert.equal(await page.locator("[data-delete-note]").count(), 0);
    for (let attempt = 0; attempt < 2; attempt++) {
      const previous = await page.locator("#ledger-file").elementHandle();
      await previous.setInputFiles({name:"ledger.json", mimeType:"application/json", buffer:backup});
      await page.waitForFunction(element => !element.isConnected, previous);
    }
    assert.equal(await page.locator("[data-thumbnail]").count(), 1);
    assert.equal(await page.locator("[data-delete-note]").count(), 1);
    await page.locator("#ledger-file").setInputFiles({name:"invalid.json", mimeType:"application/json",
      buffer:Buffer.from(JSON.stringify({...payload, version:99}))});
    await page.locator("#toast.err").waitFor({state:"visible"});
    assert.equal(await page.locator("[data-delete-note]").count(), 1);
    await page.locator("#toast.err").waitFor({state:"hidden"});
    await page.locator("#ledger-file").setInputFiles({name:"truncated.json", mimeType:"application/json", buffer:Buffer.from('{"history":[')});
    await page.locator("#toast.err").waitFor({state:"visible"});
    assert.equal(await page.locator("[data-delete-note]").count(), 1);
    assert.equal(await page.locator("[data-thumbnail]").count(), 1);

    await page.waitForFunction(() => navigator.serviceWorker.controller);
    const atlas = await page.evaluate(async () => {
      const index = await (await fetch("js/taxa/index.json")).json();
      const buckets = await Promise.all(index.buckets.map(name => fetch(`js/taxa/${name}`).then(response => response.json())));
      return index.index.filter(row => row.botany_status === "missing").map(row => ({...row,
        context: buckets[Number(row.species_id.slice(5)) % buckets.length][row.species_id].literary_context}));
    });
    await context.setOffline(true);
    await page.reload();
    await page.locator("#ledger-export").waitFor();
    await page.locator("#navbar a[href='#/library']").click();
    await page.locator("#lib-taxa").check();
    await page.locator("#lib-q").fill("Plumbago auriculata");
    await page.locator("a[href='#/library/inat-78631']").waitFor();
    for (const row of atlas) {
      await page.evaluate(id => { location.hash = "#/library/" + id; }, row.species_id);
      await page.locator(".folio-latin").filter({hasText: row.latin_name}).waitFor();
      assert.match(await page.locator(".folio-en").textContent(), new RegExp(row.family));
      if (row.page_slug) await page.locator(`a[href='#/library/${row.page_slug}']`).first().waitFor();
      if (row.context) {
        await page.getByRole("heading", {name: row.context.relation === "genus" ? "同属文化延伸" : "同科文化延伸"}).waitFor();
        for (const origin of row.context.origins) await page.locator(`a[href='#/library/${origin.folio_key}']`).first().waitFor();
      }
    }
    const localModel = await fs.access("models/browser-trial/bloom25.onnx").then(() => true, () => false);
    if (localModel) {
      await context.setOffline(false);
      await page.goto(`${base}/?inference=browser#/identify`);
      await page.evaluate(() => FF.browserInference.ready());
      const runtime = await page.evaluate(async () => {
        const root = new URL("models/browser-trial/runtime/dist/", document.baseURI);
        const files = ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"];
        const stored = await Promise.all(files.map(file => FloraliaRuntime.get(new URL(file, root).href)));
        await caches.delete(`floralia-ort:${new URL("./", document.baseURI).href}:1.31.1`);
        return stored.every(data => data?.byteLength > 0);
      });
      assert.equal(runtime, true);
      await context.setOffline(true);
      await page.reload();
      await page.locator("#file-input").setInputFiles("assets/samples/lily-of-the-valley/photo.jpg");
      await page.locator("#start-identify").click();
      try { await page.locator("#result-area .rank-row").first().waitFor(); }
      catch (error) {
        console.error(await page.evaluate(async () => ({
          notice: document.querySelector("#toast").textContent,
          area: document.querySelector("#result-area").textContent,
          modelCache: (await Promise.all((await caches.keys()).map(async name =>
            (await (await caches.open(name)).keys()).map(request => request.url).filter(url => url.includes("browser-trial"))))).flat()
        })));
        throw error;
      }
      assert.match(await page.locator("#result-area .result-top .flower").textContent(), /铃兰/);
      console.log("Cached Bloom 25 recognized an uploaded photo after an offline reload.");
    }
    assert.deepEqual(errors, []);
    const restricted = await browser.newPage({serviceWorkers:"block"});
    await restricted.addInitScript(() => {
      const unavailable = () => { throw new DOMException("Storage denied", "SecurityError"); };
      Storage.prototype.setItem = unavailable;
      Storage.prototype.getItem = unavailable;
      indexedDB.open = unavailable;
    });
    await restricted.goto(base);
    await restricted.locator("#guest-btn").click();
    await restricted.locator("#navbar a[href='#/history']").click();
    await restricted.getByText("个人花谱暂不可用，请检查浏览器存储设置。").waitFor();
    await restricted.close();
    console.log("Legacy migration, account isolation, thumbnails, two progress totals, notes, idempotent restore, offline search, 109 empty profiles and PNG fallback passed.");
  } finally { await browser.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
