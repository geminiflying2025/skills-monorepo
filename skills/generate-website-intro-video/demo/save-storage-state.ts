import 'dotenv/config';

import { mkdir } from 'node:fs/promises';
import path from 'node:path';

import { chromium } from 'playwright';

import { loadProjectConfig, resolveProjectPath } from '../scripts/lib/config.js';
import { buildPrivacyInitScript } from './privacy.js';

const config = loadProjectConfig();
const outputPath = resolveProjectPath(config.auth.storageStatePath);
await mkdir(path.dirname(outputPath), { recursive: true });

const browser = await chromium.launch({ headless: config.auth.loginUrl === null });
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, locale: 'zh-CN' });
await context.addInitScript({ content: buildPrivacyInitScript(config.privacy) });
const page = await context.newPage();
await page.goto(config.auth.loginUrl ?? config.site.url, { waitUntil: 'networkidle' });

if (config.auth.loginUrl) {
  process.stdout.write('请在浏览器中完成登录，然后回到终端按 Enter 保存登录状态。\n');
  await new Promise<void>((resolve) => process.stdin.once('data', () => resolve()));
}

await context.storageState({ path: outputPath });
await browser.close();
process.stdout.write(`Storage state saved: ${outputPath}\n`);
