# Codex CLI (`gpt-6.3-astra` Persistent Mode) 三代理双环对抗、模型漏斗收敛与 Meta-Skill 自进化协议

本协议定义了如何基于 **Codex Persistent Mode（`-m gpt-6.3-astra -c 'model_reasoning_effort="persistent"' --enable multi_agent_v2` + `codex exec` / `codex exec resume <session_id>`）** 协同运行三大角色：
1. **持久态创作代理（`Persistent Creator Agent`）**：跨轮次保留完整模型试错与画布拓扑记忆，执行「全目录可用模型扩筛 → 基于双盲 RSI 连续减半缩小范围 → 纯内生多模型协同组装 → 冠军模型专属方言深挖」；
2. **零记忆双盲评委代理（`Ephemeral Blind Judge Subagents`）**：每轮新建独立只读临时沙箱（`--ephemeral -s read-only`），执行正反序双考场同流派品质盲测；
3. **持久态元技能复盘与热进化代理（`Persistent Meta-Skill Subagent`）**：跨轮次追踪本 Skill 的控制效能，每轮结束仅在本任务隔离 Worktree 分支内热修补 `aigc-reverse-forge` 控制漏洞，**下一轮立即热加载新 Skill 运行，收官时仅提交 PR 供人类所有者本人合入**。

---

## 一、三代理权限与记忆隔离矩阵（Zero-Leakage & Human-Only Merge Boundary）

| 维度 | `Persistent Creator Agent`（内环创作） | `Ephemeral Judge Subagents`（内环双盲评委） | `Persistent Meta-Skill Subagent`（外环元进化） |
| :--- | :--- | :--- | :--- |
| **会话持久模式** | **Persistent 跨轮恢复**（首轮 `codex exec` 记录 `creator_session_id`，后续 `codex exec resume`） | **强制每轮零记忆销毁**（`--ephemeral -s read-only`，严禁 `resume`） | **Persistent 跨轮恢复**（首轮记录 `meta_skill_session_id`，后续 `codex exec resume` 追踪补丁实效） |
| **工作目录与写权限** | `workspace/rsi/` + `rhTV` 个人积分画布 MCP（**严禁修改 Skill 目录，严禁调用 `canvas_media_upload` 上传原素材**） | 独立 `/tmp/arena_<uuid>/` 只读沙箱（仅可见匿名对齐后的 `Specimen_*` 与 `*_Probe.png`） | 项目 `workspace/rsi/`（只读审计）+ **本任务专属隔离 Git Worktree `<WORKSPACE>/.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支；底层 Hook 已物理封死直改/合入 `main`！）** |
| **核心使命** | `0→1` 纯内生逆向生产：广筛全部可用模型 → 淘汰劣币与异构组队 → 精调冠军模型直至双盲胜出 | 不考像素/旋律照抄重合度，只按**同品类商业大师出品标准**盲测谁更真实、谁有 AI 破绽并开具源头处方 | 审计本轮暴露的 **Skill 控制机制盲区**（防照抄漏洞/扩筛遗漏/前置淘汰阈值/参数陷阱），在本分支热更新 Skill 并置顶注入下一轮 |

---

## 二、内环创作代理（`Persistent Creator Agent`）标准协议与命令

统一通过脚本托管持久会话 ID（记录在 `workspace/rsi/persistent_sessions.json`）并自动置顶注入上一轮产生的 `hot_reload_skill_delta`：

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py creator-step \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT> \
  --prompt-file workspace/rsi/G{k}/creator_prompt.md
```

### Creator 三阶段漏斗收敛执行纪律

1. **`G0` · 全目录可用模型最大化扩筛态（Maximize Model Exploration）**：
   - 调用 `mcp__rhTV__canvas_model_search(type=..., all=true)` 枚举全部 `available=true` 的异构模型家族，按 `P0 / P1 / P2` 优先级全量写入 `workspace/rsi/model_tournament_ledger.json`；
   - 审看/聆听原作提取**可迁移物理/声学与结构配方**（**严禁照搬原作像素、干声分轨或受版权保护的原词原旋律，严禁向 `rhTV` 上传任何原素材及其衍生切片！**）；
   - 构建不绑定单一模型私有黑话的通用基因组 `genome_G0.json`（必过 `validate-prompts`），在魔鬼测试切片（Canary Anchor）或省流全曲档上对池内各异构模型家族尽可能广泛地并行打样；
   - `pre-veto` 与 `multi-blind-rank` 共用 `--ledger`。当前 `candidate_manifest` 的 `candidates` 按 `model_code + path` 唯一匹配，核对 `sha256` 与 `eligible_for_blind_rank=true`。重剪另存重验。不同基因、首帧、剪点或规格只作对照，静音与音画同出分池。

2. **`G1..G_m` · 基于双盲 RSI 缩小模型范围与 `0→1` 异构多模型协同态（Successive Halving & Pure 0→1 Collaboration）**：
   - 依据评委盲评排名与单科专长 `specialty_tags`，每轮将后 `50%` 弱势模型标记为 `ELIMINATED_PERMANENTLY`；
   - 若多模型存在正交互补长板（如模型 A 擅长纯文生干净器乐动机/角色母板，模型 B 擅长全曲混音总线/复杂物理运动，模型 C 擅长高性价比常规镜或后置超分），则在 `rhTV` 画布内通过 `canvas_edge_connect` 组建 **`100% 纯内生 0→1 异构协作 DAG`**；若单一旗舰全维领先，则收敛至 Top 1~2 旗舰正面对决。

3. **`G_{m+1}..G_win` · 冠军模型专属方言与控制旋钮深挖态（Champion Dialect & Knob Exploitation）**：
   - 模型池收敛至唯一 `ACTIVE_CHAMPION`（单模型或固定异构 DAG）后，停止跨模型发散；
   - 按 `Gene_A（光学/音色频响滚降）`、`Gene_B（同源母板/跨段调性恒定）`、`Gene_C（受力物理因果/演奏呼吸微律动）`、`Gene_D（空间声学与正向互补锚点）` 进化 `genome_G{k}.json`，并协同微调冠军模型原生旋钮（如 `styleWeight / weirdnessConstraint / audioWeight / negativeTags`）；
   - 冻结已验收锚点，仅重跑短板。为完整作品另建账本和 `candidate_manifest`，清单写明 `round_id / modality`，作品条目标 `full_length=true`。先 `pre-veto` 后 `blind-judge`，两次共用 `--ref --cand --ledger --model-code --round-id` 各项值。作品 ID 独立于原生型号，胜出不解除历史样本的复核。
   - 送评后保留账本与清单快照，裁决另存，按轮次和文件指纹关联。区分原生实测、多候选排名与全片对评。更新交付记录后重算校验和。

---

## 三、内环双盲评委（`Ephemeral Judge Subagents`）反照抄品质标尺

评委严禁考核“复刻品与原作某一帧动作或某一句旋律音高是否一模一样”，**必须以「同一流派/题材下的两件独立商业作品，哪一件达到了真人大师实拍/顶级录音室水准，哪一件露出了 AI 廉价破绽」为唯一准绳**：

- **五维权重（`1.0~5.0` 分）**：`axis_1_deep_texture (25% 光学/声学材质真实度与模拟滚降)`、`axis_2_identity_world (20% 角色/声线与空间调性恒定)`、`axis_3_physics_dynamics (20% 物理因果/演奏微律动与 Crest 动态起伏)`、`axis_4_structure_emotion (20% 叙事钩子/多幕曲式呼吸与感染力)`、`axis_5_sync_coherence (15% 瞬态同步/咬字清晰度与声场融合)`。
- **多候选赛马附加裁决（`multi-blind-rank`）**：对匿名候选集给出去偏总分排名、淘汰名单（`ELIMINATE`）、单科长板标签（`specialty_tags`）及**纯内生异构协作组队处方（`collaboration_prescription`）**。
- **先判资格再排名**。两序均否决则淘汰。单序否决或偏好相反（`SPLIT_DECISION`）进入 `review_required`，暂停晋级和减半。独立复核、记录结论并更新待复核状态后再参赛。仅双序均判同档才记 `TIE`。全片依照 `SKILL.md` 的 Phase 4 放行。

### Corpus Odd-One-Out Turing Arena

**K 真 + 1 创语料库双盲找假**用于定位可识别差异。先声明评的是原生作品还是用同一流程提取的工作流。后者只能反映提取和创作两条路径的差异。以下是实验协议，独立于双样本品质裁决。

1. **分库**。按原始来源及故事家族分组去重，同源切片、翻拍、改写归同组。先冻结训练、调优、独立留出三组。仅训练组拟合先验和动作索引，调优组比较版本。两者合称开发集。已用于提取先验的全部样本都算开发数据。留出集只做冻结版本验收，结果不回灌。有泄漏就重建留出集。
2. **出题**。创作者只见新题与开发集汇总，并在抽样前封存一份新作。独立主持人按题材、时长、规格匹配，从指定集合无放回抽 K 个不同来源。例，20 抽 4 真 + 1 新创，五选一。池不足则报告缺口。保留真实整秒剪辑、工整原作和节奏不规则的新作作困难对照。
3. **隔离**。主持人用同一转换器统一字段、单位与显示格式，移除模型名、路径、标题来源、时间戳、种子、调试字段与文件顺序线索。保留被测帧表的原有精度、动作和声音。随机置换后仅投放匿名副本。抽样种子、来源、哈希与槽位映射封存在评委和创作者均不可见处。若可读答案或样本格式泄漏，本轮作废。
4. **分层**。同一组分为仅时间线、仅剧情文本、仅母板与首帧、仅原声提示、完整工作流五场。各场重新编号打乱，独立无记忆评委再做反序复评。各自封卷后才揭盲。每份答卷交唯一选择、全体可疑度排序、置信度、定位证据、反证和替代解释。记录分歧。音频或音乐任务将视觉层换为对应编排层，缺失层标明未测。

**反事实复核（只在匿名诊断副本上操作）**

- 增设去文体联合场。全组共用同一套母板、首帧、画面与原声字段规则，统一数字写法、格位称谓和拟音句首。复查人物、空间、动作和听觉事实未变。对比完整 JSON 场，再单独只统一首帧或只统一拟音，定位哪一层改变排名。
- 在题材、镜数、动作可剪区间相容的一真一创间互换时间轴，保留双方剧情，重算总长、生成余量和所有冗余帧表。先单换一侧再双向交换，单换时用独立匹配的供体避免同场重复帧表。越界、损失关键接触或声尾就记不可比。新编号、新评委，封卷后由主持人按原案身份对照。混合样本只记录选择是否跟随时间轴或措辞迁移，不计正式命中率。

**判读与回修**

- 防整十帧号先区分镜长与切点。按同一时基记录每镜保留帧数 n、内部累计切点（剔除首尾）、生成可用帧数减 n 的余量。统计奇偶、整十、整秒与半秒倍数的镜长和切点占比，另报零余量、分位数、时长变异系数和相邻绝对跳幅。检查源帧率、抽帧步长、转码或探针量化造成的规律。
- 逐片报精确帧熵 H = −Σ p log₂ p、归一化 H / log₂(镜数) 和多尺度分箱熵（例如 5、15、30 帧同起点分箱）。镜数不足两镜的相邻量和归一化项记缺失。与同长度组比较，单项离群只复核。至少再找独立的动作、空间或声音证据。多个网格比例来自同一时间线，只算一类。
- 主持人另存逐来源时间精度档案，注明原生与编辑帧率、探针步长、补切、取整和片尾余量，未知项留空。对内部累计切点和非末镜镜长分别统计候选步长的余数直方图。例，30 fps 以 10 Hz 探测时常见 3 帧间隔，补切或换算可能破例。先按来源精度分层，再按片长、动作及相邻变化抽取切点，累计切点相减得镜长，末镜以总帧数减末切点并验可剪范围。不同来源不共用固定模数。
- 自动检查按作品输出镜长标准差、最大相邻跳幅、相邻等长对数除以相邻对数、最长与最短镜长比、首帧字符数分位数、各字段固定句首比例、有效叙事格数除以可用格数（扣除规定校验格）。另查情节转折与母板边界重合率。用同类训练作品的逐片分布给出参考区间，记录样本量与缺失项。样本过少只列原值，不能从当轮对照直接立阈值，精确帧熵最大也不代表节奏自然。
- 先定动作起势、接触、反应与声尾的可剪区间，再从相近动作和片长的经验分布取候选。保留自然整值、重复与长短差异。分别记录生成预算、实测动作入出点和保留区间。余量不足就重排或重拍，禁止整片凑秒、随机抖帧、强制奇偶交替或复制某片帧表。
- 防工整剧本套路时，去掉专名和道具名，将起因、目标、受阻、反应、后果按顺序对照开发集动作索引。连续多步同构先复查是否为必要工序，再改非必要冲突来源或后果。检查材料变形、器物来路、角色各自注意对象、声音遮蔽与余响。允许未获回应的动作和未回收的小事。母板余格用作参照，不能为填格添加情节。
- 区分用户指定结局与创作者自由选择。先写独立行动目标和场地里本就在用的物件，再按动作依赖分镜、装板。逐镜追踪持物位置、接触、数量和污渍。分层记录环境、接触、角色声音、人声与音乐的起止、远近和跨镜延续。只见提示词时标为拟音设计，不能声称测得峰值。若选票随某一层迁移，优先修该层并在新题复验。
- 每轮只改一类生成规则，用多道新题复测。按视图报告新作首选命中率、排名、真实样本误选数 / 真实曝光数及动作完整性、器物连续性、音画同步。强制单选时误选率与命中率联动。随机基线为 1/(K+1)，五选一为 20%。同题多视图和换序不算独立轮，按独立题组统计样本量与 95% 置信区间，复用来源时按来源聚类。单轮漏判、连胜或区间覆盖基线均不能证明无法识别。
- 按版本、题组、视图和评委保存选择、置信度、证据所属层与反证。多名独立评委先各自评分，预先确定题组汇总与平票规则。另报剧情自然度、实际生成成功数与尝试数。未出片记未测。仅在独立留出集复验稳定且质量未退步时报告改善，工作流诊断不能替代全片双盲放行。

---

## 四、外环元技能复盘与热进化代理（`Persistent Meta-Skill Subagent`）标准协议

**每一轮 `G_k` 的内环盲评完成后，必须立即执行外环 Skill 自审与本分支热更新**：

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py meta-skill-evolve \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT>
```

### Meta-Skill Subagent 四项强制复盘职责
1. **红线与控制失灵审计**：检查本轮 `Creator` 或脚本是否出现违背工业级初衷的行为（如试图上传原素材照抄、用 DTW/MSE 数学脚本排座次、漏测可用高优先级模型、被低码率缩水模型蒙混过关、或撞上未记录的模型 Schema/安全审查陷阱）。
2. **区分「单案参数」与「通用 Skill 进化」**：仅针对当前单个作品的具体镜头词或歌词修改归内环 `genome_G{k+1}.json`；跨选题普遍成立的模型规律、前置淘汰规则、异构连接范式或防呆拦截项，立即在本任务 `.skill_worktrees/aigc-reverse-forge` 内修补。
3. **验证上一轮 Skill 补丁实效（依托 Persistent Session 跨轮记忆）**：核验上一轮补丁在本轮是否生效，无效则主动精简修正。
4. **过 `validate-skill` 确定性元门禁、写入本任务 `rsi/*` 分支并收官提 PR**：
   - 修改仅发生在 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge`（`rsi/*` 独立分支），过 `validate-skill` 后自动 Commit 并推送 `origin/rsi/*`，同时生成 `workspace/rsi/hot_reload_skill_delta_latest.md` 置顶注入下一轮；
   - 整个任务在 Phase 5 收官时，调用 `skill-vcs submit-pr` 生成待审 PR（严禁尝试合并 `main`，只有人类所有者本人可通过 `aigc-skill-pr merge` 合入，详阅 [skill-git-governance.md](./skill-git-governance.md)）。
