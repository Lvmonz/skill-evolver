"""新任务先校验主干，再从确定的版本启动。恢复只读任务快照。"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import skill_vcs as vcs
from evo_protocol import CONTROLLER_FILES, read, require
from evo_store import checked_path, copy_skill, skill_name, snapshot_hash
from multimodal_blind_arena import validate_skill_directory

ROOT = Path(__file__).resolve().parents[1]


def validate(root):
    digest = snapshot_hash(root)
    require(skill_name(root) == vcs.SKILL_NAME, "Skill 名称不符")
    info = read(root / "VERSION.json")
    require(info.get("github_repo") == vcs.GITHUB_REPO_SLUG, "仓库不符")
    require(re.fullmatch(r"\d+\.\d+\.\d+", str(info.get("version"))), "版本号异常")
    for rel in (*CONTROLLER_FILES, "scripts/start_task.py", "scripts/check_alignment.py",
                "references/alignment/README.md", "references/startup.md"):
        require((root / rel).is_file(), f"缺少 {rel}")
    errors = validate_skill_directory(root)
    require(not errors, str(errors))
    return {"version": info["version"], "sha256": digest}


def fetch(repo):
    # 限制访问范围和等待时间。不要把可能带凭据的网络错误写入任务回执。
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    try:
        result = subprocess.run(
            ["/usr/bin/git", "-c", "http.followRedirects=false", "fetch", "--no-tags",
             "--no-recurse-submodules", "origin", "refs/heads/main"],
            cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        return "检查主干超时，使用已校验的本地版"
    if result.returncode:
        return "无法获取主干，使用已校验的本地版，未确认最新"
    return None


def managed(repo, dest, offline):
    # 与人工 sync-main 使用同一把锁。固定提交后再导出，避免其他任务混入。
    with vcs.SYNC_LOCK_PATH.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)

        def git(*args):
            return vcs._git(repo, *args).stdout.strip()

        require((repo / ".git").is_dir(), "受管安装缺少独立 Git 仓库")
        require((repo / vcs.READONLY_LOCK_FILE).is_file(), "缺少受管主干标记")
        require(git("branch", "--show-current") == "main", "只允许受管 main")
        require(git("remote", "get-url", "origin") == vcs.GITHUB_REMOTE_URL, "来源不符")
        require(not git("status", "--porcelain"), "主干有未提交修改")
        old = git("rev-parse", "HEAD")
        warning = "本次离线，未检查远端" if offline else fetch(repo)
        target = old if warning else git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
        require(vcs._git(repo, "merge-base", "--is-ancestor", old, target,
                         check=False).returncode == 0, "主干分叉或回退，未替换本地版")
        vcs._archive_skill(repo, target, dest)
        result = validate(dest)
        if old != target:
            require(git("rev-parse", "HEAD") == old and not git("status", "--porcelain"),
                    "同步期间本地发生变化")
            try:
                vcs._set_tree_writable(repo, True)
                git("merge", "--ff-only", target)
            finally:
                vcs._set_tree_writable(repo, False)
        require(git("rev-parse", "HEAD") == target and not git("status", "--porcelain"),
                "本地同步结果与目标不符")
        return dict(result, commit=target, previous=old, updated=old != target,
                    checked_remote=warning is None, warning=warning)


def start(directory, *, resume=False, offline=False):
    directory = checked_path(directory)
    root = directory / "skill"
    receipt = directory / "startup.json"
    if resume:
        require(receipt.is_file(), "缺少启动记录，不得用新版本替代旧任务")
        result = read(receipt)
        require(snapshot_hash(root) == result.get("sha256"), "任务快照变化，停止恢复")
        require(read(root / "VERSION.json").get("version") == result.get("version"),
                "启动记录与任务版本不符")
        return dict(result, resumed=True, skill=str(root), checked_remote=False,
                    updated=False, warning="复用已冻结版本，未检查远端")

    require(not directory.exists() and ROOT not in directory.parents
            and vcs.MAIN_CHECKOUT.resolve() not in directory.parents, "请指定包外的新任务目录")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp) / "task"
        stage.mkdir()
        dest = stage / "skill"
        if ROOT == vcs.MAIN_CHECKOUT.resolve():
            result = managed(ROOT, dest, offline)
        else:
            # 开发分支、独立安装和测试副本不能改写受管主干。
            copy_skill(ROOT, dest)
            result = dict(validate(dest), commit=None, previous=None, updated=False,
                          checked_remote=False, warning="非受管安装，按本地内容摘要固定")
        (stage / "startup.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
        require(not directory.exists(), "任务目录已占用")
        stage.rename(directory)
    return dict(result, resumed=False, skill=str(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="独立任务版本目录，不能是实验工作区")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--resume", action="store_true")
    opts = parser.parse_args()
    try:
        print(json.dumps(start(**vars(opts)), ensure_ascii=False, indent=2))
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        parser.exit(1, f"任务版本检查失败：{exc}\n")
