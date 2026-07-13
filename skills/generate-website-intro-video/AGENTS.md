# Website Intro Video Project Rules

## Scope

This skill is both the Codex workflow and the runnable MarketSimulate example. Keep `project.config.json` as the single source of truth for site, brand, narration, privacy, demo steps, and delivery settings.

<!-- videowright:start -->
## Videowright

- The Videowright consumer project lives in `intro/`.
- Use `defineSegment`; every segment must declare a valid `advances` array.
- Render at 1920×1080 and 30 fps. The branded intro is 4–7 seconds and has no voiceover.
- Keep `intro/videos/marketsimulate_intro/PLAN.md` current and append meaningful changes to its log.
<!-- videowright:end -->

## Argo and Playwright

- The Argo consumer project lives in `demo/` and records the public site with Chromium in `jpeg-stitch` mode.
- Finish login, cookie dismissal, deterministic scenario selection, page initialization, and privacy-mask installation before `narration.startRecording(page)`.
- Reuse `demo/.auth/storage-state.json` when it exists. Never commit it.
- Never click “重新推演”. Do not claim real-time quotes, natural trading days, or that emotion percentages are population shares/probabilities.
- Show complete conclusions only at T+089. Use T+053, T+071, and T+089 as the key ticks.

## Media contract

- Deliver H.264/yuv420p at 1920×1080/30 fps with AAC 48 kHz stereo.
- Keep all generated intermediates in `output/`.
- Run ffprobe on both source videos before concatenation. Normalize either input that does not match the contract.
- Final output is `output/final.mp4`; print its absolute path, duration, resolution, and file size.

## Security

- Read secrets only from `.env`. Commit only `.env.example` placeholders.
- Never log credentials, storage state, cookies, tokens, or sensitive page values.
- Preserve automatic masking for password, email, telephone, payment, token, and explicitly marked private content.

## Verification

- Run `npm test`, `npm run typecheck`, and the relevant render command after code changes.
- Before committing, inspect `git status`, the diff, and staged files for secrets and unrelated changes.
