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
   - 逆向验收默认把可用的原歌词、台词或剧本与标题放入顶层 `topic`，各路线共用同一正文。换题测试单独记录。原媒体只读取证，严禁向 `rhTV` 上传原片、原声、分轨或截帧。所有媒体输入都要追溯到同画布纯文生节点。
   - 构建不绑定单一模型私有黑话的通用基因组 `genome_G0.json`（必过 `validate-prompts`），在魔鬼测试切片（Canary Anchor）或省流全曲档上对池内各异构模型家族尽可能广泛地并行打样；
   - 登记正式原件的 `raw_sha256`。同文对标在本轮验收记录和参赛项的 `text_contract` 同步 `mode=same_text`、`title`、`clean_body_sha256`，排名显式传账本的 `--round-id`。各关传原件和约定的 `--min-mp3-kbps`，转成 WAV 后不能反证原码率。存档另跑 `pre-veto`，省略 `--ledger`，只记风险。

2. **`G1..G_m` · 基于双盲 RSI 缩小模型范围与 `0→1` 异构多模型协同态（Successive Halving & Pure 0→1 Collaboration）**：
   - 依据评委盲评排名与单科专长 `specialty_tags`，每轮将后 `50%` 弱势模型标记为 `ELIMINATED_PERMANENTLY`；
   - 若多模型存在正交互补长板（如模型 A 擅长纯文生干净器乐动机/角色母板，模型 B 擅长全曲混音总线/复杂物理运动，模型 C 擅长高性价比常规镜或后置超分），则在 `rhTV` 画布内通过 `canvas_edge_connect` 组建 **`100% 纯内生 0→1 异构协作 DAG`**；若单一旗舰全维领先，则收敛至 Top 1~2 旗舰正面对决。

3. **`G_{m+1}..G_win` · 冠军模型专属方言与控制旋钮深挖态（Champion Dialect & Knob Exploitation）**：
   - 模型池收敛至唯一 `ACTIVE_CHAMPION`（单模型或固定异构 DAG）后，停止跨模型发散；
   - 按 `Gene_A（光学/音色频响滚降）`、`Gene_B（同源母板/跨段调性恒定）`、`Gene_C（受力物理因果/演奏呼吸微律动）`、`Gene_D（空间声学与正向互补锚点）` 进化 `genome_G{k}.json`，并协同微调冠军模型原生旋钮（如 `styleWeight / weirdnessConstraint / audioWeight / negativeTags`）；
   - 执行 **Selective Re-generation**（冻结高分上游锚点与高分段落，每轮仅定点重跑暴露破绽的 `1~2` 个短板节点），直至 `blind-judge` 赢得对抗！

---

## 三、内环双盲评委（`Ephemeral Judge Subagents`）反照抄品质标尺

评委只比较独立制作的品质。共用文本时考察咬字、重音、呼吸、表演和编排。平台文本回读只证明输入一致，重复段、密字句与尾声须实听，未核实逐字演唱时如实标明。文本相同不加减分，严禁按逐帧、逐音符重合或 Chroma DTW、PSNR、SSIM、波形 MSE 排名。

- **五维权重（`1.0~5.0` 分）**：`axis_1_deep_texture (25% 光学/声学材质真实度与模拟滚降)`、`axis_2_identity_world (20% 角色/声线与空间调性恒定)`、`axis_3_physics_dynamics (20% 物理因果/演奏微律动与 Crest 动态起伏)`、`axis_4_structure_emotion (20% 叙事钩子/多幕曲式呼吸与感染力)`、`axis_5_sync_coherence (15% 瞬态同步/咬字清晰度与声场融合)`。
- **只用标准匿名考场**。路径和提示均隐藏模型、原作身份与正反序。逐对评审，最多并行两场。缺评、占位或超时（`ARENA_JUDGE_TIMEOUT_SEC` 默认 300）换新沙箱，最多 3 次。缺评或单场硬否决时停止减半。
- **两侧全长连续审看或审听**。音频只加固定增益。任一 WAV 超过 10 MiB，两侧均用去元数据的 320 kb/s MP3 试听，探针取转码前 PCM。音频评委用 medium，分窗听至末尾，高频与空间须另用双声道原采样率复听。
- **热更新前核验决胜记录**。用评审版 `blind-judge --verify-only` 传原模态、原件、码率档、裁决的 `--round-id` 和 `--out-dir`。缺凭据或破盲须重评。`pool_ranking` 和 `last_pool_result` 仅记录池内结果。`acceptance_by_round` 中的 `final_verdict` 单独登记，未决或未通过时不得沿用旧胜出结论。
- **决胜与离线核验均仅在放行时退出 0**。须双场均无硬否决，且 `debiased_overall_gsb` 为 `REMAKE_BETTER / TIE / REMAKE_EDGE_OR_TIE`。一胜一负记 `SPLIT`。保留有效负判，按短板改进。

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
