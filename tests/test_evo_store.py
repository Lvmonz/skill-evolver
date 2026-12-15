"""Run with python3 -B -m unittest discover -s tests -p test_evo_store.py."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_store import changed_paths, copy_skill, create_candidate, skill_hash, skill_name, snapshot_hash


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="isolated skill ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = self.root / "session"
        self.skill = self.root / "seed"
        self.skill.mkdir()
        self.doc = self.skill / "SKILL.md"
        self.doc.write_text("---\nname: toy\ndescription: >-\n  two\n  lines\n---\n# Demo\n")
        self.script = self.skill / "scripts" / "script.sh"
        self.script.parent.mkdir()
        self.script.write_bytes(b"#!/bin/sh\nexit 0\n")
        self.script.chmod(0o755)
        self.asset = self.skill / "assets" / "任意 文件.bin"
        self.asset.parent.mkdir()
        self.asset.write_bytes(bytes(range(256)))
        self.dest = self.ws / "candidates" / "a"

    def test_extract_name_ignores_nested_fields_and_body(self):
        for style in (">-", "|", "|+", ">", "first line"):
            self.doc.write_text(
                f"\ufeff---\ndescription: {style}\n  multiline\n  name: not-top-level\n"
                "metadata:\n  name: other\nname: 'test_2.0' # identifier\n---\nname: ignored"
            )
            self.assertEqual(skill_name(self.skill), "test_2.0")
        self.doc.write_text('---\nname: "quoted"\ndescription: 你好\n---\n')
        self.assertEqual(skill_name(self.skill), "quoted")

    def test_invalid_name(self):
        for value in ("  name: field", "name: ../outside", "name: ok\nname: dup", "name:"):
            self.doc.write_text(f"---\n{value}\ndescription: demo\n---\n")
            with self.assertRaises(ValueError):
                skill_name(self.skill)

    def test_copy_and_compare(self):
        original = skill_hash(self.skill)
        for path in [".git/config", "scripts/__pycache__/file.pyc", ".readonly_main_lock",
                     "outputs/old", "workspace/rsi/state.json", ".DS_Store"]:
            p = self.skill / path
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_text("excluded")
        self.assertEqual(original, skill_hash(self.skill))
        self.dest.mkdir(parents=True)
        self.assertEqual(create_candidate(self.ws, self.skill, self.dest, "copy"), original)
        self.assertEqual(changed_paths(self.skill, self.dest), [])
        self.assertFalse((self.dest / ".git").exists())
        self.assertFalse((self.dest / "workspace").exists())
        self.assertTrue((self.dest / "scripts/script.sh").stat().st_mode & 0o100)
        (self.dest / "scripts/script.sh").chmod(0o644)
        self.assertEqual(changed_paths(self.skill, self.dest), ["scripts/script.sh"])
        (self.dest / "assets" / self.asset.name).unlink()
        (self.dest / "SKILL.md").write_text("modified")
        (self.dest / "new").write_bytes(b"\0")
        self.assertEqual(changed_paths(self.skill, self.dest),
                         ["SKILL.md", "assets/任意 文件.bin", "new", "scripts/script.sh"])
        self.assertNotEqual(original, skill_hash(self.dest))
        self.assertEqual(original, skill_hash(self.skill))

    def test_refuse_overlap_existing_and_external_destinations(self):
        for target in (self.skill, self.skill / "nested", self.root):
            with self.assertRaises(ValueError):
                copy_skill(self.skill, target)
        self.dest.mkdir(parents=True)
        marker = self.dest / "keep"
        marker.write_text("never overwrite")
        for backend in ("copy", "git"):
            for target in (self.dest, self.root / "outside", self.ws / ".evo-store" / "x"):
                with self.assertRaises(ValueError):
                    create_candidate(self.ws, self.skill, target, backend)
        self.assertEqual(marker.read_text(), "never overwrite")
        with self.assertRaises(ValueError):
            create_candidate(self.ws, self.skill, self.ws / "b", "unknown")

    def test_frozen_package_cannot_hide_material_in_excluded_paths(self):
        copy_skill(self.skill, self.dest)
        self.assertEqual(snapshot_hash(self.dest), skill_hash(self.skill))
        for path in ("outputs", ".cache", "scripts/__pycache__"):
            extra = self.dest / path
            extra.mkdir()
            (extra / "note.txt").write_text("untracked")
            self.assertEqual(skill_hash(self.dest), skill_hash(self.skill))
            with self.assertRaisesRegex(ValueError, "unmeasured"):
                snapshot_hash(self.dest)
            shutil.rmtree(extra)

    def test_special_and_sensitive_files_rejected_before_copy(self):
        for path in (".env.local", "credentials.json", "token.json", "secret.key", "id_rsa",
                     "judge_verdict.json", "detective_raw_verdict.json", "round_summary.json",
                     "skill_optimization_trajectory.jsonl", "blind_arena_verdict.json"):
            p = self.skill / "scripts" / path
            p.write_text("must not escape")
            with self.assertRaises(ValueError):
                copy_skill(self.skill, self.dest)
            self.assertFalse(self.dest.exists())
            p.unlink()
        link = self.skill / "link"
        link.symlink_to(self.doc)
        with self.assertRaises(ValueError):
            copy_skill(self.skill, self.dest)
        link.unlink()
        os.mkfifo(link)
        with self.assertRaises(ValueError):
            skill_hash(self.skill)

    def test_symlinks_in_destination_and_workspace(self):
        other = self.root / "other"
        other.mkdir()
        self.ws.symlink_to(other, target_is_directory=True)
        with self.assertRaises(ValueError):
            copy_skill(self.skill, self.dest)
        self.ws.unlink()
        self.ws.mkdir()
        (self.ws / ".evo-store").symlink_to(other)
        with self.assertRaises(ValueError):
            create_candidate(self.ws, self.skill, self.dest, "git")
        self.assertEqual(list(other.iterdir()), [])

    @unittest.skipUnless(shutil.which("git"), "requires local Git")
    def test_git_is_detached_and_preserves_dirty_source(self):
        env = {"PATH": os.defpath, "HOME": str(self.root), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ALLOW_PROTOCOL": ""}

        def git(cwd, *args):
            result = subprocess.run(["git", *args], cwd=cwd, env=env, check=True,
                                    capture_output=True, text=True)
            return result.stdout.strip()

        git(self.skill, "init", "--template=", "-b", "fixture")
        git(self.skill, "add", "SKILL.md")
        git(self.skill, "-c", "user.name=Fixture", "-c", "user.email=test@localhost",
            "commit", "-m", "seed")
        git(self.skill, "add", "scripts")
        original_head = git(self.skill, "rev-parse", "HEAD")
        original_index = (self.skill / ".git/index").read_bytes()
        self.doc.write_bytes(self.doc.read_bytes().replace(b"\n", b"\r\n"))
        self.script.write_bytes(b"#!/bin/sh\necho changed\n")
        (self.skill / ".gitattributes").write_text("*.md text eol=lf\n")
        (self.skill / ".gitignore").write_text("assets/\n")
        original = skill_hash(self.skill)
        self.dest.mkdir(parents=True)
        with patch.dict(os.environ, {"GIT_DIR": str(self.skill / ".git"),
                                     "GIT_INDEX_FILE": str(self.skill / ".git/index")}):
            self.assertEqual(create_candidate(self.ws, self.skill, self.dest, "git"), original)
            self.assertEqual(create_candidate(self.ws, self.dest, self.ws / "b", "git"), original)
        self.assertEqual(git(self.dest, "rev-parse", "--abbrev-ref", "HEAD"), "HEAD")
        self.assertTrue((self.dest / ".git").is_file())
        common = Path(git(self.dest, "rev-parse", "--git-common-dir"))
        self.assertIn(self.ws / ".evo-store", common.resolve().parents)
        self.assertEqual(git(self.dest, "remote"), "")
        self.assertEqual(git(self.dest, "status", "--porcelain"), "")
        self.assertEqual(self.doc.read_bytes(), (self.dest / "SKILL.md").read_bytes())
        self.assertEqual(original_head, git(self.skill, "rev-parse", "HEAD"))
        self.assertEqual(original_index, (self.skill / ".git/index").read_bytes())
        (self.dest / "SKILL.md").write_text("candidate edit")
        self.assertEqual(skill_hash(self.skill), original)
        self.assertEqual(skill_hash(self.ws / "b"), original)


if __name__ == "__main__":
    unittest.main()
