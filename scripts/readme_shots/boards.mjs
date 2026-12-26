// Composes the README showcase boards from the screenshots taken by shoot.mjs.
// Usage: node boards.mjs <screenshots-dir> <output-dir>
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { chromium } from 'playwright-core';

const [shots, out] = [path.resolve(process.argv[2]), path.resolve(process.argv[3])];
fs.mkdirSync(out, { recursive: true });
const img = (n) => 'file://' + path.join(shots, n + '.png');

const css = `
*{box-sizing:border-box;margin:0}
body{width:1600px;background:#000;position:relative;overflow:hidden;font-family:sans-serif}
.bg{position:absolute;inset:0;background:
  radial-gradient(900px 420px at 50% 0%,rgba(178,248,40,.16),transparent 70%),
  linear-gradient(#141414 1px,transparent 1px) 0 0/48px 48px,
  linear-gradient(90deg,#141414 1px,transparent 1px) 0 0/48px 48px}
.win{position:absolute;border-radius:16px;overflow:hidden;border:1px solid #2c2c2c;background:#000;
  box-shadow:0 30px 80px rgba(0,0,0,.65)}
.win img{width:100%;height:100%;object-fit:cover;object-position:top left;display:block}
.phone{position:absolute;width:300px;height:650px;border-radius:38px;border:9px solid #1c1c1c;overflow:hidden;
  box-shadow:0 0 0 1px #333,0 30px 70px rgba(0,0,0,.7);background:#000}
.phone img{width:100%;height:100%;object-fit:cover;object-position:top;display:block}
`;
const win = (n, x, y, w, h, rot = 0, z = 1) =>
  `<div class="win" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;transform:rotate(${rot}deg);z-index:${z}"><img src="${img(n)}"></div>`;
const phone = (n, x, y, rot = 0) =>
  `<div class="phone" style="left:${x}px;top:${y}px;transform:rotate(${rot}deg)"><img src="${img(n)}"></div>`;

const boards = {
  'showcase-coach': [880,
    win('coach-students', 0, 110, 600, 470, -5, 1) +
    win('coach-finance', 1000, 130, 600, 470, 5, 1) +
    win('coach-dashboard', 270, 110, 1060, 720, 0, 3)],
  'showcase-student': [880,
    win('student-course', 0, 110, 600, 470, -5, 1) +
    win('student-programs', 1000, 130, 600, 470, 5, 1) +
    win('student-home', 270, 110, 1060, 720, 0, 3)],
  'showcase-mobile': [760,
    phone('mobile-coach-dashboard', 150, 70, -3) + phone('mobile-coach-students', 480, 40, 2) +
    phone('mobile-student-home', 810, 70, -2) + phone('mobile-student-course', 1140, 40, 3)],
  'showcase-training': [760,
    phone('mobile-student-live', 150, 70, -3) + phone('mobile-student-chat', 480, 40, 2) +
    phone('mobile-student-habits', 810, 70, -2) + phone('mobile-student-classes', 1140, 40, 3)],
};

const browser = await chromium.launch({ channel: 'chrome' });
for (const [name, [h, body]] of Object.entries(boards)) {
  const page = await browser.newPage({ viewport: { width: 1600, height: h }, deviceScaleFactor: 1 });
  const html = path.join(os.tmpdir(), `gymcore-${name}.html`);
  fs.writeFileSync(html, `<meta charset="utf-8"><style>${css}body{height:${h}px}</style><div class="bg"></div>${body}`);
  await page.goto('file://' + html);
  await page.waitForLoadState('load');
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(out, name + '.png') });
  console.log(name);
  await page.close();
}
await browser.close();
