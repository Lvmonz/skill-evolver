# 一次可复核的 Skill 实验

真实优化先完成[阶段 0 的目标确认与样例校准](alignment/README.md)，再初始化正式实验。

从包根目录运行。使用 macOS 或 Linux 上的 Python 3.11+，Git 仅供 `--backend git` 使用。先看[演示代码](../examples/offline/adapter.py)。新目录必须放在所有输入 Skill 包之外。

## 先跑两条离线路径

```bash
LAB="$(mktemp -d)"
python3 scripts/evoctl.py init --workspace "$LAB/task" --skill examples/offline/skill --optimizer examples/offline/optimizer --plan examples/offline/task.json --backend git
python3 scripts/evoctl.py run --workspace "$LAB/task" --allow-adapters
python3 scripts/evoctl.py init --workspace "$LAB/meta" --skill examples/offline/optimizer --plan examples/offline/meta.json
python3 scripts/evoctl.py run --workspace "$LAB/meta" --allow-adapters
python3 scripts/evoctl.py status --workspace "$LAB/meta"
printf '%s\n' "$LAB"
```

演示只解释 Markdown 内的确定性 JSON 规则。两次 `review_candidate` 均只供流程验收。对照[预期读数](../examples/offline/README.md)，不要把它当作真实模型表现。离线单元测试用 `python3 -B -m unittest discover -s tests -v`。

## 换成自己的包

1. 固定可被反驳的目标。例子是“让路由 Skill 对新措辞仍选对队列，且查询类请求绝不误触发”。先写出负例、基线、预期增益、允许回退、最多候选数、环境和计费上限。先确定验证器与样本，再改包。
2. 从独立来源划分 `train`、`validation`、`test`。三组非空，训练集供诊断，验证集供选择，终测集只验收最后一个决定。程序拒绝重复编号和 JSON 完全相同的输入。人工再查重同源片段、同一用户会话、换名变体及近似样本。改完再看同一批终测就相当于用它调参，下一轮换一批。
3. 用下面的格式把计划保存到实验目录外。示例只说明格式，真实评测要覆盖更多独立来源、失败路径和历史能力。用包的实际目录，避免符号链接。`SKILL.md` 开头须有顶层 `name`。先检查私密信息、缓存和生成物，快照按文件名拦截部分敏感文件，无法判断文件内容是否敏感。
4. 运行 SKILL.md 的 `init` 和 `run`。`task` 默认以当前控制器所在的 Skill 为优化器，`--optimizer` 可指定别的完整包。无适配器时按[角色交接](roles.md)逐项完成请求并重跑 `run`。宿主可驱动这个循环直至停止，不依赖聊天记忆。
5. 采用前核对 `selection.json` 与 `result.json`。回看 `iterations/i000/decision.json`、子目录内的 `proposal.json`、`assessment.json`、`review/` 和各组 `score.json`。记录未覆盖样本、失败原因和真实开销。保留原始工作区，不把它提交到仓库。

```json
{
  "kind": "task",
  "goal": "只处理派单，输出队列代码。其他请求由宿主返回空值",
  "grading": "exact",
  "execution": {"runner": "native", "revision": "frozen-1", "temperature": 0},
  "budget": 4, "width": 2, "patience": 2, "repeats": 2,
  "target": 0.9, "min_gain": 0.05, "max_regression": 0,
  "splits": {
    "train": [{"id": "a", "input": "给我派一位水管工", "expected": "PLUMBING"}],
    "validation": [
      {"id": "b", "input": "洗手盆下漏水，派人来修", "expected": "PLUMBING"},
      {"id": "c", "input": "查一下上次账单", "expected": null, "activate": false, "critical": true}
    ],
    "test": [
      {"id": "d", "input": "厨房龙头失灵，请安排维修", "expected": "PLUMBING"},
      {"id": "e", "input": "师傅还有多久到", "expected": null, "activate": false, "critical": true}
    ]
  }
}
```

## 计划字段和边界

| 字段 | 含义 |
|---|---|
| `kind`、`goal`、`budget`、`splits` | 必填。`task` 评业务包，`meta` 评改进方法。预算是提交的候选总数上限，审核拒绝、空修改同样计数。空白预留目录不计。 |
| `width`、`patience` | 每次 1 或 2 个候选，默认 2。所选分数连续未刷新最高值的轮数上限默认 3。允许主动停止和回溯。 |
| `repeats`、`timeout` | 每例默认 1 次。单次适配器进程默认 120 秒。进程超时中断实验，执行者报告的单个任务超时按 0 分处理。 |
| `target` | 可省略。业务分 0 到 1，元技能净增量 −1 到 1。验证达到目标可停止搜索。送审时验证和终测均须达标。 |
| `min_gain`、`max_regression` | 均默认 0。平均改善必须为正且达到最小幅度。普通案例下降不得超过容忍值，`critical: true` 案例不允许下降。 |
| `grading` | `task` 可用 `exact`，由控制器比对 JSON 输出和 `expected`，忽略对象键顺序，保留类型与数组顺序。默认 `external`，由独立验证方给 0 到 1 的奖励。 |
| `activate` | 业务案例默认期望触发。相邻负例设 false。未知激活状态、与期望不符都阻止候选晋级。 |
| `execution`、`adapters` | 可选对象。前者是传给各角色的公开运行约定，后者将角色映射到相对计划文件或绝对路径的 Python 脚本。不要写入答案、凭据或私密材料。 |
| `inner_budget` | 仅 `meta` 必填，覆盖每个业务计划自己的候选上限。读[元技能评测](meta.md)。 |
| `protected_texts` | 可选非空字符串列表，供本机检查候选是否抄写样本、私有标识或评语。保存在私有实验目录，不进入角色请求。不要填凭据。 |

## 如何判断证据

每例先平均所有重复，再对各例等权平均。按同一案例求新旧差，报告均值、逐例变化、胜负平及案例间差值的标准误 `paired_case_se`。单例时标准误为空。重复采样不能增加独立任务数。标准误只描述波动，不能单凭它宣称显著性。

对比当前父版和最初版本，关键回退、超限回退、激活异常或验证器错误不能用平均分弥补。验证平分时，即使独立评审指出具体进展，也必须有新的训练轨迹证明至少一例改善且守住约束。此类版本只可继续探索。选定一个版本后先写 `selection.json`，只对原版和所选版本开启终测。不得根据终测再改选。

`review_candidate` 表示相对原版在验证和终测都实质改善、符合数值目标及约束，可以送审。`retain_seed` 表示保留原版，`skill_dir` 仍指向实际被测的版本。`target_met` 仅指数字，未声明则为 null。看 `guard_failures` 和逐项得分判断失败，`test_valid` 仅代表测量能否比较。无论结果如何都不会自动部署。

## 恢复和隔离

`init` 固定输入快照、计划、适配器脚本摘要和本控制器代码摘要。`run` 独占实验锁，从已验证回执重建进度。完整实验用不带 `--allow-adapters` 的 `run` 复核，无需再次调用模型。`status` 只查看最近进度。代码、冻结包或回执发生变化时停止，保留证据并另建实验。

`copy` 为默认独立副本。`git` 用实验内的本地仓库建立分离的 Git worktree，包含父版未提交的有效包内容，与用户仓库的索引和远端隔离。缓存、Git 元数据及顶层运行目录按 [evo_store.py](../scripts/evo_store.py) 排除。快照和哈希防误改，不提供防恶意进程的权限隔离。需要真正盲测时，由受信任的调度器在隔离环境只投递必要字段和候选副本，保证执行者读不到计划、标签和其他试验。详见[操作边界](skill-git-governance.md)。
