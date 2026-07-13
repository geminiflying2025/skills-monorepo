import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { spawn } from 'node:child_process';

export interface TargetMediaSpec {
  width: number;
  height: number;
  fps: number;
  videoCodec: string;
  pixelFormat: string;
  audioCodec: string;
  audioSampleRate: number;
  audioChannels: number;
}

export interface MediaInfo extends TargetMediaSpec {
  durationSeconds: number;
  sizeBytes: number;
  hasAudio: boolean;
}

export const targetMediaSpec: TargetMediaSpec = {
  width: 1920,
  height: 1080,
  fps: 30,
  videoCodec: 'h264',
  pixelFormat: 'yuv420p',
  audioCodec: 'aac',
  audioSampleRate: 48000,
  audioChannels: 2,
};

interface ProbeStream {
  codec_type?: string;
  codec_name?: string;
  width?: number;
  height?: number;
  avg_frame_rate?: string;
  r_frame_rate?: string;
  pix_fmt?: string;
  sample_rate?: string;
  channels?: number;
}

interface ProbePayload {
  streams?: ProbeStream[];
  format?: { duration?: string; size?: string };
}

type MediaBinary = 'ffmpeg' | 'ffprobe';

export function resolveMediaBinary(binary: MediaBinary, env: NodeJS.ProcessEnv = process.env): string {
  const override = binary === 'ffmpeg' ? env.FFMPEG_PATH : env.FFPROBE_PATH;
  return override?.trim() || binary;
}

export function hasFfmpegFilter(filterListing: string, filterName: string): boolean {
  return filterListing.split('\n').some((line) => line.trim().split(/\s+/)[1] === filterName);
}

function parseFrameRate(value = '0/1'): number {
  const parts = value.split('/').map(Number);
  const numerator = parts[0] ?? 0;
  const denominator = parts[1] ?? 1;
  return denominator ? numerator / denominator : 0;
}

export function parseProbeResult(payload: ProbePayload): MediaInfo {
  const video = payload.streams?.find((stream) => stream.codec_type === 'video');
  const audio = payload.streams?.find((stream) => stream.codec_type === 'audio');
  if (!video) throw new Error('ffprobe found no video stream');
  return {
    width: video.width ?? 0,
    height: video.height ?? 0,
    fps: parseFrameRate(video.avg_frame_rate || video.r_frame_rate),
    videoCodec: video.codec_name ?? 'unknown',
    pixelFormat: video.pix_fmt ?? 'unknown',
    audioCodec: audio?.codec_name ?? 'none',
    audioSampleRate: Number(audio?.sample_rate ?? 0),
    audioChannels: audio?.channels ?? 0,
    durationSeconds: Number(payload.format?.duration ?? 0),
    sizeBytes: Number(payload.format?.size ?? 0),
    hasAudio: Boolean(audio),
  };
}

export function compareMediaSpec(actual: MediaInfo, target: TargetMediaSpec): string[] {
  const mismatches: string[] = [];
  if (actual.width !== target.width || actual.height !== target.height) mismatches.push(`resolution ${actual.width}x${actual.height}`);
  if (Math.abs(actual.fps - target.fps) > 0.01) mismatches.push(`fps ${actual.fps}`);
  if (actual.videoCodec !== target.videoCodec) mismatches.push(`video codec ${actual.videoCodec}`);
  if (actual.pixelFormat !== target.pixelFormat) mismatches.push(`pixel format ${actual.pixelFormat}`);
  if (actual.audioCodec !== target.audioCodec) mismatches.push(`audio codec ${actual.audioCodec}`);
  if (actual.audioSampleRate !== target.audioSampleRate) mismatches.push(`audio sample rate ${actual.audioSampleRate}`);
  if (actual.audioChannels !== target.audioChannels) mismatches.push(`audio channels ${actual.audioChannels}`);
  return mismatches;
}

async function run(command: string, args: string[], cwd?: string): Promise<string> {
  return await new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd, stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => (stdout += String(chunk)));
    child.stderr.on('data', (chunk) => (stderr += String(chunk)));
    child.on('error', reject);
    child.on('close', (code) => {
      if (code === 0) resolve(stdout);
      else reject(new Error(`${command} failed (${code}):\n${stderr}`));
    });
  });
}

export async function probeMedia(filePath: string): Promise<MediaInfo> {
  const stdout = await run(resolveMediaBinary('ffprobe'), [
    '-v', 'error',
    '-show_streams',
    '-show_format',
    '-of', 'json',
    filePath,
  ]);
  return parseProbeResult(JSON.parse(stdout) as ProbePayload);
}

export async function normalizeMedia(
  inputPath: string,
  outputPath: string,
  target = targetMediaSpec,
  subtitlePath?: string,
): Promise<MediaInfo> {
  const source = await probeMedia(inputPath);
  await mkdir(path.dirname(outputPath), { recursive: true });
  const args = ['-y', '-i', inputPath];
  if (!source.hasAudio) args.push('-f', 'lavfi', '-i', `anullsrc=r=${target.audioSampleRate}:cl=stereo`);
  const videoFilters = [
    `scale=${target.width}:${target.height}:force_original_aspect_ratio=decrease`,
    `pad=${target.width}:${target.height}:(ow-iw)/2:(oh-ih)/2`,
    `fps=${target.fps}`,
  ];
  if (subtitlePath) {
    const ffmpegBinary = resolveMediaBinary('ffmpeg');
    const filterListing = await run(ffmpegBinary, ['-hide_banner', '-filters']);
    if (!hasFfmpegFilter(filterListing, 'subtitles')) {
      throw new Error(
        `FFmpeg at ${ffmpegBinary} lacks the subtitles filter. Install a libass-enabled build or set FFMPEG_PATH.`,
      );
    }
    const escaped = path.resolve(subtitlePath).replaceAll('\\', '\\\\').replaceAll(':', '\\:').replaceAll("'", "\\'");
    videoFilters.push(
      `subtitles='${escaped}':force_style='FontName=PingFang SC,FontSize=16,PrimaryColour=&H00FFFFFF,BackColour=&H99000000,BorderStyle=3,Outline=1,Shadow=0,Alignment=2,MarginV=34'`,
    );
  }
  args.push(
    '-map', '0:v:0',
    '-map', source.hasAudio ? '0:a:0' : '1:a:0',
    '-vf', videoFilters.join(','),
    '-c:v', 'libx264',
    '-preset', 'medium',
    '-crf', '18',
    '-pix_fmt', target.pixelFormat,
    '-r', String(target.fps),
    '-c:a', target.audioCodec,
    '-ar', String(target.audioSampleRate),
    '-ac', String(target.audioChannels),
    '-b:a', '192k',
    '-shortest',
    '-movflags', '+faststart',
    outputPath,
  );
  await run(resolveMediaBinary('ffmpeg'), args);
  return await probeMedia(outputPath);
}

function concatListPath(filePath: string): string {
  return filePath.replaceAll("'", "'\\''");
}

export async function concatMedia(inputs: string[], outputPath: string): Promise<MediaInfo> {
  if (inputs.length < 2) throw new Error('At least two videos are required for concatenation');
  await mkdir(path.dirname(outputPath), { recursive: true });
  const listPath = path.join(path.dirname(outputPath), 'concat-list.txt');
  await writeFile(listPath, `${inputs.map((item) => `file '${concatListPath(path.resolve(item))}'`).join('\n')}\n`);
  await run(resolveMediaBinary('ffmpeg'), [
    '-y',
    '-f',
    'concat',
    '-safe',
    '0',
    '-i',
    listPath,
    '-c',
    'copy',
    '-movflags',
    '+faststart',
    outputPath,
  ]);
  return await probeMedia(outputPath);
}
