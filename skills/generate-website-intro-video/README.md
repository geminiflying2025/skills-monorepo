# 自动生成网站介绍视频

这是一个可直接运行的 Node.js + TypeScript 技能工程。它使用 Videowright 生成品牌片头，使用 Argo + Playwright 录制真实网站操作，再通过 FFmpeg 统一规格、烧录中文字幕并拼接，最终输出 `output/final.mp4`。

当前最小可运行示例是 MarketSimulate，叙事主线为“流动性崩塌如何逐步形成”。中文旁白默认使用 `zh-CN-YunyangNeural` Edge Neural 声线，免费、无需 Gemini 或其他 API Key；生成旁白时需要联网。

## 输出规格

- 视频：1920×1080、30fps、H.264、yuv420p
- 音频：AAC、48kHz、双声道
- 片头：4–7 秒，默认无旁白
- 字幕：简体中文、底部居中、每屏最多两行、每行最多 22 个字符
- 最终文件：`output/final.mp4`
- 中间文件：全部保留在 `output/`

## 环境要求

- Node.js 20 或更高版本
- npm
- FFmpeg 与 ffprobe
- FFmpeg 必须包含 `libass`，用于 `subtitles` 滤镜
- 可访问 Microsoft Edge Read Aloud 服务的网络，用于默认免费中文 TTS

检查字幕能力：

```bash
ffmpeg -hide_banner -filters | grep subtitles
```

macOS 的 Homebrew 精简版 FFmpeg 可能不带 `libass`。可安装完整版，并在 `.env` 中指定路径：

```bash
brew install ffmpeg-full
cp .env.example .env
```

```dotenv
FFMPEG_PATH=/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg
FFPROBE_PATH=/opt/homebrew/opt/ffmpeg-full/bin/ffprobe
```

## 安装

```bash
npm install
npx playwright install chromium
```

项目明确使用 Node.js Playwright，因此浏览器也通过同一 Node 项目安装，不与 Python Playwright 运行时混用。

## 配置

所有业务输入统一放在 `project.config.json`：

| 区域 | 内容 |
| --- | --- |
| `site` | 网站地址、产品名称、宣传语、封面或 Logo、页面就绪定位器、Cookie 关闭选择器 |
| `brand` | 品牌风格、颜色、字体 |
| `intro` | 片头时长、标题、问题、音乐与输出路径 |
| `narration` | 语言、免费 TTS 引擎、声线、语速、字幕行长 |
| `auth` | 登录页与本地 storage state 路径 |
| `privacy` | 敏感字段选择器、文本规则、遮挡颜色 |
| `demo.steps` | 分镜、讲解、强调文字和真实页面操作 |
| `video` | 最终视频和音频规格、输出路径、时长容差 |

真实密钥和登录凭据只能写入 `.env`。仓库仅保留 `.env.example` 空占位，`.env`、Cookie 和 storage state 均被 Git 忽略。

## 常用命令

完整生成：

```bash
npm run video
```

单独预览或重做：

```bash
npm run intro:dev
npm run intro:render
npm run demo:render
```

`npm run intro:dev` 启动 Videowright 开发预览；`npm run demo:render` 只重新执行中文旁白、Playwright 录制和 Argo 导出。

保存登录状态：

```bash
npm run auth:save
```

当 `auth.loginUrl` 不为空时，脚本会打开浏览器等待手动登录；按 Enter 后将状态保存到 `demo/.auth/storage-state.json`。登录、Cookie 关闭、场景选择、页面初始化和隐私遮挡必须在正式录制开始前完成。

验证：

```bash
npm test
npm run typecheck
npm run media:validate -- output/intro.raw.mp4 output/demo.normalized.mp4 output/final.mp4
npm run report
```

## 流水线产物

一次完整运行会保留：

- `output/intro.raw.mp4`：Videowright 片头
- `output/demo.raw.mp4`：Argo 原始网站演示
- `output/demo.zh-CN.srt`：重排后的简体中文字幕
- `output/intro.normalized.mp4`：仅在片头规格不一致时生成
- `output/demo.normalized.mp4`：烧录字幕并统一规格的演示
- `output/argo/`：Argo 导出和元数据
- `output/tts-source/`：本地 TTS 音频中间文件
- `output/final.mp4`：最终成片

拼接前会分别使用 ffprobe 检查分辨率、帧率、编码、像素格式、音频编码、采样率和声道数；任何不一致都会先重编码，验证通过后才执行拼接。

## 隐私保护

录制前注入的遮挡脚本默认覆盖密码、邮箱、电话、支付自动填充字段、Token、API Key、银行卡样式文本，以及 `data-private`、`data-sensitive` 和配置中的自定义选择器。`MutationObserver` 会继续处理运行时新增内容。

遮挡发生在浏览器录制前，不依赖后期模糊。对新网站录制前仍应人工检查一帧，确认网站特有的敏感区域已加入 `privacy.selectors`。

## MarketSimulate 示例边界

- 不点击公开站点的“重新推演”。
- 不把 Tick 描述为自然日，也不宣称使用实时行情。
- 情绪百分比是主导情绪强度，不是人数占比或概率。
- 曲线必须随 Tick 逐步生长。
- 完整结果只在 T+089 展示，关键 Tick 为 T+053、T+071、T+089。
- 页面实际数字与讲稿不一致时，以可见页面为准。

## 故障排查

- `lacks the subtitles filter`：安装带 `libass` 的 FFmpeg，或在 `.env` 设置 `FFMPEG_PATH`。
- Playwright 缺少浏览器：在本项目目录运行 `npx playwright install chromium`。
- 登录失效：重新运行 `npm run auth:save`，不要提交生成的 storage state。
- 页面定位器失效：根据失败截图更新 `demo/` 脚本，禁止跳过失败步骤生成误导视频。
- Edge TTS 失败：检查网络或代理后重试。它无需 Key，但在线服务可能限流或变更；离线时可把 `narration.engine` 改为 `macos-say`，并选择本机已有声线。
