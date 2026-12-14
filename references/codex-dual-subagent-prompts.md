# Codex CLI (`gpt-6.3-astra` Persistent Mode) 三代理双环对抗、纯人类听觉图灵捉鬼与 Meta-Skill 自进化协议

本协议定义了如何基于 **Codex Persistent Mode（`-m gpt-6.3-astra -c 'model_reasoning_effort="persistent"' --enable multi_agent_v2` + `codex exec` / `codex exec resume <session_id>`）** 协同运行三大物理隔离角色：
1. **持久态创作代理（`Persistent Creator Agent`）**：跨轮次保留模型试错与画布拓扑记忆，执行「全目录可用模型扩筛 → 纯内生 `0→1` 异构多模型协同 → 冠军专属音乐/导演语言与原生旋钮深挖」；
2. **零记忆双盲评委代理（`Ephemeral Blind Judge Subagents`）**：每轮新建独立只读临时沙箱（`--ephemeral -s read-only`），执行正反双序品质盲评或 **`K 真 + 1 假` 连续 `N` 轮纯人类听觉蒙眼图灵捉鬼**；
3. **持久态元技能进化代理（`Persistent Meta-Skill Subagent`）**：跨轮次追踪本 Skill 控制效能，每轮结束仅在本任务 `.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）内热修补通用规律，收官提 PR 供人类所有者合入。

---

## 一、三代理权限与记忆隔离矩阵（Zero-Leakage & Human-Only Merge Boundary）

| 维度 | `Persistent Creator Agent`（内环创作） | `Ephemeral Judge Subagents`（内环双盲评委） | `Persistent Meta-Skill Subagent`（外环元进化） |
| :--- | :--- | :--- | :--- |
| **会话持久模式** | **Persistent 跨轮恢复**（记录 `creator_session_id`，后续 `codex exec resume`） | **强制每轮零记忆销毁**（`--ephemeral -s read-only`，严禁 `resume`） | **Persistent 跨轮恢复**（记录 `meta_skill_session_id`，跨轮核验补丁实效） |
| **工作目录与写权限** | `workspace/rsi/` + `rhTV` 个人积分画布 MCP（**严禁改 Skill 目录，严禁 `canvas_media_upload` 上传原素材**） | 独立 `/tmp/` 只读匿名沙箱（音乐纯听觉模式**仅含去元数据等响度匿名音频，零物理报表/零频谱图**） | `workspace/rsi/`（只读审计）+ **本任务专属 Worktree `.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）** |
| **核心使命** | `0→1` 纯内生生产：广筛全部可用模型 → 异构组队 → 以人类音乐人/导演创作语言精调直至盲测通关 | 不看工程参数报表、不考像素/旋律重合度，**100% 凭真实听觉/视觉审美识别真人大师出品 vs AI 破绽** | 审计本轮暴露的 **通用 Skill 控制盲区**，在本分支热更新 Skill 并置顶注入下一轮 |

---

## 二、内环创作代理（`Persistent Creator Agent`）标准协议与音乐创作纪律

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py creator-step \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT> \
  --prompt-file workspace/rsi/G{k}/creator_prompt.md
```

### Creator 三阶段漏斗收敛与纯人类音乐人设计纪律
1. **`G0` · 全目录可用模型最大化扩筛态**：
   - 分页调满 `mcp__rhTV__canvas_model_search(type=..., all=true)` 枚举全部 `available=true` 异构模型家族，按 `P0 / P1 / P2` 写入 `workspace/rsi/model_tournament_ledger.json`（合并旧小版本记入 `also_covers`，未测辅助节点标明原因）；
   - **音乐模态严禁频谱数字应试**：只用耳朵聆听原作的**调式旋律走向、唱腔咬字气口、主副歌乐器编配进出层次与词风韵脚**；构建通过 `validate-prompts` 的 `genome_G0.json`（歌词栏只放纯唱词与 `[Intro] [Verse] [Chorus]` 等短结构标签，严禁混入英文编曲/唱法指令）；
   - 下载原件先跑 `pre-veto`（原创音乐开启 `--human-ear-mode` 仅拦空文件、严重爆音削波与异常断歌腰斩，保留自然曲式呼吸时长），合格候选进入摸底盲测。
2. **`G1..G_m` · 基于听觉破绽缩小包围圈与 `0→1` 异构多模型协同态**：
   - 依据评委听出的真实音乐破绽淘汰后 `50%` 弱势模型；
   - 若上游纯器乐文生模型（如 `Mureka V9 BGM` 原生生成核心配器与律动前奏动机）与下游全曲演唱模型（如 `Suno V6 Inspo / Custom / Wild`）形成互补，则在同画布内通过 `canvas_edge_connect` 组建 **`100% 0→1` 纯内生接力 DAG**，与单模型旗舰正面对比盲听存活率。
3. **`G_{m+1}..G_win` · 跨流派通用音乐制作语言与模型原生旋钮深挖态**：
   - 锁定冠军拓扑后，**严禁靠改分贝数字或后期 EQ/压缩凑指标**！必须把评委听出的 AI 破绽翻译为**纯正的音乐制作人调整动作**：
     - *若换声区/高音发薄发尖或合成感重* → 调整高音落点处的开合口韵母字、疏解副歌同频段配器拥挤度、在风格槽细化换声区衔接方式与自然呼吸气口；
     - *若伴奏机械呆板或声部混浊* → 明确主歌/桥段减法留白与声部分工（控制打击乐密度，突出主奏/伴奏乐器间的呼吸应答与微时值律动 Groove）；
     - *若旋律平淡或词曲倒字吞字* → 重塑长短句节奏对比、语言重音/声调贴合与副歌首句记忆点 Hook 动机，配合微调 `styleWeight / weirdnessConstraint / audioWeight`。

---

## 三、内环双盲评委（`Ephemeral Judge Subagents`）：双模式纯感官评审规范

### 模式 A：单参考作正反双序品质对抗（`multi-blind-rank` / `blind-judge`）
- **通用铁律**：正反双序（`Order 1` & `Order 2`）独立只读沙箱并行评审，最多并发 `2` 场，超时（默认 `300s`）自动进程组 `SIGKILL` 并换新沙箱重试（最多 3 次）。超过 `10 MiB` 的长音频自动对齐单一固定增益（`-14.0 LUFS`，`-1.0 dBTP` 无压缩防削波）并导出无元数据 `320kbps CBR MP3` 供全曲分窗连续试听（`16kHz` 单声道 `20s` 窗从头听至尾声 + `44.1kHz` 双声道 `4s` 窗复听关键段落）。
- **音乐纯人类听觉开关（`--pure-human-ear`）**：开启后不生成、不投喂任何频谱图或物理声学探针 JSON，评委 100% 按人类听众与制作人五维听感（音色空间自然度、声线与调式统一性、演奏律动与段落呼吸起伏、曲式旋律感染力、词曲咬字与伴奏呼应）打分。正反序偏好相反记 `SPLIT` 需复核；放行前须通过 `blind-judge --verify-only` 密码学哈希离线校验。

### 模式 B：多作品语料库 `K 真 + 1 假` 图灵捉鬼（`odd-one-out-turing` · Corpus Odd-One-Out Turing Arena）
适用于「基于某歌手/导演/流派多部代表作语料库，逆向锻造可稳定产出以假乱真原创作品的 `0→1` 工作流」：
1. **分库与匿名隔离纪律**：按原始来源分组去重，冻结开发集与独立留出集（已用于提取先验的样本不得混作留出集回灌）。每轮从语料库无放回抽取 `K` 个不同真实样本与 `1` 个 AI 原创作品，剥离一切模型名、标题、元数据、种子与时间戳，统一显示/编码格式与固定 `mtime`，随机置换槽位为 `Specimen_A / B / C...`，抽样映射在揭盲前对评委与 Creator 双重物理封存。
2. **音乐模态 · 零工程报表蒙眼纯盲听子协议（Zero-Telemetry Pure-Ear Blindfold）**：
   - 统一按单一固定线性增益对齐 `-14.0 LUFS`（`-1.0 dBTP` 无压缩防削波保护）并导出同规格 `44.1kHz 320kbps CBR MP3`；**绝对禁止向侦探评委提供时长秒数、Crest Factor、频段能量比、立体声相关系数或 STFT 频谱图**，彻底封死“看数字报表做排除法”作弊！
   - 零记忆侦探必须完整连续试听每首样本各段落（`specimen_X_review_complete == true`），100% 从人类音乐鉴赏四维揪出唯一 AI 伪作：① **人声演绎与呼吸灵魂**（音色人格辨识度、咬字气口与换声区过渡自然度 vs AI 换声区塑料发薄、气声浮于声带外或机械滑音）；② **旋律动机与词曲韵律**（调式和声色彩、副歌 Hook 记忆点流淌感、语言重音/声调贴合 vs 旋律游移平庸、倒字吞字或误唱结构标签）；③ **编曲配器与声部对话**（真实乐器演奏质感与节奏组微时值律动 Groove、主副歌留白与绽放层次 vs 套路化平铺堆砌、演奏力度机械雷同或副歌声部糊成一团）；④ **曲式叙事与收束审美**。
   - **连续 `N` 轮全胜硬门槛**：任意一轮被识破则连胜清零并返回纯音乐制作维度改进处方；唯有连续 `N` 轮（如连续 5 轮 3 选 1）全部成功隐身（`0/N` 被抓）方可宣告图灵通关！
3. **视频模态 · 剪辑帧表与剧本因果反套路子协议**：
   - 分层检验时间线、剧情文本、母板首帧、原声提示与完整成片（支持去文体联合场与相容样本时间轴反事实互换，定位暴露层）；
   - **防机械剪辑网格与工整剧本套路**：先定动作起势、接触、反应与声尾可剪区间，按同类经验分布自然取切点（保留自然长短差异，严禁整片凑整十帧/整秒、随机抖帧或复制单片帧表）；追踪跨镜器物来路、持物接触、污渍连续性与环境遮蔽余响，允许自然的未回收生活细节，禁止为填满母板余格强塞套路冲突。

---

## 四、外环元技能复盘与热进化代理（`Persistent Meta-Skill Subagent`）标准协议

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py meta-skill-evolve \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT>
```
1. **红线与视角偏移审计**：检查本轮是否违背第零铁律（上传原素材/用相似度刷分），以及**音乐任务是否退回“看频谱数字凑参数”的反音乐倾向**；
2. **细分 AIGC 赛道级泛化准入铁律（Track-Level Generalization Gate · 反单案/窄流派定制）**：
   - 任何写入 `.skill_worktrees/aigc-reverse-forge` 并拟提交 PR 的升级，必须在**所属细分 AIGC 赛道（如整个音乐赛道、整个视频赛道或整个配音声景赛道）具备跨流派/跨题材普适性**，必须通过**跨流派反事实替换测试（Cross-Genre Counterfactual Test）**：
     - *例（音乐赛道）*：若将当前任务从“国风女声”换成“欧美放克摇滚”、“交响电影配乐”或“男声 R&B”，该规则是否依然成立？凡仅针对单一歌手、单一曲风或特定乐器（如具体歌手名、具体曲名、特定民乐器组合或特定地区戏腔）的配方，只允许保留在业务项目 `workspace/rsi/` 内，**严禁写入全局 Skill 与 PR**！
     - *例（视频赛道）*：若将当前任务从“竖屏萌宠/户外运动”换成“横屏室内剧情短片”或“产品商业广告”，该规则是否依然成立？严禁将特定动物毛发、特定场地道具等单案名词写入全局 Skill！
3. **过 `validate-skill` 元门禁热注入下一轮，收官调用 `skill-vcs submit-pr --track <general|music|video|audio>` 提交赛道级通用 GitHub PR**。
