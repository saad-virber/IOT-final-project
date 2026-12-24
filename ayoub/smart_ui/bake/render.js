// render.js - turns the SVG drawings into PNG with Chromium (only for bake.py).
// usage: node render.js jobs.json      jobs = [{svg, png, width, height, scale}]
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2]));
  const browser = await chromium.launch();
  const byScale = {};
  for (const j of jobs) (byScale[j.scale] = byScale[j.scale] || []).push(j);
  for (const [scale, list] of Object.entries(byScale)) {
    const page = await browser.newPage({ deviceScaleFactor: Number(scale) });
    for (const j of list) {
      await page.setViewportSize({ width: Math.ceil(j.width), height: Math.ceil(j.height) });
      await page.setContent('<style>*{margin:0}svg{display:block}</style>' + fs.readFileSync(j.svg, 'utf8'));
      await page.screenshot({ path: j.png, omitBackground: true });
    }
    await page.close();
  }
  await browser.close();
})();
