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
