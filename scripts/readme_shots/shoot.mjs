// Takes the README screenshots of the running demo panel (http://localhost:5173, dev login on).
// Usage: node shoot.mjs <output-dir>      (run.sh starts the demo and calls this)
import fs from 'node:fs';
import { chromium } from 'playwright-core';

const OUT = process.argv[2] ?? 'out';
const BASE = 'http://localhost:5173';
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });

async function open(student, viewport, scheme = 'dark') {
  const mobile = viewport.width < 600;
  const ctx = await browser.newContext({
    viewport, deviceScaleFactor: mobile ? 2 : 1.5, locale: 'fa-IR', colorScheme: scheme,
    isMobile: mobile, hasTouch: mobile,
  });
  if (scheme === 'light') await ctx.addInitScript(() => localStorage.setItem('nasim-theme', 'light'));
  const res = await ctx.request.post(`${BASE}/api/auth/dev?student=${student}`);
  if (res.status() !== 200) throw new Error(`dev login failed (${res.status()}) — is WEB_DEV_LOGIN on?`);
  return ctx;
}

async function shot(ctx, name, url, { click, tab, focus, height } = {}) {
  const page = await ctx.newPage();
  if (height) await page.setViewportSize({ width: page.viewportSize().width, height });
  await page.goto(BASE + url);
  await page.waitForLoadState('networkidle');
  if (click) {
    await page.locator('button', { hasText: click }).first().click();
    await page.waitForLoadState('networkidle');
  }
  if (tab) {
    await page.getByRole('tab', { name: tab }).click();
    await page.waitForLoadState('networkidle');
  }
  if (focus) await page.getByText(focus, { exact: true }).first().evaluate((el) => el.scrollIntoView({ block: 'start' }));
  if (focus) await page.mouse.wheel(0, -110);
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${OUT}/${name}.png` });
  console.log(name);
  await page.close();
}

const desktop = { width: 1440, height: 960 };
const phone = { width: 390, height: 844 };

// Coach
let ctx = await open(false, desktop);
await shot(ctx, 'coach-dashboard', '/', { height: 1300 });
await shot(ctx, 'coach-students', '/students');
await shot(ctx, 'coach-student', '/students/1', { height: 1100 });
await shot(ctx, 'coach-timetable', '/timetable');
await shot(ctx, 'coach-attendance', '/attendance');
await shot(ctx, 'coach-course', '/courses/1');
await shot(ctx, 'coach-finance', '/finance');
await shot(ctx, 'coach-analysis', '/finance/analysis', { height: 1500 });
await shot(ctx, 'coach-pricing', '/finance/pricing', { height: 1400 });
await shot(ctx, 'coach-reports', '/reports');
await shot(ctx, 'coach-progress', '/monitor', { height: 860 });
await shot(ctx, 'coach-followups', '/followups', { click: 'سرنخ‌ها', height: 700 });
await shot(ctx, 'coach-growth', '/growth', { height: 1000 });
await shot(ctx, 'coach-sales', '/growth?tab=report', { height: 1100 });
await shot(ctx, 'coach-checkins', '/check-ins', { height: 800 });
await shot(ctx, 'coach-programs', '/plans?tab=packages', { height: 700 });
await shot(ctx, 'coach-builder', '/plans/workout/1', { height: 1150 });
await shot(ctx, 'coach-nutrition', '/plans/nutrition/1', { height: 1150 });
await shot(ctx, 'coach-compare', '/students/1', { tab: 'پیشرفت', focus: 'نمودار مقایسه‌ای', height: 820 });
await shot(ctx, 'coach-appearance', '/appearance', { height: 1150 });
await shot(ctx, 'coach-website', '/website', { height: 1150 });
await shot(ctx, 'coach-connections', '/connections', { height: 1450 });
await shot(ctx, 'coach-formula', '/nutrition-rules', { height: 1150 });
await shot(ctx, 'coach-system', '/system', { height: 760 });
await shot(ctx, 'coach-chat', '/chat?c=1', { height: 760 });
await shot(ctx, 'coach-classes', '/group-classes', { height: 760 });
await shot(ctx, 'coach-challenges', '/challenges', { height: 760 });
await shot(ctx, 'coach-papers', '/papers', { height: 760 });
await shot(ctx, 'coach-templates', '/plans?tab=templates', { height: 900 });
await shot(ctx, 'public-page', '/c', { height: 1150 });
await ctx.close();

// Student
ctx = await open(true, desktop);
await shot(ctx, 'student-home', '/', { height: 1200 });
await shot(ctx, 'student-courses', '/courses');
await shot(ctx, 'student-course', '/courses/1');
await shot(ctx, 'student-programs', '/programs');
await shot(ctx, 'student-payments', '/payments', { height: 900 });
await shot(ctx, 'student-request', '/request');
await shot(ctx, 'student-workout', '/programs/workout/1', { height: 1000 });
await shot(ctx, 'student-nutrition', '/programs/nutrition/1', { height: 1000 });
await shot(ctx, 'student-checkin', '/check-in', { height: 1200 });
await shot(ctx, 'student-progress', '/progress', { height: 1000 });
await ctx.close();

// Phone
ctx = await open(false, phone);
await shot(ctx, 'mobile-coach-dashboard', '/');
await shot(ctx, 'mobile-coach-students', '/students');
await ctx.close();
ctx = await open(true, phone);
await shot(ctx, 'mobile-student-home', '/');
await shot(ctx, 'mobile-student-course', '/courses/1');
await shot(ctx, 'mobile-student-live', '/live/1');
await shot(ctx, 'mobile-student-chat', '/chat?c=1');
await shot(ctx, 'mobile-student-habits', '/habits');
await shot(ctx, 'mobile-student-classes', '/group-classes');
await ctx.close();

// Light theme
ctx = await open(false, desktop, 'light');
await shot(ctx, 'coach-dashboard-light', '/', { height: 1300 });
await ctx.close();

await browser.close();
