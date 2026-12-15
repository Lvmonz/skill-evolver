# AIGC 专用流程

真实优化先完成[阶段 0 的目标确认与样例校准](alignment/README.md)，再初始化正式实验。

这条路径只在处理视频、配音、音乐或声音工作流时使用。通用 Skill 实验不需要媒体、模型目录、GitHub 或付费服务。脚本入口为 `scripts/multimodal_blind_arena.py`，以下称为 `ARENA`。

## 交付目标和边界

从全新的文字 `topic` 开始生成，换题时仍能复用同一工作流。原作及其切片、截帧、深度图、分轨只可在本地只读分析和盲评。禁止通过 `canvas_media_upload`、`upload_media`、路径、外链或其他渠道将这些材料注入生成器。画布上的媒体都要能沿边回溯到同一画布内的纯文字生成节点。禁止像素、旋律或波形照搬，也不以 `Chroma DTW`、PSNR、SSIM 或波形距离给作品排名。

只在用户明确授权远程和相应费用后用 [RunningHub 路由](rh-multimodal-routing.md)。账户只用 `billingScope.type=personal` 个人积分。预估并核验 `remainPoint`，禁止扣减 `remainMoney`。不确定是否已经受理时先查任务，避免重试重复计费。本地离线检查不创建画布。禁止把原始素材或私有实验数据交给未获授权的外部评审。

## 制作与盲评

1. 登记使用的 Skill 版本、输入、赛道、流派、模型版本与预算。按来源预分开发素材和独立留测素材。在 [工业提示词规范](industrial-prompt-standard.md) 中核对结构、输入、词曲和镜头动作。音乐分析靠旋律动机、词曲和重音、编配呼吸与人声演绎。视频关注动作因果、视角、节奏和空间连续性。声音关注声源、层次和时序。
2. 授权后按适用性枚举可用模型家族并报告未测项，记录 `workspace/rsi/model_tournament_ledger.json`。用 `validate-prompts` 校验基因组。先用 `pre-veto` 拦截损坏、削波与截断，原创音乐可使用 `--human-ear-mode`。保持 `1.0x` 原速与固定线性增益，视频和一般音频对齐 −18 LUFS，音乐 −14 LUFS，真峰值不超过 −1 dBTP。技术检查与创作品质分开。
3. 参照[创作和盲评协议](codex-dual-subagent-prompts.md)。单作正反换序盲评，`multi-blind-rank` 扩筛，`blind-judge --verify-only` 核实已有结果。音乐用 `--pure-human-ear` 隐去测量数据。多曲模式用 `odd-one-out-turing` 将 K 件真实作品与一件新作匿名混排，报告实际轮数和失败。模型听评要注明评委引擎，不能宣称是真人被试。来源判断与感知质量是两种证据。
4. 完成后用 `validate-prompts`、`validate-canvas` 和 `validate-skill` 检查不同对象。将模型协作边、真实执行状态、换题测试和未验证部分交付给用户。单曲连过五轮只说明这首歌曲的结果。

## 如何把制作经验送入通用实验

保留固定题材、模型、版本、可用随机种子和同等生成预算。把旧作品失败作为训练证据；重新用父版与候选分别生成，匿名换序。对照范围必须覆盖其他题材或流派，不能把预演、结构检查、同一个产物的多票当成新的真实案例。选错来源的评语不能直接归给新作，分票或来源不明时先复核。

把可复用问题定位到实际生效的文件。路由与评测交给元技能，镜头、剧作、歌词等交给相应创作包，时长和连线交给执行程序。先比较单包变更再验证组合。不得把单个歌手、作品名、样板句或原话评语写进通用规则。输出独立评审和跨案例验证，使用 [evoctl](experiments.md) 选择候选。素材开发集、盲评记录和私有日志留在项目内。

旧 `skill-vcs bootstrap` 仅供本机分支协作。`meta-skill-evolve` 和 `creator-step --legacy-hot-reload` 已停用。普通 `creator-step --allow-codex` 按当前 Skill 内容复用会话，不会自动注入旧评语或补丁。跨包改进请用 `scripts/evoctl.py joint-init` 建立隔离实验，再用 `scripts/evoctl.py run` 执行。静态检查通过后仍须独立评测。只有用户单独授权后才可用 `submit-pr` 送审，具体要求见[人工合并协议](skill-git-governance.md)。
