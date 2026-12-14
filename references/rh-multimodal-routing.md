# RunningHub (`rhTV` 画布) 全目录模型广谱扩筛、连续减半收敛与纯内生多模型协作路由手册

所有生成必须走已 OAuth 授权的 **`rhTV` 远程画布 MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`，`billingScope: {type: "personal"}` 扣个人积分 `remainPoint`，零现金 `remainMoney` 消耗；Codex 启动须传 `-c 'mcp_servers.rhTV.startup_timeout_sec=60.0'` 与 `-c 'mcp_servers.runninghub.enabled=false'`）**。

---

## 零、全目录广谱扩筛 → 盲听/盲看收敛与纯内生异构协作总则

### 1. 纯内生 `0→1` 拓扑红线（严禁上传外部原素材）
- **禁用外部参考上传**：在逆向工作流中**绝对禁止**使用 `canvas_media_upload` / `upload_media` 上传原参考片、原音频或本地分离出的分轨/截帧去喂给下游节点！
- **多模型参考槽的唯一合法接法**：凡带有图片/音频输入槽的生成节点（如 `image-image-*`、`start-video-*`、`text-music-rhart-audio-suno-v6-inspo`、`audio-audio-mureka-ai-mureka-v8`、`audio-audio-rhart-audio-voice-clone`），其输入媒体**必须 100% 来自同一画布内上游纯文生节点（`Text-to-X`）通过 `canvas_edge_connect` 或 `inputs.add` 连线传入的原生生成产物**，回读 `edges` 与 `data.inputs` 核验，严禁手填字面量 URL、本地路径或外部素材 ID。

### 2. 三阶漏斗扩筛与收敛机制（`model_tournament_ledger.json`）
1. **`G0` 全可用家族分页盘点入池**：分页调用 `canvas_model_search(type=<"video"|"audio">, all=true)` 直至末页，将全部 `available=true` 模型按异构家族与 `P0（旗舰主力）/ P1（异构专长挑战者）/ P2（高速打样或专项辅助）` 全量登记入账本（同族旧小版本合并记入 `also_covers`，未测辅助工具标 `INVENTORY_ONLY / RESERVE_UNTESTED` 并写明原因）。
2. **前置底线防坏片（`pre-veto`）+ 纯感官盲测淘汰**：先对下载原件跑 `pre-veto` 秒杀空文件、严重爆音削波、半截断歌或低码率残次流（原创音乐启用 `--human-ear-mode` 不卡机械参考时长百分比），再经 `multi-blind-rank` 或 `odd-one-out-turing --no-fail-fast` 纯耳/原寸盲测淘汰弱势模型，提取存活模型的音乐/视觉单科长板 `specialty_tags`。
3. **`G1+` 异构多模型协作 DAG vs 冠军单点深挖**：
   - **纵向分层接力（Pipeline Relay）**：上游专长模型纯文生干净锚点（如纯民乐/室内乐器乐动机、角色定妆与同源六宫格母板）→ `canvas_edge_connect` → 下游旗舰模型渲染全曲演唱或动态主干；
   - **收敛深挖**：锁定盲测表现最优的唯一冠军拓扑（单旗舰或固定异构接力 DAG），集中打磨该模型的音乐编曲/唱腔叙事语言（或镜头物理口令）与原生控制旋钮直至通关。

---

## 一、视频模态（Video Modality）：纯内生分层协作与广筛矩阵

### 1. 上游纯内生视觉锚点链（100% 文生起步，零原片截帧输入）
1. **`Stage 1 · 角色与场景定妆资产卡`**：`text-image-seedream-v5.5`（`mode="TEXT_IMAGE"`, `whResolution="2K"`, `whAspectRatio="9:16"`, `watermark="false"`）。
2. **`Stage 2 · 同源潜空间多宫格分镜母板`**：`image-image-google-nano-banana-3-edit`（接收 Stage 1 连线，`mode="IMAGE_IMAGE"`, `resolution="4K"`, **`aspectRatio="4:5"` 采用 `3列×2行` 无缝竖屏六宫格**，源头锁死跨镜统一色温与曝光）。
3. **`Stage 3 · 单格纯净首帧提炼`**：`image-image-seedream-v5.5`（接收 Stage 2 连线，跨镜接力可双连当前母板与已验收上游首帧，最终仅将提纯单图接入 `START_VIDEO`）。

### 2. `Stage 4` 视频生成家族广筛池（提交前必调 `canvas_model_get` 核对实时 `schema.properties` 与原声开关）

| 优先级 | `rhTV` `modelCode`（动态以 `canvas_model_search` 为准） | 核心专长画像（`specialty_tags`） | 关键参数与协同分工定位 |
| :--- | :--- | :--- | :--- |
| **P0** | `start-video-seedance-2.5-token` | 复杂流体/刚体碰撞因果链闭合度极强，原生立体声同步 | 复杂物理高潮镜 / 多动作转折核心镜主力 |
| **P0** | `start-video-rhart-video-minimax-h3-rh-enhanced-i2va` | 生物微表情灵动、原生环境音细腻，支持精确积分预估 | 戏剧反应镜 / 微表情特写镜主力挑战者 |
| **P1** | `start-video-alibaba-wan-3.0-image-to-video` | 材质温润、叙事连贯，用 `firstFrameUrl + audio` | 同源首帧并测挑战者（核对 `resolution="720P"` 与字符串 `duration`） |
| **P1** | `start-video-skling-v4` / `start-video-kling-video-o3-std` / `start-video-video-vidu-q3-pro` | 唇形咬合与快切动作精准（Kling O3 用 `firstImageUrl + sound`，Vidu 用 `imageUrl + audio`） | 快切动作镜 / 真人叙事挑战者 |
| **P1** | `start-video-seedance-2.5-flash-token` | 同源 Seedance 底座，单价约正代 `1/3`，带去水印与音频 | `G0` 广筛探路 & 常规固定机位高性价比主力 |
| **P2 (后置)** | `video-hd-rhart-video-rh-upscale-enhance-frame` | `kind="VIDEO_HD"` 原生超分提清 | 定剪验收后按需对终选片段超分至 `1080p` |

---

## 二、音频 / 配音 / 声景拟音模态（Audio, Speech & Soundscape Modality）

- **纯内生音色与多层声景协同**：严禁上传原片真实干声克隆；若需跨段锁死人声，先由纯文本音色生成/TTS 节点原生生成原创干声锚点，再经画布连线驱动克隆或多模态声景节点。
- **核心池**：**P0** `text-audio-rhart-audio-speech-2.8-hd`（精细呼吸换气与华语情绪表现力）、`text-audio-bytedance-doubao-seed-audio-1.5`（全模态声景与空间早期反射自然）；**P1** `bytedance-doubao-seed-tts-2.0`、`alibaba-qwen3-tts-flash`；**P2 (纯内生锁声锚点)** `audio-audio-rhart-audio-voice-clone`。

---

## 三、音乐 / 歌曲 / BGM 模态（Music & Song Modality · 纯人类听觉编曲与唱腔协同）

### 1. 全可用家族广谱赛马池与精确 Schema 护栏（严禁混用 Custom 与 Inspo 枚举！）

| 优先级 | `rhTV` `modelCode` | 跨流派通用音乐能力画像（编曲 / 旋律 / 演唱专长） | 精确 `params` 关键约束与纯内生 `0→1` 角色 |
| :--- | :--- | :--- | :--- |
| **P0** | `text-music-rhart-audio-suno-v6-custom` | 长程多幕曲式（`[Intro]..[Outro]`）结构稳定性极强，主副歌声部加减法、和声织体与尾奏收束均衡，直出 `48kHz WAV` | 必填 `title, prompt(纯唱词+短曲式标签), tags(曲风编曲与演唱描述)`；支持 `negativeTags, styleWeight, weirdnessConstraint, duration(10-360), audioFormat="wav", vocalGender="m"/"f"` |
| **P0** | `text-music-rhart-audio-suno-v6-wild-custom` | 人声戏剧表现力、大跨度音区换声爆发、微呼吸人性化演绎与跨流派编曲融合上限更高 | 字段同 `V6 Custom`（`autoLyrics="false"`）；强情感张力与个性化唱腔风格正面夺冠主力 |
| **P1** | `text-music-mureka-ai-mureka-v9`<br>`text-music-mureka-ai-mureka-o2` | `MusiCoT` 音乐思维链架构，多乐器声部分离度高、主旋律动机与和声织体清晰干净 | `lyrics` 放纯唱词与短段落标签，`prompt` 放曲风编曲与人声设计（`<=1024` 字符），只读素材 ID 留空 |
| **P1 (上游器乐锚点)** | `text-audio-mureka-ai-mureka-v9` *(纯伴奏)* | 纯器乐前奏/主题动机生成干净纯粹、零人声伪影（兼容原声乐队、管弦、电子、爵士及民族配器） | 仅 `prompt` 可写；**可作为 `Suno V6 Inspo` 或 `Mureka V8` 的 100% 纯内生上游原创器乐动机发生器**！ |
| **P1 (纯内生接力)** | `text-music-rhart-audio-suno-v6-inspo`<br>`audio-audio-mureka-ai-mureka-v8` | 接收同画布上游原创器乐动机连线，先行锁定调性色彩、核心配器音色与律动声场后再展开全曲演唱或续写 | **严禁上传原曲或本地分轨！** `Inspo` 的 `audioUrls` 仅靠 `canvas_edge_connect` 连线注入；**注意 Schema 差异**：`Inspo` 用 `version / audioWeight / weirdness / vocalGender="Male"|"Female"`，严禁套用 Custom 的 `duration / weirdnessConstraint / "m"|"f"`！ |
| **P1/P2** | `text-music-bytedance-doubao-seed-audio-1.0`<br>`text-music-rhart-audio-suno-v6-mini-custom`<br>`text-music-rhart-audio-music-2.5` | `V6 Mini` 适合低成本快速探路；`Music 2.5` 咬字清晰但易把方括号长句唱出且默认码率偏低 | `Music 2.5` 的 `lyrics` 严禁放任何编曲提示，显式传最高可用字符串 `bitrate="256000", sampleRate="44100"`；统一进 `G0` 盲听检验 |

---

## 四、`rhTV` 画布 API 必填铁律
1. 先调 `canvas_project_use(id=<canvasId>)` 获取 `contextId`；
2. 所有写操作 `commandId`、`operationId` 与运行 `runRequestId` **必须使用 Python 3.14 标准 `uuid.uuid7()` 字符串**；
3. `billingScope` 统一传 `{ type: "personal" }`（首单前后查 `accountStatus` 双重核验仅扣个人积分 `remainPoint`、`remainMoney` 现金零消耗；若遇 `GRAPH_CAPACITY_REJECTED` 限流先查 `run_request_get`，确认未受理再安全重试，不误判为模型淘汰）。
