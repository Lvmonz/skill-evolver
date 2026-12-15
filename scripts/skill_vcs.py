#!/usr/bin/env python3
"""Optional AIGC workflow. Task checkouts and round commits stay local.

Only explicit sync, online inspection and confirmed PR publication use GitHub.
The generic skill optimizer does not depend on this legacy adapter.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable

SKILL_NAME = "skill-evolver"
GITHUB_REPO_SLUG = "Lvmonz/skill-evolver"
GITHUB_REMOTE_URL = f"https://github.com/{GITHUB_REPO_SLUG}.git"
GH_BIN = os.environ.get("GH_BIN", "gh")

HUB_ROOT = Path(os.environ.get("SKILL_GIT_HUB_ROOT", Path.home() / ".local/share/skill-git-hub"))
MAIN_CHECKOUT = HUB_ROOT / f"{SKILL_NAME}-main"
LEGACY_MAIN_CHECKOUT = HUB_ROOT / "aigc-reverse-forge-main"
PR_ROOT = HUB_ROOT / "pull_requests"
VERIFIER_SCRIPT = HUB_ROOT / "bin" / "verify_human_push.py"
SYNC_LOCK_PATH = HUB_ROOT / ".sync_main.lock"
READONLY_LOCK_FILE = ".readonly_main_lock"


def _git(cwd: Path, *args: str, check: bool = True, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    # 不继承外层仓库的索引，禁止用本地替换对象冒充待发布提交。
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE"):
        merged_env.pop(key, None)
    merged_env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    merged_env.setdefault("GIT_AUTHOR_NAME", "Skill-Evolver-RSI")
    merged_env.setdefault("GIT_AUTHOR_EMAIL", "rsi-agent@local.skill-hub")
    merged_env.setdefault("GIT_COMMITTER_NAME", "Skill-Evolver-RSI")
    merged_env.setdefault("GIT_COMMITTER_EMAIL", "rsi-agent@local.skill-hub")
    merged_env.setdefault("GIT_TERMINAL_PROMPT", "0")
    if env:
        merged_env.update(env)
    return subprocess.run(
        ["/usr/bin/git", *args],
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        check=check,
    )


def _slugify(raw: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff_-]+", "-", raw.strip()).strip("-").lower()
    ascii_s = re.sub(r"[^a-z0-9_-]+", "-", s).strip("-")
    return ascii_s[:36] or "task"


def read_version_info(skill_dir: Path) -> dict[str, Any]:
    vp = skill_dir / "VERSION.json"
    if vp.exists():
        return json.loads(vp.read_text(encoding="utf-8"))
    return {"skill_name": SKILL_NAME, "version": "unknown", "github_repo": GITHUB_REPO_SLUG}


def _set_tree_writable(root: Path, writable: bool) -> None:
    if not root.exists():
        return
    if writable:
        os.chmod(root, 0o755)
    for dirpath, dirnames, filenames in os.walk(root, topdown=writable):
        p_dir = Path(dirpath)
        if ".git" in p_dir.parts:
            continue
        if writable:
            os.chmod(p_dir, 0o755)
        for fn in filenames:
            fp = p_dir / fn
            if fp.is_symlink():
                continue
            # Git 将执行位纳入版本。不能按后缀修改评测过的文件模式。
            is_exec = bool(fp.stat().st_mode & 0o111)
            os.chmod(fp, (0o755 if is_exec else 0o644) if writable else (0o555 if is_exec else 0o444))
        if not writable:
            os.chmod(p_dir, 0o555)
    if not writable:
        os.chmod(root, 0o555)


def install_client_git_hooks(repo_dir: Path) -> None:
    """Installs read-only `0555` `pre-commit` and `pre-push` hooks blocking any AI Agent from committing or pushing to `main`."""
    git_dir_out = _git(repo_dir, "rev-parse", "--git-common-dir").stdout.strip()
    git_dir = (repo_dir / git_dir_out).resolve()
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    pre_commit = hooks_dir / "pre-commit"
    pre_push = hooks_dir / "pre-push"
    for hp in (pre_commit, pre_push):
        if hp.exists():
            os.chmod(hp, 0o755)

    pre_commit.write_text(
        "#!/bin/sh\n"
        "set -eu\n"
        "BRANCH=$(/usr/bin/git symbolic-ref --quiet --short HEAD 2>/dev/null || echo detached)\n"
        "case \"$BRANCH\" in\n"
        "  rsi/*) exit 0 ;;\n"
        "  *) /usr/bin/env python3 \"" + str(VERIFIER_SCRIPT) + "\" \"local commit on $BRANCH\" ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    pre_push.write_text(
        "#!/bin/sh\n"
        "set -eu\n"
        "ZERO=\"0000000000000000000000000000000000000000\"\n"
        "NEED_HUMAN=0\n"
        "TARGET_DESC=\"\"\n"
        "while read local_ref local_sha remote_ref remote_sha; do\n"
        "  case \"$remote_ref\" in\n"
        "    refs/heads/rsi/*)\n"
        "      if [ \"$local_sha\" = \"$ZERO\" ]; then\n"
        "        NEED_HUMAN=1\n"
        "        TARGET_DESC=\"$remote_ref (delete remote branch)\"\n"
        "      elif [ \"$remote_sha\" != \"$ZERO\" ]; then\n"
        "        if ! /usr/bin/git merge-base --is-ancestor \"$remote_sha\" \"$local_sha\" 2>/dev/null; then\n"
        "          NEED_HUMAN=1\n"
        "          TARGET_DESC=\"$remote_ref (non-fast-forward force push)\"\n"
        "        fi\n"
        "      fi\n"
        "      ;;\n"
        "    *)\n"
        "      NEED_HUMAN=1\n"
        "      TARGET_DESC=\"$remote_ref\"\n"
        "      ;;\n"
        "  esac\n"
        "done\n"
        "if [ \"$NEED_HUMAN\" = \"1\" ]; then\n"
        "  /usr/bin/env python3 \"" + str(VERIFIER_SCRIPT) + "\" \"$TARGET_DESC\"\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    os.chmod(pre_commit, 0o555)
    os.chmod(pre_push, 0o555)


def ensure_worktree_not_readonly_main(skill_dir: Path) -> None:
    resolved = skill_dir.resolve()
    if (resolved / READONLY_LOCK_FILE).exists() or resolved in (MAIN_CHECKOUT.resolve(), LEGACY_MAIN_CHECKOUT.resolve()):
        raise RuntimeError(
            f"SAFETY LOCK: Direct mutation of global read-only main checkout ({resolved}) is STRICTLY FORBIDDEN! "
            "Run `skill-vcs bootstrap --workspace <WORKSPACE_ROOT>` to open an isolated task branch."
        )


def sync_local_main_from_github() -> dict[str, Any]:
    """
    Atomically fetches `origin/main` from `https://github.com/Lvmonz/skill-evolver.git`
    and fast-forwards/aligns local read-only `MAIN_CHECKOUT` to GitHub's latest `main`.
    Safe under concurrent multi-agent invocation via `fcntl.flock`.
    """
    HUB_ROOT.mkdir(parents=True, exist_ok=True)
    with SYNC_LOCK_PATH.open("a+", encoding="utf-8") as lock_f:
        fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
        try:
            if LEGACY_MAIN_CHECKOUT.exists() and not MAIN_CHECKOUT.exists():
                raise RuntimeError("检测到旧版受保护主干，请由所有者完成改名迁移后再同步")
            if not MAIN_CHECKOUT.exists() or not (MAIN_CHECKOUT / ".git").exists():
                if MAIN_CHECKOUT.exists():
                    raise RuntimeError("Refusing to replace an existing non-Git checkout")
                _git(HUB_ROOT, "clone", "--branch", "main", GITHUB_REMOTE_URL, str(MAIN_CHECKOUT))

            cur_url = _git(MAIN_CHECKOUT, "remote", "get-url", "origin", check=False).stdout.strip()
            if cur_url != GITHUB_REMOTE_URL:
                raise RuntimeError("Unexpected origin for local main checkout")
            if _git(MAIN_CHECKOUT, "branch", "--show-current").stdout.strip() != "main":
                raise RuntimeError("Refusing to sync a non-main checkout")
            if _git(MAIN_CHECKOUT, "status", "--porcelain").stdout.strip():
                raise RuntimeError("Refusing to update local main with uncommitted changes")

            before_sha = _git(MAIN_CHECKOUT, "rev-parse", "HEAD").stdout.strip()
            fetch_res = _git(MAIN_CHECKOUT, "fetch", "origin", "main", "--tags", check=False)
            network_synced = (fetch_res.returncode == 0)

            _set_tree_writable(MAIN_CHECKOUT, True)
            try:
                if network_synced:
                    _git(MAIN_CHECKOUT, "merge", "--ff-only", "origin/main")
                (MAIN_CHECKOUT / READONLY_LOCK_FILE).write_text(
                    "READ-ONLY GLOBAL MAIN CHECKOUT (SYNCED FROM GITHUB). DO NOT EDIT DIRECTLY.\n",
                    encoding="utf-8",
                )
                install_client_git_hooks(MAIN_CHECKOUT)
            finally:
                _set_tree_writable(MAIN_CHECKOUT, False)

            after_sha = _git(MAIN_CHECKOUT, "rev-parse", "HEAD").stdout.strip()
            ver = read_version_info(MAIN_CHECKOUT).get("version", "unknown")
            return {
                "github_remote": GITHUB_REMOTE_URL,
                "network_synced": network_synced,
                "previous_main_commit": before_sha,
                "latest_main_commit": after_sha,
                "updated": before_sha != after_sha,
                "main_version": ver,
                "fetch_warning": None if network_synced else fetch_res.stderr.strip()[:300],
            }
        finally:
            fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)


def resolve_or_bootstrap_worktree(workspace_dir: Path, task_slug: str | None = None) -> dict[str, Any]:
    """Reuse the workspace's local task branch or bootstrap from a local repository."""
    workspace_dir = workspace_dir.resolve()
    pointer_p = workspace_dir / "workspace" / "rsi" / "active_skill_worktree.json"
    if pointer_p.exists():
        try:
            info = json.loads(pointer_p.read_text(encoding="utf-8"))
            wt_p = Path(info.get("worktree_path", ""))
            expected = workspace_dir / ".skill_worktrees" / SKILL_NAME
            if wt_p.resolve() == expected and (expected / ".git").is_dir():
                branch = _task_branch(expected)
                if info.get("branch_name") == branch:
                    return info
        except (ValueError, OSError):
            pass
    return bootstrap_worktree(workspace_dir, task_slug=task_slug)


def bootstrap_worktree(workspace_dir: Path, task_slug: str | None = None, sync_rebase: bool = True) -> dict[str, Any]:
    workspace_dir = workspace_dir.resolve()
    sync_report = {"network_synced": False, "mode": "local"}

    wt_dir = workspace_dir / ".skill_worktrees" / SKILL_NAME
    pointer_p = workspace_dir / "workspace" / "rsi" / "active_skill_worktree.json"
    pointer_p.parent.mkdir(parents=True, exist_ok=True)

    if wt_dir.resolve() != wt_dir:
        raise RuntimeError("Task checkout must not traverse symlinks")
    if (wt_dir / ".git").is_dir():
        cur_branch = _task_branch(wt_dir)
        is_dirty = bool(_git(wt_dir, "status", "--porcelain").stdout.strip())
        rebased = False
        if sync_rebase and not is_dirty:
            rb = _git(wt_dir, "rebase", "origin/main", check=False)
            if rb.returncode == 0:
                rebased = True
            else:
                _git(wt_dir, "rebase", "--abort", check=False)

        head_sha = _git(wt_dir, "rev-parse", "HEAD").stdout.strip()
        base_sha = _git(wt_dir, "merge-base", "HEAD", "origin/main").stdout.strip()
        ver = read_version_info(wt_dir).get("version", "unknown")
        info = {
            "skill_name": SKILL_NAME,
            "github_repo": GITHUB_REPO_SLUG,
            "main_sync": sync_report,
            "workspace": str(workspace_dir),
            "worktree_path": str(wt_dir),
            "branch_name": cur_branch,
            "base_main_commit": base_sha,
            "current_head_commit": head_sha,
            "base_skill_version": ver,
            "rebased_onto_latest_main": rebased,
            "status": "REUSED_LOCAL_CHECKOUT",
        }
        pointer_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        return info

    wt_dir.parent.mkdir(parents=True, exist_ok=True)
    if wt_dir.exists():
        raise RuntimeError(f"Refusing to replace an existing task directory: {wt_dir}")

    slug = _slugify(task_slug or workspace_dir.name)
    date_tag = dt.datetime.now().strftime("%Y%m%d")
    short_uid = uuid.uuid4().hex[:6]
    branch_name = f"rsi/{slug}-{date_tag}-{short_uid}"

    source = MAIN_CHECKOUT if (MAIN_CHECKOUT / ".git").is_dir() else Path(__file__).resolve().parents[1]
    if not (source / ".git").exists():
        raise RuntimeError("Missing local Git source. Configure SKILL_GIT_HUB_ROOT or run sync-main explicitly.")
    _git(wt_dir.parent, "clone", "--local", "--no-hardlinks", "--branch", "main", str(source), str(wt_dir))
    _set_tree_writable(wt_dir, True)
    (wt_dir / READONLY_LOCK_FILE).unlink(missing_ok=True)
    _git(wt_dir, "remote", "set-url", "origin", GITHUB_REMOTE_URL)
    _git(wt_dir, "checkout", "-b", branch_name, "main")
    install_client_git_hooks(wt_dir)

    base_sha = _git(wt_dir, "rev-parse", "HEAD").stdout.strip()
    ver = read_version_info(wt_dir).get("version", "unknown")
    info = {
        "skill_name": SKILL_NAME,
        "github_repo": GITHUB_REPO_SLUG,
        "main_sync": sync_report,
        "workspace": str(workspace_dir),
        "worktree_path": str(wt_dir),
        "branch_name": branch_name,
        "base_main_commit": base_sha,
        "current_head_commit": base_sha,
        "base_skill_version": ver,
        "canonical_origin": GITHUB_REMOTE_URL,
        "bootstrapped_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "CREATED_LOCAL_CHECKOUT",
    }
    pointer_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def _task_branch(worktree_dir: Path) -> str:
    ensure_worktree_not_readonly_main(worktree_dir)
    branch = _git(worktree_dir, "branch", "--show-current").stdout.strip()
    if not branch.startswith("rsi/"):
        raise RuntimeError(f"Expected an isolated 'rsi/*' branch, found '{branch}'")
    return branch


def require_clean_task_branch(worktree_dir: Path) -> str:
    branch = _task_branch(worktree_dir)
    if _git(worktree_dir, "status", "--porcelain").stdout.strip():
        raise RuntimeError("Refusing to include or discard existing local changes")
    return branch


def commit_worktree_round(
    worktree_dir: Path, round_id: str, message: str, paths: list[str] | None = None,
) -> dict[str, Any]:
    """Keep this validated round on the local task branch only."""
    branch = _task_branch(worktree_dir)
    status_out = _git(worktree_dir, "status", "--porcelain").stdout.strip()
    if not status_out:
        return {"committed": False, "pushed_to_github": False, "branch": branch, "commit_sha": _git(worktree_dir, "rev-parse", "HEAD").stdout.strip(), "diff": ""}

    commit_msg = f"rsi({round_id}): {message.strip()}"
    # Commit only tracked files within the validated scope. Never stage unrelated new files.
    _git(worktree_dir, "commit", "-m", commit_msg, "--only", "--", *(paths or ["."]))
    sha = _git(worktree_dir, "rev-parse", "HEAD").stdout.strip()
    diff_patch = _git(worktree_dir, "show", "--stat", "--patch", "--format=", "HEAD").stdout.strip()
    return {
        "committed": True,
        "branch": branch,
        "commit_sha": sha,
        "commit_message": commit_msg,
        "pushed_to_github": False,
        "diff": diff_patch,
    }


def rollback_worktree_dirty(worktree_dir: Path, paths: list[str]) -> None:
    _task_branch(worktree_dir)
    if paths:
        _git(worktree_dir, "restore", "--source=HEAD", "--staged", "--worktree", "--", *paths)


def _archive_skill(repo: Path, commit: str, dest: Path) -> dict[str, tuple[str, str]]:
    """将指定提交导出为普通文件。对照原始 Git 树逐一复核字节、模式和文件清单。"""
    from evo_store import _manifest

    entries = {}
    for record in _git(repo, "ls-tree", "-rz", "--full-tree", commit).stdout.split("\0"):
        if not record:
            continue
        meta, name = record.split("\t", 1)
        mode, kind, oid = meta.split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"Refusing symlink, submodule or special Git entry: {name}")
        if (any(part.casefold() in ("", ".", "..", ".git") for part in name.split("/"))
                or "\\" in name or not name.isprintable()):
            raise ValueError(f"Unsafe Git path: {name!r}")
        entries[name] = (mode, oid)

    dest.mkdir(mode=0o700)
    archive = dest.with_suffix(".tar")
    _git(repo, "-c", "core.autocrlf=false", "archive", "--format=tar", f"--output={archive}", commit)
    pending = entries.copy()
    # 禁用自动解包。仅允许树中列出的普通文件，禁止链接、路径穿越和重复成员。
    with tarfile.open(archive, "r:") as stream:
        for member in stream:
            if member.isdir():
                continue
            if not member.isfile() or member.name not in pending:
                raise ValueError(f"Unexpected Git archive entry: {member.name!r}")
            mode, oid = pending.pop(member.name)
            path = dest / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.new("sha1" if len(oid) == 40 else "sha256")
            digest.update(f"blob {member.size}\0".encode("ascii"))
            with stream.extractfile(member) as source, path.open("xb") as target:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    target.write(chunk)
                    digest.update(chunk)
            if digest.hexdigest() != oid:
                raise ValueError(f"Git archive transformed the contents of {member.name}")
            path.chmod(0o555 if mode == "100755" else 0o444)
    # export-ignore、缓存目录等都可能隐藏 PR 中的未评测文件。
    if pending or _manifest(dest).keys() != entries.keys():
        raise ValueError("Git tree includes files omitted from the archive or evaluation snapshot")
    return entries


def _verify_proposal(
    experiment: Path, workspace: Path, repo: Path, main_sha: str, head_sha: str,
    validate_fn: Callable[[Path, Path], list[str]],
) -> dict[str, Any]:
    from evo_evidence import verify_promotion

    with tempfile.TemporaryDirectory(prefix="skill-pr-") as tmp:
        baseline, candidate = Path(tmp) / "baseline", Path(tmp) / "candidate"
        before = _archive_skill(repo, main_sha, baseline)
        after = _archive_skill(repo, head_sha, candidate)
        if before == after:
            raise ValueError("Empty candidate change")
        for control in ("scripts/skill_vcs.py", "scripts/multimodal_blind_arena.py"):
            if before.get(control) != after.get(control):
                raise ValueError(f"Automatic promotion cannot modify its own publisher: {control}")
        errors = validate_fn(candidate, workspace)
        if errors:
            raise ValueError("validate-skill failed:\n- " + "\n- ".join(errors))
        return verify_promotion(experiment, baseline, candidate)


def _check_origin(repo: Path) -> None:
    for flags in ([], ["--push"]):
        urls = _git(repo, "remote", "get-url", *flags, "--all", "origin").stdout.splitlines()
        if urls != [GITHUB_REMOTE_URL]:
            raise RuntimeError("Refusing to publish to an unexpected or ambiguous Git remote")


def _remote_head(repo: Path, branch: str, baseline: str) -> str | None:
    _check_origin(repo)
    ref = f"refs/heads/{branch}"
    lines = _git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main", ref).stdout.splitlines()
    heads = {name: sha for sha, name in (line.split("\t") for line in lines)}
    if heads.get("refs/heads/main") != baseline:
        raise RuntimeError("Remote main changed during verification. Re-evaluate before publishing.")
    return heads.get(ref)


def submit_pull_request(
    workspace_dir: Path,
    validate_fn: Callable[[Path, Path], list[str]],
    title: str,
    rationale: str,
    dry_run: bool = False,
    track_scope: str = "general",
    *, confirm_publish: str | None = None, experiment: Path | None = None,
) -> dict[str, Any]:
    """离线预览，或核对实验、分支和远端后送审。合并由仓库所有者人工完成。"""
    if not dry_run:
        if confirm_publish != GITHUB_REPO_SLUG:
            raise RuntimeError(f"Requires separate user approval and --confirm-publish {GITHUB_REPO_SLUG}")
        if experiment is None or not experiment.is_absolute() or not experiment.is_dir():
            raise ValueError("Publishing requires --experiment /absolute/path/to/verified-run")
    workspace_dir = workspace_dir.resolve()
    wt_dir = workspace_dir / ".skill_worktrees" / SKILL_NAME
    if wt_dir.resolve() != wt_dir or not (wt_dir / ".git").is_dir() or (wt_dir / ".git").is_symlink():
        raise RuntimeError("Missing isolated task checkout. Run skill-vcs bootstrap first.")
    branch = require_clean_task_branch(wt_dir)
    if not dry_run:
        if not shutil.which(GH_BIN):
            raise RuntimeError("GitHub CLI is required before publishing")
        _check_origin(wt_dir)
        _git(wt_dir, "fetch", "--no-tags", "--no-recurse-submodules", "origin",
             "refs/heads/main:refs/remotes/origin/main")

    # 固定两个提交。后续导出、比对、审计及最终推送均使用相同的对象 ID。
    head_sha = _git(wt_dir, "rev-parse", "HEAD").stdout.strip()
    main_sha = _git(wt_dir, "rev-parse", "refs/remotes/origin/main").stdout.strip()
    base_sha = _git(wt_dir, "merge-base", main_sha, head_sha).stdout.strip()
    commits_ahead = int(_git(wt_dir, "rev-list", "--count", f"{main_sha}..{head_sha}").stdout.strip())
    changed_files = _git(wt_dir, "diff", "--name-only", f"{base_sha}..{head_sha}").stdout.splitlines()
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    pr_id = f"PR-{ts}-{_slugify(branch[4:])}-{head_sha[:8]}"
    if dry_run:
        return {
            "submitted": False,
            "dry_run": True,
            "promotion_verified": False,
            "github_repo": GITHUB_REPO_SLUG,
            "would_create_pr_id": pr_id,
            "branch": branch,
            "commits_ahead": commits_ahead,
            "changed_files": changed_files,
            "head_commit": head_sha,
            "cached_main_commit": main_sha,
            "based_on_cached_main": base_sha == main_sha,
            "validate_skill_passed": None,
        }
    if not commits_ahead:
        return {"submitted": False, "branch": branch, "reason": "No commits ahead of origin/main"}
    if base_sha != main_sha:
        raise ValueError("Branch is behind origin/main. Rebuild and re-evaluate on the latest baseline.")
    evidence = _verify_proposal(experiment, workspace_dir, wt_dir, main_sha, head_sha, validate_fn)
    if (not isinstance(evidence, dict) or not evidence
            or any(type(value) not in (str, int, bool, float) for value in evidence.values())):
        raise ValueError("Expected verified promotion statistics")

    # 仅发布复核返回的汇总数据，禁止从历史盲评、旧账本或创作记录拼装证据。
    proposal_md = (
        f"## AIGC track: {track_scope}\n\n{rationale}\n\n"
        f"## Verified candidate for owner review\n"
        f"- Baseline: `{main_sha}`\n- Candidate: `{head_sha}`\n"
        f"- Branch: `{branch}`\n- Audit: `{pr_id}`\n"
        f"- Static validation: passed\n\n"
        f"```json\n{json.dumps(evidence, ensure_ascii=False, allow_nan=False, indent=2)}\n```\n\n"
        "Re-evaluate if the base or candidate changes before manual merge.\n"
    )
    if len(proposal_md) > 60000:
        raise ValueError("PR body too long to publish complete verification data")
    commit_log = _git(wt_dir, "log", "--oneline", f"{main_sha}..{head_sha}").stdout.splitlines()
    diff_patch = _git(wt_dir, "diff", "--no-ext-diff", "--no-textconv", f"{main_sha}..{head_sha}").stdout

    gh_env = {**os.environ, "GH_HOST": "github.com", "GH_PROMPT_DISABLED": "1"}
    existing = subprocess.run(
        [GH_BIN, "pr", "list", "--repo", GITHUB_REPO_SLUG, "--head", branch, "--state", "open",
         "--json", "number,url,baseRefName,isCrossRepository,autoMergeRequest"],
        capture_output=True, text=True, check=True, env=gh_env,
    )
    opened = json.loads(existing.stdout)
    if (not isinstance(opened, list) or len(opened) > 1
            or any(pr["baseRefName"] != "main" or pr["isCrossRepository"] is not False
                   or pr["autoMergeRequest"] is not None for pr in opened)):
        raise RuntimeError("Only one manual-review PR targeting main may be updated")

    # 复验期间任一端移动，停止本次发布。远程仅写隔离分支，不跟随标签。
    remote_head = _remote_head(wt_dir, branch, main_sha)
    if (require_clean_task_branch(wt_dir) != branch
            or _git(wt_dir, "rev-parse", "HEAD").stdout.strip() != head_sha):
        raise RuntimeError("Branch changed during verification. Re-evaluate before publishing.")
    # 即便最终树干净，历史中也可能含有已删除的未评测内容。每次只送出一份新快照。
    if remote_head != head_sha:
        parents = _git(wt_dir, "rev-list", "--parents", "-1", head_sha).stdout.split()[1:]
        if parents != [remote_head or main_sha]:
            raise ValueError("Publish one new candidate commit on origin/main or the existing remote PR branch")
    pr_dir = PR_ROOT / "open" / pr_id
    pr_dir.mkdir(parents=True)
    body_file = pr_dir / "PR_PROPOSAL.md"
    body_file.write_text(proposal_md, encoding="utf-8")
    (pr_dir / "diff.patch").write_text(diff_patch, encoding="utf-8")
    if remote_head != head_sha:
        _git(wt_dir, "push", "--no-follow-tags", "--recurse-submodules=no", "origin",
             f"{head_sha}:refs/heads/{branch}")
        if _remote_head(wt_dir, branch, main_sha) != head_sha:
            raise RuntimeError("Branch moved after push. PR metadata was not updated.")

    common = ["--repo", GITHUB_REPO_SLUG, "--title", title, "--body-file", str(body_file)]
    if opened:
        github_pr_number, github_pr_url = opened[0]["number"], opened[0]["url"]
        subprocess.run(
            [GH_BIN, "pr", "edit", str(github_pr_number), *common],
            capture_output=True, text=True, check=True, env=gh_env,
        )
    else:
        created = subprocess.run(
            [GH_BIN, "pr", "create", "--base", "main", "--head", branch, *common],
            capture_output=True, text=True, check=True, env=gh_env,
        )
        github_pr_url = created.stdout.strip().splitlines()[-1]
        match = re.search(r"/pull/(\d+)$", github_pr_url)
        github_pr_number = int(match[1]) if match else None

    if not github_pr_url or not github_pr_number:
        raise RuntimeError("GitHub PR was not confirmed")
    manifest = {
        "pr_id": pr_id,
        "github_repo": GITHUB_REPO_SLUG,
        "github_pr_number": github_pr_number,
        "github_pr_url": github_pr_url,
        "status": "OPEN_ON_GITHUB_AWAITING_OWNER",
        "track_scope": track_scope,
        "title": title,
        "rationale": rationale,
        "source_workspace": str(workspace_dir),
        "source_experiment": str(experiment),
        "pushed_to_github": remote_head != head_sha,
        "branch_name": branch,
        "base_main_commit": base_sha,
        "latest_origin_main_commit": main_sha,
        "head_commit": head_sha,
        "commits_ahead": commits_ahead,
        "commits": commit_log,
        "changed_files": changed_files,
        "validate_skill_passed": True,
        "conflict_with_latest_main": False,
        "promotion_verified": True,
        "empirical_evidence": evidence,
        "submitted_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    (pr_dir / "pr_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "submitted": True,
        "pr_id": pr_id,
        "github_pr_number": github_pr_number,
        "github_pr_url": github_pr_url,
        "pr_dir": str(pr_dir),
        "manifest": manifest,
    }


def list_pull_requests(status_filter: str = "open", *, online: bool = False) -> dict[str, Any]:
    norm = {"pending": "open", "rejected": "closed"}.get(status_filter, status_filter)
    gh_prs: list[dict[str, Any]] = []
    if online and shutil.which(GH_BIN):
        gh_state = "all" if norm == "all" else norm
        res = subprocess.run(
            [GH_BIN, "pr", "list", "--repo", GITHUB_REPO_SLUG, "--state", gh_state, "--json", "number,title,headRefName,state,url,createdAt"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            gh_prs = json.loads(res.stdout)

    buckets = ["open", "merged", "closed"] if norm == "all" else [norm]
    local_items: list[dict[str, Any]] = []
    for b in buckets:
        b_dir = PR_ROOT / b
        if not b_dir.exists():
            continue
        for d in sorted(b_dir.iterdir()):
            mp = d / "pr_manifest.json"
            if mp.exists():
                local_items.append(json.loads(mp.read_text(encoding="utf-8")))
    return {"filter": norm, "github_repo": GITHUB_REPO_SLUG, "github_pull_requests": gh_prs, "local_records": local_items}


def inspect_pull_request(pr_id_or_num: str, *, online: bool = False) -> dict[str, Any]:
    if online and pr_id_or_num.isdigit() and shutil.which(GH_BIN):
        v = subprocess.run(
            [GH_BIN, "pr", "view", pr_id_or_num, "--repo", GITHUB_REPO_SLUG, "--json", "number,title,state,body,headRefName,url"],
            capture_output=True,
            text=True,
            check=True,
        )
        d = subprocess.run(
            [GH_BIN, "pr", "diff", pr_id_or_num, "--repo", GITHUB_REPO_SLUG],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(v.stdout)
        return {"source": "github", "manifest": info, "proposal_markdown": info.get("body", ""), "diff_patch": d.stdout}

    for b in ("open", "merged", "closed"):
        d_dir = PR_ROOT / b / pr_id_or_num
        if d_dir.exists():
            return {
                "source": f"local/{b}",
                "manifest": json.loads((d_dir / "pr_manifest.json").read_text(encoding="utf-8")),
                "proposal_markdown": (d_dir / "PR_PROPOSAL.md").read_text(encoding="utf-8"),
                "diff_patch": (d_dir / "diff.patch").read_text(encoding="utf-8"),
            }
    raise RuntimeError(f"Pull Request '{pr_id_or_num}' not found on GitHub or in local open/merged/closed archive.")
