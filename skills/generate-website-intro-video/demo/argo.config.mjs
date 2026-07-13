import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import { defineConfig } from '@argo-video/cli';

import { edgeTTSEngine } from './edge-tts-engine.mjs';
import { macOSSayEngine } from './macos-say-engine.mjs';

const projectConfig = JSON.parse(
  readFileSync(fileURLToPath(new URL('../project.config.json', import.meta.url)), 'utf8'),
);
const ttsEngine = projectConfig.narration.engine === 'edge-tts'
  ? edgeTTSEngine({ baseRatePercent: 3, pitchPercent: -2 })
  : macOSSayEngine({ baseRate: 197 });

export default defineConfig({
  baseURL: projectConfig.site.url,
  demosDir: 'demos',
  outputDir: '../output/argo',
  tts: {
    defaultVoice: projectConfig.narration.voice,
    defaultSpeed: projectConfig.narration.speed,
    engine: ttsEngine,
  },
  video: {
    width: projectConfig.video.width,
    height: projectConfig.video.height,
    fps: projectConfig.video.fps,
    browser: 'chromium',
    captureMode: 'jpeg-stitch',
    jpegQuality: 94,
    deviceScaleFactor: 1,
    sceneThumbnails: true,
    showActions: false,
    contextOptions: { locale: 'zh-CN', colorScheme: 'light' },
    retries: 1,
  },
  export: {
    preset: 'slow',
    crf: 16,
    encoder: 'cpu',
    transition: { type: 'dissolve', durationMs: 250 },
    speedRamp: { gapSpeed: 1.5, minGapMs: 700 },
    sharpen: { strength: 0.35 },
    audio: {
      loudnorm: true,
      music: '../output/demo-music.wav',
      musicVolume: 0.08,
    },
  },
  overlays: {
    autoBackground: true,
    defaultPlacement: 'top-right',
  },
});
