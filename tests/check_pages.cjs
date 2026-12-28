const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const {chromium, devices} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const base = new URL(process.argv[2]);
const screenshots = process.argv.includes("--screenshots");
const imageFolder = "docs/screenshots";

async function capture(page, name) {
  if (!screenshots) return;
  await fs.mkdir(imageFolder, {recursive:true});
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await page.screenshot({path:`${imageFolder}/${name}.png`, animations:"disabled"});
}

async function sample(page) {
  await page.locator("#replay-lily").click();
  await page.locator("#result-area .cam-images").waitFor();
  await page.waitForFunction(() => [...document.querySelectorAll("#result-area .cam-images img")]
    .every(image => image.complete && image.naturalWidth > 0));
}

async function main() {
  const context = await chromium.launchPersistentContext("", {
    ...devices["Pixel 7"], channel:"chrome", acceptDownloads:true,
  });
  try {
    await context.route("https://fonts.googleapis.com/**", route => route.abort());
    const page = await context.newPage();
    const outside = new Set();
    const shardDownloads = new Set();
    context.on("request", request => {
      const url = new URL(request.url());
      if (url.origin === base.origin && !url.pathname.startsWith(base.pathname)) outside.add(url.pathname);
    });
    page.on("response", response => {
      if (/\/js\/taxa\/detail-/.test(response.url()) && response.ok()) shardDownloads.add(response.url());
    });
    await page.goto(new URL("#/history?restore=1", base).href);
    await page.locator("#guest-btn").click();
    await page.waitForFunction(() => document.activeElement?.id === "ledger-import");
    const chooser = page.waitForEvent("filechooser");
    await page.locator("#ledger-import").click();
    await (await chooser).setFiles({name:"floralia-flower-ledger.json", mimeType:"application/json",
      buffer:Buffer.from(JSON.stringify({format:"floralia-flower-ledger", version:1, history:[],
        discoveries:[], notes:[], favorites:[{id:"lotus", key:"lotus", time:1000, zh:"荷花", en:"Lotus"}]}))});
    await page.locator("#fav-list a[href='#/library/lotus']").waitFor();
    await page.waitForFunction(() => navigator.serviceWorker.controller);

    const cdp = await context.newCDPSession(page);
    const manifestResponse = await cdp.send("Page.getAppManifest");
    assert.deepEqual(manifestResponse.errors, []);
    const manifest = JSON.parse(manifestResponse.data);
    assert.equal(manifest.display, "standalone");
    assert.equal(new URL(manifest.scope, manifestResponse.url).href, base.href);
    assert.equal(new URL(manifest.start_url, manifestResponse.url).href, new URL("#/identify", base).href);
    assert.deepEqual((await cdp.send("Page.getInstallabilityErrors")).installabilityErrors, []);

    const assets = await page.evaluate(async icons => {
      const registration = await navigator.serviceWorker.getRegistration();
      const cache = await caches.open(`floralia-offline:${registration.scope}:v1.0.0-beta.1`);
      const favicon = document.querySelector('link[rel="icon"]').href;
      const check = async (url, type) => (await fetch(url)).headers.get("Content-Type")?.startsWith(type);
      return {
        scope: registration.scope, worker: registration.active.scriptURL, favicon,
        icons: await Promise.all(icons.map(icon => check(new URL(icon.src, document.baseURI), "image/png"))),
        validManifest: await check("manifest.webmanifest", "application/manifest+json"),
        validFavicon: await check(favicon, "image/png"),
        cached: (await cache.keys()).map(request => request.url),
      };
    }, manifest.icons);
    assert.equal(assets.scope, base.href);
    assert.equal(assets.worker, new URL("sw.js", base).href);
    assert.equal(assets.favicon, new URL("assets/app/icon-192.png", base).href);
    assert(assets.validManifest && assets.validFavicon && assets.icons.every(Boolean));
    assert(assets.cached.every(url => url.startsWith(base.href)));
    assert.equal(assets.cached.filter(url => /\/js\/taxa\/detail-/.test(url)).length, 32);
    for (const name of ["index.html", "manifest.webmanifest", "assets/app/icon-512.png", "js/taxa/index.json"]) {
      assert(assets.cached.includes(new URL(name, base).href));
    }

    await context.setOffline(true);
    await page.reload();
    await page.locator("#fav-list a[href='#/library/lotus']").waitFor();
    await page.locator("#navbar a[href='#/library']").click();
    await page.locator("#lib-taxa").check();
    await page.locator("#lib-q").fill("Plumbago auriculata");
    await page.locator("a[href='#/library/inat-78631']").click();
    await page.locator(".folio-latin").filter({hasText:"Plumbago auriculata"}).waitFor();
    assert.equal(shardDownloads.size, 1);
    await page.locator(".nav-links a[href='#/identify']").click();
    await sample(page);
    await page.locator("#sample-letter").click();
    await page.waitForFunction(() => document.querySelector(".letter-image")?.naturalWidth === 1080);
    const download = page.waitForEvent("download");
    await page.locator(".letter-download").click();
    assert.match((await download).suggestedFilename(), /lotus\.png$/);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    assert.deepEqual([...outside], []);
    await capture(page, "flower-letter-android");

    if (screenshots) {
      await context.setOffline(false);
      const browser = await chromium.launch({channel:"chrome"});
      try {
        const desktop = await browser.newPage({viewport:{width:1440,height:1080}});
        await desktop.route("https://fonts.googleapis.com/**", route => route.abort());
        await desktop.goto(base.href);
        await desktop.locator("#guest-btn").click();
        await sample(desktop);
        await capture(desktop, "identify-sample");
        await desktop.locator("#open-folio[data-key='lily-of-the-valley']").click();
        await desktop.locator(".folio-latin").filter({hasText:"Convallaria majalis"}).waitFor();
        await desktop.waitForFunction(() => [...document.querySelectorAll(".folio-page img")]
          .every(image => image.complete));
        await capture(desktop, "lily-folio");
      } finally { await browser.close(); }
    }
    console.log("Chrome Pages subpath: manifest, icons, service worker scope, 32 cached shards, offline lookup, PNG download and direct JSON restore passed.");
  } finally { await context.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
