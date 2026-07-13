import { test, expect, focusRing, showOverlay, cursorHighlight, resetCursor } from '@argo-video/cli';
import type { NarrationTimeline } from '@argo-video/cli';
import type { Locator, Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

import { loadProjectConfig, resolveProjectPath } from '../../scripts/lib/config.js';
import { buildPrivacyInitScript } from '../privacy.js';

const config = loadProjectConfig(new URL('../../project.config.json', import.meta.url));
const accent = config.brand.colors.teal;
const coverDataUrl = `data:image/png;base64,${readFileSync(resolveProjectPath(config.site.coverImage)).toString('base64')}`;
test.setTimeout(300_000);

async function dismissCookies(page: Page): Promise<void> {
  for (const selector of config.site.cookieDismissSelectors) {
    const candidate = page.locator(selector).first();
    if (await candidate.isVisible().catch(() => false)) await candidate.click();
  }
  const generic = page.getByRole('button', { name: /接受|同意|允许全部|Accept|Agree/i }).first();
  if (await generic.isVisible().catch(() => false)) await generic.click();
}

async function clickWithCursor(page: Page, locator: Locator): Promise<void> {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error('Cannot locate clickable element');
  await cursorHighlight(page, { color: accent, radius: 22, pulse: true, clickRipple: true, opacity: 0.8 });
  const clickFocus = focusRing(page, locator, { color: accent, duration: 1600, width: 4 });
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 14 });
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await clickFocus;
  await resetCursor(page);
}

async function dragToTick(page: Page, tick: number): Promise<void> {
  const slider = page.locator('input[aria-label="演进时间轴"]');
  await slider.scrollIntoViewIfNeeded();
  const box = await slider.boundingBox();
  if (!box) throw new Error('Timeline slider is not visible');
  const max = Number(await slider.getAttribute('max')) || 89;
  const current = Number(await slider.inputValue());
  const startX = box.x + Math.min(1, Math.max(0, current / max)) * box.width;
  const x = box.x + Math.min(1, Math.max(0, tick / max)) * box.width;
  const y = box.y + box.height / 2;
  await cursorHighlight(page, { color: accent, radius: 24, pulse: true, clickRipple: true, opacity: 0.8 });
  const dragFocus = focusRing(page, slider, { color: accent, duration: 1800, width: 4 });
  await page.mouse.move(startX, y, { steps: 8 });
  await page.mouse.down();
  await page.mouse.move(x, y, { steps: 28 });
  await page.mouse.up();
  await expect.poll(async () => Number(await slider.inputValue())).toBe(tick);
  await dragFocus;
  await resetCursor(page);
}

async function scene(
  page: Page,
  narration: NarrationTimeline,
  id: string,
  action: (duration: number) => Promise<void>,
): Promise<void> {
  const duration = narration.sceneDuration(id, { leadInMs: 250, leadOutMs: 500, minMs: 6500, multiplier: 1.02 });
  const startedAt = Date.now();
  await Promise.all([showOverlay(page, id, Math.min(duration, 2_400)), action(duration)]);
  const remaining = duration - (Date.now() - startedAt);
  if (remaining > 0) await page.waitForTimeout(remaining);
}

async function showOutroCover(page: Page, duration: number): Promise<void> {
  await page.waitForTimeout(500);
  await page.evaluate(
    ({ cover, productName, tagline, siteUrl }) => {
      const overlay = document.createElement('section');
      overlay.setAttribute('data-video-outro', 'true');
      Object.assign(overlay.style, {
        position: 'fixed',
        inset: '0',
        zIndex: '2147483647',
        overflow: 'hidden',
        background: '#edf0e8',
        color: '#13242d',
        fontFamily: 'Avenir Next, PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif',
        opacity: '0',
        transition: 'opacity 900ms ease',
      });

      const image = document.createElement('img');
      image.src = cover;
      image.alt = '';
      Object.assign(image.style, {
        position: 'absolute',
        inset: '0',
        width: '100%',
        height: '100%',
        objectFit: 'cover',
      });

      const footer = document.createElement('div');
      Object.assign(footer.style, {
        position: 'absolute',
        inset: 'auto 0 0 0',
        padding: '28px 92px 34px',
        background: 'rgba(237, 240, 232, 0.94)',
        borderTop: '3px solid #138f8a',
      });

      const title = document.createElement('div');
      title.textContent = `${productName} · ${tagline}`;
      Object.assign(title.style, { fontSize: '44px', fontWeight: '750', lineHeight: '1.2' });

      const url = document.createElement('div');
      url.textContent = siteUrl;
      Object.assign(url.style, {
        marginTop: '10px',
        fontSize: '24px',
        lineHeight: '1.3',
        overflowWrap: 'anywhere',
      });

      footer.append(title, url);
      overlay.append(image, footer);
      document.body.append(overlay);
      requestAnimationFrame(() => requestAnimationFrame(() => { overlay.style.opacity = '1'; }));
    },
    {
      cover: coverDataUrl,
      productName: config.site.productName,
      tagline: config.site.tagline,
      siteUrl: config.site.url,
    },
  );
  await page.waitForTimeout(Math.max(2000, duration - 500));
}

test('marketsimulate', async ({ page, narration }) => {
  await page.addInitScript({ content: buildPrivacyInitScript(config.privacy) });
  await page.goto(config.site.url, { waitUntil: 'networkidle' });
  await dismissCookies(page);
  await expect(page.getByRole('heading', { name: config.site.readyLocator.name })).toBeVisible();

  const scenario = page.locator('select[aria-label="场景"]');
  await scenario.selectOption('liquidity_crash');
  await expect(scenario).toHaveValue('liquidity_crash');
  await expect(page.locator('input[aria-label="演进时间轴"]')).toHaveValue('0');
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'auto' }));

  await narration.startRecording(page as unknown as Parameters<NarrationTimeline['startRecording']>[0]);

  narration.mark('opening-question');
  await scene(page, narration, 'opening-question', async () => {
    await focusRing(page, page.getByRole('heading', { name: '市场生态演进剧场' }), { color: accent, duration: 4800 });
  });

  narration.mark('product-overview');
  await scene(page, narration, 'product-overview', async () => {
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
    await focusRing(page, page.locator('.topbar').first(), { color: accent, duration: 6000 });
  });

  narration.mark('scenarios');
  await scene(page, narration, 'scenarios', async () => {
    await clickWithCursor(page, scenario);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(1800);
    const settings = page.locator('details').filter({ hasText: '实验参数' }).first();
    if ((await settings.getAttribute('open')) === null) await clickWithCursor(page, settings.locator('summary'));
    await focusRing(page, settings, { color: accent, duration: 4200 });
    if ((await settings.getAttribute('open')) !== null) await clickWithCursor(page, settings.locator('summary'));
    await expect(settings).not.toHaveAttribute('open', '');
  });

  narration.mark('tick-loop');
  await scene(page, narration, 'tick-loop', async (duration) => {
    const stage = page.locator('[aria-label="逐 Tick 市场回放舞台"]');
    await stage.scrollIntoViewIfNeeded();
    const labels = ['市场输入', 'Agent 决策', '需求聚合', '市场后果'];
    for (const label of labels) {
      const target = page.getByText(label, { exact: true }).first();
      if (await target.isVisible().catch(() => false)) {
        await focusRing(page, target, { color: accent, duration: Math.max(2400, Math.floor(duration / 5)) });
        await page.waitForTimeout(Math.max(1200, Math.floor(duration / 6)));
      }
    }
  });

  narration.mark('participants');
  await scene(page, narration, 'participants', async () => {
    const heading = page.getByText('参与者行动', { exact: true }).first();
    await heading.scrollIntoViewIfNeeded();
    await focusRing(page, heading, { color: accent, duration: 3500 });
    const driver = page.getByText(/本轮需求主导者/).first();
    if (await driver.isVisible().catch(() => false)) await focusRing(page, driver, { color: accent, duration: 5000 });
  });

  narration.mark('tick-sync');
  await scene(page, narration, 'tick-sync', async () => {
    const next = page.getByRole('button', { name: '前进一步' });
    await clickWithCursor(page, next);
    await dragToTick(page, 53);
    const consequence = page.getByText('本轮后果', { exact: true }).first();
    await consequence.scrollIntoViewIfNeeded();
    await focusRing(page, consequence, { color: accent, duration: 5000 });
  });

  narration.mark('emotion-strength');
  await scene(page, narration, 'emotion-strength', async () => {
    const retail = page.getByText('个人投资者', { exact: true }).first();
    await retail.scrollIntoViewIfNeeded();
    await focusRing(page, retail, { color: config.brand.colors.risk, duration: 7000, width: 4 });
    const hesitant = page.getByText(/犹豫\s*51%/).first();
    if (await hesitant.isVisible().catch(() => false)) {
      await focusRing(page, hesitant, { color: config.brand.colors.risk, duration: 6000, width: 4 });
    }
  });

  narration.mark('agent-details');
  await scene(page, narration, 'agent-details', async () => {
    const detailsButton = page.getByRole('button', { name: '查看个人投资者的 Agent 明细' });
    await clickWithCursor(page, detailsButton);
    await expect(page.getByRole('button', { name: /关闭 Agent 明细/ })).toBeVisible();
    const modal = page.getByRole('dialog').first();
    if (await modal.isVisible().catch(() => false)) await focusRing(page, modal, { color: accent, duration: 7500 });
  });

  narration.mark('growing-charts');
  await scene(page, narration, 'growing-charts', async () => {
    const close = page.getByRole('button', { name: /关闭 Agent 明细/ });
    if (await close.isVisible().catch(() => false)) await clickWithCursor(page, close);
    const speed = page.locator('select[aria-label="播放速度"]');
    await clickWithCursor(page, speed);
    await speed.selectOption('2');
    const play = page.getByRole('button', { name: /播放演进|播放/ }).first();
    await clickWithCursor(page, play);
    const slider = page.locator('input[aria-label="演进时间轴"]');
    await expect.poll(async () => Number(await slider.inputValue()), { timeout: 30_000 }).toBeGreaterThanOrEqual(71);
    const pause = page.getByRole('button', { name: /暂停演进|暂停/ }).first();
    if (await pause.isVisible().catch(() => false)) await clickWithCursor(page, pause);
    const chart = page.getByText('价格与系统压力', { exact: true }).first();
    await chart.scrollIntoViewIfNeeded();
    await focusRing(page, chart, { color: accent, duration: 6500 });
  });

  narration.mark('final-results');
  await scene(page, narration, 'final-results', async () => {
    await dragToTick(page, 89);
    const results = page.locator('#results-title');
    await results.scrollIntoViewIfNeeded();
    await expect(results).toContainText(/结果复盘|完整结果/);
    await focusRing(page, results, { color: config.brand.colors.risk, duration: 8000, width: 4 });
  });

  narration.mark('outro');
  await scene(page, narration, 'outro', async (duration) => {
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
    await showOutroCover(page, duration);
  });
});
