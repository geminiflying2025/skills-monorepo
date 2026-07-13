import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import { loadProjectConfig } from '../scripts/lib/config.ts';

const config = loadProjectConfig(new URL('../project.config.json', import.meta.url));
const demoSource = readFileSync(new URL('../demo/demos/marketsimulate.demo.ts', import.meta.url), 'utf8');

describe('MarketSimulate recording contract', () => {
  it('uses the approved story and key ticks without rerunning the public simulation', () => {
    const actions = config.demo.steps.flatMap((step) => step.actions);
    const serialized = JSON.stringify(actions);
    assert.doesNotMatch(serialized, /rerun|重新推演/i);

    const ticks = actions.flatMap((action) => (typeof action.tick === 'number' ? [action.tick] : []));
    assert.ok(ticks.includes(53));
    assert.ok(ticks.includes(71));
    assert.ok(ticks.includes(89));
  });

  it('avoids prohibited claims and explains emotion percentages correctly', () => {
    const narration = config.demo.steps.map((step) => step.narration).join('\n');
    assert.doesNotMatch(narration, /实时行情|九十个自然日|人数占比/);
    assert.match(narration, /主导情绪强度/);
    assert.match(narration, /不是人数比例或概率/);
  });

  it('shows complete results only at the final T+089 step', () => {
    const finalStep = config.demo.steps.find((step) => step.actions.some((action) => action.tick === 89));
    assert.equal(finalStep?.id, 'final-results');
    assert.ok(config.demo.steps.indexOf(finalStep!) >= config.demo.steps.length - 2);
  });

  it('ends on the configured cover image with the public site URL', () => {
    assert.match(demoSource, /resolveProjectPath\(config\.site\.coverImage\)/);
    assert.match(demoSource, /data-video-outro/);
    assert.match(demoSource, /config\.site\.url/);
  });

  it('keeps scene labels brief, closes experiment settings, and highlights every click', () => {
    assert.match(demoSource, /Math\.min\(duration, 2_400\)/);
    assert.match(demoSource, /if \(\(await settings\.getAttribute\('open'\)\) !== null\) await clickWithCursor/);
    assert.match(demoSource, /const clickFocus = focusRing\(page, locator/);
  });
});
