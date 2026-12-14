---
name: aigc-reverse-forge
description: 通用多模态 AIGC（视频 / 音频 / 音乐）从 0 到 1 工业级生成生产线逆向、全目录可用模型广谱扩筛与异构协同收敛、基于 Codex CLI × Antigravity CLI (agy) 的「创作者 + 导演视角双盲评委 + 全局 SKILL 归因泛化优化代理」三 Subagent 对抗自进化（严禁 One-Shot 硬编码、跨轮失效复盘、每次拉新 GitHub main 切独立 Worktree 分支、完工提 PR 且三重 Hook 禁止一切 Agent 合入 main）及 RunningHub 画布自动导出 Master Skill（v4.4）。
---

# AIGC Multi-Modal Reverse Forge v4.4（纯内生 0→1 生产线逆向 × 导演视角盲评 × 全局多 Skill 归因泛化自进化）

---

## 第零铁律：工业级 AIGC 工作流与底层泛化四大红线（最高宪法）

> **我们逆向与进化的目标是「输入任意新选题文本，就能从 0 到 1 稳定产出与参考作同档大师品质的可迁移 AIGC 工业生产线与通用创作 Skill」，绝不是「垫原素材照抄」或「把历次评委挑刺硬编码成一次性错题本」！**

全生命周期必须死守 **四条一票否决红线**：
1. **绝对禁止上传原素材及其衍生切片上云（Zero Reference-Asset Injection）**：
   - **严禁**调用 `canvas_media_upload` / `upload_media` 将原参考视频、原图、原音频，或本地提取的截帧、深度图、干声、分轨（如 Demucs `other.wav`）上传喂给任何生成节点（`Suno Inspo`、`Mureka Extend`、`Img2Img`、`I2V`、`Voice Clone`）！
   - 所有上游锚点（定妆卡、多宫格母板、参考音色、器乐动机）**必须 100% 在画布内由上游纯文生节点从 0 到 1 原生生成并通过 `canvas_edge_connect` 连线驱动**。
2. **严禁像素级/波形级/旋律级照抄（Anti-Cloning Law）**：
   - 原作仅作 **Phase 2 只读物理/声学规律取证** 与 **Phase 3 同流派导演级品质标尺**；**严禁**使用 `Chroma DTW`、`PSNR / SSIM / 波形 MSE` 等照抄指标排座次！
3. **零 One-Shot 与零评委原话直贴铁律（Zero One-Shot & Principle Generalization Law）**：
   - 任何提示词与关联规则文件中，**严禁写入具体单案的 One-Shot 正反例句、特定测试题道具/数字特例，严禁将评委单轮反馈原样拼接进创作提示词**！
   - 一切反馈必须经由 `Skill Optimizer Subagent` 执行 **「单案表象 → 结构性机制缺陷 → 规则文件适用域底层公理」三级抽象升维**，确保 100% 跨题材迁移泛化。
4. **GitHub 云端主干同步与 Human-Only Merge 铁律（禁止任何 AI Agent 合入或直改 `main`）**：
   - 权威仓库托管于 GitHub（`https://github.com/Lvmonz/aigc-reverse-forge`），本地主干受 **`PreToolUse` Hook + Git 进程树 Hook + OS `0555` 只读锁**三重保护；
   - 每次使用必先执行 `Phase 0: skill-vcs bootstrap` 拉新 `main` 并切出独立分支 Worktree（`.skill_worktrees/aigc-reverse-forge` 的 `rsi/*` 分支），收官运行 `skill-vcs submit-pr` 向 GitHub 提 PR，仅人类所有者本人可合并 `main`（详阅 [GitHub 协同治理协议](./references/skill-git-governance.md)）。

---

## 核心三 Subagent 导演对抗 + 全局多 Skill 归因泛化架构总览

```text
[Phase 0: skill-vcs bootstrap → 从 GitHub 拉取最新 main → 切出本任务独立 Worktree 分支 rsi/<slug>]
          ↓
[Phase 1: 前沿多模型协同架构与流派导演美学基线调研] → [Phase 2: 原作只读视听/物理/声学规律取证 (0 素材入生成流)]
          ↓
[Phase 3: 三 Subagent 职责分离对抗与跨 Skill 归因泛化闭环 (Codex gpt-6.3-astra × Antigravity CLI agy)]
   ├─ 【Subagent 1 · 创作者代理 (Creator Subagent: creator-step --creator-cli codex|agy|auto)】
   │    ├─ 仅读取干净通用的关联「内容创作 Skill」与画布路由规范执行 0→1 创作（严禁直读评委原始错题账本，严禁改规则文件）
   │    └─ G0 全可用模型扩筛 → 过 pre-veto 硬规格秒杀 → G1+ 连续减半组建 0→1 异构协作 DAG → 冠军专属方言与旋钮深挖
   │
   ├─ 【Subagent 2 · 导演视角双盲评委代理 (Director Blind Judge: blind-judge / director-blind-judge --judge-cli codex|agy|cross)】
   │    ├─ 独立只读零记忆沙箱（正反双序 / 跨家族四考场去偏），以「总导演脑内成片预演」视角评审：
   │    │    ① 风格美学气韵  ② 剧作钩子与叙事呼吸  ③ 角色灵魂与对手戏张力  ④ 镜头调度与动作物理可拍性  ⑤ 声画叙事融合
   │    └─ 严格执行「细枝末节豁免铁律」：严禁扣字数方差、标点分句、虚词频次、等价规格同义写法与帧余数微差！
   │
   └─ 【Subagent 3 · 全局 SKILL 归因与泛化优化代理 (Skill Optimizer Subagent: skill-optimize / meta-skill-evolve)】
        ├─ ① 全景发现：扫描识别本地任务关联的全部 Skill（如 RSI Skill + 内容创作 Skill）及各规则文件的适用领域边界
        ├─ ② 历史复盘：对照最近 N 轮评委反馈与迭代轨迹账本，核验前序迭代思路是否生效；未生效或摇摆则先复盘根因并清理无效旧补丁
        ├─ ③ 精准归因：将导演级短板精确归因至具体目标规则文件（评审/路由机制归 RSI Skill，叙事/角色/调度归内容创作 Skill）
        ├─ ④ 向上泛化：站在目标规则文件的完整通用场景提炼底层抽象规则（零 One-Shot、零单案名词硬编码）
        └─ ⑤ 全域巡检：确保每份规则文件在其适用域内高度通用精炼 → 过 validate-skill 双重元门禁 → 提交分支并热注入下一轮
          ↓ (循环直至导演双盲评委达成品质胜出 / 以假乱真收敛)
[Phase 4: 纯内生画布校验 (validate-canvas) + 零 One-Shot 工业提示词校验 (validate-prompts) + 技能通用性终检 (validate-skill)]
          ↓
[Phase 5: 导出 rhTV 精简分级生产画布 + 导出通用内容创作 Skill + 自动向 GitHub 提交 PR (skill-vcs submit-pr)]
```

---

## 标准六阶段执行协议（SOP）

### Phase 0：同步 GitHub 最新 `main` 并检出独立 Worktree 分支（必做第一步）
```bash
python3 /Users/jackchi/.gemini/config/skills/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  skill-vcs bootstrap --workspace <WORKSPACE_ROOT> --task-slug <modality>-<topic_slug>
```
自动快进更新本地只读主干并检出 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支），此后一律调用该 Worktree 下脚本与规范。

### Phase 1 & Phase 2：流派导演基线调研与原作只读视听取证
识别模态（`video` / `audio` / `music`）与风格流派，对照 [RH 全目录多模型协作路由手册](./references/rh-multimodal-routing.md) 建立候选池；对参考作执行只读视听结构、光学/声学动态与动作因果取证（0 素材切片进入生成流）。

### Phase 3：三 Subagent 导演对抗与全局多 Skill 归因泛化闭环
严格遵守 [三 Subagent 导演对抗与全局 Skill 归因泛化协议](./references/codex-dual-subagent-prompts.md)：

1. **`Subagent 1 · Creator Subagent`（纯规则驱动 `0→1` 创作与模型漏斗收敛）**：
   - **`G0` 广筛与 `pre-veto` 前置秒杀**：分页拉取 `mcp__rhTV__canvas_model_search(type=..., all=true)` 可用家族登记入账；生成候选先过 `pre-veto`（时长偏差 `>15%`、近满幅削波占比 `>0.08%` 或音乐峰均比 `<9.5 dB` 直接淘汰）。
   - **`G1..G_win` 异构协同与纯线性总装**：经 `multi-blind-rank` 减半淘汰，在 `rhTV` 个人积分通道（`billingScope: {type: "personal"}`，仅扣 `remainPoint`、`remainMoney` 零消耗）组建 **`100% 0→1` 异构协作 DAG**；成片总装死守 `1.0x` 原速硬切与单一固定线性增益（视频/音频 `-18 LUFS`，音乐 `-14 LUFS`）；支持 `--creator-cli codex|agy|auto` 异构引擎切换。

2. **`Subagent 2 · Director Blind Judge Subagent`（总导演视角抓大放小双盲评审）**：
   - 成片对评调用 `blind-judge`，多真一创工作流/作品盲审调用 `director-blind-judge`（均支持 `--judge-cli codex|agy|cross` 正反双序或跨家族四考场盲审）。
   - **导演视角评审准则**：只审决定最终成片观感的**美学风格纯度、开场钩子与叙事呼吸、角色性格生命力与互动化学反应、镜头机位与单镜时长-动作承载匹配度、声画空间叙事**；**强制豁免**字数标准差、标点符号、虚词计数、等价同义规格写法与帧号尾数模数等细枝末节，严禁跑文本字频统计脚本代替导演审片！

3. **`Subagent 3 · Skill Optimizer Subagent`（跨 Skill 规则归因、跨轮失效复盘与去 One-Shot 泛化）**：
   - **每轮盲评未达标后必跑**（同时纳管本任务 `RSI Skill` 与业务侧 `Content Creation Skill`）：
     ```bash
     python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
       skill-optimize --round-id rsi_G{k} --workspace <WORKSPACE_ROOT> \
       --verdict-file <本轮评委裁决JSON>
     ```
     （兼容别名 `meta-skill-evolve`）。
   - 自动发现本地关联的所有 Skill 与规则文件 → 读取最近 `N` 轮评委反馈与 `skill_optimization_trajectory.jsonl` 复盘前序迭代是否生效（失效则先清理回滚旧补丁）→ 将本轮导演级短板精确归因到具体规则文件 → 按该文件的通用业务域抽象为**零 One-Shot**底层规则 → 全文件通用性巡检并过 `validate-skill` 硬门禁（失败原子回滚）→ 自动在 `rsi/*` 分支提交推送并热生效于下一轮！

### Phase 4：双盲放行、纯内生画布校验与零 One-Shot 通用性终检
1. 运行 `validate-prompts <final_genome.json>` 校验 [工业级提示词与零 One-Shot 标准](./references/industrial-prompt-standard.md)；
2. 运行 `validate-canvas <exported_canvas.json>` 硬校验画布 **0 外部原素材上传、100% 纯内生 `0→1` 闭环**；
3. 运行 `validate-skill --workspace <WORKSPACE_ROOT> --check-related-skills` 确认所有关联规则文件零单案硬编码、零 One-Shot 残留、高通用可迁移。

### Phase 5：导出 `rhTV` 精简生产画布 + 自动向 GitHub 提交 Pull Request（`submit-pr`）
1. 在 `rhTV` 个人空间（`0` 积分纯导入）生成精简生产画布并过 `canvas_node_estimate` 连通性预检；
2. 运行 `skill-vcs submit-pr --workspace <WORKSPACE_ROOT> --title "..." --rationale "..."` 推送 `rsi/*` 分支并向 GitHub 提交 PR 供人类所有者审核合入（严禁尝试合并 `main`）。
