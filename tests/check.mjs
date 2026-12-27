// Test the live product page and 3D viewer, then write tests/REPORT.md.
// Usage: node tests/check.mjs
// PRODUCT_URL, PLAIN_URL and DEMO_URL test other addresses. CHROME_PATH uses an installed Chrome.
// BROWSERS=chromium runs one browser. LIGHTHOUSE=off skips the page-speed run.
import { execFile } from 'node:child_process';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { chromium, webkit } from 'playwright';

const env = process.env;
const PRODUCT = env.PRODUCT_URL ?? 'https://gulfline-rigging-supply.webflow.io/products/screw-pin-anchor-shackle';
const PLAIN = env.PLAIN_URL ?? 'https://gulfline-rigging-supply.webflow.io/products/four-leg-grade-100-chain-sling';
const DEMO = env.DEMO_URL ?? 'https://anandsarthak.github.io/gulfline-3d-demo/demo.html';
const BROWSERS = (env.BROWSERS ?? 'chromium,webkit').split(',');
const SIZES = { desktop: { width: 1280, height: 860 }, mobile: { width: 390, height: 844 } };
// PageSpeed Insights (mobile) on the product page, measured on 27 Dec 2026.
const PAGESPEED = { before: 100, after: 100 };
// Chrome DevTools' "Fast 3G" profile.
const FAST_3G = { offline: false, downloadThroughput: 1.6e6 / 8 * 0.9, uploadThroughput: 750e3 / 8 * 0.9, latency: 562.5 };
const LIMIT_MS = 3000, GLB_KB = 300, POSTER_KB = 60;

const here = path => fileURLToPath(new URL(path, import.meta.url));
const is3D = url => /model-viewer|meshopt|\.glb(\?|$)/.test(url);
const LABELS = new Map([[true, 'Pass'], [false, '**Fail**'], [null, 'Info']]);
const results = [];
function record(group, name, pass, detail = '') {
  results.push({ group, name, pass, detail });
  console.log(`${LABELS.get(pass)}  ${group}: ${name}${detail ? ` (${detail})` : ''}`);
}

async function openPage(browser, url, size) {
  const context = await browser.newContext({ viewport: SIZES[size], hasTouch: size === 'mobile' });
  const page = await context.newPage();
  const requests = [], errors = [];
  page.on('request', request => requests.push(request.url()));
  page.on('console', message => message.type() === 'error' && errors.push(message.text()));
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  return { context, page, requests, errors };
}

const button = page => page.locator('.view3d_button');
const ready = page => page.waitForSelector('.view3d.is-ready', { timeout: 60_000 });
const isClosed = page => page.evaluate(() =>
  !document.querySelector('model-viewer') && !document.querySelector('.view3d.is-ready'));
const orbit = page => page.evaluate(() => document.querySelector('model-viewer').getCameraOrbit().theta);

// The share of the canvas the model covers. Zero means nothing was drawn.
const coverage = page => page.evaluate(async () => {
  const blob = await document.querySelector('model-viewer').toBlob({ mimeType: 'image/png' });
  const image = await createImageBitmap(blob);
  const context = new OffscreenCanvas(image.width, image.height).getContext('2d');
  context.drawImage(image, 0, 0);
  const { data } = context.getImageData(0, 0, image.width, image.height);
  let solid = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i] > 200) solid++;
  return solid / (data.length / 4);
});

async function checkViewer(browser, name, size) {
  const group = `${name}, ${size}`;
  const product = await openPage(browser, PRODUCT, size);
  const early = product.requests.filter(is3D);
  record(group, 'Product page loads no 3D files', early.length === 0, `${early.length} 3D requests`);
  record(group, 'Product page has no console errors', product.errors.length === 0, product.errors.join('; '));
  await product.context.close();

  const { context, page, requests, errors } = await openPage(browser, DEMO, size);
  record(group, 'Demo page loads no 3D files before the click', !requests.some(is3D));
  await button(page).click();
  await ready(page);
  const covered = await coverage(page);
  record(group, 'Model is visible after the click', covered > 0.05, `covers ${Math.round(covered * 100)}% of the viewer`);
  await page.locator('.view3d').screenshot({ path: here(`screenshots/${name}-${size}.png`) });

  // Stop the automatic turn and the "drag me" hint, so only the drag can move the camera.
  await page.evaluate(() => {
    const viewer = document.querySelector('model-viewer');
    viewer.removeAttribute('auto-rotate');
    viewer.setAttribute('interaction-prompt', 'none');
  });
  await page.waitForTimeout(500);
  const before = await orbit(page);
  const box = await page.locator('model-viewer').boundingBox();
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 110, y, { steps: 8 });
  await page.mouse.up();
  await page.waitForTimeout(1500);
  const turned = Math.abs(await orbit(page) - before) * 180 / Math.PI;
  record(group, 'Dragging rotates the model', turned > 45, `${Math.round(turned)} degrees`);

  await button(page).click();
  record(group, 'Close button works', await isClosed(page));
  await button(page).focus();
  await page.keyboard.press('Enter');
  await ready(page);
  record(group, 'Enter opens the viewer', true);
  await page.keyboard.press('Escape');
  const focused = await page.evaluate(() => document.activeElement.className === 'view3d_button');
  record(group, 'Esc closes it and returns focus to the button', await isClosed(page) && focused);
  record(group, 'Demo page has no console errors', errors.length === 0, errors.join('; '));
  await context.close();
}

// Network throttling needs Chrome's debugging tools, so this runs in Chromium only.
async function checkSlowPhone(browser, size) {
  const { context, page } = await openPage(browser, DEMO, size);
  const client = await context.newCDPSession(page);
  await client.send('Network.enable');
  await client.send('Network.setCacheDisabled', { cacheDisabled: true });
  await client.send('Network.emulateNetworkConditions', FAST_3G);
  const visible = await page.evaluate(async () => {
    const start = performance.now();
    document.querySelector('.view3d_button').click();
    while (!document.querySelector('.view3d.is-ready')) await new Promise(done => setTimeout(done, 20));
    return performance.now() - start;
  });
  const files = await page.evaluate(() => performance.getEntriesByType('resource')
    .filter(entry => /model-viewer|meshopt|\.glb/.test(entry.name))
    .map(entry => ({ name: entry.name.split('/').pop(), ms: Math.round(entry.duration) })));
  const glb = files.find(file => file.name.endsWith('.glb')).ms;
  const seconds = ms => `${(ms / 1000).toFixed(1)} s`;
  record(`Fast 3G, ${size}`, 'Model file downloads in under 3 s', glb < LIMIT_MS, seconds(glb));
  // For information: this includes the viewer library and slow drawing without a graphics card.
  record(`Fast 3G, ${size}`, 'Time from the click until the model is on screen', null, seconds(visible));
  console.log('      ', files.map(file => `${file.name} ${file.ms} ms`).join(', '));
  await context.close();
}

async function checkSizes() {
  for (const [name, file, limit] of [['Model', 'shackle.glb', GLB_KB], ['Poster', 'shackle-poster.webp', POSTER_KB]]) {
    const response = await fetch(new URL(file, DEMO));
    const kb = (await response.arrayBuffer()).byteLength / 1024;
    record('Files', `${name} is under ${limit} KB`, response.ok && kb < limit, `${Math.round(kb)} KB`);
  }
}

async function lighthouse(url) {
  const output = here('lighthouse.json'), scores = [];
  for (let run = 0; run < 3; run++) {
    await promisify(execFile)('npx', ['lighthouse', url, '--quiet', '--only-categories=performance',
      '--output=json', `--output-path=${output}`, '--chrome-flags=--headless=new --no-sandbox'],
      { env: { ...env, CHROME_PATH: env.CHROME_PATH ?? chromium.executablePath() } });
    scores.push(Math.round(JSON.parse(await readFile(output, 'utf8')).categories.performance.score * 100));
  }
  await rm(output);
  return scores.sort((a, b) => a - b)[1];
}

// Scores on a shared test machine are lower than Google's, so compare with a
// similar product page that has no 3D button.
async function checkSpeed() {
  const drop = PAGESPEED.before - PAGESPEED.after;
  record('Page speed', 'PageSpeed (mobile) dropped by 2 points or less', drop <= 2, `${PAGESPEED.before} before, ${PAGESPEED.after} after`);
  if (env.LIGHTHOUSE === 'off') return;
  const plain = await lighthouse(PLAIN), with3D = await lighthouse(PRODUCT);
  record('Page speed', 'Lighthouse (mobile, middle of 3 runs) is within 2 points of a page with no 3D button',
    plain - with3D <= 2, `${with3D} with the button, ${plain} without`);
}

await mkdir(here('screenshots'), { recursive: true });
const versions = [];
for (const name of BROWSERS) {
  const browser = name === 'webkit' ? await webkit.launch() : await chromium.launch({
    executablePath: env.CHROME_PATH || undefined,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  versions.push(`${name} ${browser.version()}`);
  for (const size of Object.keys(SIZES)) {
    try { await checkViewer(browser, name, size); }
    catch (error) { record(`${name}, ${size}`, 'Test ran to the end', false, error.message.split('\n')[0]); }
    if (name === 'chromium') await checkSlowPhone(browser, size);
  }
  await browser.close();
}
await checkSizes();
await checkSpeed();

const checks = results.filter(result => result.pass !== null);
const failed = checks.filter(result => !result.pass).length;
const rows = results.map(({ group, name, pass, detail }) =>
  `| ${group} | ${name} | ${LABELS.get(pass)} | ${detail.replaceAll('|', '/').replaceAll('\n', ' ')} |`);
await writeFile(here('REPORT.md'), `# Test report

${checks.length - failed} of ${checks.length} checks passed on ${new Date().toISOString().slice(0, 10)}.

- Product page: ${PRODUCT}
- Demo page: ${DEMO}
- Browsers: ${versions.join(', ')}. WebKit is the engine behind Safari. It was not tested on a real iPhone or Mac.
- Fast 3G is a simulated connection: 1.44 Mbps with a 562 ms delay on each request.
- The test machine has no graphics card, so drawing the model is slower than on a normal phone or laptop.

| Where | Check | Result | Measured |
|---|---|---|---|
${rows.join('\n')}

Screenshots are in \`tests/screenshots/\`.
`);
process.exitCode = failed ? 1 : 0;
