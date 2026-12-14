# RunningHub (`rhTV` 画布) 全目录模型广谱扩筛、连续减半收敛与纯内生多模型协作路由手册

所有生成必须走已 OAuth 授权的 **`rhTV` 远程画布 MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`，`billingScope: {type: "personal"}` 扣个人积分 `remainPoint`，零现金 `remainMoney` 消耗；Codex 启动须传 `-c 'mcp_servers.rhTV.startup_timeout_sec=60.0'` 与 `-c 'mcp_servers.runninghub.enabled=false'`）**。

---

## 零、全目录广谱扩筛 → RSI 漏斗收敛与纯内生异构协作总则

### 1. 纯内生 `0→1` 拓扑红线（严禁上传外部原素材）
- **禁用外部参考上传**：在逆向工作流中**绝对禁止**使用 `canvas_media_upload` 上传原参考片、原音频或本地分离出的分轨/截帧去喂给下游节点！
- **媒体只走同画布连线**。创建时用 `inputs.add`，已有节点用 `canvas_edge_connect`。导出完整节点和边，从每个媒体槽回溯至纯文生起点。生成结果 URL 只供核验，禁止回填参数、下载切片后重传或用空上传节点占位。

### 2. 三阶漏斗扩筛与收敛机制（`model_tournament_ledger.json`）
1. **`G0` 按家族扩筛**。按所需模态分页调用 `canvas_model_search(type=..., all=true)`，核对总数和目录版本。逐个 `model_code` 登记可用型号，区分入账、查参、实测和过门。先让适配的 P0/P1 家族各出一个代表，再测同族变体。记录未测原因，未测不淘汰。
2. **先验规格再减半**。有明确编码规格时，在账本对应型号的 `min_stream_bps` 按 `audio / video` 填写最低比特率（bit/s）。`pre-veto` 拦截低于约定值的轨道，缺读数先复核。无约定时保留实测值，结合盲评确认压缩损伤。`multi-blind-rank` 只对合格候选减半。
3. **`G1+` 异构多模型协作 DAG vs 冠军单点深挖**：
   - **纵向分层接力（Pipeline Relay）**：上游专长模型文生干净锚点（定妆/母板/纯器乐动机/合成音色卡）→ 下游旗舰模型渲染主干 → 后置原生超分节点提清；
   - **横向分段专精**。同一内生首帧分叉给不同家族，固定口令、剪点和声轨要求。复查剪后能否看清诱因、反应和跨镜结果。重复接触逐次配对起音，记录漏响、多响及最差偏差，再做 `1.0x` 硬切。
   - 收敛至唯一胜出拓扑后，在 `G2+` 锁定模型池，集中火力微调该模型专属提示词方言与原生控制旋钮直至赢得双盲对抗。

---

## 一、视频模态（Video Modality）：纯内生分层协作与广筛矩阵

### 1. 上游纯内生视觉锚点链（100% 文生起步，零原片截帧输入）
1. **`Stage 1 · 角色与场景定妆资产卡`**：`text-image-seedream-v5.5`（`mode="TEXT_IMAGE"`, `whResolution="2K"`, `whAspectRatio="9:16"`, `watermark="false"`）。
2. **`Stage 2 · 同源潜空间多宫格分镜母板`**：`image-image-google-nano-banana-3-edit`（接收 Stage 1 连线，`mode="IMAGE_IMAGE"`, `resolution="4K"`, **`aspectRatio="4:5"` 采用 `3列×2行` 无缝竖屏六宫格**，源头锁死跨镜统一色温与曝光）。
3. **`Stage 3 · 单格首帧提炼`**。`image-image-seedream-v5.5` 沿用 Stage 1 的画幅、分辨率与水印参数。跨镜接力可双连当前母板与已验收的上游首帧，分别约束构图与器物。核对支撑、余量与遮挡恢复，仅将单图接入 `START_VIDEO`。导出保留全部上游连线。

### 2. `Stage 4` 视频生成家族广筛池（G0 魔鬼锚点镜并行赛马 → G1 按专长分镜协同）

用 `canvas_model_get` 查 `mode` 与 `schema.properties`。只读的 `imageUrls / firstFrameUrl / firstImageUrl / imageUrl` 由连线满足。按 `type` 传值，核对时长范围、步长和枚举大小写。`kind=boolean` 也可能要求字符串。枚举取原值或 `value`，`whAspectRatio` 无 `value` 时按画幅标签与 `whResolution` 查 `listResolution`，核对导出宽高。精简图可能省略原声开关，查完整参数与原生流。

Kling O3 Std 用 `firstImageUrl + sound`，无分辨率槽。Vidu Q3 Pro 用 `imageUrl + audio`，Wan 3.0 用 `firstFrameUrl + audio`。其他型号另查 `generateAudio / generateAudioSwitch / audioMode`。遇 `GRAPH_CAPACITY_REJECTED` 先核对请求、任务与扣费，确认未受理再重试，不计模型淘汰。

| 优先级 | `rhTV` `modelCode`（动态以 `canvas_model_search` 为准） | 核心专长画像（`specialty_tags`） | 协同分工定位 |
| :--- | :--- | :--- | :--- |
| **P0** | `start-video-seedance-2.5-token` | 多主体复杂流体/刚体碰撞因果链闭合度极强，原生立体声同步 | 复杂物理高潮镜 / 多动作转折核心镜主力 |
| **P0** | `start-video-rhart-video-minimax-h3-rh-enhanced-i2va` | 生物微表情灵动、原生环境音与声音基因细腻，支持精确积分预估 | 戏剧反应镜 / 微表情特写镜主力挑战者 |
| **P1** | `start-video-alibaba-wan-3.0-image-to-video` | 材质与叙事候选，重点复核遮挡恢复和声画同步 | 用同源首帧并测，核对 `resolution="720P"`、字符串 `duration`、布尔 `audio` |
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
