"""只在临时仓库验证启动和版本隔离，不访问网络或真实安装。"""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import start_task as task
import skill_vcs as vcs


class StartupTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.tmp = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.tmp / "managed"
        self.remote = self.tmp / "upstream"
        self.pin = self.tmp / "first"
        task.copy_skill(task.ROOT, self.remote)
        vcs._git(self.remote, "init", "-b", "main")
        self.first = self.commit()
        vcs._git(self.tmp, "clone", "--no-local", str(self.remote), str(self.repo))
        (self.repo / vcs.READONLY_LOCK_FILE).touch()
        stack.enter_context(patch.multiple(vcs, MAIN_CHECKOUT=self.repo,
                                           SYNC_LOCK_PATH=self.tmp / "sync.lock",
                                           GITHUB_REMOTE_URL=str(self.remote)))
        stack.enter_context(patch.object(task, "ROOT", self.repo))
        stack.callback(vcs._set_tree_writable, self.repo, True)

    def commit(self):
        vcs._git(self.remote, "add", "-A")
        vcs._git(self.remote, "commit", "-m", "合成版本")
        return vcs._git(self.remote, "rev-parse", "HEAD").stdout.strip()

    def test_update_does_not_change_existing_task(self):
        old = task.start(self.pin)
        self.assertFalse(old["updated"])
        meta = self.remote / "VERSION.json"
        meta.write_text(json.dumps(dict(task.read(meta), version="8.8.8")))
        second = self.commit()
        new = task.start(self.tmp / "second")
        self.assertEqual((new["commit"], new["version"], new["updated"]),
                         (second, "8.8.8", True))
        self.assertEqual(vcs._git(self.repo, "rev-parse", "HEAD").stdout.strip(), second)
        self.assertFalse(self.repo.stat().st_mode & 0o222)
        with patch.object(task, "fetch", side_effect=AssertionError):
            resumed = task.start(self.pin, resume=True)
            self.assertEqual(resumed["sha256"], old["sha256"])
            self.assertEqual(resumed["commit"], self.first)
            self.assertNotEqual(resumed["sha256"], new["sha256"])
            with self.assertRaises(ValueError):
                task.start(self.pin)

    def test_explicit_offline_and_changed_snapshot(self):
        with patch.object(task, "fetch", side_effect=AssertionError):
            out = task.start(self.pin, offline=True)
            self.assertFalse(out["checked_remote"])
            (self.pin / "skill" / "SKILL.md").unlink()
            with self.assertRaises(ValueError):
                task.start(self.pin, resume=True)
            with self.assertRaises(ValueError):
                task.start(self.tmp / "unknown", resume=True)

    def test_unreachable_uses_validated_local(self):
        self.remote.rename(self.tmp / "unreachable")
        out = task.start(self.pin)
        self.assertEqual(out["commit"], self.first)
        self.assertTrue(out["warning"])
        self.assertFalse(out["checked_remote"])

    def test_timeout(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 30)):
            self.assertIn("超时", task.fetch(self.repo))

    def test_broken_remote_never_installed(self):
        (self.remote / "scripts/evoctl.py").unlink()
        self.commit()
        with self.assertRaisesRegex(ValueError, "evoctl"):
            task.start(self.pin)
        self.assertEqual(vcs._git(self.repo, "rev-parse", "HEAD").stdout.strip(), self.first)
        self.assertFalse(self.pin.exists())

    def test_local_changes_and_wrong_remote_block_fetch(self):
        with patch.object(task, "fetch", side_effect=AssertionError):
            extra = self.repo / "local"
            extra.write_text("keep")
            with self.assertRaisesRegex(ValueError, "未提交"):
                task.start(self.pin)
            extra.unlink()
            vcs._git(self.repo, "remote", "set-url", "origin", str(self.tmp))
            with self.assertRaisesRegex(ValueError, "来源"):
                task.start(self.pin)

    def test_divergence(self):
        (self.repo / "local").write_text("keep")
        vcs._git(self.repo, "add", "local")
        vcs._git(self.repo, "commit", "-m", "仅本地")
        with self.assertRaisesRegex(ValueError, "分叉"):
            task.start(self.pin)
        self.assertEqual((self.repo / "local").read_text(), "keep")
