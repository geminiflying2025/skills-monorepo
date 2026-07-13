import path from 'node:path';

import 'dotenv/config';

import { renderDemo } from './render-demo.js';
import { renderIntro } from './render-intro.js';
import { loadProjectConfig, projectRoot, resolveProjectPath } from './lib/config.js';
import { compareMediaSpec, concatMedia, normalizeMedia, probeMedia, targetMediaSpec } from './lib/media.js';
import { reportMedia } from './report-media.js';

function logProbe(label: string, info: Awaited<ReturnType<typeof probeMedia>>): void {
  process.stdout.write(
    `${label}: ${info.width}x${info.height}, ${info.fps.toFixed(3)}fps, ${info.videoCodec}/${info.pixelFormat}, ${info.audioCodec} ${info.audioSampleRate}Hz ${info.audioChannels}ch\n`,
  );
}

async function ensureCompatible(inputPath: string, outputName: string): Promise<string> {
  const initial = await probeMedia(inputPath);
  const mismatches = compareMediaSpec(initial, targetMediaSpec);
  logProbe(`ffprobe ${path.basename(inputPath)}`, initial);
  if (mismatches.length === 0) return inputPath;

  const outputPath = path.join(projectRoot, 'output', outputName);
  process.stdout.write(`Normalizing ${path.basename(inputPath)}: ${mismatches.join(', ')}\n`);
  const normalized = await normalizeMedia(inputPath, outputPath);
  const remaining = compareMediaSpec(normalized, targetMediaSpec);
  if (remaining.length > 0) throw new Error(`Normalization failed: ${remaining.join(', ')}`);
  logProbe(`ffprobe ${path.basename(outputPath)}`, normalized);
  return outputPath;
}

async function main(): Promise<void> {
  const config = loadProjectConfig();
  const introRaw = await renderIntro();
  const demo = await renderDemo();

  process.stdout.write('\nValidating both source videos with ffprobe before concatenation...\n');
  const introReady = await ensureCompatible(introRaw, 'intro.normalized.mp4');
  const demoProbe = await probeMedia(demo.videoPath);
  logProbe(`ffprobe ${path.basename(demo.videoPath)}`, demoProbe);

  const demoReady = path.join(projectRoot, 'output', 'demo.normalized.mp4');
  process.stdout.write('Burning simplified-Chinese subtitles and normalizing the demo...\n');
  const normalizedDemo = await normalizeMedia(demo.videoPath, demoReady, targetMediaSpec, demo.subtitlePath);
  const demoMismatches = compareMediaSpec(normalizedDemo, targetMediaSpec);
  if (demoMismatches.length > 0) throw new Error(`Demo normalization failed: ${demoMismatches.join(', ')}`);
  logProbe(`ffprobe ${path.basename(demoReady)}`, normalizedDemo);

  const finalPath = resolveProjectPath(config.video.finalOutputPath);
  process.stdout.write('Concatenating standardized intro and demo...\n');
  const finalInfo = await concatMedia([introReady, demoReady], finalPath);
  const finalMismatches = compareMediaSpec(finalInfo, targetMediaSpec);
  if (finalMismatches.length > 0) throw new Error(`Final media contract failed: ${finalMismatches.join(', ')}`);
  const durationDelta = Math.abs(finalInfo.durationSeconds - config.video.expectedFinalDurationSeconds);
  if (durationDelta > config.video.durationToleranceSeconds) {
    process.stderr.write(`Warning: final duration differs from target by ${durationDelta.toFixed(2)} seconds.\n`);
  }
  await reportMedia(finalPath);
}

await main();
