# GitHub 云端主干同步、多 Agent 本地 Worktree 自迭代与 Human-Only Merge 三重 Hook 治理协议（v4.3）

本协议规定了 `aigc-reverse-forge` 的标准协同闭环：**权威仓库托管于 GitHub（`Lvmonz/aigc-reverse-forge`）→ 所有 Agent 在本地路径发现 Skill → 每次使用前自动先从 GitHub 拉取最新 `main` 更新本地主干 → 切出专属分支 Worktree 自迭代 → 任务结束向 GitHub 提交 Pull Request → 仅人类所有者本人可合入 `main`**。

---

## 一、云端 + 本地物理隔离拓扑

```text
GitHub 云端权威仓库 (origin):
└── https://github.com/Lvmonz/aigc-reverse-forge.git
    ├── main                            # 受保护权威主干：仅人类所有者本人可在 GitHub 页面或本地终端合入 PR
    └── rsi/<task_slug>-<date>-<id>     # 各并发 Agent 推送的自进化特性分支与对应 GitHub Pull Requests

本地全局只读发现层 (/Users/jackchi/.local/share/skill-git-hub/):
├── aigc-reverse-forge-main/            # [本地只读 main 检出] (0555/0444 只读锁；origin 直连 GitHub)
│                                       # ~/.gemini、~/.codex、~/.agents、~/.claude 下的 skills/aigc-reverse-forge 软链均指向此处
│                                       # 每次 Agent 运行 skill-vcs bootstrap 时，自动加锁从 GitHub pull 快进到最新 origin/main！
├── bin/
│   ├── verify_human_push.py            # [Git Hook 人类身份核验器] 零环境变量后门！进程祖先链反 Agent + /dev/tty 4 位动态确认码
│   └── skill_repo_guard.py             # [全局 Agent PreToolUse 硬拦截器] 挂载于 Antigravity / Claude Code / Codex 规则层
└── pull_requests/                      # 本地 PR 审计归档镜像 (open / merged / closed)

各业务项目工作区 (<WORKSPACE_ROOT>/):
└── .skill_worktrees/
    └── aigc-reverse-forge/             # [单任务专属隔离 Worktree] (origin 直连 GitHub，内置 0555 pre-push/pre-commit 钩子)
                                        # 分支名: rsi/<task_slug>-<date>-<id>；本任务所有自迭代与热加载 100% 在此目录内完成！
```

---

## 二、所有 AI Agent 每次使用的强制三步闭环

### 第一步：每次使用先更新本地 `main` 并开独立分支（Phase 0 · `bootstrap`）
Agent 虽然在本地 `~/.gemini/config/skills/aigc-reverse-forge`（或 `~/.codex/skills/...`）找到本 Skill，但**严禁直接滞留使用旧缓存或直改主干**，每次启动必须运行：
```bash
python3 /Users/jackchi/.gemini/config/skills/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  skill-vcs bootstrap --workspace <WORKSPACE_ROOT> --task-slug <modality>-<topic_slug>
```
该命令在底层原子执行两件事：
1. **更新本地 `main` 分支（`sync-main`）**：通过 `flock` 互斥锁从 `https://github.com/Lvmonz/aigc-reverse-forge.git` 执行 `git fetch origin main --tags`，将本地 `aigc-reverse-forge-main` 快进对齐至云端最新 `origin/main` 后立即恢复 `0555/0444` 只读锁（确保你在 GitHub 上刚合并的任何 PR 立刻被所有新启动的本地 Agent 继承！）；
2. **开独立分支 Worktree**：从最新 `origin/main` 检出 `<WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge`（分支 `rsi/<slug>-<date>-<id>`），自动写入 `0555` `pre-push` 与 `pre-commit` 钩子。

### 第二步：在独立分支内逐轮自迭代与即时热生效（Phase 3 · `meta-skill-evolve`）
```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  meta-skill-evolve --round-id rsi_G{k} --workspace <WORKSPACE_ROOT>
```
仅在本任务 `.skill_worktrees/aigc-reverse-forge` 分支内修补通用控制漏洞，通过 `validate-skill` 元门禁后自动 Commit、推送至 GitHub `origin/rsi/*` 分支，并将 Diff 热注入本任务下一轮 `G_{k+1}`。

### 第三步：细分赛道泛化自检并向 GitHub 提交 PR（Phase 5 · `submit-pr`）
```bash
python3 <WORKSPACE_ROOT>/.skill_worktrees/aigc-reverse-forge/scripts/multimodal_blind_arena.py \
  skill-vcs submit-pr \
  --workspace <WORKSPACE_ROOT> \
  --track <general|music|video|audio> \
  --title "feat(<track>-rsi): <在整个细分 AIGC 赛道跨流派/跨题材通用的控制升级>" \
  --rationale "<说明解决的赛道级通用控制盲区、跨流派反事实泛化证明（如音乐优化须对流行/摇滚/爵士/电子/交响/国风均通用）及本场盲测实证>"
```
- **赛道级泛化硬门禁（Anti-Customization Gate）**：严禁向 PR 提交仅服务于当前单个任务、单个歌手/IP 或单一窄流派的定制提示词与特判规则（`validate-skill` 会自动扫描工作区 `corpus_manifest.json`、`genome_*.json` 与 `output/` 拦截一切单案名称泄漏）；所有进入 PR 的优化必须在对应细分 AIGC 赛道（如整个 AI 音乐赛道或整个 AI 视频赛道）具备开箱即用的跨题材泛化能力。
- 自动将 `rsi/*` 分支推送至 GitHub 并调用 `gh pr create --repo Lvmonz/aigc-reverse-forge --base main --head rsi/*` 创建/更新真实 **GitHub Pull Request**（同时在本地 `pull_requests/open/` 保存离线提案与实证账本备份）。

---

## 三、三重 Hook 物理封死一切 Agent 合并权限（Human-Only Merge）

1. **全局 Agent `PreToolUse` / `execpolicy` Hook**（Antigravity `hooks.json` + Claude Code `settings.json` + Codex `default.rules`）：
   - 硬拦截任何 Agent 执行 `gh pr merge`、调用 GitHub `/pulls/<N>/merge` 或 `mergePullRequest` API、修改 GitHub 分支保护规则、执行 `aigc-skill-pr merge/close`、执行 `git push ... main`、或直写本地 `aigc-reverse-forge-main` 与 Hook 脚本；
   - 唯独放行只读脚本 `skill-vcs bootstrap` / `skill-vcs sync-main` 从官方 GitHub `origin/main` 单向快进拉取最新主干。
2. **Git 客户端 `pre-push` & `pre-commit` 硬钩子（`0555` 只读锁定）**：
   - 凡试图在本地 `main` 提交或向 GitHub `refs/heads/main`、`refs/tags/*` 推送/删分支，强制触发 `verify_human_push.py`（核查 macOS `PPID` 进程树无任何 AI Agent 祖先 + 要求人类在 `/dev/tty` 实时输入 4 位随机挑战码）。
3. **OS 内核只读文件锁（`chmod 0555/0444`）**：本地 `aigc-reverse-forge-main` 常规态全程只读。

---

## 四、人类所有者（Jack 本人）如何审核与合并 PR

你可以任选最顺手的一种方式合入 PR（合入后，下一个启动的本地 Agent 会自动 `pull` 到最新 `main`）：

- **方式 A（推荐 · 直接在 GitHub 网页/手机端操作）**：
  打开 `https://github.com/Lvmonz/aigc-reverse-forge/pulls`，查看 Agent 提交的 Diff 与双盲实证报告，点击绿色的 **`Merge pull request`** 即可！
- **方式 B（在本人系统终端使用专属 CLI `aigc-skill-pr`）**：
  ```bash
  aigc-skill-pr list                                        # 查看云端 GitHub 与本地所有待审 PR
  aigc-skill-pr inspect <PR编号或PR_ID>                     # 查看完整提案与 Diff
  aigc-skill-pr merge <PR编号或PR_ID> --bump patch          # 本人终端输入 4 位动态确认码合入 GitHub main、自动升版本号打 Tag 并同步本地 main
  aigc-skill-pr sync                                        # 手动一键将本地 main 同步至 GitHub 最新 main
  ```
