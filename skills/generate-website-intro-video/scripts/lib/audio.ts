import { mkdir } from 'node:fs/promises';
import path from 'node:path';

import { runCommand } from './command.js';

export async function generateIntroMusic(outputPath: string, durationSeconds: number): Promise<void> {
  await mkdir(path.dirname(outputPath), { recursive: true });
  const expression = '0.05*sin(2*PI*110*t)+0.025*sin(2*PI*165*t)+0.018*sin(2*PI*220*t)';
  await runCommand('ffmpeg', [
    '-y', '-f', 'lavfi', '-i', `aevalsrc=${expression}:s=48000:d=${durationSeconds}`,
    '-af', `afade=t=in:st=0:d=0.8,afade=t=out:st=${Math.max(0, durationSeconds - 1.2)}:d=1.2,volume=0.25`,
    '-ar', '48000', '-ac', '2', outputPath,
  ], { quiet: true });
}

export async function generateDemoMusic(outputPath: string, durationSeconds = 240): Promise<void> {
  await mkdir(path.dirname(outputPath), { recursive: true });
  const bed = '0.018*sin(2*PI*55*t)+0.012*sin(2*PI*82.5*t)+0.008*sin(2*PI*165*t)';
  const pulse = 'if(gte(t\\,130)\\,0.012*sin(2*PI*110*t)*(0.5+0.5*sin(2*PI*2*t))\\,0)';
  await runCommand('ffmpeg', [
    '-y', '-f', 'lavfi', '-i', `aevalsrc=${bed}+${pulse}:s=48000:d=${durationSeconds}`,
    '-af', `afade=t=in:st=0:d=2,afade=t=out:st=${durationSeconds - 3}:d=3,lowpass=f=1800`,
    '-ar', '48000', '-ac', '2', outputPath,
  ], { quiet: true });
}
