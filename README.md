# Gulfline 3D demo

A sample screw pin anchor shackle, taken from a CAD file to a light 3D model for
the web. This is demo geometry, not for lifting or manufacturing decisions.

Live demo: https://anandsarthak.github.io/gulfline-3d-demo/demo.html

Each push to `main` rebuilds everything from the code and publishes `dist/` to
GitHub Pages.

## Set up

Needs Node 20 or newer and Python 3.

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    npm install

On Windows, use `.venv\Scripts\python` in place of `.venv/bin/python`, and run
the Python commands below directly instead of through npm.

## Make the CAD file

    npm run model

This runs `python src/make_shackle.py` and writes `cad/shackle.step` and
`cad/shackle.stl`. The default is a 1 in shackle, to match
the Gulfline product page. For a 3/4 in shackle:

    npm run model -- --size 3/4

Add `--shape wide` or `--shape narrow` to change the bow.

## Convert it for the web

    npm run convert

This runs `python src/cad_to_glb.py`, which reads the STEP file, writes
`dist/shackle.glb` and prints the triangle count, file sizes and timings. It
stops with an error if the result is over 300 KB or 50,000 triangles.

Pick the colours with `--look`, for example `npm run convert -- --look red-pin`.
The choices are listed as `LOOKS` in the script.

The GLB uses Meshopt compression, so `meshopt-decoder.js` must sit in the
same folder as the model.

## Build the pages

    npm run pages

This renders the poster image and writes `dist/viewer-snippet.html` (the code for
a product page) and `dist/demo.html` (a full sample page). It uses Playwright's
Chromium: run `npx playwright install chromium` first, or set `CHROME_PATH` to an
installed Chrome.

Edit the snippet in `src/viewer-snippet.html`, not in `dist/`.

## Test

    npm test

This opens the live product page and demo in Chromium and WebKit (the engine
behind Safari), then writes `tests/REPORT.md` and `tests/screenshots/`. Run
`npx playwright install chromium webkit` first. GitHub also runs it after each
publish and saves the results here.
