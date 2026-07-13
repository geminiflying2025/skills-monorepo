import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { loadProjectConfig, resolveProjectPath, validateProjectConfig } from '../scripts/lib/config.ts';

const configPath = new URL('../project.config.json', import.meta.url);

describe('project config', () => {
  it('loads the fixed delivery specification', () => {
    const config = loadProjectConfig(configPath);

    assert.equal(config.site.url, 'https://marketsimulate-ecosystem.chenchen-ai.chatgpt.site/');
    assert.equal(config.video.width, 1920);
    assert.equal(config.video.height, 1080);
    assert.equal(config.video.fps, 30);
    assert.equal(config.video.videoCodec, 'h264');
    assert.equal(config.video.pixelFormat, 'yuv420p');
    assert.equal(config.video.audioCodec, 'aac');
    assert.equal(config.video.audioSampleRate, 48000);
    assert.equal(config.video.audioChannels, 2);
    assert.equal(config.video.finalOutputPath, 'output/final.mp4');
  });

  it('keeps the intro silent and between four and seven seconds', () => {
    const config = loadProjectConfig(configPath);

    assert.equal(config.intro.voiceover, false);
    assert.ok(config.intro.durationSeconds >= 4);
    assert.ok(config.intro.durationSeconds <= 7);
    assert.match(resolveProjectPath(config.site.coverImage), /assets\/og\.png$/);
  });

  it('rejects unsafe output paths and invalid intro lengths', () => {
    const config = structuredClone(loadProjectConfig(configPath));
    config.intro.durationSeconds = 8;
    config.video.finalOutputPath = '../final.mp4';

    assert.throws(() => validateProjectConfig(config), /intro duration|output path/i);
  });

  it('requires Chinese narration and at least one demo step', () => {
    const config = structuredClone(loadProjectConfig(configPath));
    config.narration.language = 'en-US';
    config.demo.steps = [];

    assert.throws(() => validateProjectConfig(config), /Chinese narration|demo step/i);
  });

  it('uses a no-key neural Chinese voice and readable two-line subtitles', () => {
    const config = loadProjectConfig(configPath);

    assert.equal(config.narration.engine, 'edge-tts');
    assert.match(config.narration.voice, /^zh-CN-.*Neural$/);
    assert.equal(config.narration.subtitleMaxCharactersPerLine, 22);
  });
});
