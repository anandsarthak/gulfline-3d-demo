// Render the poster image and build the pages in dist/.
// Usage: node src/build_pages.mjs   (needs dist/shackle.glb)
// Set CHROME_PATH to use an installed Chrome instead of Playwright's own browser.
import { copyFile, readFile, stat, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const root = new URL('../', import.meta.url);
const at = path => fileURLToPath(new URL(path, root));
const POSTER = 'dist/shackle-poster.webp', MAX_POSTER_KB = 60;

await copyFile(at('node_modules/meshoptimizer/meshopt_decoder.cjs'), at('dist/meshopt-decoder.js'));

const files = {
  '/viewer.js': ['node_modules/@google/model-viewer/dist/model-viewer.min.js', 'text/javascript'],
  '/decoder.js': ['dist/meshopt-decoder.js', 'text/javascript'],
  '/shackle.glb': ['dist/shackle.glb', 'model/gltf-binary'],
};
// Same camera and lighting as the live viewer, so the picture and the model line up.
const page = `<!DOCTYPE html><script>self.ModelViewerElement={meshoptDecoderLocation:'/decoder.js'}</script>
<script type="module" src="/viewer.js"></script>
<style>body{margin:0}model-viewer{width:1200px;height:900px;background:none}</style>
<model-viewer src="/shackle.glb" camera-orbit="35deg 72deg auto" shadow-intensity="1" exposure="1"
  environment-image="neutral" interaction-prompt="none"></model-viewer>`;

const server = createServer(async (request, response) => {
  const file = files[request.url];
  if (!file && request.url !== '/') return response.writeHead(204).end();
  response.setHeader('Content-Type', file ? file[1] : 'text/html');
  response.end(file ? await readFile(at(file[0])) : page);
});
await new Promise(ready => server.listen(0, ready));
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
try {
  const tab = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await tab.goto(`http://localhost:${server.address().port}/`);
  await tab.waitForFunction(() => document.querySelector('model-viewer').loaded, null, { timeout: 60_000 });
  const image = await tab.evaluate(async () => {
    const viewer = document.querySelector('model-viewer');
    await new Promise(done => setTimeout(done, 500));
    const blob = await viewer.toBlob({ mimeType: 'image/webp', qualityArgument: 0.85 });
    return Array.from(new Uint8Array(await blob.arrayBuffer()));
  });
  await writeFile(at(POSTER), Buffer.from(image));
} finally {
  await browser.close();
  server.close();
}

const snippet = await readFile(at('src/viewer-snippet.html'), 'utf8');
const template = await readFile(at('src/demo-template.html'), 'utf8');
await writeFile(at('dist/viewer-snippet.html'), snippet);
await writeFile(at('dist/demo.html'), template.replace('<!-- VIEWER SNIPPET -->', () => snippet.trimEnd()));

const kb = (await stat(at(POSTER))).size / 1024;
console.log(`${POSTER}: ${kb.toFixed(0)} KB`);
if (kb > MAX_POSTER_KB) throw new Error(`The poster is over ${MAX_POSTER_KB} KB`);
