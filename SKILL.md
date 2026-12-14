---
name: aigc-reverse-forge
description: 通用多模态 AIGC（视频 / 音频 / 音乐）从 0 到 1 工业级生成生产线逆向、全目录可用模型广谱扩筛与异构协同收敛、基于 Codex CLI (gpt-6.3-astra Persistent Mode) 的「每次使用先从 GitHub 拉新本地 main → 独立分支 Worktree 内环对抗 & 外环 Meta-Skill 自进化 → 完工向 GitHub 提 PR（三重 Hook 禁止一切 Agent 合入 main）」双环 RSI 工作流及 RunningHub 画布自动导出 Master Skill（v4.3）。
---

# AIGC Multi-Modal Reverse Forge v4.3（纯内生 0→1 生产线逆向 × GitHub 云端同步分支自进化 × Human-Only Merge Hook）

---

## 第零铁律：什么是「工业级 AIGC 工作流」（反照抄第一性原理 · 最高红线）

> **逆向对标验收默认使用相同的纯文本**。把用户提供或获准用于本次对标的原歌词、台词或剧本与标题放在顶层 `topic`，独立生成旋律、表演、声音与画面。换题量产只替换 `topic`，复用声学、光学和编排规则。正文不同时只比较同类制作质量，不得宣称通过同一文本的对标验收。

全生命周期必须死守 **三条一票否决红线**：
1. **绝对禁止上传原素材及其衍生切片上云（Zero Reference-Asset Injection）**：
   - **严禁**调用 `canvas_media_upload` / `upload_media` 将原参考视频、原图、原音频，或从原资产提取的**截帧、深度图、人声干声、纯伴奏分轨（如 Demucs `other.wav`）**上传喂给任何生成节点（如 `Suno Inspo`、`Mureka Extend`、`Img2Img`、`I2V`、`Voice Clone`）！
   - **所有媒体输入必须 100% 源于同画布纯文生节点**。角色、母板、音色和器乐动机等锚点只走画布连线。禁止用外部地址、素材 ID 或转写的逐帧、逐音符数据替代上传。
2. **严禁像素级/波形级/旋律级照抄（Anti-Cloning Law）**：
   - 原始音视频和图像仅供本地只读取证与匿名品质盲评。严禁用 `Chroma DTW`、`PSNR / SSIM / 波形 MSE` 等相似度指标排名。生成前核对正文一致性，不计分。
3. **GitHub 云端主干同步与 Human-Only Merge 铁律（禁止任何 AI Agent 合入或直改 `main`）**：
   - 本 Skill 权威仓库托管于 GitHub（`https://github.com/Lvmonz/aigc-reverse-forge`），本地发现路径（`~/.gemini/config/skills/aigc-reverse-forge` 等软链指向的 `aigc-reverse-forge-main`）受 **Agent `PreToolUse` Hook + Git `pre-push/pre-commit` 进程树 Hook + OS `0555` 只读锁**三重保护；
   - **所有 Agent 每次使用本 Skill 时**：必须第一时间执行 `Phase 0: skill-vcs bootstrap` **先从 GitHub 拉取更新本地 `main` 分支，再基于最新 `main` 切出独立 Worktree 分支（`.skill_worktrees/aigc-reverse-forge` 的 `rsi/*` 分支）进行自迭代，用完后在 Phase 5 运行 `skill-vcs submit-pr` 向 GitHub 提交 Pull Request**；除人类所有者本人外，任何 Agent 绝无权限合并 PR 或直推 `main`（详阅 [GitHub 协同与 Human-Only Hook 协议](./references/skill-git-governance.md)）。

---

## 核心双环持久态 + GitHub 分支自进化架构总览

```text
[Phase 0: 每次使用必跑 skill-vcs bootstrap → 先从 GitHub 自动 pull 更新本地 main → 再从最新 main 切出本任务独立分支 rsi/<slug>]
          ↓ (本地找 Skill，云端对标最新 main，单任务独立 Worktree 并发零干扰)
[Phase 1: DeepResearch 前沿多模型架构、源头去 AI 味物理手段与非对齐品质评测基线]
          ↓
[Phase 2: 原作只读物理/声学探针取证（提取可迁移导演/制作人配方，0 素材切片进入生成流）]
          ↓
[Phase 3: Codex 6.3 Persistent Mode 三代理双环对抗与分支内热进化闭环]
   ├─ 【内环 · 全模型广筛 → RSI 缩小包围圈 → 纯内生异构协同与单点深挖】
   │    ├─ 持久态创作代理 (Persistent Creator: creator-step / codex exec resume)
   │    │    ├─ G0 全量扩筛：扫描 rhTV 全部可用模型家族按优先级入池 → 统一通用物理基因组广谱实测
   │    │    ├─ G1 减半收敛与异构协作：过 pre-veto 硬淘汰 + 多候选盲评砍半 → 组建 0→1 异构多模型 DAG
   │    │    └─ G2..G_win 冠军深挖：锁定唯一冠军拓扑 → 模型专属方言 + 原生旋钮精调 + 短板节点定点重跑
   │    └─ 零记忆双盲评委 (Ephemeral Swap-Debiased Judges: Order 1 & Order 2 独立只读临时沙箱)
   │         └─ 同流派商业品质盲评（只考谁更像真人大师出品 vs 谁有 AI 破绽，不考像素/旋律重合度）
   │
   └─ 【外环 · 本任务 Worktree 分支内 Meta-Skill 复盘与即时热进化】(每轮 G_k 结束后必跑)
        └─ 持久态元复盘代理 (Persistent Meta-Skill Subagent: meta-skill-evolve / codex exec resume)
             └─ 仅在本任务 .skill_worktrees/aigc-reverse-forge (rsi/* 分支) 内修补通用控制盲区
                → 过 validate-skill 元门禁(失败自动 git checkout 回滚) → 自动 commit 并 push 到 GitHub rsi/* 分支
                → 生成本分支 git diff 热更新差量置顶注入 G_{k+1}，本任务即刻用新 SKILL 且不干扰其他并发 Agent！
          ↓ (循环 G0 → G1 → G2 ... 直至双盲评委裁决 TIE / REMAKE_EDGE_OR_TIE / REMAKE_BETTER 赢得对抗)
[Phase 4: 纯内生画布校验 (validate-canvas) + 工业级提示词六大标准硬校验 (validate-prompts)]
          ↓
[Phase 5: 导出 rhTV 精简分级生产画布 + 自动向 GitHub 提交 Pull Request (skill-vcs submit-pr) 供人类所有者本人合入 main]
```

---

## 标准六阶段执行协议（SOP）

### Phase 0：每次使用先从 GitHub 更新本地 `main` 并检出独立 Worktree 分支（必做第一步）
任何 Agent 在本地找到并激活本 Skill 后，在读取参考手册或开始任务前，**每次都必须先执行 `bootstrap` 同步 GitHub 最新 `main` 并切出独立工作分支**：
```bash
python3 /Users/jackchi/.gemini/config/skills/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  skill-vcs bootstrap --workspace <WORKSPACE_ROOT> --task-slug <modality>-<topic_slug>
```
- **第一步（自动执行）**：加锁从 `https://github.com/Lvmonz/aigc-reverse-forge.git` 拉取最新 `origin/main` 快进更新本地只读主干 `aigc-reverse-forge-main`；
- **第二步（自动执行）**：基于最新 `origin/main` 在 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge` 检出独立分支 `rsi/<slug>-<id>`（若同任务已有分支且干净则自动同步最新 `origin/main`），并注入 `pre-push / pre-commit` 防直推 `main` 钩子；
- **此后本任务全部参考文档读取与 CLI 调用一律使用 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/` 下的副本！**

### Phase 1：前置前沿生成与评测最佳实践调研
识别模态（`video` / `audio` / `music`）与流派，对照本 Worktree 下 [RH 全目录扩筛与纯内生多模型协作路由手册](./references/rh-multimodal-routing.md) 落盘 `workspace/rsi/best_practices_init.md`。

### Phase 2：原作只读无损取证（0 素材切片进入生成流）
- **视频**：测算切镜、景别递进、高光滚降 `P99-P90`、静止纹理沸腾度与施力-受力物理因果结构；
- **音频**：测算积分响度 `LUFS`、`Crest Factor`、`P95-P15` 动态跨度、空间反射尾音与呼吸韵律；
- **音乐**：测算 `BPM`、调式色彩、多幕配器加减法 `dB` 能量阶梯与高频模拟滚降斜率（分轨工具仅限本地只读测量规律，任何分轨文件严禁上传）。

### Phase 3：Codex Persistent Mode 三代理双环对抗与分支热进化
严格遵守 [Codex Persistent 三代理协议](./references/codex-dual-subagent-prompts.md)：

1. **内环 · `Creator Persistent Agent`（全模型广筛 → RSI 收敛与异构协作 → 单点打穿）**：
   - **`G0` 先区分登记与实测**。用 `mcp__rhTV__canvas_model_search(type=..., all=true)` 将全部 `available=true` 家族按 `P0 / P1 / P2` 写入 `workspace/rsi/model_tournament_ledger.json`，区分参赛路线、接力组件和未测候补。用 `validate-prompts` 检查 `genome_G0.json` 的共用内容和编译输入，按各模型实际字段打样。
   - **各下载原件跑 `pre-veto`，仅预先选定的正式样本参加 `multi-blind-rank`**。按约定档核验码率。时长偏差 `>15%`、固定增益后通道采样触顶比 `>0.08%` 或音乐峰均比 `Crest <9.5 dB` 判该样本不合格。真峰值（dBTP）单独记录。存档副本仅诊断稳定性，不替补、不改排名。
   - **`G1..G_win` 连续减半、纯内生异构协作与冠军深挖**：经 `multi-blind-rank` 每轮淘汰后 `50%` 模型，根据单科长板在 `rhTV` 个人积分通道（`billingScope: {type: "personal"}`，核验仅扣 `remainPoint` 且 `remainMoney` 零消耗）组建 **`100% 0→1` 异构多模型协作 DAG**；收敛至唯一冠军拓扑后精调专属方言与原生旋钮、定点重跑短板节点，保持 `1.0x` 硬切与单一固定线性增益（视频/音频 `-18 LUFS`，音乐 `-14 LUFS`）直至赢得双盲对抗。

2. **内环 · `Ephemeral Blind Judge Subagents`（零记忆双盲品质对抗）**：
   - 扩筛用 `multi-blind-rank --ledger`，决胜用 `blind-judge`。正反序均须匿名、全长审听或审看。漏评或泄露身份须重评，硬否决有分歧先复核，胜负票对冲不算平局。放行前用评审时的脚本执行 `blind-judge --verify-only`。

3. **外环 · `Persistent Meta-Skill Subagent`（每轮在本任务 Worktree 分支内复盘热进化并即时生效）**：
   - **每轮 `G_k` 盲评结束后必跑**：
     ```bash
     python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
       meta-skill-evolve --round-id rsi_G{k} --workspace <WORKSPACE_ROOT>
     ```
   - 持久态 `Meta-Skill Subagent` 仅在 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）内修补暴露的通用 Skill 控制漏洞 → 过 `validate-skill` 元门禁（失败自动 `git checkout` 回滚）→ **自动在 `rsi/*` 分支 Commit 并推送至 GitHub `origin/rsi/*`** → 下一轮 `creator-step` 自动置顶热注入该分支最新 Diff，**本任务立刻享受新 Skill，同时绝不干扰其他并发 Agent**！

### Phase 4：双盲胜出放行、纯内生画布校验与提示词六大标准终检
以同一原件、同一验收口径的最新有效决胜裁决为准。双场有效、`blind-judge --verify-only` 退出码为 0、`gate1_hard_veto.passed == true` 且 `debiased_overall_gsb` 为 `REMAKE_BETTER / TIE / REMAKE_EDGE_OR_TIE` 才放行。池内第一名或画布预检通过均不能替代决胜。
1. 运行 `validate-prompts <final_genome.json>` 校验 [工业级提示词标准](./references/industrial-prompt-standard.md)；
2. 运行 `validate-canvas <exported_canvas.json>` 硬校验画布 **0 外部原素材上传节点、100% 纯内生 `0→1` 闭环**。

### Phase 5：导出 `rhTV` 精简生产画布 + 自动向 GitHub 提交 Pull Request（`submit-pr`）
1. 在用户 `rhTV` 个人空间（`0` 积分纯搭建不自动扣费）新建精简生产画布（含 `00_使用与一键换题量产指南` 并过 `canvas_node_estimate` 预检）；
2. **强制收官动作 —— 推送分支并向 GitHub 提交 PR，严禁尝试合并 `main`**（若本分支产生了 Skill 进化 Commit）：
   ```bash
   python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
     skill-vcs submit-pr --workspace <WORKSPACE_ROOT> \
     --title "<提炼自本次逆向的通用控制升级摘要>" \
     --rationale "<通用控制盲区根因、跨选题普适性证明与本场双盲胜出实证>"
   ```
3. 向用户交付：精简画布 `Canvas ID` 与 `.json` 备份、双盲胜出成品、模型赛马账本 `model_tournament_ledger.json`、**GitHub Pull Request 链接（`https://github.com/Lvmonz/aigc-reverse-forge/pull/<N>`）**及积分明细。
