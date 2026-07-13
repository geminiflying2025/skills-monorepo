import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { EdgeTTS } from 'node-edge-tts';

const outputDir = fileURLToPath(new URL('../output/tts-source/', import.meta.url));

async function run(command, args) {
  await new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ['ignore', 'ignore', 'pipe'] });
    let stderr = '';
    child.stderr.on('data', (chunk) => (stderr += String(chunk)));
    child.on('error', reject);
    child.on('close', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} exited with ${code}: ${stderr}`));
    });
  });
}

function edgeRate(baseRatePercent, speed) {
  const percent = Math.max(-50, Math.min(100, Math.round(baseRatePercent + ((speed || 1) - 1) * 100)));
  return `${percent >= 0 ? '+' : ''}${percent}%`;
}

export function edgeTTSEngine({ baseRatePercent = 3, pitchPercent = -2 } = {}) {
  return {
    describe() {
      return { engine: 'edge-tts', model: 'edge-neural', baseRatePercent, pitchPercent };
    },

    async generate(text, options = {}) {
      if (!text?.trim()) throw new Error('TTS text must not be empty');
      await mkdir(outputDir, { recursive: true });
      const voice = options.voice || 'zh-CN-YunyangNeural';
      const rate = edgeRate(baseRatePercent, options.speed);
      const pitch = `${pitchPercent >= 0 ? '+' : ''}${pitchPercent}%`;
      const id = createHash('sha256').update(`${voice}\0${rate}\0${pitch}\0${text}`).digest('hex').slice(0, 20);
      const mp3Path = path.join(outputDir, `${id}.mp3`);
      const wavPath = path.join(outputDir, `${id}.wav`);

      try {
        return await readFile(wavPath);
      } catch {
        // Generate and retain both source and normalized audio for diagnosis.
      }

      const tts = new EdgeTTS({
        voice,
        lang: 'zh-CN',
        outputFormat: 'audio-24khz-96kbitrate-mono-mp3',
        rate,
        pitch,
        proxy: process.env.HTTPS_PROXY || process.env.HTTP_PROXY,
        timeout: 45_000,
      });
      await tts.ttsPromise(text, mp3Path);
      await run(process.env.FFMPEG_PATH || 'ffmpeg', [
        '-y', '-v', 'error', '-i', mp3Path,
        '-ac', '1', '-ar', '24000', '-c:a', 'pcm_f32le', wavPath,
      ]);
      return await readFile(wavPath);
    },
  };
}
