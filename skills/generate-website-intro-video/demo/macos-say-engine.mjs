import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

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

export function macOSSayEngine({ baseRate = 260 } = {}) {
  return {
    describe() {
      return { engine: 'macos-say', model: 'system-speech', baseRate };
    },

    async generate(text, options = {}) {
      if (!text?.trim()) throw new Error('TTS text must not be empty');
      await mkdir(outputDir, { recursive: true });
      const voice = options.voice || 'Tingting';
      const rate = Math.round(baseRate * (options.speed || 1));
      const id = createHash('sha256').update(`${voice}\0${rate}\0${text}`).digest('hex').slice(0, 20);
      const aiffPath = path.join(outputDir, `${id}.aiff`);
      const wavPath = path.join(outputDir, `${id}.wav`);

      await run('say', ['-v', voice, '-r', String(rate), '-o', aiffPath, text]);
      await run('ffmpeg', [
        '-y', '-v', 'error', '-i', aiffPath,
        '-ac', '1', '-ar', '24000', '-c:a', 'pcm_f32le', wavPath,
      ]);
      return await readFile(wavPath);
    },
  };
}
