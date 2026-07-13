import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { reflowSrt, wrapChineseSubtitle } from '../scripts/lib/subtitles.ts';

describe('Chinese subtitles', () => {
  it('wraps every visible line at the configured character limit', () => {
    const lines = wrapChineseSubtitle(
      '情绪表情同样由当前 Tick 驱动。表情后的百分比代表主导情绪强度，不是人数比例或概率。',
      18,
    );

    assert.ok(lines.length > 1);
    assert.ok(lines.every((line) => Array.from(line).length <= 18));
    assert.equal(lines.join(''), '情绪表情同样由当前 Tick 驱动。表情后的百分比代表主导情绪强度，不是人数比例或概率。');
  });

  it('splits a long cue across its original time window', () => {
    const source = [
      '1',
      '00:00:00,000 --> 00:00:05,000',
      'MarketSimulate 让抽象的市场反馈变成可回放、可追踪、可解释的演进过程。',
      '',
    ].join('\n');

    const result = reflowSrt(source, 18);
    assert.match(result, /00:00:00,000 -->/);
    assert.match(result, /--> 00:00:05,000/);
    assert.ok((result.match(/-->/g) ?? []).length > 1);
    const textLines = result.split('\n').filter((line) => line && !/^\d+$/.test(line) && !line.includes('-->'));
    assert.ok(textLines.every((line) => Array.from(line).length <= 18));
  });
});
