import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const projectRoot = fileURLToPath(new URL('../../', import.meta.url));

export interface DemoAction {
  type: string;
  target?: string;
  value?: string | number;
  tick?: number;
  group?: string;
}

export interface DemoStep {
  id: string;
  startSeconds: number;
  endSeconds: number;
  emphasis: string;
  narration: string;
  actions: DemoAction[];
}

export interface ProjectConfig {
  site: {
    url: string;
    productName: string;
    tagline: string;
    coverImage: string;
    readyLocator: { role: string; name: string };
    cookieDismissSelectors: string[];
  };
  brand: {
    style: string;
    colors: Record<string, string>;
    fontFamily: string;
  };
  intro: {
    durationSeconds: number;
    voiceover: boolean;
    title: string;
    question: string;
    musicPath: string;
    outputPath: string;
  };
  narration: {
    language: string;
    engine: string;
    modelId: string;
    dtype: string;
    voice: string;
    speed: number;
    tone: string;
    targetCharactersPerMinute: number;
    subtitleMaxCharactersPerLine: number;
  };
  auth: { storageStatePath: string; loginUrl: string | null };
  privacy: { selectors: string[]; textPatterns: string[]; maskColor: string };
  demo: {
    name: string;
    scenario: string;
    outputPath: string;
    expectedDurationSeconds: number;
    steps: DemoStep[];
  };
  video: {
    width: number;
    height: number;
    fps: number;
    videoCodec: string;
    pixelFormat: string;
    audioCodec: string;
    audioSampleRate: number;
    audioChannels: number;
    finalOutputPath: string;
    expectedFinalDurationSeconds: number;
    durationToleranceSeconds: number;
  };
}

function validateOutputPath(value: string, label: string, errors: string[]): void {
  const normalized = value.replaceAll('\\', '/');
  if (path.isAbsolute(value) || normalized === 'output' || !normalized.startsWith('output/') || normalized.includes('../')) {
    errors.push(`${label} output path must stay inside output/`);
  }
}

export function validateProjectConfig(config: ProjectConfig): ProjectConfig {
  const errors: string[] = [];

  if (config.intro.durationSeconds < 4 || config.intro.durationSeconds > 7) {
    errors.push('intro duration must be between 4 and 7 seconds');
  }
  if (config.intro.voiceover) {
    errors.push('intro voiceover must be disabled');
  }
  validateOutputPath(config.intro.outputPath, 'intro', errors);
  validateOutputPath(config.demo.outputPath, 'demo', errors);
  validateOutputPath(config.video.finalOutputPath, 'final', errors);

  if (!config.narration.language.toLowerCase().startsWith('zh')) {
    errors.push('Chinese narration is required');
  }
  if (config.demo.steps.length === 0) {
    errors.push('at least one demo step is required');
  }
  if (config.demo.steps.some((step) => step.endSeconds <= step.startSeconds || !step.narration.trim())) {
    errors.push('every demo step needs increasing timestamps and narration');
  }
  if (config.video.width !== 1920 || config.video.height !== 1080 || config.video.fps !== 30) {
    errors.push('video must be 1920x1080 at 30 fps');
  }
  if (
    config.video.videoCodec !== 'h264' ||
    config.video.pixelFormat !== 'yuv420p' ||
    config.video.audioCodec !== 'aac' ||
    config.video.audioSampleRate !== 48000 ||
    config.video.audioChannels !== 2
  ) {
    errors.push('media codecs must be H.264/yuv420p with AAC 48kHz stereo');
  }
  if (config.video.finalOutputPath !== 'output/final.mp4') {
    errors.push('final output path must be output/final.mp4');
  }

  if (errors.length > 0) {
    throw new Error(`Invalid project.config.json:\n- ${errors.join('\n- ')}`);
  }
  return config;
}

export function loadProjectConfig(source: string | URL = new URL('../../project.config.json', import.meta.url)): ProjectConfig {
  const filePath = source instanceof URL ? fileURLToPath(source) : path.resolve(source);
  const parsed = JSON.parse(readFileSync(filePath, 'utf8')) as ProjectConfig;
  return validateProjectConfig(parsed);
}

export function resolveProjectPath(relativePath: string): string {
  const absolutePath = path.resolve(projectRoot, relativePath);
  const relativeToRoot = path.relative(projectRoot, absolutePath);
  if (relativeToRoot.startsWith('..') || path.isAbsolute(relativeToRoot)) {
    throw new Error(`Path escapes project root: ${relativePath}`);
  }
  return absolutePath;
}
