#!/usr/bin/env python3
"""
GitHub-Backed Git Worktree, Auto-Main-Sync & Pull Request Governance Engine for `skill-evolver` (v4.4)

Workflow Lifecycle for Every AI Agent:
1. Local Discovery: Agents find the skill locally at `~/.gemini/config/skills/skill-evolver`
   (symlinked to `/Users/jackchi/.local/share/skill-git-hub/skill-evolver-main`).
2. First Step on Every Use (`skill-vcs bootstrap`):
   - Acquires an exclusive file lock and pulls/fast-forwards local `skill-evolver-main` from
     GitHub `https://github.com/Lvmonz/skill-evolver.git` (`origin/main`), then re-locks it `0555/0444`;
   - Checks out an isolated per-workspace branch worktree `<WORKSPACE_ROOT>/.skill_worktrees/skill-evolver`
     on branch `rsi/<task_slug>-<date>-<id>` tracking the freshly updated `origin/main`, with `0555`
     `pre-commit` & `pre-push` hooks preventing any Agent push to `main`.
3. Self-Iteration (`meta-skill-evolve`):
   - Commits and pushes validated skill evolutions ONLY to `origin/rsi/<branch>` on GitHub.
4. Completion (`skill-vcs submit-pr`):
   - Pushes `rsi/<branch>` to GitHub and opens/updates a real GitHub Pull Request via `gh pr create`
     targeting `main` (plus a local backup packet in `pull_requests/open/`).
5. Human-Only Merge:
   - NO AI Agent can merge into `main` locally or on GitHub (enforced by Agent `PreToolUse` hooks,
     Codex `execpolicy` forbidden rules, Git `pre-push` PPID ancestry + `/dev/tty` challenge, and OS read-only lock).
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any, Callable

SKILL_NAME = "skill-evolver"
GITHUB_REPO_SLUG = "Lvmonz/skill-evolver"
GITHUB_REMOTE_URL = f"https://github.com/{GITHUB_REPO_SLUG}.git"
GH_BIN = "/opt/homebrew/bin/gh"

HUB_ROOT = Path(os.environ.get("SKILL_GIT_HUB_ROOT", "/Users/jackchi/.local/share/skill-git-hub"))
MAIN_CHECKOUT = HUB_ROOT / f"{SKILL_NAME}-main"
LEGACY_MAIN_CHECKOUT = HUB_ROOT / "aigc-reverse-forge-main"
PR_ROOT = HUB_ROOT / "pull_requests"
VERIFIER_SCRIPT = HUB_ROOT / "bin" / "verify_human_push.py"
SYNC_LOCK_PATH = HUB_ROOT / ".sync_main.lock"
READONLY_LOCK_FILE = ".readonly_main_lock"


def _git(cwd: Path, *args: str, check: bool = True, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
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
    return {"skill_name": SKILL_NAME, "version": "4.4.0", "github_repo": GITHUB_REPO_SLUG}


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
            is_exec = fp.suffix in (".py", ".sh")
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
            "Run `skill-vcs bootstrap --workspace <WORKSPACE_ROOT>` to sync latest main and open an isolated worktree branch."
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
                    _set_tree_writable(MAIN_CHECKOUT, True)
                    shutil.rmtree(MAIN_CHECKOUT)
                _git(HUB_ROOT, "clone", "--branch", "main", GITHUB_REMOTE_URL, str(MAIN_CHECKOUT))

            cur_url = _git(MAIN_CHECKOUT, "remote", "get-url", "origin", check=False).stdout.strip()
            if cur_url != GITHUB_REMOTE_URL:
                if cur_url:
                    _git(MAIN_CHECKOUT, "remote", "set-url", "origin", GITHUB_REMOTE_URL)
                else:
                    _git(MAIN_CHECKOUT, "remote", "add", "origin", GITHUB_REMOTE_URL)

            before_sha = _git(MAIN_CHECKOUT, "rev-parse", "HEAD").stdout.strip()
            fetch_res = _git(MAIN_CHECKOUT, "fetch", "origin", "main", "--tags", check=False)
            network_synced = (fetch_res.returncode == 0)

            _set_tree_writable(MAIN_CHECKOUT, True)
            try:
                if network_synced:
                    _git(MAIN_CHECKOUT, "checkout", "-f", "main")
                    _git(MAIN_CHECKOUT, "reset", "--hard", "origin/main")
                (MAIN_CHECKOUT / READONLY_LOCK_FILE).write_text(
                    "READ-ONLY GLOBAL MAIN CHECKOUT (SYNCED FROM GITHUB). DO NOT EDIT DIRECTLY.\n",
                    encoding="utf-8",
                )
                install_client_git_hooks(MAIN_CHECKOUT)
            finally:
                _set_tree_writable(MAIN_CHECKOUT, False)

            after_sha = _git(MAIN_CHECKOUT, "rev-parse", "HEAD").stdout.strip()
            ver = read_version_info(MAIN_CHECKOUT).get("version", "4.4.0")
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
    """Returns active task worktree metadata, auto-syncing `main` from GitHub and bootstrapping on first use."""
    workspace_dir = workspace_dir.resolve()
    pointer_p = workspace_dir / "workspace" / "rsi" / "active_skill_worktree.json"
    if pointer_p.exists():
        try:
            info = json.loads(pointer_p.read_text(encoding="utf-8"))
            wt_p = Path(info.get("worktree_path", ""))
            if wt_p.exists() and (wt_p / ".git").exists() and wt_p.name == SKILL_NAME:
                return info
        except Exception:
            pass
    return bootstrap_worktree(workspace_dir, task_slug=task_slug)


def bootstrap_worktree(workspace_dir: Path, task_slug: str | None = None, sync_rebase: bool = True) -> dict[str, Any]:
    workspace_dir = workspace_dir.resolve()
    sync_report = sync_local_main_from_github()

    wt_dir = workspace_dir / ".skill_worktrees" / SKILL_NAME
    pointer_p = workspace_dir / "workspace" / "rsi" / "active_skill_worktree.json"
    pointer_p.parent.mkdir(parents=True, exist_ok=True)

    if wt_dir.exists() and (wt_dir / ".git").exists():
        _git(wt_dir, "remote", "set-url", "origin", GITHUB_REMOTE_URL)
        install_client_git_hooks(wt_dir)
        _git(wt_dir, "fetch", "origin", "main", "--tags", check=False)
        cur_branch = _git(wt_dir, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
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
        ver = read_version_info(wt_dir).get("version", "4.4.0")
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
            "status": "SYNCED_MAIN_AND_REUSED_WORKTREE",
        }
        pointer_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        return info

    wt_dir.parent.mkdir(parents=True, exist_ok=True)
    if wt_dir.exists():
        shutil.rmtree(wt_dir)

    slug = _slugify(task_slug or workspace_dir.name)
    date_tag = dt.datetime.now().strftime("%Y%m%d")
    short_uid = uuid.uuid4().hex[:6]
    branch_name = f"rsi/{slug}-{date_tag}-{short_uid}"

    _git(wt_dir.parent, "clone", "--no-hardlinks", "--branch", "main", str(MAIN_CHECKOUT), str(wt_dir))
    _set_tree_writable(wt_dir, True)
    (wt_dir / READONLY_LOCK_FILE).unlink(missing_ok=True)
    _git(wt_dir, "remote", "set-url", "origin", GITHUB_REMOTE_URL)
    if sync_report["network_synced"]:
        _git(wt_dir, "fetch", "origin", "main", "--tags", check=False)
        _git(wt_dir, "checkout", "-b", branch_name, "origin/main")
    else:
        _git(wt_dir, "checkout", "-b", branch_name, "main")
    install_client_git_hooks(wt_dir)

    base_sha = _git(wt_dir, "rev-parse", "HEAD").stdout.strip()
    ver = read_version_info(wt_dir).get("version", "4.4.0")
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
        "status": "SYNCED_MAIN_AND_CREATED_ISOLATED_WORKTREE",
    }
    pointer_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def commit_worktree_round(worktree_dir: Path, round_id: str, message: str) -> dict[str, Any]:
    """Commits validated round skill updates onto the isolated `rsi/*` branch and pushes branch to GitHub."""
    ensure_worktree_not_readonly_main(worktree_dir)
    install_client_git_hooks(worktree_dir)
    branch = _git(worktree_dir, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch == "main" or not branch.startswith("rsi/"):
        raise RuntimeError(f"Worktree must be on an isolated 'rsi/*' branch, found '{branch}'")

    status_out = _git(worktree_dir, "status", "--porcelain").stdout.strip()
    if not status_out:
        return {"committed": False, "branch": branch, "commit_sha": _git(worktree_dir, "rev-parse", "HEAD").stdout.strip(), "diff": ""}

    _git(worktree_dir, "add", "-A")
    commit_msg = f"rsi({round_id}): {message.strip()}"
    _git(worktree_dir, "commit", "-m", commit_msg)
    sha = _git(worktree_dir, "rev-parse", "HEAD").stdout.strip()
    diff_patch = _git(worktree_dir, "show", "--stat", "--patch", "--format=", "HEAD").stdout.strip()
    push_res = _git(worktree_dir, "push", "-u", "origin", branch, check=False)
    return {
        "committed": True,
        "branch": branch,
        "commit_sha": sha,
        "commit_message": commit_msg,
        "pushed_to_github": push_res.returncode == 0,
        "diff": diff_patch,
    }


def rollback_worktree_dirty(worktree_dir: Path) -> None:
    ensure_worktree_not_readonly_main(worktree_dir)
    _git(worktree_dir, "checkout", "--", ".")
    _git(worktree_dir, "clean", "-fd")


def _collect_empirical_evidence(workspace_dir: Path) -> dict[str, Any]:
    evidence: dict[str, Any] = {"verdicts": [], "turing_streak_verdicts": [], "tournament_summary": None, "skill_evolutions": 0}
    rsi_dir = workspace_dir / "workspace" / "rsi"
    blind_dir = workspace_dir / "workspace" / "blind_eval"
    turing_dir = workspace_dir / "workspace" / "turing_eval"
    if (rsi_dir / "skill_evolution_ledger.jsonl").exists():
        lines = [ln for ln in (rsi_dir / "skill_evolution_ledger.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        evidence["skill_evolutions"] = len(lines)
    if (rsi_dir / "model_tournament_ledger.json").exists():
        try:
            t_led = json.loads((rsi_dir / "model_tournament_ledger.json").read_text(encoding="utf-8"))
            pool = t_led.get("candidate_pool", [])
            status_counts: dict[str, int] = {}
            evaluated = []
            for ent in pool:
                st = str(ent.get("status", "UNKNOWN"))
                status_counts[st] = status_counts.get(st, 0) + 1
                if st not in ("REGISTERED", "AUXILIARY", "RESERVE_UNTESTED", "INVENTORY_ONLY") or ent.get("last_blind_score") is not None or ent.get("last_pre_veto") is not None:
                    evaluated.append({
                        k: ent[k]
                        for k in ("model_code", "family", "status", "last_pre_veto", "last_blind_score", "strongest_axis", "eliminated_at", "elimination_reason")
                        if k in ent
                    })
            evidence["tournament_summary"] = {
                "total_catalog_registered": len(pool),
                "status_counts": status_counts,
                "evaluated_models": evaluated,
            }
        except Exception:
            pass
    if blind_dir.exists():
        for vp in sorted(blind_dir.rglob("blind_arena_verdict.json")):
            try:
                vd = json.loads(vp.read_text(encoding="utf-8"))
                g2 = vd.get("gate2_swap_debiased_gsb", {})
                evidence["verdicts"].append({
                    "round_id": vd.get("round_id"),
                    "final_passed": vd.get("final_passed"),
                    "overall_gsb": g2.get("debiased_overall_gsb"),
                    "candidate_weighted_score": g2.get("candidate_weighted_score_1_to_5"),
                    "reference_weighted_score": g2.get("reference_weighted_score_1_to_5"),
                })
            except Exception:
                pass
    if turing_dir.exists():
        for tp in sorted(turing_dir.rglob("turing_*_streak_verdict.json")):
            try:
                td = json.loads(tp.read_text(encoding="utf-8"))
                evidence["turing_streak_verdicts"].append({
                    "challenge_id": td.get("challenge_id"),
                    "turing_streak_passed": td.get("turing_5_streak_passed", td.get("turing_streak_passed")),
                    "consecutive_rounds_survived": td.get("consecutive_rounds_survived"),
                    "total_rounds_run": td.get("total_rounds_run"),
                    "pure_human_ear_blindfold": td.get("pure_human_ear_blindfold", True),
                })
            except Exception:
                pass
    return evidence


def submit_pull_request(
    workspace_dir: Path,
    validate_fn: Callable[[Path, Path], list[str]],
    title: str,
    rationale: str,
    dry_run: bool = False,
    track_scope: str = "general",
) -> dict[str, Any]:
    """
    Phase 5 Finalization Action (Agent-safe, PR-only):
    Validates isolated branch, pushes `rsi/*` to GitHub `Lvmonz/skill-evolver`,
    and opens/updates a real GitHub Pull Request targeting `main` via `gh pr create`
    (plus a local backup packet in `pull_requests/open/`).
    """
    workspace_dir = workspace_dir.resolve()
    wt_info = resolve_or_bootstrap_worktree(workspace_dir)
    wt_dir = Path(wt_info["worktree_path"])
    ensure_worktree_not_readonly_main(wt_dir)
    install_client_git_hooks(wt_dir)

    val_errs = validate_fn(wt_dir, workspace_dir)
    if val_errs:
        raise RuntimeError("Cannot submit PR — validate-skill failed:\n- " + "\n- ".join(val_errs))

    if not dry_run and _git(wt_dir, "status", "--porcelain").stdout.strip():
        commit_worktree_round(wt_dir, "final", title)

    _git(wt_dir, "fetch", "origin", "main", check=False)
    branch = _git(wt_dir, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    commits_ahead = int(_git(wt_dir, "rev-list", "--count", "origin/main..HEAD").stdout.strip())
    if commits_ahead == 0:
        return {
            "submitted": False,
            "branch": branch,
            "reason": "Branch has 0 new commits ahead of origin/main; no Pull Request needed.",
        }

    head_sha = _git(wt_dir, "rev-parse", "HEAD").stdout.strip()
    main_sha = _git(wt_dir, "rev-parse", "origin/main").stdout.strip()
    base_sha = _git(wt_dir, "merge-base", "origin/main", "HEAD").stdout.strip()
    changed_files = [ln.strip() for ln in _git(wt_dir, "diff", "--name-only", f"{base_sha}..HEAD").stdout.splitlines() if ln.strip()]
    commit_log = [ln.strip() for ln in _git(wt_dir, "log", "--oneline", "origin/main..HEAD").stdout.splitlines() if ln.strip()]
    diff_patch = _git(wt_dir, "diff", f"{base_sha}..HEAD").stdout
    mt = _git(wt_dir, "merge-tree", "--write-tree", "origin/main", "HEAD", check=False)
    has_conflict = (mt.returncode != 0)

    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    slug_tail = branch.replace("rsi/", "")[:28]
    pr_id = f"PR-{ts}-{slug_tail}"

    if dry_run:
        return {
            "submitted": False,
            "dry_run": True,
            "github_repo": GITHUB_REPO_SLUG,
            "would_create_pr_id": pr_id,
            "branch": branch,
            "commits_ahead": commits_ahead,
            "changed_files": changed_files,
            "conflict_with_latest_main": has_conflict,
        }

    _git(wt_dir, "push", "-u", "origin", branch)

    evidence = _collect_empirical_evidence(workspace_dir)
    proposal_md = (
        f"## 1. AIGC Track Scope & Cross-Genre Generalizability Rationale (`track={track_scope}`)\n"
        f"- **Target AIGC Track**: `{track_scope}` (Must generalize across ALL genres/styles/topics within this AIGC track; zero single-project customization)\n\n"
        f"{rationale}\n\n"
        f"## 2. Metadata & Verification Gates\n"
        f"- **Local Audit ID**: `{pr_id}`\n"
        f"- **Branch**: `{branch}` (`{commits_ahead}` commit(s) ahead of base `{base_sha[:8]}`)\n"
        f"- **Source Workspace**: `{workspace_dir}`\n"
        f"- **Conflict with Current `main` (`{main_sha[:8]}`)**: `{'YES' if has_conflict else 'NO (Clean Merge)'}`\n"
        f"- **`validate-skill` Deterministic Meta-Gate**: `PASSED`\n\n"
        f"## 3. Changed Files\n" + "\n".join(f"- `{cf}`" for cf in changed_files) + "\n\n"
        f"## 4. Commit History\n" + "\n".join(f"- `{cl}`" for cl in commit_log) + "\n\n"
        f"## 5. Empirical Blind-Arena & Tournament Evidence\n```json\n{json.dumps(evidence, ensure_ascii=False, indent=2)}\n```\n"
    )

    pr_dir = PR_ROOT / "open" / pr_id
    pr_dir.mkdir(parents=True, exist_ok=True)
    if len(proposal_md) > 60000:
        (pr_dir / "PR_PROPOSAL_FULL.md").write_text(proposal_md, encoding="utf-8")
        proposal_md = (
            proposal_md[:59500]
            + "\n```\n\n*(Truncated to fit GitHub 65,536-char PR body limit; full evidence saved in local `PR_PROPOSAL_FULL.md`.)*\n"
        )
    body_file = pr_dir / "PR_PROPOSAL.md"
    body_file.write_text(proposal_md, encoding="utf-8")
    (pr_dir / "diff.patch").write_text(diff_patch, encoding="utf-8")

    github_pr_url = None
    github_pr_number = None
    if Path(GH_BIN).exists():
        existing = subprocess.run(
            [GH_BIN, "pr", "list", "--repo", GITHUB_REPO_SLUG, "--head", branch, "--state", "open", "--json", "number,url"],
            capture_output=True,
            text=True,
            check=False,
        )
        ex_list = json.loads(existing.stdout) if existing.returncode == 0 and existing.stdout.strip() else []
        if ex_list:
            github_pr_number = ex_list[0]["number"]
            github_pr_url = ex_list[0]["url"]
            subprocess.run(
                [GH_BIN, "pr", "edit", str(github_pr_number), "--repo", GITHUB_REPO_SLUG, "--title", title, "--body-file", str(body_file)],
                capture_output=True,
                text=True,
                check=False,
            )
        else:
            cr = subprocess.run(
                [
                    GH_BIN, "pr", "create",
                    "--repo", GITHUB_REPO_SLUG,
                    "--base", "main",
                    "--head", branch,
                    "--title", title,
                    "--body-file", str(body_file),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if cr.returncode == 0:
                github_pr_url = cr.stdout.strip().splitlines()[-1].strip()
                m_num = re.search(r"/pull/(\d+)$", github_pr_url)
                if m_num:
                    github_pr_number = int(m_num.group(1))
            else:
                raise RuntimeError(f"GitHub PR creation failed: {cr.stderr.strip() or cr.stdout.strip()}")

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
        "branch_name": branch,
        "base_main_commit": base_sha,
        "latest_origin_main_commit": main_sha,
        "head_commit": head_sha,
        "commits_ahead": commits_ahead,
        "commits": commit_log,
        "changed_files": changed_files,
        "validate_skill_passed": True,
        "conflict_with_latest_main": has_conflict,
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


def list_pull_requests(status_filter: str = "open") -> dict[str, Any]:
    norm = {"pending": "open", "rejected": "closed"}.get(status_filter, status_filter)
    gh_prs: list[dict[str, Any]] = []
    if Path(GH_BIN).exists():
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


def inspect_pull_request(pr_id_or_num: str) -> dict[str, Any]:
    if pr_id_or_num.isdigit() and Path(GH_BIN).exists():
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
