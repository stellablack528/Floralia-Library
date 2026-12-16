const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const base = process.argv[2] || "http://127.0.0.1:8518";
const field = process.argv[3] || "data/raw/floralia-p1";
const atlasSamples = process.argv[4];
const lily = "assets/samples/lily-of-the-valley/photo.jpg";
const cosmos = path.join(field, "photos/cosmos/755541335.jpg");
const closeCosmos = path.join(field, "photos/cosmos/754718379.jpg");
const fern = path.join(field, "photos/fern/769253734.jpg");

async function upload(page, file, deep = false) {
  await page.goto(`${base}/#/identify`);
  await page.locator("#guest-btn, #file-input, #rechoose").first().waitFor({state: "attached"});
  if (await page.locator("#guest-btn").isVisible()) await page.locator("#guest-btn").click();
  if (await page.locator("#rechoose").isVisible()) await page.locator("#rechoose").click();
  await page.locator("#file-input").setInputFiles(file);
  if (deep) await page.locator("#deep-gallery").check();
  await page.locator("#start-identify").click();
  await page.locator("#result-area .result-top").waitFor({state: "attached", timeout: 30000});
}

async function downloadLetter(page, button, slug) {
  await button.click();
  const dialog = page.locator("#flower-letter-dialog");
  const link = dialog.locator(".letter-download");
  await link.waitFor({state: "visible"});
  assert.equal(await dialog.locator(".letter-sources a").first().isVisible(), true);
  const nextDownload = page.waitForEvent("download");
  await link.click();
  const download = await nextDownload;
  assert.equal(download.suggestedFilename(), `floralia-${slug}.png`);
  const file = await fs.readFile(await download.path());
  assert.equal(file.toString("hex", 0, 8), "89504e470d0a1a0a");
  assert.deepEqual([file.readUInt32BE(16), file.readUInt32BE(20)], [1080, 1560]);
  await dialog.locator("form button").click();
  return file;
}

async function main() {
  const browser = await chromium.launch({channel: process.env.FLORALIA_BROWSER_CHANNEL || "msedge"});
  try {
    const manifest = JSON.parse(await fs.readFile("data/bioclip_gallery/manifest.json", "utf8"));
    const page = await browser.newPage();
    const health = await (await page.request.get(`${base}/api/health`)).json();
    assert.equal(health.ok, true);
    assert.equal(health.data.indexed_species_count, manifest.species.length);
    assert.match(health.data.index_digest, /^[a-f0-9]{64}$/);
    assert.equal(health.data.modules.bioclip_multimodal, true);
    const missing = await page.request.get(`${base}/api/missing`);
    assert.equal(missing.status(), 404);
    assert.deepEqual(await missing.json(), {ok: false, data: null, error: {code: 404, message: "Not Found"}});
    const posts = [];
    const errors = [];
    page.on("request", request => {
      if (request.method() === "POST") posts.push(new URL(request.url()).pathname);
    });
    page.on("pageerror", error => errors.push(error.message));
    await upload(page, lily);
    assert.deepEqual(posts, []);
    assert.ok((await page.locator(".engine-status").textContent()).includes(String(health.data.scope_count)));
    assert.match(await page.locator("#result-area .demo-note").last().textContent(), /ONNX/);
    await downloadLetter(page, page.locator("[data-letter-key='lily-of-the-valley']"), "lily-of-the-valley");

    await page.goto(`${base}/#/library/snowdrop`);
    await page.locator(".folio-name").waitFor();
    await page.goto(`${base}/#/library`);
    await page.locator("#folio-progress").waitFor();
    assert.equal(await page.locator("#folio-progress").getAttribute("value"), "1");
    assert.equal(await page.locator(".lib-card[href='#/library/snowdrop']").getAttribute("data-lit"), "false");
    await page.locator("#lib-lit-only").check();
    assert.equal(await page.locator(".lib-card").count(), 1);
    assert.equal(await page.locator(".lib-card").getAttribute("href"), "#/library/lily-of-the-valley");
    await page.locator("#lib-q").fill("unmatched-test-text");
    assert.equal(await page.locator(".lib-card").count(), 0);
    await page.reload();
    await page.locator("#folio-progress").waitFor();
    assert.equal(await page.locator("#folio-progress").getAttribute("value"), "1");

    await upload(page, cosmos);
    assert.deepEqual(posts.splice(0), ["/api/bioclip"]);
    const result = page.locator(".reference-match").first();
    assert.equal(await result.getAttribute("data-species"), "cosmos-bipinnatus");
    const uploadPng = await downloadLetter(page, result.locator("[data-letter-key]"), "cosmos-bipinnatus");
    await result.locator("a[href='#/library/cosmos-bipinnatus']").click();
    await page.locator(".folio-latin").filter({hasText: "Cosmos bipinnatus"}).waitFor();
    assert.equal(await page.locator(".folio-excerpt").isVisible(), true);
    const folioPng = await downloadLetter(page, page.locator("#folio-letter"), "cosmos-bipinnatus");
    assert.deepEqual(folioPng, uploadPng);

    await upload(page, lily, true);
    assert.deepEqual(posts.splice(0), ["/api/bioclip"]);
    await upload(page, fern);
    assert.deepEqual(posts.splice(0), ["/api/bioclip"]);
    const refusal = page.locator("[data-reference-rejected]");
    assert.ok((await refusal.textContent()).includes(String(health.data.scope_count)));
    assert.equal(await page.locator("#result-area [data-letter-key]").count(), 0);

    await upload(page, closeCosmos);
    assert.deepEqual(posts.splice(0), ["/api/bioclip"]);
    await page.locator("[data-reference-ambiguous]").waitFor({state: "visible"});
    assert.equal(await page.locator(".reference-match[open] [data-reference-traits]").count(), 2);
    assert.equal(await page.locator("#result-area [data-letter-key]").count(), 0);

    await page.goto(`${base}/#/library`);
    await page.locator("#folio-progress").waitFor();
    assert.equal(await page.locator("#folio-progress").getAttribute("value"), "2");
    const linked = await page.evaluate(() => FF.data.flowers.map(f => [f.key, f.latin,
      f.culture.some(r => r.excerpt) || !!f.published_excerpts?.some(r => r.excerpt)]));
    const cards = new Map(linked.map(([key, latin, hasExcerpt]) => [key, {latin, hasExcerpt}]));
    assert.equal(cards.size, 42);
    assert.equal([...cards.values()].every(card => card.hasExcerpt), true);
    const taxonName = name => name.replaceAll("×", " ").trim().replace(/\s+/g, " ");
    for (const species of manifest.species) {
      const card = cards.get(species.page_slug);
      assert.ok(card?.hasExcerpt, `Missing sourced excerpt for ${species.page_slug}`);
      assert.equal(taxonName(card.latin), taxonName(species.scientific_name));
      await page.goto(`${base}/#/library/${species.page_slug}`);
      await page.locator(".folio-latin").filter({hasText: card.latin}).waitFor();
      await page.locator(".folio-excerpt, [aria-labelledby=folio-published-excerpts] blockquote")
        .first().waitFor({state: "visible"});
    }
    await page.setViewportSize({width: 390, height: 844});
    await page.goto(`${base}/#/library/hibiscus-syriacus`);
    await page.locator(".folio-latin").filter({hasText: "Hibiscus syriacus"}).waitFor();
    const sample = await downloadLetter(page, page.locator("#folio-letter"), "hibiscus-syriacus");
    if (process.env.FLORALIA_LETTER_SAMPLE) await fs.writeFile(process.env.FLORALIA_LETTER_SAMPLE, sample);

    const fallback = await browser.newPage();
    await fallback.route("**/bloom25.onnx", route => route.abort());
    const python = fallback.waitForRequest("**/api/identify?bloom_only=1");
    await upload(fallback, lily);
    await python;
    assert.equal(await fallback.locator("[data-letter-key='lily-of-the-valley']").isVisible(), true);

    const offline = await browser.newPage();
    await offline.route("**/api/health", route => route.abort());
    await upload(offline, lily);
    assert.match(await offline.locator(".engine-status").textContent(), /Bloom 25/);
    assert.equal(await offline.locator("#deep-gallery").count(), 0);

    if (atlasSamples) {
      for (const [file, id, name] of [
        ["Plumbago_auriculata-774098178.jpg", "inat-78631", "Plumbago auriculata"],
        ["Tagetes_erecta-773662101.jpg", "inat-79312", "Tagetes erecta"],
      ]) {
        const candidatePage = await browser.newPage({viewport: {width: 390, height: 844}});
        const response = candidatePage.waitForResponse(`${base}/api/bioclip`);
        await upload(candidatePage, path.join(atlasSamples, file), true);
        assert.equal((await response).ok(), true);
        await candidatePage.getByRole("heading", {name: "BioCLIP 参考图库候选"}).waitFor();
        const card = candidatePage.getByRole("region", {name: "广谱词典候选"});
        assert.match(await card.textContent(), new RegExp(name));
        const photo = await candidatePage.locator("#preview-img").getAttribute("src");
        await card.getByRole("link", {name: "查看图鉴并制作花笺", exact: false}).click();
        assert.equal(new URL(candidatePage.url()).hash, `#/library/${id}`);
        await candidatePage.getByRole("heading", {name: "生物属性"}).waitFor();
        await candidatePage.locator("[data-language-toggle]").click();
        await candidatePage.getByRole("heading", {name: "Biological traits"}).waitFor();
        assert.equal(await candidatePage.locator(".folio-latin").textContent(), name);
        await candidatePage.evaluate(() => {
          const drawImage = CanvasRenderingContext2D.prototype.drawImage;
          CanvasRenderingContext2D.prototype.drawImage = function(image, ...args) {
            if (this.canvas.closest("#flower-letter-dialog")) window.flowerLetterImage = image.src;
            return drawImage.call(this, image, ...args);
          };
        });
        await downloadLetter(candidatePage, candidatePage.locator("#folio-letter"), id);
        assert.equal(await candidatePage.evaluate(() => window.flowerLetterImage), photo);
        await candidatePage.close();
      }
      console.log("Real Plumbago and Tagetes uploads opened bilingual atlas details and reused the uploaded image in PNG letters.");
    }
    assert.deepEqual(errors, []);
    console.log("Health, offline Bloom, BioCLIP routing, rejection, folio collection, and PNG verified.");
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
