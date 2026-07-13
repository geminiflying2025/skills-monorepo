import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { generateIntroMusic } from './lib/audio.js';
import { runCommand } from './lib/command.js';
import { loadProjectConfig, projectRoot, resolveProjectPath } from './lib/config.js';

export async function renderIntro(): Promise<string> {
  const config = loadProjectConfig();
  const introRoot = path.join(projectRoot, 'intro');
  const musicPath = resolveProjectPath(config.intro.musicPath);
  const outputPath = resolveProjectPath(config.intro.outputPath);

  process.stdout.write(`Generating intro music: ${musicPath}\n`);
  await generateIntroMusic(musicPath, config.intro.durationSeconds);
  process.stdout.write('Rendering Videowright intro...\n');
  await runCommand('videowright', [
    'render',
    'videos/marketsimulate_intro/timeline.ts',
    '--width', String(config.video.width),
    '--height', String(config.video.height),
    '--fps', String(config.video.fps),
    '--output', path.relative(introRoot, outputPath),
    '--verbose',
  ], { cwd: introRoot });
  return outputPath;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await renderIntro();
}
