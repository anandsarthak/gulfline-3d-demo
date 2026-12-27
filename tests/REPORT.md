# Test report

42 of 42 checks passed on 2026-12-27.

- Product page: https://gulfline-rigging-supply.webflow.io/products/screw-pin-anchor-shackle
- Demo page: https://anandsarthak.github.io/gulfline-3d-demo/demo.html
- Browsers: chromium 161.0.8219.4, webkit 27.2. WebKit is the engine behind Safari. It was not tested on a real iPhone or Mac.
- Fast 3G is a simulated connection: 1.44 Mbps with a 562 ms delay on each request.
- The test machine has no graphics card, so drawing the model is slower than on a normal phone or laptop.

| Where | Check | Result | Measured |
|---|---|---|---|
| chromium, desktop | Product page loads no 3D files | Pass | 0 3D requests |
| chromium, desktop | Product page has no console errors | Pass |  |
| chromium, desktop | Demo page loads no 3D files before the click | Pass |  |
| chromium, desktop | Model is visible after the click | Pass | covers 18% of the viewer |
| chromium, desktop | Dragging rotates the model | Pass | 94 degrees |
| chromium, desktop | Close button works | Pass |  |
| chromium, desktop | Enter opens the viewer | Pass |  |
| chromium, desktop | Esc closes it and returns focus to the button | Pass |  |
| chromium, desktop | Demo page has no console errors | Pass |  |
| Fast 3G, desktop | Model file downloads in under 3 s | Pass | 1.9 s |
| Fast 3G, desktop | Time from the click until the model is on screen | Info | 3.0 s |
| chromium, mobile | Product page loads no 3D files | Pass | 0 3D requests |
| chromium, mobile | Product page has no console errors | Pass |  |
| chromium, mobile | Demo page loads no 3D files before the click | Pass |  |
| chromium, mobile | Model is visible after the click | Pass | covers 21% of the viewer |
| chromium, mobile | Dragging rotates the model | Pass | 124 degrees |
| chromium, mobile | Close button works | Pass |  |
| chromium, mobile | Enter opens the viewer | Pass |  |
| chromium, mobile | Esc closes it and returns focus to the button | Pass |  |
| chromium, mobile | Demo page has no console errors | Pass |  |
| Fast 3G, mobile | Model file downloads in under 3 s | Pass | 1.9 s |
| Fast 3G, mobile | Time from the click until the model is on screen | Info | 3.0 s |
| webkit, desktop | Product page loads no 3D files | Pass | 0 3D requests |
| webkit, desktop | Product page has no console errors | Pass |  |
| webkit, desktop | Demo page loads no 3D files before the click | Pass |  |
| webkit, desktop | Model is visible after the click | Pass | covers 18% of the viewer |
| webkit, desktop | Dragging rotates the model | Pass | 94 degrees |
| webkit, desktop | Close button works | Pass |  |
| webkit, desktop | Enter opens the viewer | Pass |  |
| webkit, desktop | Esc closes it and returns focus to the button | Pass |  |
| webkit, desktop | Demo page has no console errors | Pass |  |
| webkit, mobile | Product page loads no 3D files | Pass | 0 3D requests |
| webkit, mobile | Product page has no console errors | Pass |  |
| webkit, mobile | Demo page loads no 3D files before the click | Pass |  |
| webkit, mobile | Model is visible after the click | Pass | covers 21% of the viewer |
| webkit, mobile | Dragging rotates the model | Pass | 124 degrees |
| webkit, mobile | Close button works | Pass |  |
| webkit, mobile | Enter opens the viewer | Pass |  |
| webkit, mobile | Esc closes it and returns focus to the button | Pass |  |
| webkit, mobile | Demo page has no console errors | Pass |  |
| Files | Model is under 300 KB | Pass | 154 KB |
| Files | Poster is under 60 KB | Pass | 30 KB |
| Page speed | PageSpeed (mobile) dropped by 2 points or less | Pass | 100 before, 100 after |
| Page speed | Lighthouse (mobile, middle of 3 runs) is within 2 points of a page with no 3D button | Pass | 100 with the button, 100 without |

Screenshots are in `tests/screenshots/`.
