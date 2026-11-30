// Рендер PNG-версий всех моделей и общего превью preview.png.
//
//   node models/tools/render_png.mjs      # PNG в исходном размере
//   node models/tools/render_png.mjs 2    # PNG в двойном размере
//
// Нужен Node 18+ и пакет playwright с Chromium:
//   npm i -g playwright && npx playwright install chromium
import { mkdir, readFile, rm } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const scale = Number(process.argv[2] ?? 1) || 1;
const manifest = JSON.parse(await readFile(path.join(root, "manifest.json"), "utf8"));
const palette = JSON.parse(await readFile(path.join(root, "palette.json"), "utf8"));

const dataUri = async (rel) =>
  "data:image/svg+xml;base64," + (await readFile(path.join(root, rel))).toString("base64");

const browser = await chromium.launch();
try {
  await rm(path.join(root, "png"), { recursive: true, force: true });
  const page = await browser.newPage({ deviceScaleFactor: scale });
  for (const m of manifest.models) {
    const [w, h] = m.size;
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(
      `<html><body style="margin:0;background:transparent">` +
        `<img id="m" width="${w}" height="${h}" src="${await dataUri(m.svg)}"></body></html>`,
    );
    await page.waitForFunction(() => document.getElementById("m").complete);
    const out = path.join(root, m.png);
    await mkdir(path.dirname(out), { recursive: true });
    await page.screenshot({ path: out, omitBackground: true, clip: { x: 0, y: 0, width: w, height: h } });
  }
  console.log(`PNG: ${manifest.models.length} файлов (масштаб ${scale}x)`);

  // Превью: все модели сеткой, по категориям.
  let body = "";
  for (const [cat, info] of Object.entries(manifest.categories)) {
    const cells = [];
    for (const m of manifest.models.filter((x) => x.category === cat)) {
      cells.push(`<div class="c"><div class="s"><img src="${await dataUri(m.svg)}"></div><span>${m.id}</span></div>`);
    }
    body += `<h2>${info.title}</h2><div class="g">${cells.join("")}</div>`;
  }
  const sheet = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1440, height: 900 } });
  await sheet.setContent(`<html><head><meta charset="utf-8"><style>
    body{margin:0;padding:18px 24px 24px;background:${palette.background};color:#E8EAFF;font:13px system-ui,sans-serif}
    h2{font-size:17px;margin:14px 0 8px;font-weight:600}
    .g{display:grid;grid-template-columns:repeat(12,1fr);gap:8px}
    .c{background:#141833;border:1px solid #262c55;border-radius:10px;overflow:hidden}
    .s{height:92px;display:grid;place-items:center;padding:8px}
    .s img{max-width:100%;max-height:76px}
    span{display:block;padding:4px 6px 6px;font:10px ui-monospace,monospace;color:#9AA0C8;
         white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  </style></head><body>${body}</body></html>`);
  await sheet.waitForFunction(() => [...document.images].every((i) => i.complete));
  await sheet.screenshot({ path: path.join(root, "preview.png"), fullPage: true });
  console.log("preview.png готов");
} finally {
  await browser.close();
}
