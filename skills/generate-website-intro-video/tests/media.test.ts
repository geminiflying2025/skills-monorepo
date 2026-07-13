import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  compareMediaSpec,
  hasFfmpegFilter,
  parseProbeResult,
  resolveMediaBinary,
  targetMediaSpec,
} from '../scripts/lib/media.ts';

const matchingProbe = {
  streams: [
    { codec_type: 'video', codec_name: 'h264', width: 1920, height: 1080, avg_frame_rate: '30/1', pix_fmt: 'yuv420p' },
    { codec_type: 'audio', codec_name: 'aac', sample_rate: '48000', channels: 2 },
  ],
  format: { duration: '185.000000', size: '10485760' },
};

describe('media validation', () => {
  it('accepts the exact delivery contract', () => {
    const actual = parseProbeResult(matchingProbe);
    assert.deepEqual(compareMediaSpec(actual, targetMediaSpec), []);
    assert.equal(actual.durationSeconds, 185);
  });

  it('reports every incompatible stream property before concatenation', () => {
    const invalid = structuredClone(matchingProbe);
    assert.ok(invalid.streams[0]);
    assert.ok(invalid.streams[1]);
    invalid.streams[0]!.avg_frame_rate = '60/1';
    invalid.streams[1]!.sample_rate = '44100';
    invalid.streams[1]!.channels = 1;

    const mismatches = compareMediaSpec(parseProbeResult(invalid), targetMediaSpec);
    assert.ok(mismatches.some((item) => item.includes('fps')));
    assert.ok(mismatches.some((item) => item.includes('sample rate')));
    assert.ok(mismatches.some((item) => item.includes('channels')));
  });

  it('uses explicit FFmpeg binaries when the environment provides them', () => {
    const env = {
      FFMPEG_PATH: '/opt/tools/ffmpeg-full',
      FFPROBE_PATH: '/opt/tools/ffprobe-full',
    };

    assert.equal(resolveMediaBinary('ffmpeg', env), env.FFMPEG_PATH);
    assert.equal(resolveMediaBinary('ffprobe', env), env.FFPROBE_PATH);
    assert.equal(resolveMediaBinary('ffmpeg', {}), 'ffmpeg');
  });

  it('detects whether an FFmpeg filter listing supports hard subtitles', () => {
    const fullListing = ' TS overlay VV->V Overlay a video source\n .. subtitles V->V Render text subtitles';
    const minimalListing = ' TS overlay VV->V Overlay a video source';

    assert.equal(hasFfmpegFilter(fullListing, 'subtitles'), true);
    assert.equal(hasFfmpegFilter(minimalListing, 'subtitles'), false);
  });
});
