---
name: aigc-reverse-forge
description: 通用多模态 AIGC（视频 / 音频 / 音乐）从 0 到 1 工业级生成生产线逆向、全目录可用模型广谱扩筛与异构协同收敛、音乐模态 100% 纯人类听觉与编曲旋律设计逆向（零工程报表蒙眼盲听图灵捉鬼）、基于 Codex CLI (gpt-6.3-astra Persistent Mode) 的「每次使用先从 GitHub 拉新本地 main → 独立分支 Worktree 内环对抗 & 外环 Meta-Skill 自进化 → 完工向 GitHub 提 PR（三重 Hook 禁止一切 Agent 合入 main）」双环 RSI 工作流及 RunningHub 画布自动导出 Master Skill（v4.4）。
---

# AIGC Multi-Modal Reverse Forge v4.4（纯内生 0→1 生产线逆向 × 音乐纯人类听觉图灵范式 × GitHub 分支自进化）

---

## 第零铁律：什么是「工业级 AIGC 工作流」（反照抄第一性原理 · 最高红线）

> **我们逆向的是「输入任意新选题文本（顶层 `topic`），就能从 0 到 1 稳定产出与参考大师/原作同档商业品质的可复用 AIGC 工业生产线」，绝不是「把原片/原曲喂给参考节点去像素级/旋律级照抄翻唱」，更不是「盯着频谱仪分贝数凑工程报表」！**

全生命周期必须死守 **三条一票否决红线**：
1. **绝对禁止上传原素材及其衍生切片上云（Zero Reference-Asset Injection）**：
   - **严禁**调用 `canvas_media_upload` / `upload_media` 将原参考视频、原图、原音频，或从原资产提取的**截帧、深度图、人声干声、纯伴奏分轨（如 Demucs `other.wav`）**上传喂给任何生成节点（如 `Suno Inspo`、`Mureka Extend`、`Img2Img`、`I2V`、`Voice Clone`）！
   - 多模型协作所需的任何上游媒体锚点（角色定妆卡、六宫格母板、参考音色、器乐动机），**必须 100% 在同画布内由上游纯文生节点从 0 到 1 原生生成并通过 `canvas_edge_connect` / `inputs.add` 连线驱动**，换题仅替换顶层 `topic` 文本即可一键量产。
2. **严禁像素级/波形级/旋律级照抄（Anti-Cloning Law）**：
   - 原作仅作本地只读规律学习与匿名品质盲评标尺（单作对标支持将获准对标的原词/剧本置于顶层 `topic` 做同文纯 `0→1` 盲评；多作歌手/导演风格语料库逆向则必须创作 100% 全新原创 `topic` 词曲/剧本参加 `K 真 + 1 创` 图灵捉鬼）；**严禁**使用 `Chroma DTW`、`PSNR / SSIM / 波形 MSE` 等照抄相似度指标排名！
3. **GitHub 云端主干同步与 Human-Only Merge 铁律（禁止任何 AI Agent 合入或直改 `main`）**：
   - 本 Skill 权威仓库托管于 GitHub（`https://github.com/Lvmonz/aigc-reverse-forge`），本地主干受 **Agent `PreToolUse` Hook + Git `pre-push/pre-commit` 进程树 Hook + OS `0555` 只读锁**三重保护；
   - **所有 Agent 每次使用本 Skill 时**：必须第一时间执行 `Phase 0: skill-vcs bootstrap` 从 GitHub 拉取更新本地 `main` 并切出独立分支 `.skill_worktrees/aigc-reverse-forge`（`rsi/*`），在分支内热进化，Phase 5 运行 `skill-vcs submit-pr` 向 GitHub 提 PR（详阅 [GitHub 协同与 Human-Only Hook 协议](./references/skill-git-governance.md)）。

---

## 核心双环持久态 + 音乐纯人类听觉图灵架构总览

```text
[Phase 0: skill-vcs bootstrap → 从 GitHub pull 最新 main → 切出本任务独立 Worktree 分支 rsi/<slug>]
          ↓
[Phase 1 & 2: 前沿路由调研 + 原作只读解构（音乐模态严守「100% 纯人类听觉与编曲旋律唱腔视角」，废除频谱分贝凑指标）]
          ↓
[Phase 3: Codex 6.3 Persistent Mode 三代理双环对抗与分支内热进化闭环]
   ├─ 【内环 · Persistent Creator (creator-step)】：G0 全目录模型广筛 → pre-veto 底线防坏片 → 纯内生 0→1 异构协同与冠军深挖
   ├─ 【内环 · Ephemeral Blind Judges】：
   │    ├─ 单参考作模式 (multi-blind-rank / blind-judge --verify-only)：正反双序匿名品质对抗
   │    └─ 多作语料库模式 (odd-one-out-turing)：K真+1假 连续 N 轮纯听觉蒙眼捉鬼（严禁向音乐评委喂客观声学探针表或频谱图！）
   └─ 【外环 · Persistent Meta-Skill Subagent (meta-skill-evolve)】：每轮在 .skill_worktrees 内热修补通用控制盲区 → validate-skill → 即时热注入下一轮
          ↓
[Phase 4 & 5: validate-prompts & validate-canvas 全图 DAG 终检 → 导出 rhTV 0 积分精简可换题画布 → skill-vcs submit-pr 提交 GitHub PR]
```

---

## 标准六阶段执行协议（SOP）

### Phase 0：每次使用先从 GitHub 更新本地 `main` 并检出独立 Worktree 分支（必做第一步）
```bash
python3 /Users/jackchi/.gemini/config/skills/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  skill-vcs bootstrap --workspace <WORKSPACE_ROOT> --task-slug <modality>-<topic_slug>
```
此后本任务全部文档读取、脚本调用与自进化一律使用 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/` 下的副本！

### Phase 1：前置前沿生成与评测最佳实践调研
识别模态（`video` / `audio` / `music`）与评测模式（单作双盲对决 vs 多作语料库 `K 真 + 1 假` 图灵盲测），对照本 Worktree 下 [RH 全目录扩筛与纯内生多模型协作路由手册](./references/rh-multimodal-routing.md) 落盘 `workspace/rsi/best_practices_init.md`。

### Phase 2：原作只读解构（0 素材切片进入生成流 · 音乐模态强制纯人类听觉与音乐设计视角）
- **音乐模态（100% 纯人类听觉与跨流派通用音乐制作视角 · 严禁工程频谱应试化）**：**禁止**用频谱滚降斜率、频段分贝比等物理仪表数字指导音乐创作！Creator 必须像真人音乐制作人一样，仅凭真耳试听与乐理词曲分析提炼跨曲风通用的四维音乐设计基因：① **作曲调式与旋律动机**（调性/调式色彩、和声进行张力、主歌乐句呼吸与副歌记忆点 Hook 走向）；② **词作结构与声调韵律**（句式长短律动、韵脚开合度及语言声调/重音与旋律音高的自然咬合）；③ **编曲配器与声部动态对话**（前奏引子、主歌减法留白、预副歌能量铺垫、副歌织体绽放、器乐间奏应答对话、桥段对比收放与尾奏克制收束）；④ **人声/主奏演绎细节**（音色特质、起音咬字与呼吸气口、换声区真假声过渡方式、和声层次与情绪叙事张力）。
- **视频 / 拟音模态**：提炼景别运镜节奏、施力-受力物理因果链、自然光影质感与空间声场层次。

### Phase 3：Codex Persistent Mode 三代理双环对抗与分支热进化
严格遵守 [Codex Persistent 三代理协议](./references/codex-dual-subagent-prompts.md)：

1. **内环 · `Creator Persistent Agent`（全模型广筛 → 缩小包围圈与纯内生异构协作 → 单点打穿）**：
   - **`G0` 全可用模型扩筛**：分页拉全 `mcp__rhTV__canvas_model_search(type=..., all=true)` 全部 `available=true` 模型家族，按 `P0 / P1 / P2` 登记入 `workspace/rsi/model_tournament_ledger.json`；构建通过 `validate-prompts` 的 `genome_G0.json`（歌词槽严禁混入英文制作指令），按实时 Schema 广谱实测各异构家族；
   - **前置底线防坏片检查（`pre-veto`）**：拦截空文件、严重数字削波破音、中途腰斩断歌或低码率残次流（原创音乐/语料库风格逆向启用 `--human-ear-mode`，不以机械参考曲时长百分比或频谱分贝卡死自然编曲表达）；
   - **`G1..G_win` 纯内生异构协作与音乐设计深挖**：在 `rhTV` 个人积分通道（`billingScope: {type: "personal"}`，首单前后核验仅扣 `remainPoint` 且 `remainMoney` 零消耗）择优组建 **`100% 0→1` 异构多模型协作 DAG** 或锁定冠军旗舰；保持 `1.0x` 原速与单一固定线性增益（视频/音频 `-18 LUFS`，音乐 `-14 LUFS`，`-1.0 dBTP` 无压缩防削波保护），针对评委听出的**唱腔、旋律、编曲声部与咬字破绽**迭代音乐设计与原生旋钮直至通关。

2. **内环 · `Ephemeral Blind Judge Subagents`（零记忆蒙眼双盲对抗）**：
   - **单作对标**：扩筛用 `multi-blind-rank --ledger`，决胜用 `blind-judge`（音乐支持 `--pure-human-ear` 剥离物理探针与频谱图）并在放行前执行 `blind-judge --verify-only` 离线密码学核验；
   - **多作语料库图灵捉鬼（`odd-one-out-turing`）**：每轮随机抽取 `K` 首真人无损原作 + `1` 首 AI 新作匿名混排，**严禁向评委提供任何客观声学探针数字或频谱图（100% 蒙眼纯耳盲听）**，唯有连续 `N` 轮（如连续 5 轮 3 选 1）评委全部抓错人（`0/N` 被识破）方可通关！

3. **外环 · `Persistent Meta-Skill Subagent`（每轮必跑 · 独立分支热进化）**：
   ```bash
   python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
     meta-skill-evolve --round-id rsi_G{k} --workspace <WORKSPACE_ROOT>
   ```
   仅在 `.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）修补**在所属细分 AIGC 赛道（如整个音乐赛道、整个视频赛道或整个配音赛道）跨流派/跨题材普遍成立的通用规律**（严禁写入单案歌手名、作品名，亦严禁把仅适用于单一窄流派/单一题材的配器或镜头定制特征固化进全局 Skill！），过 `validate-skill` 自动 commit 并置顶热注入下一轮 `creator-step`。

### Phase 4：通关放行、纯内生全图 DAG 校验与提示词终检
达成决胜双盲胜出（或语料库连续 `N` 轮纯听觉图灵盲测 `100%` 零识破通关）后：
1. 运行 `validate-prompts <final_genome.json>` 校验 [工业级提示词标准](./references/industrial-prompt-standard.md)；
2. 运行 `validate-canvas <exported_canvas.json>` 全图拓扑回溯校验 **0 外部素材上传、所有媒体边 100% 溯源至同画布纯文生根节点**。

### Phase 5：导出 `rhTV` 精简可换题生产画布 + 向 GitHub 提交 Pull Request（`submit-pr`）
1. 在 `rhTV` 个人空间（`0` 积分纯搭建不自动扣费）新建精简可换题生产画布（含一键换题量产指南并过 `canvas_node_estimate` 预检）；
2. **强制收官动作 —— 推送 `rsi/*` 分支并向 GitHub 提交 PR，严禁尝试合并 `main`**：
   ```bash
   python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
     skill-vcs submit-pr --workspace <WORKSPACE_ROOT> --track <general|music|video|audio> \
     --title "<所属细分 AIGC 赛道的通用控制升级摘要>" \
     --rationale "<赛道级控制盲区根因、跨流派/跨题材泛化性自证（Counterfactual Test）与本场盲测通关实证>"
   ```
