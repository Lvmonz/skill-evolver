# 离线验证单个 Skill、优化器和多包组合

本例用标准库解释每个 `SKILL.md` 的 JSON 规则。适配器在独立进程里分别模拟提案、执行、审查和选择，不调用模型或网络。它可以验证流程和计分，无法验证真实模型的技能发现能力、审查独立性或跨领域性能。

五个业务任务计划都用 `grading: exact`。执行请求每次只包含一个输入和运行所需的元数据，不传入答案、目标触发状态、样例编号或所属数据集。控制器负责将输出与期望值逐项比较，在训练证据中记录输入、期望、实际输出和轨迹。这里隔离的是请求内容，依然需要信任本机执行的适配器。

## 运行

从仓库根目录执行。用 `--backend copy` 将每个候选放进独立副本。下面的 `--allow-adapters` 会在本机执行 [adapter.py](adapter.py)，请只用于已核对的代码。

```bash
lab="$(mktemp -d)"
example=examples/offline
python3 scripts/evoctl.py init --workspace "$lab/task" --backend copy \
  --skill "$example/skill" --optimizer "$example/optimizer" --plan "$example/task.json"
python3 scripts/evoctl.py run --workspace "$lab/task" --allow-adapters
python3 scripts/evoctl.py init --workspace "$lab/meta" --backend copy \
  --skill "$example/optimizer" --plan "$example/meta.json"
python3 scripts/evoctl.py run --workspace "$lab/meta" --allow-adapters
printf 'Experiment directory: %s\n' "$lab"
```

## 读结果

每个任务分别提供训练、验证和测试样例。每组有一个带空格的键、一个大写键和一个不该触发的相邻请求。目标分数为 0.6，每次搜索最多提出一个候选。

| 试验 | 改动 | 预期封存测试结果 |
|---|---|---|
| 任务层 | 表头 Skill 新增 `strip` | 从 1/3 提升到 2/3，大写键仍失败 |
| 元技能层 | 训练用表头，验证用工单，测试用库存。允许优化器在修复任务时尝试 `casefold` | 原优化器把库存任务从 1/3 提高到 2/3，新优化器将同一任务从 1/3 提高到 3/3 |

在 `$lab/meta/result.json` 中，`seed_test` 和 `selected_test` 表示各版优化器带来的**净增量**，分别约为 1/3 和 2/3。两者之差约为 1/3。候选与原版都用相同的业务 Skill 和预算。候选目录下的 `test/inner-001-1/seed/test/source.json` 记录复用的原始基线文件及摘要。实验期间不替换源文件。元测试集只有一个任务，无法估计跨任务波动。

运行 `python3 scripts/evoctl.py run --workspace "$lab/meta"` 可重放已封存的结果。重新试验请创建新的实验目录。

## 联合试验

[联合计划](joint.json)给[仓库路由](depot.json)和[承运商分配](carrier.json)各一次修改机会。优化器在原有的表头、工单、库存任务上单独训练和评测。两组业务包互不复用。下面的 Git 后端只在临时目录建立本地快照。

```bash
lab="$(mktemp -d)"
python3 scripts/evoctl.py joint-init --workspace "$lab/joint" --plan examples/offline/joint.json --backend git
python3 scripts/evoctl.py run --workspace "$lab/joint" --allow-adapters
```

集成测试有五例，使用单包试验从未见过的输入。原版只能正确忽略运单追踪请求，得 1/5。每个业务包加上 `strip` 后可单独修复一例，两个包一起换才能正确解析同时带有仓库和承运商的订单。最后一例要求优化器找出能把观测值变成规范值的操作，只有启用 `casefold` 的版本能够通过。

| 参与集成测试的版本 | 预期得分 |
|---|---|
| 全部原版 | 1/5 |
| 仅换掉一个包，其他保持原版 | 2/5 |
| 只换两个业务包 | 4/5 |
| 两个业务包和优化器都更新 | 5/5 |

这五例用于检查组合行为和各包贡献。不要把它们计入任一业务包的独立终测成绩。
