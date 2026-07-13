import { normalizeMedia } from './lib/media.js';

const [input, output, subtitles] = process.argv.slice(2);
if (!input || !output) throw new Error('Usage: tsx scripts/normalize-media.ts <input> <output> [subtitles.srt]');
await normalizeMedia(input, output, undefined, subtitles);
