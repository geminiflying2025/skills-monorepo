---
name: generate-website-intro-video
description: Use when a user asks Codex to create, record, render, or regenerate a branded website introduction or product demo video with real browser actions, narration, captions, privacy masking, and MP4 delivery.
---

# Generate Website Intro Video

## Overview

Build a real-site introduction video with a fixed pipeline: Videowright intro, Argo and Playwright walkthrough, FFmpeg normalization and concatenation, then ffprobe verification. Keep business inputs in `project.config.json` and retain every intermediate in `output/`.

## Workflow

1. Read `AGENTS.md`, `README.md`, and `project.config.json` before editing or rendering.
2. Put the site URL, product copy, cover or logo, brand style, narration language, demo steps, privacy selectors, and delivery spec only in `project.config.json`.
3. Read secrets from `.env`; never print or commit `.env`, storage state, cookies, or credentials.
4. Adapt the Videowright timeline in `intro/` and the Argo walkthrough in `demo/` to the target site. Use real UI recording for complex interfaces.
5. Finish login, cookie dismissal, deterministic page setup, and privacy-mask injection before calling `narration.startRecording`.
6. Save reusable login state with `npm run auth:save`. Keep `demo/.auth/storage-state.json` local.
7. Render the intro with `npm run intro:render` and the walkthrough with `npm run demo:render`, or run the full pipeline with `npm run video`.
8. Probe both inputs before concatenation. Normalize any mismatch to 1920x1080, 30fps, H.264, yuv420p, AAC 48kHz stereo. Require a libass-enabled FFmpeg build when burning SRT subtitles.
9. Inspect key frames, subtitle placement, narration audibility, mouse cues, sensitive-data masks, and the final outro. Run `npm run report` and deliver `output/final.mp4` only after validation passes.

## Commands

| Command | Purpose |
| --- | --- |
| `npm run video` | Render, normalize, concatenate, verify, and report |
| `npm run intro:dev` | Open the Videowright intro preview |
| `npm run intro:render` | Render only `output/intro.raw.mp4` |
| `npm run demo:render` | Re-record only the Argo walkthrough |
| `npm run auth:save` | Save local Playwright storage state |
| `npm test` | Validate configuration, privacy, subtitles, media, and story contracts |
| `npm run typecheck` | Type-check the TypeScript project |
| `npm run report` | Print final path, duration, resolution, and size |

## Guardrails

- Keep the branded intro between 4 and 7 seconds and narration-free by default.
- Show the cursor only for real interaction; prefer hard cuts, short dissolves, and native scrolling.
- Mask password, email, telephone, payment, token, and configured sensitive content before recording.
- Never record login, cookie dismissal, data seeding, or other preparation.
- Re-check on-screen facts against the live page. Do not preserve scripted numbers when the visible result differs.
- Keep `output/` intermediates for diagnosis and commit only `output/.gitkeep`.
