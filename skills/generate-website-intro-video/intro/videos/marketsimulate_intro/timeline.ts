import '../../styles/marketsimulate-documentary/tokens.css';
import type { Timeline } from 'videowright';

import defaultAudioTrack from './audio/tracks/v1/track.js';

const timeline: Timeline = {
  meta: {
    title: 'MarketSimulate · 市场危机如何逐步形成',
    resolution: [1920, 1080],
    fps: 30,
    aspectRatio: '16:9',
  },
  segments: [{ id: 'brand-opening' }],
  default_audio_track: defaultAudioTrack,
};

export default timeline;
