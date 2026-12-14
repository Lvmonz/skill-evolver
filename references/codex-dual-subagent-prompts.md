# 三 Subagent 导演对抗、全局多 Skill 归因泛化与跨轮复盘协议（Creator × Director Judge × Skill Optimizer）

本协议定义了基于 **Codex CLI（`-m gpt-6.3-astra` `persistent` / `ephemeral`）× Antigravity CLI（`agy` `claude-opus-5-5-high` / `gemini-4-hydrogen-xhigh`）** 物理隔离协同的三大核心 Subagent 架构，彻底根除三大顽疾：**① 评委沉迷扣字数/标点/虚词等细枝末节而忽视导演级成片质量；② 把单轮评委反馈或 One-Shot 例句硬编码塞进提示词导致丧失跨题泛化能力；③ 多轮迭代缺乏历史生效复盘导致“按下葫芦浮起瓢”**。

---

## 一、三 Subagent 职责边界、视野隔离与异构路由矩阵

| 维度 | `Subagent 1 · Creator`（创作者代理） | `Subagent 2 · Director Judge`（导演视角盲测评委） | `Subagent 3 · Skill Optimizer`（全局技能归因与泛化代理） |
| :--- | :--- | :--- | :--- |
| **会话模式与 CLI** | `creator-step`（`persistent` 跨轮恢复；支持 `--creator-cli codex\|agy\|auto` 异构切换） | `blind-judge` / `director-blind-judge`（强制每轮 `--ephemeral` / `--sandbox` 零记忆销毁；支持 `--judge-cli codex\|agy\|cross`） | `skill-optimize` / `meta-skill-evolve`（`persistent` 跨轮恢复；支持 `--meta-cli codex\|agy`） |
| **可见输入视野** | 仅见本期创作命题 + **当前已泛化的关联内容创作 Skill 与路由规范**（**严禁直接读取评委原始错题账本！**） | 仅见 `/tmp/arena_<uuid>/` 沙箱内匿名脱敏样本与物理探针图（严禁读取外部任何 Skill、密钥或历史记录） | **全景视野**：本地关联的全部 Skill 与规则文件清单 + **最近 N 轮评委反馈历史** + **历轮 Skill 迭代路线账本（Git Diff & Trajectory）** |
| **写权限边界** | 仅写 `workspace/rsi/` 创作产物与 `rhTV` 个人积分画布（**严禁修改任何 Skill 或规则文件**） | **纯只读沙箱**（仅输出结构化导演评审 JSON 裁决书） | **唯一拥有规则写权限**：可精准编辑本任务 `.skill_worktrees/aigc-reverse-forge`（`rsi/*` 分支）及工作区关联的内容创作 Skill 规则文件（禁触碰全局只读 `main`） |
| **核心使命** | 依通用规则执行 `0→1` 纯内生创作、全目录模型扩筛与冠军拓扑打磨 | 站在**总导演与监制脑内成片预演**视角评审风格、剧情、角色与动作调度，豁免文本细枝末节 | **归因具体规则文件 → 复盘前序迭代是否生效 → 向上抽象为适用域通用原则（零 One-Shot）→ 全文件通用性巡检** |

---

## 二、`Subagent 1 · Creator`（创作者代理）：纯泛化规则驱动与模型漏斗收敛

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py creator-step \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT> \
  --creator-cli auto \
  --prompt-file workspace/rsi/G{k}/creator_prompt.md
```

1. **纯净泛化输入纪律**：`Creator` 的质量提升必须 **100% 来自关联 Skill 底层规则的泛化进化与编译拓扑改进**，严禁把历轮评委抓出的具体错题列表（如 `past_caught_tells`）或单题 One-Shot 范例直接喂给 `Creator` 临时抱佛脚。
2. **异构引擎互补**：`Codex CLI (gpt-6.3-astra)` 主导原生音视频理解与 `rhTV` 画布调度；当单模型剧作文案出现结构僵化时，`--creator-cli auto|agy` 自动路由至 `Antigravity CLI (claude-opus-5-5-high)` 破除同源生成习惯。
3. **三阶模型收敛**：`G0` 全量扫描可用模型家族广谱打样 → `pre-veto` 硬规格秒杀 + `multi-blind-rank` 折半淘汰组建纯内生 `0→1` 异构协作 DAG → `G2+` 锁定冠军拓扑深挖专属物理/声学方言与原生旋钮。

---

## 三、`Subagent 2 · Director Blind Judge`（导演视角双盲评委）：抓大放小与细枝末节豁免协议

无论是成片 `1v1` 盲评（`blind-judge`）还是语料库 `K 真 + 1 创` 工作流/作品盲审（`director-blind-judge`），评委提示词均强制锚定**「资深总导演与内容监制（Executive Director & Showrunner）」**视角——**一切以“照此拍出的最终作品是否具备纯正目标风格、抓人剧作节奏、鲜活角色生命力与可信动作物理调度”为唯一标尺**！

### 1. 导演主审五大核心支柱（Director's 5 Core Pillars）
1. **`axis_1_deep_texture (25%)` · 美学风格纯度与视听质感**：光影色调、空间生活烟火气、材质真实度/模拟滚降与整体艺术基调是否纯正统一，有无廉价 AI 塑料摆拍感或刻板符号堆砌；
2. **`axis_2_identity_world (20%)` · 角色灵魂与世界观一致性**：角色性格本能、情绪反应弧光、对手戏化学反应（主动发起、注意力错位、受挫或干脆反击）以及跨镜骨相/器物空间状态是否鲜活可信，拒绝提线木偶式工具人走位；
3. **`axis_3_physics_dynamics (20%)` · 动作物理因果与镜头承载度**：机位景别调度是否让观众清晰看清施力点与戏剧反应；**单镜时长预算是否与动作复杂度匹配**（短镜绝不塞入多步连续动作导致成片糊成一团，长镜有真实受阻、停顿或余波）；施力-失衡-接触-残留符合真实物理逻辑；
4. **`axis_4_structure_emotion (20%)` · 剧作钩子、叙事呼吸与反套路编排**：开场是否迅速进入高看点情境而非沉闷说明书；主线与意外插曲是否有自然的生活化留白与节奏起伏（识别并扣分“为凑结尾包袱反向预设一连串精密巧合机关”“分段过度对称工整”“强行温情说教收尾”等 AI 编剧套路）；
5. **`axis_5_sync_coherence (15%)` · 声画空间叙事协同**：环境声场延续、关键动作接触起音与角色情绪发声是否服务于临场感与戏剧节拍（而非机械的逐词看图报幕）。

### 2. 评委强制「细枝末节豁免清单」（Micro-Trivia Immunity Rules · 严禁扣分与判假依据）
为彻底防止评委退化为“挑字眼、算字数的文字狱会计”，评委系统提示词内置以下 **五条硬禁令**：
1. **严禁字频与标点统计**：不得统计或比较各样本的字数均值/标准差、分句数量、句号/分号/冒号习惯或虚词（如“了/着/的”）频次；**严禁在沙箱中编写或运行任何文本字数/词频统计脚本**！
2. **豁免等价表面措辞**：不同等价规格写法（如 `9:16` 与 `九比十六`、`4:5` 与 `四比五`）、同义取景动词（“提取”与“提炼”）及同义景别术语对成片渲染效果等价，一律不作区分依据；
3. **豁免毫秒与帧号尾数模数**：只要单镜时长能自然容纳画内动作且留有合理剪辑余量，严禁纠结帧数能否被 `3` 或 `10` 整除、总时长是否为整数秒；
4. **允许合理生活留白**：真实优秀作品天然包含不推动主线的环境闲笔、过程省略与未回收的小插曲，严禁以“某背景物件未被后续包袱调用”扣分；
5. **诊断与处方强制面向导演机制**：输出的破绽诊断与改进处方必须指向**风格气韵、剧作动机、角色互动、镜头调度或物理连续性机制**，**严禁开出“禁用某词、把字数改到某区间、统一句首前缀”的表面文字处方**！

---

## 四、`Subagent 3 · Skill Optimizer`（全局技能归因、历史复盘与泛化优化代理）标准协议

每轮盲评未达收敛目标时，必须唤醒专职 **`Skill Optimizer Subagent`** 统一审计并进化本地关联技能生态：

```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py skill-optimize \
  --round-id rsi_G{k} \
  --workspace <WORKSPACE_ROOT> \
  --verdict-file <本轮评委裁决JSON路径>
```

### Skill Optimizer 强制执行的「五步归因复盘与泛化闭环」

1. **Step 1 · 全量发现本地关联 Skill 与规则文件拓扑（Discover All Related Skills & Rules）**：
   - 自动扫描并列出当前工作区关联的全部 Skill 与规则文件及其**适用领域（Domain Scope）**：
     - **元进化与评测层（`RSI Skill`）**：`<WORKSPACE>/.skill_worktrees/aigc-reverse-forge/` 下的 `SKILL.md`、`references/*.md`（适用域：跨模态通用对抗流程、评委标尺、多模型路由治理）；
     - **领域内容创作层（`Content Creation Skill`）**：工作区 `skills/*/` 或 `.agents/skills/*/` 下的 `SKILL.md`、`references/*.md` 与主控导演模板（适用域：该内容流派下**任意新选题、任意自定义主角、任意场景**的通用导演创作法则）；
     - **工程拓扑与工作区规则层**：画布拓扑规范及工作区级规则文件。

2. **Step 2 · 跨轮历史轨迹审阅与失效迭代复盘（Longitudinal Trajectory & Postmortem）**：
   - 读取最近 `N` 轮（默认 5 轮）评委反馈序列与 `workspace/rsi/skill_optimization_trajectory.jsonl`（含历轮修改的目标文件、迭代假设与 Git Diff）：
   - **生效核验**：检查前几轮针对某类导演问题的修改，在后续轮次中是否真正消除了该问题；
   - **失效复盘与清退**：若前序迭代思路在后续版本**未生效**或引发顾此失彼的摇摆，必须先在审计报告中输出**《前序迭代失效复盘》**，定位根因（① 归因错文件；② 抽象太浅只做了表层替词；③ 多条细碎规则互相冲突；④ 应由代码结构承接却堆在了文本里），**立即回滚、合并或重写失效的旧补丁**，绝不在无效规则上继续打补丁！

3. **Step 3 · 精准规则文件职责归因（File-Level Root-Cause Attribution）**：
   - 将本轮评委反馈的每个核心问题精确路由到**职责最匹配的唯一规则文件**：
     - 评审视角偏差、考场脱敏、跨模态质量控制 → 归因至 `RSI Skill` 对应规范；
     - 流派美学基调、开场叙事张力、角色性格反差、镜头景别与动作密度调度 → 归因至 `内容创作 Skill` 的导演圣经或主控规则文件；
     - 节点连线一致性、生成时长预算公式 → 归因至画布拓扑规范或编译代码。

4. **Step 4 · 零 One-Shot 三级抽象泛化（3-Tier Generalization · 严禁一次性硬编码）**：
   - 写入任何规则文件前，强制完成三级跃迁：
     - ❌ **禁止 Level 0（单案硬编码 / One-Shot）**：严禁把本轮测试菜名/曲名、具体道具、单案对比示例句或某轮评委原话写进规则文件或主控 Prompt；
     - 🔍 **提炼 Level 1（结构性机制归因）**：识别该现象背后的导演/视听/物理结构失真模式；
     - ✅ **沉淀 Level 2（适用域通用法则）**：站在该规则文件的**完整通用业务场景**，凝练为对未来一切未知选题均成立的底层导演/工程公理，并优先融合进现有章节而非堆砌新条文。

5. **Step 5 · 全文件通用性巡检、双重元门禁与轨迹落盘（Global Generality Audit & Meta-Gate）**：
   - 通盘巡检本次及历史涉及的**每一个规则文件**，主动剔除任何过窄特例或冗余赘述，确保每份文件在其适用领域内足够抽象、自洽、精炼；
   - 运行 `validate-skill --workspace <WORKSPACE_ROOT> --check-related-skills`（硬拦截 One-Shot 标记、轮次评语泄漏、具体资产词与 `>260` 行膨胀，任一不过自动原子回滚全部文件）；
   - 将本轮「问题归因 → 抽象公理 → 下轮待验假设」记入 `skill_optimization_trajectory.jsonl`，在 `rsi/*` 分支自动 Commit/Push 并生成热更新摘要供下一轮生效（收官统一由 `skill-vcs submit-pr` 提 PR 交人类合入）。
