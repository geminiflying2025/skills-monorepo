export function wrapChineseSubtitle(text: string, maxCharacters = 18): string[] {
  if (!Number.isInteger(maxCharacters) || maxCharacters < 1) {
    throw new Error('Subtitle line length must be a positive integer');
  }
  const characters = Array.from(text.replace(/\r?\n/g, ''));
  const lines: string[] = [];
  for (let index = 0; index < characters.length; index += maxCharacters) {
    lines.push(characters.slice(index, index + maxCharacters).join(''));
  }
  return lines.length > 0 ? lines : [''];
}

export function reflowSrt(source: string, maxCharacters = 18): string {
  const blocks = source.trim().split(/\r?\n\s*\r?\n/);
  const cues = blocks.flatMap((block) => {
    const lines = block.split(/\r?\n/);
    if (lines.length < 3 || !lines[1]?.includes('-->')) {
      return [];
    }
    const text = lines.slice(2).join('');
    const chunks = wrapChineseSubtitle(text, maxCharacters);
    const [startText, endText] = lines[1].split(' --> ');
    if (!startText || !endText) throw new Error(`Invalid SRT cue timing: ${lines[1]}`);
    const start = parseTimestamp(startText);
    const end = parseTimestamp(endText);
    const duration = end - start;
    return chunks.map((chunk, index) => {
      const chunkStart = start + Math.round((duration * index) / chunks.length);
      const chunkEnd = start + Math.round((duration * (index + 1)) / chunks.length);
      return { start: chunkStart, end: chunkEnd, text: chunk };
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
