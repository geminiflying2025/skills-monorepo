import type { AudioTrack } from 'videowright';

const track: AudioTrack = {
  audio_file: '../../../output/intro-music.wav',
  length_s: 6,
  timing: { perSegment: { 'brand-opening': [6] } },
  created_at: '2026-07-13T00:00:00Z',
  notes: 'Locally synthesized low-presence ambient bed; no voiceover.',
};

export default track;
