---
name: aigc-reverse-forge
description: 通用多模态 AIGC（视频 / 音频 / 音乐）从 0 到 1 工业级生成生产线逆向、全目录可用模型广谱扩筛与异构协同收敛、基于 Codex CLI (gpt-6.3-astra Persistent Mode) × Antigravity CLI (agy) 异构双引擎创作与跨家族双盲评审的「每次使用先从 GitHub 拉新本地 main → 独立分支 Worktree 内环对抗 & 外环 Meta-Skill 自进化 → 完工向 GitHub 提 PR（三重 Hook 禁止一切 Agent 合入 main）」双环 RSI 工作流及 RunningHub 画布自动导出 Master Skill（v4.3）。
---

# AIGC Multi-Modal Reverse Forge v4.3（纯内生 0→1 生产线逆向 × GitHub 云端同步分支自进化 × Human-Only Merge Hook）

---

## 第零铁律：什么是「工业级 AIGC 工作流」（反照抄第一性原理 · 最高红线）

> **我们逆向的是「输入任意新选题文本，就能从 0 到 1 稳定产出与参考作同档大师品质的可复用 AIGC 工业生产线」，绝不是「把原片/原曲喂给图生视频或音频参考节点去像素级/旋律级照抄翻唱」！**

全生命周期必须死守 **三条一票否决红线**：
1. **绝对禁止上传原素材及其衍生切片上云（Zero Reference-Asset Injection）**：
   - **严禁**调用 `canvas_media_upload` / `upload_media` 将原参考视频、原图、原音频，或从原资产提取的**截帧、深度图、人声干声、纯伴奏分轨（如 Demucs `other.wav`）**上传喂给任何生成节点（如 `Suno Inspo`、`Mureka Extend`、`Img2Img`、`I2V`、`Voice Clone`）！
   - 多模型协作所需的任何上游锚点（角色定妆卡、六宫格母板、参考音色、器乐动机），**必须 100% 在画布内由上游纯文生节点从 0 到 1 原生生成并通过 `canvas_edge_connect` 连线驱动**，确保改一个选题词即可一键量产全新作品。
2. **严禁像素级/波形级/旋律级照抄（Anti-Cloning Law）**：
   - 原作仅作 **Phase 2 只读物理/声学规律取证** 与 **Phase 3 同流派商业品质双盲标尺**；**严禁**使用 `Chroma DTW`、`PSNR / SSIM / 波形 MSE` 等照抄指标排座次！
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
[Phase 3: Codex 6.3 × Antigravity CLI (agy) 异构双引擎三代理双环对抗与分支内热进化闭环]
   ├─ 【内环 · 全模型广筛 → RSI 缩小包围圈 → 纯内生异构协同与单点深挖】
   │    ├─ 持久态创作代理 (Persistent Creator: creator-step --creator-cli codex|agy|auto)
   │    │    ├─ Codex CLI (gpt-6.3-astra): 原生音视频理解 + rhTV 画布编排与模型赛马主控
   │    │    ├─ Antigravity CLI (agy: claude-opus-5-5-high / gemini-4-hydrogen-xhigh): 当 Codex 文案/剧作/Workflow 编排出现套路化或连续被识破时接管创作，消除同源文风指纹
   │    │    ├─ G0 全量扩筛 → G1 过 pre-veto 硬淘汰 + 盲评砍半组建 0→1 异构 DAG → G2..G_win 冠军专属方言与旋钮深挖
   │    └─ 零记忆双盲评委 (Ephemeral Swap-Debiased Judges: --judge-cli codex|agy|cross 独立只读临时沙箱)
   │         └─ 同流派商业品质盲评 & 跨家族联合鉴伪（支持 Codex × Antigravity 四考场正反序交叉盲评，破除单模型自评盲区）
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

### Phase 3：Codex × Antigravity (`agy`) 异构三代理双环对抗与分支热进化
严格遵守 [Codex × Antigravity Persistent 三代理协议](./references/codex-dual-subagent-prompts.md)：

1. **内环 · `Creator Persistent Agent`（异构 CLI 自适应路由 + 全模型广筛 → RSI 收敛 → 单点打穿）**：
   - **异构 CLI 创作切换（`--creator-cli codex|agy|auto`）**：默认由 `Codex CLI` 执行多模态拆解与 `rhTV` MCP 调度；当 `Codex` 在文字剧作、提示词自然度或合成 Workflow 编排上暴露同构套路（如伏笔过度工程化、虚词频率漂移或盲测连续被识破）时，`--creator-cli auto`（或 `--creator-cli agy --creator-agy-model claude-opus-5-5-high`）自动启用 `Antigravity CLI` 持久态创作（`agy --resume`），消除单一模型生成指纹。
   - **`G0` 全可用模型扩筛**：分页拉全 `mcp__rhTV__canvas_model_search(type=..., all=true)` 的 `available=true` 型号，按家族和 `P0 / P1 / P2` 登记到 `workspace/rsi/model_tournament_ledger.json`。用通过 `validate-prompts` 的 `genome_G0.json` 做同条件打样，优先补测尚未覆盖的家族，同族变体只计一次。
   - **前置检查（`pre-veto`）**。原生音频及有声视频按生成请求传 `--expected-duration <秒数>`，静音池与送评文件用 `--ref`。时长偏差 `>15%`、任一声道近满幅采样（绝对值 ≥ 0.985）占比 `>0.08%` 或音乐峰均比 `<9.5 dB` 触发淘汰。真峰值另记。指纹或资格冲突先复核，禁止覆盖旧片或恢复 `ELIMINATED_PERMANENTLY`。
   - **`G1..G_win` 连续减半、纯内生异构协作与冠军深挖**：经 `multi-blind-rank` 每轮淘汰后 `50%` 模型，根据单科长板在 `rhTV` 个人积分通道（`billingScope: {type: "personal"}`，核验仅扣 `remainPoint` 且 `remainMoney` 零消耗）组建 **`100% 0→1` 异构多模型协作 DAG**；收敛至唯一冠军拓扑后精调专属方言与原生旋钮、定点重跑短板节点，保持 `1.0x` 硬切与单一固定线性增益（视频/音频 `-18 LUFS`，音乐 `-14 LUFS`）直至赢得双盲对抗。

2. **内环 · `Ephemeral Blind Judge Subagents`（零记忆双盲品质对抗与跨家族联合鉴伪）**：
   - 扩筛期运行 `multi-blind-rank` 匿名淘汰并输出异构组队建议；决胜期运行 `blind-judge`（支持 `--judge-cli codex|agy|cross`：单家族正反双序或 `Codex × Antigravity` 四考场跨家族交叉盲评，彻底消除同源模型自评偏袒）。
   - 多份同类原作用下节的 `K 真 + 1 创` 协议检验来源是否容易识别。工作流、原生作品分别测试。完整匿名卷保留原文，是来源判断的唯一主判。内容质量单独盲评，工作流漏判不能代替全片放行。
   - **同源直写与单调分布门禁**。先抽样符合探针网格与反近重复约束的时间轴，再由创作者按与逆向提取 100% 共用的最终 Schema 直接撰写。写盘前校验全语料实测分布与**虚词频谱不变量**（现在时紧凑镜头语体去口语虚词 `了/个/往/来/着/的` 离群值、机位景别起笔、首帧光学套话上限、视觉观察密度去时长耦合、原声连续环境底声非整块机械重复、双角色非 100% 满格强塞而保留合理单角色/纯物态特写镜）；多轮自进化对已验证的分布门禁实行**单调保护**防回退。

3. **外环 · `Persistent Meta-Skill Subagent`（每轮在本任务 Worktree 分支内复盘热进化并即时生效）**：
   - **每轮 `G_k` 盲评结束后必跑**：
     ```bash
     python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
       meta-skill-evolve --round-id rsi_G{k} --workspace <WORKSPACE_ROOT>
     ```
   - 持久态 `Meta-Skill Subagent` 仅在 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）内修补暴露的通用 Skill 控制漏洞 → 过 `validate-skill` 元门禁（失败自动 `git checkout` 回滚）→ **自动在 `rsi/*` 分支 Commit 并推送至 GitHub `origin/rsi/*`** → 下一轮 `creator-step` 自动置顶热注入该分支最新 Diff，**本任务立刻享受新 Skill，同时绝不干扰其他并发 Agent**！

#### Corpus Odd-One-Out Turing Arena · K 真 + 1 创语料库双盲找假

按[三代理协议的分库与封卷规则](./references/codex-dual-subagent-prompts.md#corpus-odd-one-out-turing-arena)执行。以下两轮用同一题组区分内容疑点与制作线索。正式版本回归另按协议做单层盲测，日常诊断按需拆卷，复用已封存的相同视图，不重复计票。这里规定评测方法，不增加生成阶段。

1. **先封题再制卷。** 按原始来源和故事家族分组，先留出未见题与来源。拟合先验、试写或调参用过的来源只供开发。创作者只见题目与训练摘要。主持人封存一份新作，从匹配的来源中无放回抽 K 份真件。例如从 20 份抽 4 真加 1 创做五选一。轮换题材、镜数、时长档和新作位置，保留有整秒、工整分段的真件作反例。
2. **双盲隔离。** 主持人独管版本、哈希、样本来源和匿名编号与来源的对应表，同法移除各件身份信息。每轮重新编号、洗牌，正反两序各给一名未参与创作或改稿的新评委。评委只读本卷，独立交唯一首选、全排序、首选概率、最强证据位置、反证及替代解释。全部封卷后才揭盲。
3. **先看内容，再查写法。** 第一轮由不知标签的人统一比例、称谓和句法，保留机位、动作先后、时长、遗漏、矛盾及声源遮挡。隐藏工程字段，只看剧情、物理、剪辑与声音。另请未看选票的评审独立给质量分。第二轮用独立评委看完整匿名原文。只在第二轮命中时，从原卷每次只统一一类写法或隐藏一组工程字段复测，不能直接归因于文风。等义改写做不到时标不可比。

**四项分别记录。** 结构校验只判工作流能否执行，故障另报。剧作盲评看角色选择和工序省略，物理连续性看支撑、遮挡、惯性和状态交接，拟音节奏看可听接触、间隔与余响。后三项由看不到来源票的评审按预定量表独立打分，逐项给位置与反例。共用模型、节点命名、布局和公共指南不计入来源判断。任何单项异常只触发复核，身份泄漏按废卷处理。

**定位线索时让各场只见一层。** 工作流回归按三代理协议分出节奏、纯剧情、母板衔接、声源事件四卷。另取原声提示原文卷，保留句序、标点与缺项。每卷独立洗牌、双序、新评委，按原题组与完整卷配对。若只有原声原文命中，单独统一断句复测，声源、强弱或时序改变的配对作废。格式对照只统一可等义转换的写法与工程单位，隐藏可能泄漏来源的字段，保留真实时长、精度和缺失。

**有成片再开静音画面和纯声音两场。** 同一组 K+1 件须都有可比成片。静音卷保留原速与剪点，纯声音卷遮住画面和文件信息，两场各自重编编号、洗牌、双序独评。完整成片另判。若只有文字，记这两场及渲染质量未测，不能拿提示词卷替代。各场规则与版本先冻结，全体封卷后按题组配对记录两场都中、仅一场中、都未中及改选对象。

**逐片核对。** 封卷后用同一统计脚本分别汇总训练分布、当场真件与新作。需判读的动作和声场先盲标。复核范围从匹配的训练真件按作品等权估计，留一来源复算，在调优组冻结。样本稀少只报分布与反例。无法判断或分母为零时记缺失，只有确认未发生才记零。文本写出的切换与实测剪点分列。

- **防整十帧号。** 匹配镜数、时基、片长与探针精度。分列单镜保留帧数、内部累计切点、尾镜和模型请求时长。查奇偶、整十、半秒倍数、整秒及交集。以每秒 30 帧为例，分别统计能被 10、15、30 整除的比例，再单列除以 30 余 15 的比例。三帧采样网格本身会抬高整值率。非整数帧率按原时基预定误差范围，不把帧率取整。回查取整首次出现于采样、编译还是制卷。
- **复核快慢变化。** 逐片报镜长中位数、总体方差、相邻镜长比、相邻绝对跳幅与等长率。按主功能分采集、赶路、加工、事故、偷吃、反应、收尾等，按题材换词，保留并发标记。按可判秒数统计可辨动作起点密度。遮住帧号看最长等长段和跳幅最大处，接触、失衡、恢复与声尾各落在哪里？可选剪点时据此定区间，锁表直写时重排动作或省略，禁止抖帧、强排奇偶、套用示例帧号。
- **查连续片段有没有刻意用齐时长档。** 在同一采样步长下，预先选定窗口长度，例如连续四镜，每次前移一镜，尾镜补差另看。逐窗记最大与最小镜长之差、不同镜长数及相邻变化方向。四个值互异且跨度恰为三个步长时，核实是否都落在同一网格，即使顺序打乱也能发现相邻四档各用一次。按片报命中窗数 / 可比窗数、最小跨度和镜位。混合精度分段核查，精度未知只报原始差值。重叠窗口不计独立题组。取同功能的连续真段核对景别、动作数和跨切接续，保留快切、等长和长时间静候的真例。没有相似参照只记待查。
- **区分采样和排戏。** 可调节奏时，从训练库同类相邻段提取镜长比、动作密度、景别转移与连续停留的联合分布，按段选择可剪范围内的节奏，不移植原作逐镜序列。帧表已锁时只调整动作落点和省略。若仅看帧表仍反复命中，登记时间轴疑点，单独测试采样，不能把文案改进算成帧表修复。
- **防工整剧本套路。** 隐去板号和结局，按角色目标或材料去向发生改变的位置盲标转折。恢复板号后报恰逢转折的内部板界占比，并与同容量真件及全部可判切点的转折率比较。另报明确镜内跳切的段占比、动作未完且下镜接续的切点占可判切点比例。每次失误分别统计后续仍影响行动的镜数，当镜解决记零，片尾仍未解决单列。复查是否总由同一方补救、器具是否只为包袱预置、分量是否为结尾刻意配平。保留必要工序、题定结局与无人回应的意外。
- **分清在场与参与。** 逐镜分列材料变化和各方行动，标谁发起、谁分心、谁承担后果、下一镜改变什么。仅推进工序的连续镜长求和，报最长段及占全片比例，混合镜与未知镜中断累计。只给首帧让盲评者猜事故，再看视频描述检查道具是否提前布好全部后果。母板有效使用率按直接取景格与有接收镜、可核实属性的辅助格之并集除以全部格数。另列直接取景率，按相同尾板余量比较，防止把空余容量当成无效填充。
- **把物理延续与反复强调分开标。** 选取偶发变化，逐镜分别记状态是否仍在、能否看见、是否刻意点明或摆到前景、是否改变持有者或下一步操作。遮挡记不可见，不能推断状态复原。连续三镜以上强调时复核一次，隐藏重复指认而保留必要物理事实，看工序或题定结果还能否成立。再遮掉参与者的干扰，检查另一方的支撑、重心、动作中断和恢复是否仍完全相同。保留独立活动、真实工艺约束与题定回收作为反例。
- **检验辅助格是否预演结局。** 按相同时间点截断，遮去后续正式格和结果文字。一卷仅给截至当前的直接取景格，另一卷加本板辅助格，两组评委按相同规则独立预测下一动作和落点。先封预测再对照实际后续。按尾板余格数匹配，逐题记增加辅助格后猜对了什么、同时解决了什么空间歧义。后镜起点承接已发生的结果不算泄漏。
- **分开查语言与声场。** 仅取视觉动作正文，先报每千字虚词候选数和覆盖镜数，再剔除专名、物名及同形词误中并保留两组结果。比例写法以作品为单位，母板与首帧同步使用同一写法只算一条来源线索。环境首句最长逐字复用段同时报镜数和保留秒数。逐处对照距离、遮挡、近声盖过底声和跨切余响，分清同场连续与换场后仍照抄。
- **分开查指令轮换和声源变化。** 对功能相同的指令按原词编码，缺项截断，报相邻换词次数 / 可比切点数和最长交替段。与同一作品的格位、镜号奇偶对照。声场则先按位置和时间划连续场景，逐切点标首句是否改写、持续声源是否增减及变化依据。换词但同源、原词却换源分列。成片在切点前后各约半秒复听底噪、声源方位、动作起音与声尾。文字不同不能推出实听断裂。
- **拟音数量与句长一起查。** 每镜只取一次原声正文。有独立环境首句时先剥离，按预先约定的分隔符（如中文逗号）拆次句。报逐镜片段数、片段长度分布与最常见长度占比，中文按汉字计。单句或无法分离者另报，缺失截断序列。计算两个不同计数连续交替的最长镜数及起止镜号，如 3、5、3、5、5 的最长段为 4 镜。保留片内计数频次打乱镜序复算，与同镜数真件对照。再按声源复听连响、遮蔽和余音，检查是否跨场仍套同一排列。文本分段不能当作物理接触次数。
- **揭盲后单变量复测。** 绑定版本、视图、镜号、命中依据、误选真件的理由及反例。固定同一故事、角色、总预算和真件，基线分别配只改镜长、只改互动、只改器物延续、只改声场的版本。每卷仍只有一份新作，版本间隔离评委。调镜长锁事件，改内容锁帧表。若其他层必须联动，标明混合改动，不能归因给单项。按题组列改前命中改后漏判及相反方向的数量，分题材比首位命中率变化。
- **按题组结算。** 分卷报有效题组数、首选命中率、真件误选数 / 真件曝光数、新作平均嫌疑名次、首选置信度和校准误差（按预定分档，用各档票数占比加权平均置信度与命中率的绝对差）。随机基线为 `1/(K+1)`，五选一为 20%。同题换序、分卷和消融不增加独立样本量。按三代理协议在未参与调整的留出题组跨题材复验。反复改善且剧作、角色一致性、工序、物理、声音与可执行性均通过回归才采纳。成片另验音画同步与实际渲染，禁止靠制造穿帮降低命中率。一次漏判不能证明改进。

### Phase 4：双盲胜出放行、纯内生画布校验与提示词六大标准终检
全片按三代理协议绑定送评账本。仅 `full_blind_passed == true` 才进入终检。要求两序均无硬否决、无待复核项且 `debiased_overall_gsb` 为 `REMAKE_BETTER / TIE / REMAKE_EDGE_OR_TIE`。切片晋级和未绑定的对评仅供诊断。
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
