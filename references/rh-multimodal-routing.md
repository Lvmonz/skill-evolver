# RunningHub (`rhTV` 画布) 全目录模型广谱扩筛、连续减半收敛与纯内生多模型协作路由手册

所有生成必须走已 OAuth 授权的 **`rhTV` 远程画布 MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`，`billingScope: {type: "personal"}` 扣个人积分 `remainPoint`，零现金 `remainMoney` 消耗；Codex 启动须传 `-c 'mcp_servers.rhTV.startup_timeout_sec=60.0'` 与 `-c 'mcp_servers.runninghub.enabled=false'`）**。

---

## 零、全目录广谱扩筛 → RSI 漏斗收敛与纯内生异构协作总则

### 1. 纯内生 `0→1` 拓扑红线（严禁上传外部原素材）
- **禁用外部参考上传**：在逆向工作流中**绝对禁止**使用 `canvas_media_upload` 上传原参考片、原音频或本地分离出的分轨/截帧去喂给下游节点！
- **多模型参考槽的唯一合法接法**：凡带有图片/音频输入槽的生成节点（如 `image-image-*`、`start-video-*`、`text-music-rhart-audio-suno-v6-inspo`、`audio-audio-mureka-ai-mureka-v8`、`audio-audio-rhart-audio-voice-clone`），其输入媒体**必须 100% 来自同一画布内上游纯文生节点（`Text-to-X`）通过 `canvas_edge_connect` 连线传入的原生生成产物**，保证整条工作流仅输入新选题文本即可从 0 到 1 独立运行。

### 2. 三阶漏斗扩筛与收敛机制（`model_tournament_ledger.json`）
1. **`G0` 全可用家族动态入池**：调用 `canvas_model_search(type=<"video"|"audio">, all=true)` 获取当前账号全部 `available=true` 模型，合并同代冗余小版本后，将**所有异构模型家族**按 `P0（旗舰主力）/ P1（异构专长挑战者）/ P2（高速打样或专项辅助）` 全量注册入账本，在代表性魔鬼切片（Canary Anchor）或省流全曲档上用**同一套模型无关基础物理基因组**最大化首轮实测覆盖。
2. **硬规格前置淘汰 + `Successive Halving` 连续减半**：每轮先过 `pre-veto` 秒杀残次模型（时长误差 `>15%`、破音削波、动态砖墙压扁），再经 `multi-blind-rank` 隔离评委真耳/原寸盲评，**每轮淘汰后 `50%` 模型**，同时提取存活模型的单科专长 `specialty_tags`。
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
| **P1** | `text-music-mureka-ai-mureka-v9`<br>`text-music-mureka-ai-mureka-o2` | 昆仑万维 `MusiCoT` 音乐思维链架构，原声器乐声部干净通透 | 可编辑 `lyrics(必填), prompt(风格<=1024)`；全曲声部清晰度强力挑战者 |
| **P1 (上游锚点)** | `text-audio-mureka-ai-mureka-v9` *(纯伴奏)* | 纯民乐/管弦器乐动机极其干净、零人声伪影 | 仅 `prompt` 可编辑；除独立赛马 BGM 外，**可作为 `Suno V6 Inspo` 或 `Mureka V8 Extend` 的 100% 纯内生上游器乐动机发生器**！ |
| **P1 (协同接力)** | `text-music-rhart-audio-suno-v6-inspo`<br>`audio-audio-mureka-ai-mureka-v8` *(续写)* | 接收上游音频锚点锁死调式、配器织体与前奏声场 | **严禁上传原曲或原曲伴奏！** 仅允许通过画布连线接收上游 `Mureka V9 BGM` 或 `Suno Mini` 纯文生出的原创动机音频，配 `audioWeight=0.70~0.85` 协同渲染全曲 |
| **P1** | `text-audio-bytedance-doubao-seed-audio-1.5` | 中文声学唱腔与空间感自然 | 适合短段戏腔唱段或特色人声广筛对照 |
| **P2** | `text-music-rhart-audio-suno-v6-mini-custom`<br>`text-music-rhart-audio-suno-v5.5-custom`<br>`text-music-rhart-audio-music-2.5` | `V6 Mini` 适合低成本快速探路；`music-2.5` 中文咬字正但易直出压缩 MP3 及砍时长 | 纳入 `G0` 广筛池实测，但必须严过 `pre-veto`（凡时长缩水 `>15%` 或糊高频立刻永久淘汰，禁入后续轮次） |

---

## 四、`rhTV` 画布 API 必填铁律
1. 先调 `canvas_project_use(id=<canvasId>)` 获取 `contextId`；
2. 所有写操作 `commandId`、`operationId` 与运行 `runRequestId` **必须使用 Python 3.14 标准 `uuid.uuid7()` 字符串**；
3. `billingScope` 统一传 `{ type: "personal" }`（注：`canvas_node_estimate` 显示的 `CNY 0.54` 为平台内部积分折算面值，实际扣减个人积分 `remain_points` 约 `54` 分，`remainMoney` 现金钱包保持 `0` 消耗；首单运行前后须通过 `accountStatus` 双重核验）。
