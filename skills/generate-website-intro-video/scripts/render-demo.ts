import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { generateDemoMusic } from './lib/audio.js';
import { runCommand } from './lib/command.js';
import { loadProjectConfig, projectRoot, resolveProjectPath } from './lib/config.js';
import { reflowSrt } from './lib/subtitles.js';

export interface DemoRenderResult {
  videoPath: string;
  subtitlePath: string;
}

export async function renderDemo(): Promise<DemoRenderResult> {
  const config = loadProjectConfig();
  const demoRoot = path.join(projectRoot, 'demo');
  const argoOutput = path.join(projectRoot, 'output', 'argo');
  const musicPath = path.join(projectRoot, 'output', 'demo-music.wav');
  const sourceVideo = path.join(argoOutput, `${config.demo.name}.mp4`);
  const sourceSrt = path.join(argoOutput, `${config.demo.name}.srt`);
  const videoPath = resolveProjectPath(config.demo.outputPath);
  const subtitlePath = path.join(projectRoot, 'output', 'demo.zh-CN.srt');

  await mkdir(argoOutput, { recursive: true });
  process.stdout.write(`Generating low-presence demo music: ${musicPath}\n`);
  await generateDemoMusic(musicPath);
  process.stdout.write('Running Argo TTS, Playwright recording, and export...\n');
  await runCommand('argo', ['pipeline', config.demo.name], {
    cwd: demoRoot,
    env: { ARGO_USE_GPU: '0', NODE_USE_ENV_PROXY: '1' },
  });

  await copyFile(sourceVideo, videoPath);
  const rawSrt = await readFile(sourceSrt, 'utf8');
  await writeFile(subtitlePath, reflowSrt(rawSrt, config.narration.subtitleMaxCharactersPerLine));
  process.stdout.write(`Argo video: ${videoPath}\nSubtitles: ${subtitlePath}\n`);
  return { videoPath, subtitlePath };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await renderDemo();
}
