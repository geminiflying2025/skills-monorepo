import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { loadProjectConfig, resolveProjectPath } from './lib/config.js';
import { probeMedia } from './lib/media.js';

export function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let size = value;
  let unit = -1;
  do {
    size /= 1024;
    unit += 1;
  } while (size >= 1024 && unit < units.length - 1);
  return `${size.toFixed(2)} ${units[unit]}`;
}

export async function reportMedia(filePath: string): Promise<void> {
  const info = await probeMedia(filePath);
  process.stdout.write([
    `视频路径: ${path.resolve(filePath)}`,
    `视频时长: ${info.durationSeconds.toFixed(2)} 秒`,
    `视频分辨率: ${info.width}×${info.height}`,
    `视频大小: ${formatBytes(info.sizeBytes)}`,
    '',
  ].join('\n'));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const config = loadProjectConfig();
  await reportMedia(resolveProjectPath(config.video.finalOutputPath));
}
