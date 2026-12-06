/* Run with a loopback static preview and the fixtures from export_browser_trial.py. */
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const {chromium, devices} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const origin = process.argv[2] || "http://127.0.0.1:8515";
const report = process.argv[3] || "models/browser-trial/parity.json";
const url = `${origin}/?inference=browser#/identify`;

async function measure(page, mobile) {
  await page.goto(url);
  return page.evaluate(async mobile => {
    const engine = FF.browserInference;
    const start = performance.now();
    const model = await engine.ready();
    const coldMs = performance.now() - start;
    const base = "models/browser-trial/fixtures/";
    const {manifestSha256, photos} = await (await fetch(base + "reference.json")).json();
    const referenceInputs = mobile ? null : await (await fetch(base + "inputs.f32")).arrayBuffer();
    const size = 3 * model.meta.crop ** 2;
    const gap = (a, b) => a.reduce((max, value, i) => Math.max(max, Math.abs(value - b[i])), 0);
    const rank = array => array.map((value, index) => ({value, index})).sort((a, b) => b.value - a.value)
      .slice(0, 3).map(({index}) => model.meta.classes[index]);
    const rows = [];
    for (const [index, photo] of (mobile ? photos.slice(0, 12) : photos).entries()) {
      const image = await (await fetch(base + photo.file)).blob();
      const start = performance.now();
      const tensor = await engine.preprocess(image, model.meta);
      const beforeRun = performance.now();
      const browser = await engine.logits(tensor, model);
      const afterRun = performance.now();
      const shared = referenceInputs && new Float32Array(referenceInputs, index * size * 4, size);
      const sharedLogits = shared && await engine.logits(shared, model);
      rows.push({file: photo.file, expected: photo.expected, pytorch: rank(photo.logits), browser: rank(browser),
        sharedTop3: sharedLogits && rank(sharedLogits), inputMaxAbs: shared && gap(tensor, shared),
        sharedLogitMaxAbs: sharedLogits && gap(sharedLogits, photo.logits), browserLogitMaxAbs: gap(browser, photo.logits),
        preprocessMs: beforeRun - start, runMs: afterRun - beforeRun, totalMs: afterRun - start});
    }
    return {coldMs, manifestSha256, checkpointSha256: model.meta.checkpointSha256, rows};
  }, mobile);
}

async function main() {
  const browser = await chromium.launch({channel: process.env.FLORALIA_BROWSER_CHANNEL || "msedge"});
  try {
    const page = await browser.newPage();
    const traffic = [];
    page.on("request", request => traffic.push({url: request.url(), method: request.method(), type: request.resourceType()}));
    const desktop = await measure(page, false);
    assert.equal(desktop.rows.length, 50);
    assert.ok(desktop.rows.every(row => row.sharedTop3[0] === row.pytorch[0]));
    await page.locator("#guest-btn").click();
    await page.locator("#file-input").setInputFiles("assets/samples/lily-of-the-valley/photo.jpg");
    await page.locator("#start-identify").click();
    await page.locator("#open-folio[data-key='lily-of-the-valley']").waitFor();
    assert.equal(await page.locator(".rank-row").count(), 2);
    assert.equal(await page.locator(".cam-panel").count(), 0);
    await page.locator("#open-folio").click();
    await page.waitForURL(current => current.hash === "#/library/lily-of-the-valley");
    await page.getByRole("heading", {name: "铃兰", exact: true}).waitFor();
    assert.ok(traffic.every(request => request.method === "GET" && (
      new URL(request.url).origin === origin || ["font", "stylesheet"].includes(request.type))));

    const phone = await browser.newPage(devices["Pixel 7"]);
    const mobileEmulation = await measure(phone, true);
    await fs.writeFile(report, JSON.stringify({version: browser.version(), desktop, mobileEmulation}, null, 2) + "\n");
    console.log(`Desktop benchmark: ${desktop.rows.length} images; mobile layout emulation: ${mobileEmulation.rows.length} images`);
    console.log(`End-to-end Top-1 parity: ${desktop.rows.filter(row => row.browser[0] === row.pytorch[0]).length}/50`);
    console.log(`Ordered Top-3 parity: ${desktop.rows.filter(row => String(row.browser) === String(row.pytorch)).length}/50`);
    console.log(`Details: ${report}`);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
