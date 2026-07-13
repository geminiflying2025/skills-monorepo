import { compareMediaSpec, probeMedia, targetMediaSpec } from './lib/media.js';

const inputs = process.argv.slice(2);
if (inputs.length === 0) throw new Error('Usage: tsx scripts/validate-media.ts <video> [video...]');

let failed = false;
for (const input of inputs) {
  const info = await probeMedia(input);
  const mismatches = compareMediaSpec(info, targetMediaSpec);
  process.stdout.write(`${input}: ${mismatches.length === 0 ? 'OK' : mismatches.join(', ')}\n`);
  failed ||= mismatches.length > 0;
}
if (failed) process.exitCode = 1;
