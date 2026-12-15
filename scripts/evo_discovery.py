"""只读盘点项目 Skill。只汇总旧账本声明的变更，不能用它证明评测有效。"""
from __future__ import annotations

from datetime import datetime, timezone
import errno
import hashlib
import json
from pathlib import Path
import re
import stat

from evo_store import checked_path, skill_hash, skill_name


_LOCATIONS = ("", ".agents", ".codex", ".claude")
_LEDGERS = ("skill_evolution_ledger.jsonl", "skill_optimization_trajectory.jsonl")
_MAX_BYTES = 4 * 1024 * 1024
_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\\|;&<>$`\u202a-\u202e\u2066-\u2069]")


def _safe(path: Path) -> bool:
    return ".." not in path.parts and not _UNSAFE.search(str(path))


def _children(folder: Path):
    # 禁止通过搜索目录的链接扩大项目范围。仅允许包目录本身是项目内别名。
    if not folder.is_symlink() and folder.is_dir():
        yield from sorted(folder.iterdir())


def _regular(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _inventory(project: Path, scan_packages: bool):
    packages, rules = [], []
    if _regular(project / "AGENTS.md"):
        rules.append("AGENTS.md")
    for prefix in _LOCATIONS:
        base = project / prefix
        if base.is_symlink():
            continue
        if scan_packages:
            packages.extend(_children(base / "skills"))
        if prefix:
            for entry in _children(base / "rules"):
                if re.fullmatch(r"[\w.-]+\.md", entry.name) and _regular(entry):
                    rules.append(entry.relative_to(project).as_posix())
    return packages, rules


def _target(project: Path, path: Path, explicit: bool) -> Path | None:
    if not _safe(path):
        raise ValueError("unsafe target path")
    source = project / path
    try:
        if source.is_relative_to(project):
            root = source.resolve(strict=True)
            if not root.is_relative_to(project):
                if explicit:
                    raise ValueError("target link escapes project")
                return None
        else:
            # 只有调用方显式指定的真实绝对路径可以在项目之外。
            root = checked_path(source)
    except (OSError, RuntimeError) as exc:
        # Python 3.13 起，循环链接由 RuntimeError 改报 OSError(ELOOP)。
        if isinstance(exc, OSError) and exc.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            raise
        if explicit:
            raise ValueError("missing target or cyclic link") from None
        return None
    if not _safe(root):
        raise ValueError("unsafe resolved target path")
    reserved = [project / prefix / "rules" for prefix in _LOCATIONS if prefix]
    reserved.append(project / "workspace")
    if root == project or root in project.parents or any(root.is_relative_to(p) for p in reserved):
        if explicit:
            raise ValueError("project, runtime and rule directories cannot be targets")
        return None
    if not root.is_dir() or not _regular(root / "SKILL.md"):
        if explicit:
            raise ValueError("expected a regular Skill package")
        return None
    return root


def _digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def _unique(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate JSON key")
    return record


def _records(path: Path, *, ledger=False):
    # 固定文件名、普通文件、有限长度。绝不沿日志内的文件名打开补丁、评语或凭据。
    if not _regular(path):
        return
    with path.open("rb") as stream:
        size = path.stat().st_size
        if size > _MAX_BYTES:
            if not ledger:
                return
            stream.seek(size - _MAX_BYTES)
            stream.readline(_MAX_BYTES)  # 舍弃可能不完整的第一行
        data = stream.read(_MAX_BYTES)
    for raw in data.splitlines() if ledger else [data]:
        try:
            record = json.loads(raw, object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict):
            yield record


def _timestamp(value, default):
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
            if not parsed.tzinfo:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    return default


def _changes(row, targets):
    # 旧记录使用「目录名:包内相对路径」。只给唯一匹配的目录归因，绝不解析为本地路径。
    summary = {}
    for src, dest in (("rolled_back_by_meta_gate", "rolled_back"), ("skill_modified", "skill_modified")):
        if type(row.get(src)) is bool:
            summary[dest] = row[src]
    if isinstance(row.get("validation_errors"), list):
        summary["validation_error_count"] = len(row["validation_errors"])
    files = row.get("modified_files")
    if isinstance(files, list):
        counts = [0] * len(targets)
        optimizer = unknown = 0
        for item in files:
            owner, _, rel = item.partition(":") if isinstance(item, str) else ("", "", "")
            if not rel or ":" in rel or Path(rel).is_absolute() or not _safe(Path(rel)):
                unknown += 1
            elif owner == "rsi_skill":
                optimizer += 1
            elif targets.count(owner) == 1:
                counts[targets.index(owner)] += 1
            else:
                unknown += 1
        summary.update(target_file_counts=counts, optimizer_file_count=optimizer,
                       unattributed_file_count=unknown)
    return summary


def _trajectory(workspace, targets, window):
    folder = workspace / "rsi"
    if folder.is_symlink() or not folder.is_dir():
        return []
    changes = {}
    for name in _LEDGERS:
        path = folder / name
        if not _regular(path):
            continue
        mtime = path.stat().st_mtime
        for index, record in enumerate(_records(path, ledger=True)):
            rid = record.get("round_id")
            if type(rid) not in (str, int) or not str(rid).strip():
                continue
            stamp = record.get("timestamp")
            when = _timestamp(stamp, mtime)
            commit = record.get("git_commit")
            sha = commit.get("commit_sha") if isinstance(commit, dict) else None
            key = _digest([rid, stamp if isinstance(stamp, str) else None,
                           sha if isinstance(sha, str) else None])
            summary = _changes(record, targets)
            if not summary:
                continue
            if key in changes and changes[key][2] != summary:
                summary = {"conflict": True}  # 镜像账本冲突时不归因
            changes[key] = (when, index, summary, _digest(rid))
    ordered = sorted(changes.values(), key=lambda entry: entry[:2])
    return [dict(summary, round_sha256=rid, summary_sha256=_digest(summary))
            for _, _, summary, rid in ordered[-window:]]


def _rounds(workspace, window):
    files = []
    for arena in _children(workspace):
        if not arena.name.startswith("workflow_turing_arena"):
            continue
        for folder in _children(arena):
            if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r"round_[0-9]+", folder.name):
                continue
            path = folder / "round_summary.json"
            if _regular(path):
                files.append((path.stat().st_mtime_ns, path))
    recent = []
    for _, path in sorted(files, reverse=True):
        for record in _records(path):
            # 只读汇总标志，不能据此判断评语针对哪个样本，更不能向生成方传递原始评语。
            caught = record.get("judge_caught_synthetic")
            passed = record.get("final_passed")
            if type(caught) is not bool and type(passed) is not bool:
                continue
            rid = record.get("round_id")
            if type(rid) not in (str, int) or not str(rid).strip():
                rid = str(path.parent.relative_to(workspace))
            summary = {}
            if type(caught) is bool:
                summary["judge_caught_synthetic"] = caught
            if type(passed) is bool:
                summary["passed"] = passed
            recent.append(dict(summary, round_sha256=_digest(rid), summary_sha256=_digest(summary)))
        if len(recent) == window:
            break
    return recent[::-1]


def discover(project: Path, optimizer: Path, targets: list[Path], history_window: int = 5) -> dict:
    """显式列表替代自动发现。相对目标以 project 为基准，历史计数按返回包序排列。"""
    if type(history_window) is not int or history_window < 0:
        raise ValueError("history_window must be a nonnegative integer")
    if not _safe(project) or not _safe(optimizer):
        raise ValueError("unsafe project or optimizer path")
    project, optimizer = checked_path(project), checked_path(optimizer)
    if not project.is_dir():
        raise ValueError("missing project")
    meta = dict(name=skill_name(optimizer), path=str(optimizer), sha256=skill_hash(optimizer))
    reserved = {meta["name"].casefold(), "skill-evolver", "aigc-reverse-forge", "workspace_rules"}
    packages, rules = _inventory(project, not targets)
    roots, names, selected = [], set(), []
    for source in targets or packages:
        root = _target(project, source, bool(targets))
        if root is None or root in roots:
            continue
        name = skill_name(root)
        if (root == optimizer or name.casefold() in reserved or root.name.casefold() in reserved):
            if targets:
                raise ValueError("optimizer or workspace rules cannot be a target")
            continue
        if name.casefold() in names:
            raise ValueError("duplicate target Skill name")
        if any(root in other.parents or other in root.parents for other in [optimizer, *roots]):
            raise ValueError("overlapping Skill packages")
        roots.append(root)
        names.add(name.casefold())
        selected.append(dict(name=name, path=str(root), sha256=skill_hash(root)))

    history = dict(window=history_window, trajectory=[], rounds=[])
    workspace = project / "workspace"
    if history_window and not workspace.is_symlink() and workspace.is_dir():
        history["trajectory"] = _trajectory(workspace, [p.name for p in roots], history_window)
        history["rounds"] = _rounds(workspace, history_window)
    return dict(targets=selected, optimizer=meta, history=history, rule_files=rules)
