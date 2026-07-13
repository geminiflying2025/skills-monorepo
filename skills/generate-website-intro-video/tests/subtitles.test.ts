import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { reflowSrt, wrapChineseSubtitle } from '../scripts/lib/subtitles.ts';

describe('Chinese subtitles', () => {
  it('wraps every visible line without splitting words or Chinese number phrases', () => {
    const source = '比如“犹豫百分之五十一”，以及每个 Agent 对本轮需求贡献了多少。';
    const lines = wrapChineseSubtitle(source, 22);

    assert.ok(lines.length > 1);
    assert.ok(lines.every((line) => Array.from(line).length <= 22));
    assert.equal(lines.join('').replace(/\s+/g, ''), source.replace(/\s+/g, ''));
    assert.ok(lines.some((line) => line.includes('百分之五十一')));
    assert.ok(lines.some((line) => line.includes('Agent')));
  });

  it('uses semantic two-line cues across the original time window', () => {
    const source = [
      '1',
      '00:00:00,000 --> 00:00:05,000',
      '打开 Agent 明细，还能继续追踪到个体：谁买入、谁卖出，仓位如何变化，信念和情绪如何改变，以及每个 Agent 对本轮需求贡献了多少。',
      '',
    ].join('\n');

    const result = reflowSrt(source, 22);
    assert.match(result, /00:00:00,000 -->/);
    assert.match(result, /--> 00:00:05,000/);
    const blocks = result.trim().split(/\n\n/);
    assert.ok(blocks.length > 1);
    const cueLines = blocks.map((block) => block.split('\n').slice(2));
    assert.ok(cueLines.every((lines) => lines.length <= 2));
    assert.ok(cueLines.flat().every((line) => Array.from(line).length <= 22));
    assert.equal(
      cueLines.flat().join('').replace(/\s+/g, ''),
      source.split('\n')[2]?.replace(/\s+/g, ''),
    );
    assert.doesNotMatch(result, /\bAg\n|\nent\b/);
  });

  it('keeps common Chinese product terms intact at line boundaries', () => {
    const source = [
      '1',
      '00:00:00,000 --> 00:00:08,000',
      '这里提供平稳市场、泡沫叙事、流动性崩塌、信念分裂和真实数据回放等场景。本次以流动性崩塌为例，观察负反馈如何建立。',
      '',
    ].join('\n');

    const result = reflowSrt(source, 22);
    assert.doesNotMatch(result, /流动\n性|个人投资\n者|流动性提供\n者/);

    const tickSync = wrapChineseSubtitle(
      '点击前进一步，输入、参与者行动和本轮后果会同步更新。拖到 T 加零五三，可以看到四类群体都开始减仓，个人投资者转为紧张，其他群体出现犹豫。',
      22,
    ).join('\n');
    assert.doesNotMatch(tickSync, /本\n轮|个人投资\n者/);
  });
});
