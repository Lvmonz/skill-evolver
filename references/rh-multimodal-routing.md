# RunningHub (`rhTV` 画布) 全目录模型广谱扩筛、连续减半收敛与纯内生多模型协作路由手册

所有生成必须走已 OAuth 授权的 **`rhTV` 远程画布 MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`，`billingScope: {type: "personal"}` 扣个人积分 `remainPoint`，零现金 `remainMoney` 消耗；Codex 启动须传 `-c 'mcp_servers.rhTV.startup_timeout_sec=60.0'` 与 `-c 'mcp_servers.runninghub.enabled=false'`）**。

---

## 零、全目录广谱扩筛 → RSI 漏斗收敛与纯内生异构协作总则

### 1. 纯内生 `0→1` 拓扑红线（严禁上传外部原素材）
- **禁用外部参考上传**：在逆向工作流中**绝对禁止**使用 `canvas_media_upload` 上传原参考片、原音频或本地分离出的分轨/截帧去喂给下游节点！
- **媒体槽只接同画布产物**。从纯文生节点经 `canvas_edge_connect` 或 `inputs.add` 接力，回读 `edges` 与目标 `data.inputs`。复用前核对节点、全部输入、成功状态和主输出版本。换题只可复用与 `topic` 无关且核验一致的锚点，受影响的节点及下游重跑。禁止手填 URL、路径或 `referenceId / vocalId / melodyId / instrumentalId`。

### 2. 三阶漏斗扩筛与收敛机制（`model_tournament_ledger.json`）
1. **`G0` 逐项核对目录**。用 `canvas_model_search(type=<"video"|"audio">, all=true)` 查到末页，将可用代码按 P0 主力、P1 异构挑战、P2 辅助分组，合并的旧版记 `also_covers`。优先实测不同架构和输入方式。未测项标 `RESERVE_UNTESTED` 并说明原因，区分歌曲与同品牌短音频入口。
2. **先实测再减半**。按模型查询实时 Schema，核对可写字段、类型、枚举和必填项，回读验证。多输出预先固定取样，协作链单独参赛，组件不重复计分。用下载原件过 `pre-veto`，双场有效后再由 `multi-blind-rank` 保留前半。
3. **`G1+` 异构多模型协作 DAG vs 冠军单点深挖**：
   - **纵向分层接力（Pipeline Relay）**：上游专长模型文生干净锚点（定妆/母板/纯器乐动机/合成音色卡）→ 下游旗舰模型渲染主干 → 后置原生超分节点提清；
   - **横向分段专精（Segment Specialist）**：常规固定/铺垫段路由给高性价比优胜模型，复杂物理交互/戏腔爆发高潮段路由给高上限旗舰优胜模型，`1.0x` 硬切总装；
   - 收敛至唯一胜出拓扑后，在 `G2+` 锁定模型池，集中火力微调该模型专属提示词方言与原生控制旋钮直至赢得双盲对抗。

---

## 一、视频模态（Video Modality）：纯内生分层协作与广筛矩阵

### 1. 上游纯内生视觉锚点链（100% 文生起步，零原片截帧输入）
1. **`Stage 1 · 角色与场景定妆资产卡`**：`text-image-seedream-v5.5`（`mode="TEXT_IMAGE"`, `whResolution="2K"`, `whAspectRatio="9:16"`, `watermark="false"`）。
2. **`Stage 2 · 同源潜空间多宫格分镜母板`**：`image-image-google-nano-banana-3-edit`（接收 Stage 1 连线，`mode="IMAGE_IMAGE"`, `resolution="4K"`, **`aspectRatio="4:5"` 采用 `3列×2行` 无缝竖屏六宫格**，源头锁死跨镜统一色温与曝光）。
3. **`Stage 3 · 单格 2K 纯净首帧提炼`**：`image-image-seedream-v5.5`（接收 Stage 2 连线，`whResolution="2K"`, `whAspectRatio="9:16"`, `watermark="false"`）。

### 2. `Stage 4` 视频生成家族广筛池（G0 魔鬼锚点镜并行赛马 → G1 按专长分镜协同）

| 优先级 | `rhTV` `modelCode`（动态以 `canvas_model_search` 为准） | 核心专长画像（`specialty_tags`） | 协同分工定位 |
| :--- | :--- | :--- | :--- |
| **P0** | `start-video-seedance-2.5-token` | 多主体复杂流体/刚体碰撞因果链闭合度极强，原生立体声同步 | 复杂物理高潮镜 / 多动作转折核心镜主力 |
| **P0** | `start-video-rhart-video-minimax-h3-rh-enhanced-i2va` | 生物微表情灵动、原生环境音与声音基因细腻，支持精确积分预估 | 戏剧反应镜 / 微表情特写镜主力挑战者 |
| **P1** | `start-video-skling-v4` / `multimodal-video-kling-v4-omni-video` | 真人唇形咬合、大动态运镜与 `3s` 短镜快切精准度高 | 快切动作镜 / 真人叙事备选挑战者 |
| **P1** | `start-video-seedance-2.5-flash-token` | 同源 Seedance 物理底座，单价约正代 `1/3`，原生带去水印与音频 | `G0` 广筛探路 & 导出生产流中的常规固定机位省流主力 |
| **P2 (后置)** | `video-hd-rhart-video-rh-upscale-enhance-frame` | `kind="VIDEO_HD"` 原生超分提清 | 先在 `720p/768p` 完成 RSI 进化定剪，仅对终选片段超分至 `1080p` |

---

## 二、音频 / 配音 / 声景拟音模态（Audio, Speech & Soundscape Modality）

- **纯内生音色与多层声景协同**：严禁上传原片真实人声干声克隆；若需固定人声资产，先由纯文本音色生成/TTS 节点生成原创锚点干声，再连线驱动克隆或多模态声景节点。

| 优先级 | `rhTV` `modelCode` | 核心专长画像 | 协同分工定位 |
| :--- | :--- | :--- | :--- |
| **P0** | `text-audio-rhart-audio-speech-2.8-hd` | 精细呼吸换气、中文情绪张力与高保真频响 | 高表现力角色台词 / 叙事旁白主干挑战者 |
| **P0** | `text-audio-bytedance-doubao-seed-audio-1.5`<br>`image-audio-bytedance-doubao-seed-audio-1.5`<br>`audio-audio-bytedance-doubao-seed-audio-1.5` | 全模态声景与演唱/配音一体，空间早期反射与环境底声自然 | 同期环境声景拟音 & 多模态配音主力挑战者（可与 Speech 2.8 分轨协同） |
| **P1** | `bytedance-doubao-seed-tts-2.0` / `alibaba-qwen3-tts-flash` | 多语种口音自然、响应极快 | `G0` 广谱扩筛对照 & 大批量轻旁白省流分支 |
| **P2 (锚点)** | `audio-audio-rhart-audio-voice-clone` / `speech-2.8-turbo` | 跨段声线锁死（仅限接收画布内上游纯内生音色节点连线！） | Layer 1 纯内生跨段音色恒定器 |

---

## 三、音乐 / 歌曲 / BGM 模态（Music & Song Modality）

### 1. 全可用家族广谱赛马池与精确 Schema 要点

| 优先级 | `rhTV` `modelCode` | 核心专长与已知物理特性 | 精确 `params` 关键约束与异构协同角色 |
| :--- | :--- | :--- | :--- |
| **P0** | `text-music-rhart-audio-suno-v6-custom` | 长程多幕曲式（`[Intro]..[Outro]`）遵从度极稳，直出 `48kHz WAV`，时长控制精准 | 必填 `title, prompt(结构化歌词), tags(风格)`；支持原生 `negativeTags, styleWeight, weirdnessConstraint, duration(10-360), audioFormat="wav", vocalGender="m"/"f"` |
| **P0** | `text-music-rhart-audio-suno-v6-wild-custom` | 戏剧张力、戏腔翻高、强动态反差与跨流派融合上限更高 | 字段同 `V6 Custom`（`autoLyrics="false"`）；适合强情绪爆发与戏曲/民乐融合正面赛马 |
| **P1** | `text-music-mureka-ai-mureka-v9`<br>`text-music-mureka-ai-mureka-o2` | 分别登记、独立比较编曲与分句 | `lyrics` 放唱词，`prompt` 放风格（≤1024 字符）。只读素材 ID 留空 |
| **P1 (上游锚点)** | `text-audio-mureka-ai-mureka-v9` *(纯伴奏)* | 纯民乐/管弦器乐动机极其干净、零人声伪影 | 仅 `prompt` 可编辑；除独立赛马 BGM 外，**可作为 `Suno V6 Inspo` 或 `Mureka V8 Extend` 的 100% 纯内生上游器乐动机发生器**！ |
| **P1 (协同接力)** | `text-music-rhart-audio-suno-v6-inspo`<br>`audio-audio-mureka-ai-mureka-v8` | 上游先文生器乐，再经同画布音频边驱动全曲或续写 | Inspo 的 `audioUrls` 靠连线满足，勿手填。用 `version / audioWeight / weirdness` 和 `vocalGender="Male"/"Female"`，勿套用 Custom 的 `duration / weirdnessConstraint / m,f` |
| **P1** | `text-music-bytedance-doubao-seed-audio-1.0`<br>`text-audio-bytedance-doubao-seed-audio-1.5` | 歌曲与短唱段分别评估 | 按实际输入、可控歌词与可用时长决定是否进入全曲池 |
| **P2** | `text-music-rhart-audio-suno-v6-mini-custom`<br>`text-music-rhart-audio-suno-v5.5-custom`<br>`text-music-rhart-audio-music-2.5` | 前两者作成本对照，Music 2.5 测咬字 | Music 2.5 的 `lyrics` 只放唱词和短曲式标签，说明进 `prompt`。`bitrate / sampleRate` 默认数值可能偏低，按可用枚举显式传字符串，如 `"256000" / "44100"`，核对下载原件 |

---

## 四、`rhTV` 画布 API 必填铁律
1. 先调 `canvas_project_use(id=<canvasId>)` 获取 `contextId`；
2. 所有写操作 `commandId`、`operationId` 与运行 `runRequestId` **必须使用 Python 3.14 标准 `uuid.uuid7()` 字符串**；
3. `billingScope` 用 `{type: "personal"}`。首单前后查 `accountStatus`，按作业 ID 核对个人积分与 `remainMoney`，区分并发消费和预估折算面值。限流先查 `run_request_get`，仅在 `NOT_ACCEPTED` 且 `safeToRetrySameRequestId=true` 时沿用原请求 ID 重试。
