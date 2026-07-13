# Website Intro Video Skill Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use test-driven-development for each implementation task and verification-before-completion before reporting success.

**Goal:** Build and run a self-contained Codex skill that creates a branded Videowright intro, a narrated Argo/Playwright MarketSimulate walkthrough, and a standards-compliant final MP4.

**Architecture:** Keep business inputs in `project.config.json`, implement deterministic TypeScript helpers for config/media/subtitles/privacy, and let small CLI entry points orchestrate Videowright, Argo, ffprobe, and FFmpeg. Record the real website only after setup and privacy masking, normalize each clip independently, then concatenate and verify the final artifact.

**Tech Stack:** Node.js 20+, TypeScript, Vitest, Videowright, `@argo-video/cli`, Playwright, Kokoro ONNX Chinese TTS, FFmpeg/ffprobe.

---

### Task 1: Initialize the skill package

**Files:**

- Create: `skills/generate-website-intro-video/SKILL.md`
- Create: `skills/generate-website-intro-video/agents/openai.yaml`
- Create: `skills/generate-website-intro-video/package.json`
- Create: `skills/generate-website-intro-video/tsconfig.json`
- Create: `skills/generate-website-intro-video/.gitignore`
- Create: `skills/generate-website-intro-video/.env.example`
- Create directories: `intro/`, `demo/`, `assets/`, `scripts/`, `tests/`, `output/`

**Step 1: Initialize with the official helper**

Run:

```bash
python3 /Users/macmini/.codex/skills/.system/skill-creator/scripts/init_skill.py \
  generate-website-intro-video \
  --path skills \
  --resources scripts,assets \
  --interface display_name="生成网站介绍视频" \
  --interface short_description="生成品牌片头、中文旁白网站演示和最终 MP4" \
  --interface default_prompt="使用 $generate-website-intro-video 为目标网站生成品牌化中文介绍视频。"
```

Expected: skill directory and valid UI metadata exist.

**Step 2: Add package metadata**

Pin dependencies and define:

```json
{
  "scripts": {
    "test": "vitest run",
    "typecheck": "tsc --noEmit",
    "intro:dev": "videowright dev",
    "intro:render": "tsx scripts/render-intro.ts",
    "demo:render": "tsx scripts/render-demo.ts",
    "auth:save": "tsx demo/save-storage-state.ts",
    "video": "tsx scripts/video.ts"
  }
}
```

**Step 3: Install dependencies**

Run: `npm install`

Expected: `package-lock.json` is created; no secrets are written.

**Step 4: Commit**

```bash
git add skills/generate-website-intro-video
git commit -m "chore: initialize website intro video skill"
```

### Task 2: Define and validate the project configuration

**Files:**

- Create: `skills/generate-website-intro-video/project.config.json`
- Test: `skills/generate-website-intro-video/tests/config.test.ts`
- Create: `skills/generate-website-intro-video/scripts/lib/config.ts`

**Step 1: Write failing tests**

Test the following public API:

```ts
const config = loadProjectConfig(path);
expect(config.video).toEqual({
  width: 1920,
  height: 1080,
  fps: 30,
  videoCodec: 'h264',
  pixelFormat: 'yuv420p',
  audioCodec: 'aac',
  audioSampleRate: 48000,
  audioChannels: 2,
});
expect(config.intro.durationSeconds).toBeGreaterThanOrEqual(4);
expect(config.intro.durationSeconds).toBeLessThanOrEqual(7);
```

Also reject missing site URL, unsafe output paths, empty demo steps, and a non-Chinese narration language for the MarketSimulate example.

**Step 2: Verify RED**

Run: `npm test -- tests/config.test.ts`

Expected: FAIL because `loadProjectConfig` does not exist.

**Step 3: Implement minimally**

Export typed `ProjectConfig`, `loadProjectConfig`, `resolveProjectPath`, and `validateProjectConfig`. Use Node built-ins only.

**Step 4: Verify GREEN**

Run: `npm test -- tests/config.test.ts`

Expected: PASS.

### Task 3: Add subtitle formatting and privacy masking

**Files:**

- Test: `skills/generate-website-intro-video/tests/subtitles.test.ts`
- Test: `skills/generate-website-intro-video/tests/privacy.test.ts`
- Create: `skills/generate-website-intro-video/scripts/lib/subtitles.ts`
- Create: `skills/generate-website-intro-video/demo/privacy.ts`

**Step 1: Write failing subtitle tests**

```ts
expect(wrapChineseSubtitle('表情后的百分比代表主导情绪强度', 18))
  .toEqual(['表情后的百分比代表', '主导情绪强度']);
```

Verify every emitted line has at most 18 Han characters and SRT timing remains unchanged.

**Step 2: Write failing privacy tests**

Verify default selectors include password/email/tel/payment/autocomplete fields and that `buildPrivacyInitScript` includes configured selectors, email/token/card patterns, and a `MutationObserver`.

**Step 3: Verify RED**

Run: `npm test -- tests/subtitles.test.ts tests/privacy.test.ts`

Expected: FAIL because helpers do not exist.

**Step 4: Implement and verify GREEN**

Run the same command; expected PASS.

### Task 4: Implement ffprobe validation, normalization, concatenation, and reporting

**Files:**

- Test: `skills/generate-website-intro-video/tests/media.test.ts`
- Create: `skills/generate-website-intro-video/scripts/lib/process.ts`
- Create: `skills/generate-website-intro-video/scripts/lib/media.ts`
- Create: `skills/generate-website-intro-video/scripts/verify-media.ts`
- Create: `skills/generate-website-intro-video/scripts/normalize-media.ts`
- Create: `skills/generate-website-intro-video/scripts/concat-media.ts`
- Create: `skills/generate-website-intro-video/scripts/report-media.ts`

**Step 1: Write failing tests**

Parse representative ffprobe JSON and assert:

```ts
expect(compareMediaSpec(info, TARGET_MEDIA_SPEC)).toEqual([]);
expect(needsNormalization(info, TARGET_MEDIA_SPEC)).toBe(false);
```

Test mismatched resolution, fps, codec, pixel format, missing audio, sample rate, and channel count.

**Step 2: Verify RED**

Run: `npm test -- tests/media.test.ts`

Expected: FAIL because media helpers do not exist.

**Step 3: Implement minimally**

- Probe with `ffprobe -v error -show_streams -show_format -of json`.
- Normalize with scale+pad, `fps=30`, `libx264`, `yuv420p`, AAC 48kHz stereo.
- Add anullsrc when audio is absent.
- Concatenate only normalized inputs.
- Probe final output and throw on any mismatch.

**Step 4: Verify GREEN**

Run: `npm test -- tests/media.test.ts`

Expected: PASS.

### Task 5: Build the Videowright intro

**Files:**

- Create: `skills/generate-website-intro-video/intro/videos/marketsimulate-intro/timeline.ts`
- Create: `skills/generate-website-intro-video/intro/videos/marketsimulate-intro/segments/brand-opening.ts`
- Create: `skills/generate-website-intro-video/intro/videos/marketsimulate-intro/style.css`
- Create: `skills/generate-website-intro-video/scripts/render-intro.ts`
- Create: `skills/generate-website-intro-video/scripts/create-placeholder-music.ts`
- Copy: `skills/generate-website-intro-video/assets/og.png`

**Step 1: Add a failing contract test**

Extend `tests/config.test.ts` to assert the intro duration is 6 seconds, has no narration, and resolves the real `assets/og.png`.

**Step 2: Verify RED, then implement**

Use Videowright web components to render a slow push-in over the source cover, animate the product name and question, and mix a low-volume local ambient track.

`render-intro.ts` must call the Videowright CLI and copy the result to `output/intro.raw.mp4` without deleting intermediate render files.

**Step 3: Verify**

Run: `npm run intro:render`

Expected: `output/intro.raw.mp4` exists and has duration between 4 and 7 seconds.

### Task 6: Build the Argo MarketSimulate demo

**Files:**

- Create: `skills/generate-website-intro-video/argo.config.mjs`
- Create: `skills/generate-website-intro-video/playwright.config.ts`
- Create: `skills/generate-website-intro-video/demo/marketsimulate.demo.ts`
- Create: `skills/generate-website-intro-video/demo/marketsimulate.scenes.json`
- Create: `skills/generate-website-intro-video/demo/page-setup.ts`
- Create: `skills/generate-website-intro-video/demo/save-storage-state.ts`
- Create: `skills/generate-website-intro-video/scripts/render-demo.ts`
- Test: `skills/generate-website-intro-video/tests/marketsimulate-script.test.ts`

**Step 1: Write failing contract tests**

Assert:

- every confirmed narration paragraph appears once;
- actions include T+053, T+071, and T+089;
- no action clicks “重新推演”;
- full-result narration is restricted to the final T+089 scene;
- no text claims real-time data, natural days, probability, or participant percentage for emotions.

**Step 2: Verify RED**

Run: `npm test -- tests/marketsimulate-script.test.ts`

Expected: FAIL because the manifest and demo do not exist.

**Step 3: Implement page preparation**

Load storage state, navigate, dismiss configured banners, select “流动性崩塌”, reset to T+000 with the public reset control, inject privacy masking, and only then start recording.

**Step 4: Implement the real walkthrough**

Use stable labels and roles observed on the public site. Use Argo `cursorHighlight`, `focusRing`, `spotlight`, captions, and narration marks. Manipulate the range input to reach the confirmed ticks. Let the chart grow during real playback from T+053 to around T+071.

**Step 5: Configure Chinese TTS**

Use:

```ts
engines.kokoro({
  modelId: 'onnx-community/Kokoro-82M-v1.1-zh-ONNX',
  dtype: 'q8',
})
```

Use a Chinese neutral voice and speed from `project.config.json`.

**Step 6: Verify**

Run:

```bash
npm test -- tests/marketsimulate-script.test.ts
npm run demo:render
```

Expected: contract tests pass and `output/demo.raw.mp4`, SRT, VTT, and Argo intermediates exist.

### Task 7: Orchestrate the end-to-end command and document usage

**Files:**

- Create: `skills/generate-website-intro-video/scripts/video.ts`
- Create: `skills/generate-website-intro-video/README.md`
- Create: `skills/generate-website-intro-video/AGENTS.md`
- Update: `skills/generate-website-intro-video/SKILL.md`

**Step 1: Add a failing orchestration test**

Test command ordering with an injected runner: preflight → intro → demo → probe → normalize → concat → final probe → report.

**Step 2: Verify RED, implement, and verify GREEN**

Run: `npm test`.

Expected: all tests pass.

**Step 3: Document exact commands**

Document installation, browser/model downloads, `npm run auth:save`, `npm run intro:dev`, `npm run demo:render`, `npm run video`, configuration fields, outputs, privacy behavior, and troubleshooting. Never place real credentials in examples.

### Task 8: Validate and render the final artifact

**Files:**

- Generated: `skills/generate-website-intro-video/output/*`

**Step 1: Static verification**

Run:

```bash
npm test
npm run typecheck
python3 /Users/macmini/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/generate-website-intro-video
```

Expected: all commands exit 0.

**Step 2: Runtime preflight**

Run: `npx argo doctor`

Expected: FFmpeg, ffprobe, browser, config, and TTS setup are usable.

**Step 3: Render**

Run: `npm run video`

Expected: `output/final.mp4` and all intermediates remain in `output/`.

**Step 4: Inspect final metadata**

Run: `npm run report -- output/final.mp4`

Expected: 1920×1080, 30fps, H.264, yuv420p, AAC, 48kHz, stereo, approximately 185 seconds.

### Task 9: Final review, commit, and push

**Files:** All task-related files only.

**Step 1: Review status and secrets**

Run:

```bash
git status --short
git diff --check
git diff --cached
```

Confirm no `.env`, storage state, cookies, tokens, model cache, generated videos, or unrelated files are staged.

**Step 2: Commit**

```bash
git add skills/generate-website-intro-video docs/plans/2026-07-13-generate-website-intro-video.md
git commit -m "feat: add website intro video generator skill"
```

**Step 3: Push**

Run: `git push -u origin codex/generate-website-intro-video`

Expected: remote branch is updated successfully.
