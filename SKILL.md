---
name: aigc-reverse-forge
description: >-
  用于逆向分析视频、音频和音乐的创作机制，构建从文字起步的 RunningHub 工作流。支持多模型筛选、分工、导演盲评、跨轮复盘和多 Skill 通用规则优化。仅在任务隔离分支上迭代，禁止代理合入 main。
---

# AIGC Multi-Modal Reverse Forge v4.4

目标是换题后仍能独立创作同流派的作品。元 Skill 管理证据、评测、模型路由和跨轮变更。具体的流派选择、角色调度、声音设计与生成提示由相应内容 Skill 负责。

## 第零铁律

1. **纯内生生成。** 原作和衍生切片只作本地只读分析与盲评，严禁通过 `canvas_media_upload`、`upload_media`、本地路径或外链送入生成节点。所有视觉、声源与音乐锚点都要由画布内上游纯文生节点生成，用 `canvas_edge_connect` 连接。
2. **独立创作。** 禁止照搬原作的画面、波形或旋律。不得按 `Chroma DTW`、`PSNR`、`SSIM`、波形均方误差等相似度指标排名。对照时只评价与目标风格相关的感知质量。
3. **零 One-Shot 与零原话回填。** 提示词、返修消息、规则与先验不得写入特定试题的对象、样板句、数值特例或评语原文。复盘时回到实际输入和运行结果，抽取能在别的题材、主体与场景上检验的机制。
4. **隔离分支与人工合并。** 禁止代理直接修改、推送或合入 `main`。保留 `PreToolUse`、Git 进程检查和全局只读保护。仅人类所有者可合并。按[版本治理协议](./references/skill-git-governance.md)处理工作树与交付。

## Phase 0　绑定本次任务的版本

新任务按版本治理协议通过 `skill-vcs bootstrap` 同步并建立 `rsi/*` 分支。已绑定任务沿用指定工作树，核对路径和分支。后续命令使用该工作树下的 `scripts/multimodal_blind_arena.py`，下文记为 `$ARENA`。

## Phase 1–2　确定目标并只读取证

确认模态、题意、授权范围、交付规格和判定标准。按[多模型路由手册](./references/rh-multimodal-routing.md)建立候选池。提炼原作中的感知、物理与时间关系。预先分开调优来源和独立留测来源，记录证据范围。

## Phase 3　分工、盲评和跨轮复盘

按[三方协作与盲评协议](./references/codex-dual-subagent-prompts.md)分开执行。明确各方实际可见的材料和引擎。

- **创作者**用 `creator-step` 读取当前规范与题意，不能改规则。初轮 `G0` 通过 `canvas_model_search` 分页登记适用模型家族。`pre-veto` 检查原生规格，时长偏差超过 15%、近满幅削波占比超过 0.08% 或音乐峰均比低于 9.5 dB 的候选不得晋级。随后用 `multi-blind-rank` 对合格候选逐轮减半，按实测优势分工。
- **导演评委**只看匿名副本。`blind-judge` 对两份成片正反换序。`director-blind-judge` 在多份匿名作品或工作流中判断来源，每位评委独立评一次。工作流只支持预演设计。分开记录来源判断和品质证据，禁止凭字频、标点、帧号尾数或等价工程写法判别来源。
- **优化者**在每轮未达标后用 `skill-optimize`（兼容 `meta-skill-evolve`）对照完整裁决、实际产物与历史改动。先清理相互冲突或被程序覆盖的补丁。品质意见先对照同组原作与开发语料，原作普遍具备的特征不改成创作规则。评测归元 Skill，领域判断归内容手册，时间预算、输入关系和返修条件归控制它们的程序。差异和判词留在审计侧，创作者只重读当前规则。

```bash
python3 "$ARENA" skill-optimize --workspace "$WORKSPACE" --round-id "$ROUND" --verdict-file "$VERDICT"
```

## Phase 4　分别验证产物与规则

遵守[工业提示词与生成标准](./references/industrial-prompt-standard.md)。成片按 `1.0x` 原速硬切，只允许接缝微淡化和全片单一固定增益。视频与音频目标为 −18 LUFS，音乐为 −14 LUFS，真峰值不高于 −1 dBTP。

```bash
python3 "$ARENA" validate-prompts "$GENOME"
python3 "$ARENA" validate-canvas "$CANVAS"
python3 "$ARENA" validate-skill --skill-dir "$WORKTREE" --workspace "$WORKSPACE" --check-related-skills
```

依次核对提示词、生成链路与规则完整性。另行检查运行时组装的提示、修复路径和换题结果。静态校验通过不能证明作品质量。

## Phase 5　按授权交付

RunningHub（`rhTV`）只走 `billingScope.type=personal`，仅允许个人积分 `remainPoint`，不得消耗现金 `remainMoney`。导入生产画布后用 `canvas_node_estimate` 做连通性和费用预检。分别报告导入、实际生成与验片结果。分支交付用 `skill-vcs submit-pr` 向 GitHub 提交拉取请求，留给人类所有者审核合并。
