"""Content-addressed Skill snapshots. No source Git state or network is used.

A package is a set of regular files. The hash covers relative paths, bytes,
and Git's executable flag. File times, ownership and empty directories do
not participate. Secret screening is by filename, not a content scanner.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile


_SKIP = {
    ".git", ".hg", ".svn", ".evo-store", ".readonly_main_lock", ".ds_store",
    ".skill_worktrees", ".venv", "venv", "node_modules", "__pycache__",
    ".cache", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox", ".nox",
    ".coverage", ".ipynb_checkpoints",
}
_RUN_DIRS = {"workspace", "output", "outputs", "logs", "build", "dist", "tmp", "runs"}
_PRIVATE = re.compile(
    r"^(?:(?:judge|detective_raw|round|blind_arena|turing_\d+_streak)_verdict\.json|"
    r"round_summary\.json|skill_(?:evolution_ledger|optimization_trajectory)\.jsonl)$|"
    r"^(?:\.env(?:[.\-_].*)?|\.envrc|\.netrc|\.npmrc|\.pypirc|\.git-credentials|\.envrc\.local|"
    r"\.aws|\.ssh|\.azure|\.kube|\.gnupg|id_(?:rsa|dsa|ed25519|ecdsa)(?:\..*)?|"
    r"(?:secrets?|credentials?|tokens?|api[-_]?keys?|service[-_]?account(?:[-_]key)?|"
    r"client[-_]?secret|auth|private[-_]?key)(?:\..*)?|.*\.(?:pem|key|pfx|p12|p8|jks|keystore|kdbx))$"
)
_NAME = re.compile(r"""(?:name|'name'|"name")[ \t]*:[ \t]*(['"]?)([A-Za-z0-9][A-Za-z0-9._-]{0,127})\1(?:[ \t]+#.*)?[ \t]*""")
_Manifest = dict[str, tuple[bool, bytes]]


def checked_path(p: Path) -> Path:
    # Check before resolving so a symlink cannot silently redirect a write.
    absolute = Path(p).absolute()
    for part in (absolute, *absolute.parents):
        if sys.platform == "darwin" and str(part) in {"/var", "/tmp", "/etc"}:
            continue  # macOS system aliases for the corresponding /private paths
        if part.is_symlink():
            raise ValueError(f"symlink in snapshot path: {part}")
    return absolute.resolve()


def skill_name(root: Path) -> str:
    """Extract only a top-level name scalar from Markdown front matter.

    Support plain or quoted identifiers, not arbitrary YAML expressions.
    Other fields, including block-style descriptions, are not validated.
    """
    path = checked_path(root) / "SKILL.md"
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular SKILL.md")
    with path.open(encoding="utf-8-sig") as stream:
        if stream.readline().rstrip() != "---":
            raise ValueError("missing SKILL.md front matter")
        name = None
        for line in stream:
            line = line.rstrip()
            if line in ("---", "..."):
                if name is None:
                    raise ValueError("missing top-level name in SKILL.md")
                return name
            if re.match(r"""(?:name|'name'|"name")[ \t]*:""", line):
                match = _NAME.fullmatch(line)
                if name is not None or not match:
                    raise ValueError("duplicate or invalid SKILL.md name")
                name = match[2]
    raise ValueError("unterminated SKILL.md front matter")


def _manifest(root: Path, *, frozen=False) -> _Manifest:
    result: _Manifest = {}

    def visit(folder: Path) -> None:
        for path in folder.iterdir():
            mode = path.lstat().st_mode
            key = path.name.casefold()
            if stat.S_ISLNK(mode):
                raise ValueError(f"symlink in skill: {path}")
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError(f"special file in skill: {path}")
            if _PRIVATE.fullmatch(key):
                raise ValueError(f"sensitive file in skill: {path}")
            if key in _SKIP or key.endswith((".pyc", ".pyo", ".swp", ".swo")):
                if frozen and not (folder == root and path.name == ".git" and stat.S_ISREG(mode)
                                   and path.read_bytes().startswith(b"gitdir: ")):
                    raise ValueError("unmeasured file in frozen package")
                continue
            if stat.S_ISDIR(mode):
                if frozen and folder == root and key in _RUN_DIRS:
                    raise ValueError("unmeasured directory in frozen package")
                if folder != root or key not in _RUN_DIRS:
                    visit(path)
                continue
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            result[path.relative_to(root).as_posix()] = (bool(mode & 0o111), digest.digest())

    visit(root)
    if "SKILL.md" not in result:
        raise ValueError("missing SKILL.md")
    return result


def _hash(files: _Manifest) -> str:
    digest = hashlib.sha256()
    for relative, (executable, content) in sorted(files.items()):
        digest.update(os.fsencode(relative) + b"\0" + bytes([executable]) + content)
    return digest.hexdigest()


def skill_hash(root: Path) -> str:
    return _hash(_manifest(checked_path(root)))


def snapshot_hash(root: Path) -> str:
    """实验副本不接受缓存、输出等未参与哈希的附加材料。"""
    return _hash(_manifest(checked_path(root), frozen=True))


def changed_paths(parent: Path, child: Path) -> list[str]:
    before, after = _manifest(checked_path(parent)), _manifest(checked_path(child))
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def _disjoint(a: Path, b: Path) -> None:
    if a == b or a in b.parents or b in a.parents:
        raise ValueError(f"snapshot paths overlap: {a} and {b}")


def _check_target(src: Path, dst: Path) -> None:
    _disjoint(src, dst)
    if dst.exists() and (not dst.is_dir() or any(dst.iterdir())):
        raise ValueError(f"destination must be absent or empty: {dst}")


def copy_skill(src: Path, dst: Path) -> str:
    """Copy a full candidate into a fresh directory and verify the content."""
    src, dst = checked_path(src), checked_path(dst)
    _check_target(src, dst)
    files = _manifest(src)
    dst.mkdir(mode=0o700, parents=True, exist_ok=True)
    for relative, (executable, _) in files.items():
        target = dst / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with (src / relative).open("rb") as source, target.open("xb") as out:
            shutil.copyfileobj(source, out)
        target.chmod(0o755 if executable else 0o644)
    digest = _hash(files)
    if skill_hash(dst) != digest:
        raise ValueError("skill contents changed during snapshot")
    return digest


def _git(repo: Path, cwd: Path, *args: str) -> None:
    # Never inherit a caller's Git index, hooks, filters or repository settings.
    env = {
        "PATH": os.defpath, "HOME": str(repo), "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "",
        "GIT_AUTHOR_NAME": "Skill Snapshot", "GIT_COMMITTER_NAME": "Skill Snapshot",
        "GIT_AUTHOR_EMAIL": "snapshot@localhost", "GIT_COMMITTER_EMAIL": "snapshot@localhost",
    }
    cmd = ["git", "-c", "core.autocrlf=false",
           "-c", "core.filemode=true", *args]
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError("snapshot Git error: " + result.stderr.decode(errors="replace").strip())


def create_candidate(workspace: Path, parent: Path, dest: Path, backend: str) -> str:
    """Return the snapshot digest. Git candidates retain a private bare repo.

    The isolated repo under workspace/.evo-store owns just this candidate.
    Move neither directory independently. A copy needs no Git installation.
    """
    workspace, parent, dest = checked_path(workspace), checked_path(parent), checked_path(dest)
    if workspace not in dest.parents:
        raise ValueError("candidate must be inside the workspace")
    _check_target(parent, dest)
    store = checked_path(workspace / ".evo-store")
    _disjoint(dest, store)
    if backend == "copy":
        return copy_skill(parent, dest)
    if backend != "git":
        raise ValueError(f"unsupported snapshot backend: {backend}")
    _disjoint(parent, store)
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stage-", dir=store) as temp:
        stage = Path(temp)
        expected = copy_skill(parent, stage)
        # Import only the verified copy. No Git command is run in the parent.
        repo = Path(tempfile.mkdtemp(prefix="snapshot-", suffix=".git", dir=store))
        _git(repo, store, "init", "--bare", "--template=", "-b", "snapshot", str(repo))
        # A package can contain .gitattributes. Store and restore its bytes literally.
        (repo / "info").mkdir(exist_ok=True)
        (repo / "info" / "attributes").write_text(
            "* -text -crlf -filter -ident -working-tree-encoding\n", encoding="ascii"
        )
        flags = (f"--git-dir={repo}", f"--work-tree={stage}")
        _git(repo, stage, *flags, "add", "--force", "--", ".")
        _git(repo, stage, *flags, "commit", "-m", f"Skill snapshot {expected}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        _git(repo, repo, "worktree", "add", "--detach", str(dest), "HEAD")
    if skill_hash(dest) != expected:
        raise ValueError("Git materialization changed the Skill")
    return expected
