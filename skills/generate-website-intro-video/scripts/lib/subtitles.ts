const wordSegmenter = new Intl.Segmenter('zh-CN', { granularity: 'word' });
const closingPunctuation = /^[，。！？；：、）》】”’％%,.!?;:]+$/u;
const openingPunctuation = /^[（《【“‘]+$/u;
const chineseNumber = /^[第百分之零〇一二三四五六七八九十百千万亿点两]+$/u;
const chinesePrefix = /^[第本每各该此]$/u;
const chineseSuffix = /^[性者化率度量值感力型式类]$/u;

function lengthOf(value: string): number {
  return Array.from(value).length;
}

function isSingleHanToken(value: string): boolean {
  return /^\p{Script=Han}$/u.test(value.trim());
}

function tokenizeSubtitle(text: string): string[] {
  const normalized = text.replace(/\r?\n/g, '').replace(/\s+/g, ' ').trim();
  const raw = Array.from(wordSegmenter.segment(normalized), ({ segment }) => segment);
  const tokens: string[] = [];
  let prefix = '';

  for (const segment of raw) {
    if (/^\s+$/u.test(segment)) {
      prefix = ' ';
      continue;
    }

    if (openingPunctuation.test(segment) || chinesePrefix.test(segment)) {
      prefix += segment;
      continue;
    }

    const token = `${prefix}${segment}`;
    prefix = '';
    const previous = tokens.at(-1);
    if (previous && closingPunctuation.test(segment)) {
      tokens[tokens.length - 1] = `${previous}${token}`;
      continue;
    }

    const core = token.trim();
    if (
      previous
      && token === core
      && chineseSuffix.test(core)
      && /\p{Script=Han}$/u.test(previous.trim())
    ) {
      tokens[tokens.length - 1] = `${previous}${core}`;
      continue;
    }
    if (previous && !token.startsWith(' ') && chineseNumber.test(previous.trim()) && chineseNumber.test(core)) {
      tokens[tokens.length - 1] = `${previous}${core}`;
      continue;
    }
    tokens.push(token);
  }

  if (prefix && tokens.length > 0) tokens[tokens.length - 1] += prefix;
  return tokens;
}

function wrapTokens(tokens: string[], limit: number): string[] {
  const lines: string[] = [];
  let current: string[] = [];

  const pushCurrent = () => {
    const line = current.join('').trim();
    if (line) lines.push(line);
    current = [];
  };

  for (const token of tokens) {
    if (lengthOf(`${current.join('')}${token}`.trim()) <= limit) {
      current.push(token);
      continue;
    }

    const previous = current.at(-1);
    if (current.length > 1 && previous && (isSingleHanToken(previous) || isSingleHanToken(token))) {
      current.pop();
      pushCurrent();
      const pair = `${previous}${token}`.trim();
      if (lengthOf(pair) <= limit) {
        current.push(pair);
        continue;
      }
    }

    pushCurrent();
    const cleanToken = token.trim();
    if (lengthOf(cleanToken) <= limit) {
      current.push(cleanToken);
      continue;
    }

    const characters = Array.from(cleanToken);
    for (let index = 0; index < characters.length; index += limit) {
      const chunk = characters.slice(index, index + limit).join('');
      if (index + limit < characters.length) lines.push(chunk);
      else current.push(chunk);
    }
  }

  pushCurrent();
  return lines.length > 0 ? lines : [''];
}

export function wrapChineseSubtitle(text: string, maxCharacters = 22): string[] {
  if (!Number.isInteger(maxCharacters) || maxCharacters < 1) {
    throw new Error('Subtitle line length must be a positive integer');
  }

  const tokens = tokenizeSubtitle(text);
  const totalCharacters = tokens.reduce((sum, token) => sum + lengthOf(token.trim()), 0);
  const targetLineCount = Math.max(1, Math.ceil(totalCharacters / maxCharacters));
  const minimumBalancedWidth = Math.ceil(totalCharacters / targetLineCount);
  for (let width = minimumBalancedWidth; width <= maxCharacters; width += 1) {
    const lines = wrapTokens(tokens, width);
    if (lines.length <= targetLineCount) return lines;
  }
  return wrapTokens(tokens, maxCharacters);
}

function groupCueLines(lines: string[]): string[][] {
  if (lines.length <= 2) return [lines];
  const groups: string[][] = [];
  let index = 0;
  if (lines.length % 2 === 1) {
    groups.push([lines[0] ?? '']);
    index = 1;
  }
  for (; index < lines.length; index += 2) groups.push(lines.slice(index, index + 2));
  return groups;
}

export function reflowSrt(source: string, maxCharacters = 22): string {
  const blocks = source.trim().split(/\r?\n\s*\r?\n/);
  const cues = blocks.flatMap((block) => {
    const lines = block.split(/\r?\n/);
    if (lines.length < 3 || !lines[1]?.includes('-->')) return [];

    const text = lines.slice(2).join('');
    const cueGroups = groupCueLines(wrapChineseSubtitle(text, maxCharacters));
    const [startText, endText] = lines[1].split(' --> ');
    if (!startText || !endText) throw new Error(`Invalid SRT cue timing: ${lines[1]}`);
    const start = parseTimestamp(startText);
    const end = parseTimestamp(endText);
    const duration = end - start;
    const weights = cueGroups.map((group) => lengthOf(group.join('')));
    const totalWeight = weights.reduce((sum, weight) => sum + weight, 0);
    let elapsedWeight = 0;

    return cueGroups.map((group, index) => {
      const chunkStart = start + Math.round((duration * elapsedWeight) / totalWeight);
      elapsedWeight += weights[index] ?? 0;
      const chunkEnd = start + Math.round((duration * elapsedWeight) / totalWeight);
      return { start: chunkStart, end: chunkEnd, text: group.join('\n') };
    });
  });
  return `${cues
    .map((cue, index) => `${index + 1}\n${formatTimestamp(cue.start)} --> ${formatTimestamp(cue.end)}\n${cue.text}`)
    .join('\n\n')}\n`;
}

function parseTimestamp(value: string): number {
  const match = value.match(/^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})$/);
  if (!match) throw new Error(`Invalid SRT timestamp: ${value}`);
  return (((Number(match[1]) * 60 + Number(match[2])) * 60 + Number(match[3])) * 1000) + Number(match[4]);
}

function formatTimestamp(value: number): string {
  const hours = Math.floor(value / 3_600_000);
  const minutes = Math.floor((value % 3_600_000) / 60_000);
  const seconds = Math.floor((value % 60_000) / 1000);
  const milliseconds = value % 1000;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')},${String(milliseconds).padStart(3, '0')}`;
}
