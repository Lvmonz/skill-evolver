# 可选外部工具

离线命令和示例无需账户、凭据或环境文件。示例之外的适配器由实验所有者核对权限、依赖和成本。通用控制器不转交登录环境。下列变量仅用于旧项目命令，由宿主显式配置，不在仓库内保存登录材料。

| 工具 | 配置和授权 |
|---|---|
| GitHub | 旧提案命令使用 `GH_BIN`，默认 `gh`。通过本机已有授权访问指定私有仓库。`SKILL_GIT_HUB_ROOT` 默认 `~/.local/share/skill-git-hub`。主干只读保护和人工合并工具由所有者维护。PR 检查使用 GitHub 托管运行器，可能占用账户 Actions 配额。 |
| Codex | 旧创作、评审命令使用 `CODEX_BIN`，默认 `codex`。模型和推理配置依次取 `CODEX_MODEL` 或 `MODEL`、`CODEX_EFFORT` 或 `EFFORT`，未设时使用 CLI 配置。`ARENA_JUDGE_TIMEOUT_SEC` 默认 320 秒。使用本人授权会话，先确认模型费和数据范围。 |
| FFmpeg | `FFMPEG_BIN` 默认 `ffmpeg`，`FFPROBE_BIN` 默认 `ffprobe`。本地处理媒体，无需远程账户。 |
| RunningHub | 可选的工作流服务，由已授权宿主连接。个人积分、素材和重试要求见[专用流程](../../references/aigc-workflow.md)。离线控制器不创建画布或扣费。 |

使用宿主的凭据管理和最小权限。不要把密钥放进计划、适配器命令行、样例、截图、日志或 PR。
