import { concatMedia } from './lib/media.js';

const [intro, demo, output] = process.argv.slice(2);
if (!intro || !demo || !output) throw new Error('Usage: tsx scripts/concat-videos.ts <intro> <demo> <output>');
await concatMedia([intro, demo], output);
