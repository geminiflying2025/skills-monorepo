# 自动生成网站介绍视频技能设计

## 目标

在 `skills/generate-website-intro-video/` 创建一个“技能即工程”的 Node.js + TypeScript 项目。项目以 Videowright 生成品牌化片头，以 Argo + Playwright 录制真实网站演示，以 FFmpeg 统一规格、校验并拼接，最终输出 `output/final.mp4`。

首个实际案例固定使用 MarketSimulate：

- 网站：`https://marketsimulate-ecosystem.chenchen-ai.chatgpt.site/`
- 主线：“流动性崩塌如何逐步形成”
- 时长目标：约 3 分 05 秒
- 片头：6 秒，无旁白，使用指定 `og.png`、标题动画和低存在感科技氛围音乐
- 演示：真实网页录屏、中文旁白、简体中文字幕、鼠标提示和功能高亮

## 项目形态

技能目录本身就是可运行工程，不额外生成第二套项目：

```text
skills/generate-website-intro-video/
├── SKILL.md
├── AGENTS.md
├── README.md
├── package.json
├── project.config.json
├── .env.example
├── .gitignore
├── agents/openai.yaml
├── intro/
├── demo/
├── assets/
├── scripts/
├── tests/
└── output/
```

`output/` 只提交 `.gitkeep`，运行时保留全部中间视频、音频、字幕、探测报告和最终成片。

## 配置模型

`project.config.json` 是唯一业务配置入口，包含：

- 网站地址、产品名称、宣传语、Logo/封面路径
- 品牌色、字体、动画风格、片头时长和音乐路径
- Argo 中文 TTS 模型、声线、语速和语言
- 演示步骤、每段旁白、强调文字、目标 Tick 与页面操作
- 登录 storage state 路径、准备动作、Cookie 关闭选择器
- 敏感字段选择器、敏感文本规则和遮挡样式
- 最终视频、音频和输出路径规格

脚本在任何录制或渲染前验证配置。业务文案和目标网站选择器不得散落在标准化、拼接脚本中。

## 流水线

`npm run video` 按固定顺序运行：

1. 校验配置、Node、FFmpeg、ffprobe、Videowright、Argo 与 Playwright 环境。
2. Videowright 渲染 6 秒品牌片头到 `output/intro.raw.mp4`。
3. Argo 载入本地 Kokoro 中文模型，生成分镜旁白；Playwright 完成页面准备后才开始录制，导出 `output/demo.raw.mp4` 及字幕。
4. ffprobe 分别探测片头和演示视频，写入 JSON 报告。
5. FFmpeg 将不符合目标规格的输入编码为 `intro.normalized.mp4`、`demo.normalized.mp4`。
6. 使用 concat demuxer 拼接为 `output/final.mp4`，再次 ffprobe 验证。
7. 输出最终路径、时长、分辨率、帧率、编码、音频采样率和文件大小。

统一规格：1920×1080、30fps、H.264、yuv420p、AAC、48kHz、双声道。没有音轨的片头或演示会补静音轨，避免拼接失败。

## 片头设计

Videowright 片头使用 MarketSimulate 封面作为真实品牌素材，不重绘中文 UI。镜头从生态全景缓慢推进到标题区，叠加问题“市场危机是怎样一步步形成的？”，在第 6 秒短溶解进入网站。

默认无旁白。音乐使用本地、可替换的低存在感科技氛围素材；最小示例若未提供音乐文件，则由 FFmpeg 生成短促、低音量的无版权占位氛围音，并明确标记为占位素材。

`npm run intro:dev` 启动 Videowright 热更新预览。

## MarketSimulate 演示设计

Argo 分镜使用用户确认的 11 段中文旁白与时间范围。核心操作：

1. 首页全景与产品定位。
2. 展开五个场景并保持“流动性崩塌”；展开实验参数但不触发重新推演。
3. 在 T+000 强调“市场输入 → Agent 决策 → 需求聚合 → 市场后果”的单 Tick 闭环。
4. 导览四类参与者及本轮需求主导者。
5. 单步后跳转 T+053，展示行动与后果同步变化。
6. 解释情绪百分比是主导情绪强度，不是人数占比或概率。
7. 打开 Agent 明细，展示个体动作、仓位、信念、情绪和需求贡献。
8. 关闭明细，切到 2x，从 T+053 播放到约 T+071；曲线必须随 Tick 生长。
9. 跳转 T+089，展示完整结果、31.1% 跌幅、第 67 步转折和最低 23% 流动性；现场数字不一致时以页面可见值为准。
10. 淡出到封面、产品名和线上网址。

不点击“重新推演”，不宣称实时行情，不把 Tick 解释为自然日，不使用旧版宏观阶段叙事。

`npm run demo:render` 只重新生成 Argo 演示及其音频、字幕。

## 页面准备、登录与隐私

Playwright 使用 `demo/.auth/storage-state.json`。公开站无需登录，但提供 `npm run auth:save` 供其他网站在录制前交互式保存登录状态。该文件被 Git 忽略。

录制前执行：

- 恢复 storage state
- 导航到目标网址并等待稳定锚点
- 关闭配置中的 Cookie/欢迎弹窗
- 设定场景、滚动位置、时间轴和演示初态
- 注入隐私遮挡层
- 确认页面准备完成后调用 `narration.startRecording(page)`

隐私机制同时覆盖：

- `input[type=password]`、邮箱、电话、支付与自动填充字段
- 配置中的 CSS 选择器
- 文本节点中的邮箱、银行卡样式、Token/密钥样式
- 动态新增节点（MutationObserver）

遮挡采用不透明覆盖，不依赖后期模糊；敏感准备操作绝不进入录制。

## 字幕和音频

Argo 使用本地 Kokoro 中文模型 `onnx-community/Kokoro-82M-v1.1-zh-ONNX`，默认成年中性声线、克制语气，目标语速约每分钟 270–280 个汉字。首次运行允许下载模型，后续使用缓存。

字幕由 Argo 场景文本生成 SRT/VTT，再由脚本按标点和每行最多 18 个汉字重排。最终演示视频烧录简体中文字幕，位置底部居中并保留安全边距。

背景音乐在旁白段自动压低；风险上升段允许轻微脉冲，但不得盖过旁白。

## 错误处理

- 缺少 FFmpeg/ffprobe/Node 或浏览器：在渲染前失败并给出安装命令。
- TTS 模型首次下载失败：保留已生成文件并提示重试，不退回云端服务。
- 页面选择器失效：记录当前步骤、选择器和截图，不继续生成误导视频。
- 登录状态失效：停止于准备阶段，提示重新运行 `npm run auth:save`。
- ffprobe 发现规格不一致：先标准化；标准化后仍不一致则禁止拼接。
- 最终视频校验失败：保留所有输入、标准化文件和报告。

## 测试与验收

先写失败测试，再实现：

- 配置校验与默认值
- ffprobe JSON 解析、规格比较和重编码决策
- SRT 每行不超过 18 个汉字
- 隐私选择器与敏感文本识别
- MarketSimulate 场景中禁止“重新推演”操作
- 分镜必须包含 T+053、T+071、T+089，完整结论只出现在最后一段

静态验收：`npm test`、`npm run typecheck`、技能 `quick_validate.py`。

运行验收：

- `npm run intro:dev` 可单独预览片头
- `npm run demo:render` 可单独生成演示
- `npm run video` 生成并验证 `output/final.mp4`
- 最终报告确认 1920×1080、30fps、H.264、yuv420p、AAC、48kHz、双声道
- 视频时长目标约 185 秒，允许因 TTS 对齐产生小幅偏差
