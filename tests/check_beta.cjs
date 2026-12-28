const assert = require("node:assert/strict");
const {chromium, firefox, devices} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const base = process.argv[2];
const channel = process.env.FLORALIA_BROWSER_CHANNEL || "chrome";

async function fits(page, label) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), true,
    `${label} overflowed at ${page.viewportSize().width}px`);
}

async function portrait(page) {
  return page.evaluate(async () => {
    const canvas = document.createElement("canvas");
    canvas.width = 2000;
    canvas.height = 1400;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "blue";
    ctx.fillRect(0, 0, 2000, 1400);
    ctx.fillStyle = "red";
    ctx.fillRect(0, 0, 1000, 1400);
    const jpeg = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg"));
    const bytes = new Uint8Array(await jpeg.arrayBuffer());
    const orientation6 = [255,225,0,34,69,120,105,102,0,0,73,73,42,0,8,0,0,0,1,0,18,1,3,0,1,0,0,0,6,0,0,0,0,0,0,0];
    return Array.from(new Uint8Array(await new Blob([bytes.slice(0,2), new Uint8Array(orientation6), bytes.slice(2)]).arrayBuffer()));
  });
}

async function samples(page) {
  await page.goto(`${base}/#/identify`);
  await page.locator("#guest-btn").click();
  await fits(page, "Home");
  await page.locator("#replay-lily").click();
  await page.locator("#result-area .cam-images").waitFor();
  await page.locator("#sample-compare").click();
  await page.locator("#result-area a[href='#/library/peach-blossom']").waitFor();
  await fits(page, "Comparison");
  await page.locator("#result-area a[href='#/library/plum-blossom']").click();
  await page.locator(".folio-latin").waitFor();
  await fits(page, "Folio");
  await page.locator(".nav-links a[href='#/identify']").click();
  await page.locator("#sample-letter").click();
  const preview = page.locator(".letter-image");
  await preview.waitFor();
  await page.waitForFunction(() => document.querySelector(".letter-image")?.naturalWidth === 1080);
  await page.getByText("也可长按上方图片，选择「保存到照片」或「保存图片」。").waitFor();
  await fits(page, "Flower letter");
  const downloaded = page.waitForEvent("download");
  await page.locator(".letter-download").click();
  assert.match((await downloaded).suggestedFilename(), /lotus\.png$/);
  await page.locator("#flower-letter-dialog form button").click();
  await page.locator("#navbar a[href='#/history']").click();
  await page.locator("#ledger-export").waitFor();
  await fits(page, "Ledger");
}

async function identify(page) {
  await page.goto(`${base}/#/identify`);
  try { await page.locator("#file-input").waitFor({state:"attached"}); }
  catch (error) {
    console.error("Upload entry unavailable:", await page.evaluate(async () => {
      const response = await fetch("models/browser-trial/bloom25.json", {
        method:"HEAD", signal:AbortSignal.timeout(4000),
      }).catch(() => null);
      return {route:location.hash, status:document.querySelector(".engine-status")?.textContent,
        model:FF.browserInference.enabled, modelMetadata:response?.status,
        metadataType:response?.headers.get("Content-Type")};
    }));
    throw error;
  }
  const input = page.locator("#file-input");
  await input.setInputFiles({name:"unreadable.heic", mimeType:"image/heic", buffer:Buffer.from("invalid file")});
  await page.getByText(/无法读取 HEIC/).waitFor();
  await input.setInputFiles({name:"not-an-image.txt", mimeType:"text/plain", buffer:Buffer.from("invalid file")});
  await page.getByText(/请选择 JPG、PNG 或 WEBP/).waitFor();
  await input.setInputFiles({name:"exif-portrait.jpg", mimeType:"image/jpeg", buffer:Buffer.from(await portrait(page))});
  const preview = page.locator("#preview-img");
  await preview.waitFor();
  await page.waitForFunction(() => document.querySelector("#preview-img")?.naturalHeight === 1280);
  assert.equal(await preview.evaluate(image => image.naturalWidth), 896);
  assert.deepEqual(await preview.evaluate(image => {
    const canvas = document.createElement("canvas");
    canvas.width = 1;
    canvas.height = 2;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0, 1, 2);
    const pixels = ctx.getImageData(0, 0, 1, 2).data;
    return [pixels[0] > pixels[2], pixels[6] > pixels[4]];
  }), [true, true]);
  await page.locator("#start-identify").click();
  await page.locator("#result-area .rank-row").first().waitFor({timeout:60000});
  await fits(page, "Recognition results");
}

async function androidPwa(page, context) {
  await page.goto(base);
  await page.locator("#guest-btn").click();
  await page.waitForFunction(() => navigator.serviceWorker.controller);
  assert.equal(await page.locator("#in-app-notice").isVisible(), false);
  const cdp = await context.newCDPSession(page);
  const manifest = await cdp.send("Page.getAppManifest");
  assert.equal(JSON.parse(manifest.data).display, "standalone");
  assert.deepEqual(manifest.errors, []);
  const checks = await cdp.send("Page.getInstallabilityErrors");
  assert.deepEqual(checks.installabilityErrors, []);

  await page.evaluate(() => {
    location.hash = "#/library/lotus";
    window.dispatchEvent(new ErrorEvent("error", {error:new TypeError("private-note-sentinel")}));
  });
  await page.locator("#fav-btn").click();
  await page.locator("#fav-btn.on").waitFor();
  await page.locator("#site-feedback").click();
  await page.locator("#diagnostic-copy:enabled").click();
  await page.getByText("诊断已复制。").waitFor();
  const report = await page.evaluate(() => navigator.clipboard.readText());
  assert.match(report, /Mode: browser-bloom25/);
  assert.match(report, /Service Worker: v1\.0\.0-beta\.1\r?\n/);
  assert.match(report, /Last JS error: script error \(TypeError\)/);
  assert.doesNotMatch(report, /private-note-sentinel|\blotus\b|127\.0\.0\.1/);
  await page.locator("#diagnostic-close").click();
  await fits(page, "Android profile");

  await page.evaluate(async () => {
    await fetch("/__beta__/next-worker", {method:"POST"});
    await (await navigator.serviceWorker.getRegistration()).update();
  });
  await page.locator("#site-update button").waitFor();
  assert(await page.evaluate(async () => Boolean((await navigator.serviceWorker.getRegistration()).waiting)));
  await page.locator("#fav-btn.on").waitFor();
  const reloaded = page.waitForEvent("load");
  await page.locator("#site-update button").click();
  await reloaded;
  await page.waitForFunction(async () => (await caches.keys()).some(name => name.endsWith(":v1.0.0-beta.1-test")));
  await page.locator("#fav-btn.on").waitFor();
  assert(!(await page.evaluate(() => caches.keys())).some(name => name.endsWith(":v1.0.0-beta.1")));
  await page.locator("#site-feedback").click();
  await page.waitForFunction(() => document.querySelector("#diagnostic-text")?.value.includes("beta.1-test"));
}

async function android(browser) {
  const context = await chromium.launchPersistentContext("", {
    ...devices["Pixel 7"], channel, permissions:["clipboard-read", "clipboard-write"],
  });
  try { await androidPwa(await context.newPage(), context); }
  finally { await context.close(); }

  for (const signature of ["MicroMessenger/8.0", "QQ/9.1 MQQBrowser/6", "xhsdiscover/9.0"]) {
    const webview = await browser.newPage({
      ...devices["Pixel 7"], userAgent:`${devices["Pixel 7"].userAgent} ${signature}`, serviceWorkers:"block",
    });
    await webview.route("https://fonts.googleapis.com/**", route => route.abort());
    await webview.goto(base, {waitUntil:"domcontentloaded"});
    await webview.getByText(/应用内浏览器/).waitFor();
    await webview.locator("#guest-btn").click();
    await webview.locator("#replay-lily").click();
    await webview.locator("#result-area .cam-images").waitFor();
    await fits(webview, "Android WebView");
    await webview.close();
  }
  console.log("Android Pixel 7 emulation: installability, 3 WebView hints, redacted clipboard, waiting worker upgrade and retained IndexedDB bookmark passed.");
}

async function main() {
  const browser = channel === "firefox" ? await firefox.launch() : await chromium.launch({channel});
  try {
    for (const viewport of [{width:390,height:844}, {width:375,height:667}]) {
      const page = await browser.newPage({viewport, acceptDownloads:true});
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      await page.goto(`${base}/assets/plant-placeholder.svg`);
      const oldCache = await page.evaluate(async site => {
        const previous = `floralia-offline:${site}/:v1`;
        await (await caches.open(previous)).put("/js/app.js", new Response("old shell"));
        return previous;
      }, base);
      await samples(page);
      await identify(page);
      await page.waitForFunction(() => navigator.serviceWorker.controller);
      const version = await page.evaluate(() => caches.keys());
      assert(version.some(name => name.endsWith(":v1.0.0-beta.1")));
      assert(!version.includes(oldCache));
      assert.deepEqual(errors, []);
      await page.close();
      console.log(`${channel} ${browser.version()}, ${viewport.width}x${viewport.height} simulated viewport: samples, responsive UI, large EXIF upload, format errors and PNG passed.`);
    }
    if (process.env.FLORALIA_TEST_IMPORTED_MODEL === "1") {
      const page = await browser.newPage({serviceWorkers:"block"});
      await page.route("**/models/browser-trial/bloom25.json", request => request.fulfill({status:404}));
      await page.goto(base);
      await page.locator("#guest-btn").click();
      await page.locator("#browser-model-file").setInputFiles("models/browser-trial/bloom25.onnx");
      await page.locator("#file-input").waitFor({state:"attached", timeout:90000});
      await page.locator("#file-input").setInputFiles("assets/samples/lily-of-the-valley/photo.jpg");
      await page.locator("#start-identify").click();
      await page.locator("#result-area .rank-row").first().waitFor();
      assert.match(await page.locator("#result-area .flower").textContent(), /铃兰/);
      console.log(`${channel}: manually loaded ONNX with the pinned public runtime and identified a local photo.`);
      await page.close();
    }
    if (channel === "chrome") await android(browser);
  } finally { await browser.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
