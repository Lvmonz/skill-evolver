# skill-evolver v5.2

用留出的任务检验一条修改能否复用。既可以迭代业务 Skill，也可以评估优化器本身，或在同一目标下联合改进多个包。候选只写到独立工作区，实验候选不会覆盖安装。受管安装在每个新任务开始时检查并同步 GitHub main，随后使用该任务的独立快照。

| 目标 | 入口 |
|---|---|
| 新任务检查主干、离线启动与固定版本恢复 | [启动协议](references/startup.md) |
| 真实优化前先对齐用户目标与评判口径 | [阶段 0 与记录模板](references/alignment/README.md) |
| 让 Agent 使用本包 | [SKILL.md](SKILL.md) |
| 优化一个目标 Skill | [任务与实验计划](references/experiments.md) |
| 衡量优化器对陌生任务的帮助 | [元技能与 Skill∞ 方法](references/meta.md) |
| 多个业务包与优化器共同迭代 | [联合实验和送审条件](references/joint.md) |
| 为其他 Agent 接入执行、提案和独立审核 | [角色协议](references/roles.md) |
| 视频、声音、音乐的创作与盲评 | [AIGC 流程](references/aigc-workflow.md) |

## 从用户认可的结果开始

先请用户确认什么产物算好，再用公开的对照样例校准评分。若优化一份创作工作流，即使节点全通，也可能因为主角没有完成指定动作而失败。正式选版前核对用户确认的规则和实验计划，标准变化另建实验。见[领域示例](references/alignment/domain.md)。

这是 Agent 执行协议。独立的 `scripts/check_alignment.py` 核对记录和文件摘要，不验证人的身份或代替人工判断。直接调用旧版兼容的 `evoctl` 不会自动弹出确认。以下合成演示不需要真实业务确认。

## 跑一次联合实验

在 macOS 或 Linux 仓库根目录，用 Python 3.11+ 和 Git。无第三方 Python 依赖。以下命令会在临时目录创建本地工作树，运行仓库里的[演示适配器](examples/offline/adapter.py)，不会调用生成服务。

```bash
RUN="$(mktemp -d)/joint"
python3 -B scripts/evoctl.py joint-init --workspace "$RUN" --plan examples/offline/joint.json --backend git
python3 -B scripts/evoctl.py run --workspace "$RUN" --allow-adapters
python3 -B scripts/evoctl.py status --workspace "$RUN"
```

示例用两个查表 Skill 和一个优化器演示组合对照。[预期结果](examples/offline/README.md)为原版通过 1/5、组合通过 5/5。它只验证机制，不能作为实测收益送审。换成自己的计划后，先省略 `--allow-adapters` 逐项检查请求，确认授权后再运行可信脚本。

## 维护

`make check` 校验 Skill 并跑离线测试，可用 `make check PYTHON=python3.12` 指定解释器。无 Make 时使用下列命令。

```bash
python3 -B scripts/multimodal_blind_arena.py validate-skill --skill-dir .
python3 -B -m unittest discover -s tests -v
```

参见[版本来源与缺口](docs/inventory.md)、[执行与数据边界](docs/architecture.md)、[可选工具和权限](docs/vendors/README.md)、[Git 治理](references/skill-git-governance.md)。合并、发布、安装和计费操作要分别授权。
