"""离线盘点测试，所有输入均为临时项目。"""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_discovery import discover
from evo_store import skill_hash


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    return path


def package(path, name):
    write(path / "SKILL.md", f"---\nname: {name}\ndescription: DO_NOT_ECHO\n---\n")
    return path


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="isolated skill ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "project"
        self.optimizer = package(self.root / "meta", "optimizer")
        self.a = package(self.project / "skills" / "a", "alpha")
        self.b = package(self.project / ".agents" / "skills" / "b", "beta")
        self.workspace = self.project / "workspace"
        self.log = self.workspace / "rsi" / "skill_evolution_ledger.jsonl"
        self.mirror = self.log.with_name("skill_optimization_trajectory.jsonl")

    def scan(self, *targets, window=5):
        return discover(self.project, self.optimizer, list(targets), history_window=window)

    def test_multiple_locations_aliases_rules_and_unchanged_inputs(self):
        alias = self.b.parent / "alias"
        alias.symlink_to(self.a, target_is_directory=True)
        (self.a.parent / "global-optimizer").symlink_to(self.optimizer, target_is_directory=True)
        package(self.project / ".codex/skills/c", "gamma")
        package(self.project / ".claude/skills/d", "delta")
        for name in ("optimizer", "skill-evolver", "aigc-reverse-forge", "workspace_rules"):
            package(self.a.parent / ("copy-" + name), name)
        write(self.project / "AGENTS.md", "DO_NOT_ECHO")
        write(self.project / ".agents/rules/local.md", "DO_NOT_ECHO")
        write(self.project / ".agents/rules/$(DO_NOT_ECHO).md", "unsafe")
        write(self.a / "scripts/fail.py", "raise AssertionError('not executed')")
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        result = self.scan()
        self.assertEqual([p["name"] for p in result["targets"]], ["alpha", "beta", "gamma", "delta"])
        self.assertEqual(result["rule_files"], ["AGENTS.md", ".agents/rules/local.md"])
        self.assertEqual(result["targets"][0], dict(name="alpha", path=str(self.a), sha256=skill_hash(self.a)))
        self.assertEqual(result["optimizer"]["sha256"], skill_hash(self.optimizer))
        self.assertNotIn("DO_NOT_ECHO", json.dumps(result))
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")})

    def test_explicit_paths_replace_discovery_and_preserve_order(self):
        package(self.b.parent / "other", "alpha")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.scan()
        other = package(self.root / "outside", "external")
        alias = self.b.parent / "alias"
        alias.symlink_to(self.b, target_is_directory=True)
        result = self.scan(other, alias, self.b, Path("skills/a"))
        self.assertEqual([p["name"] for p in result["targets"]], ["external", "beta", "alpha"])
        self.assertEqual(self.scan(self.a)["targets"], result["targets"][-1:])

    def test_reserved_paths_and_overlapping_packages_are_rejected(self):
        fake = package(self.project / ".agents/rules/trick", "trick")
        fake_link = self.b.parent / "trick"
        fake_link.symlink_to(fake, target_is_directory=True)
        runtime = package(self.workspace / "trial", "trial")
        legacy = package(self.project / "skills/old", "skill-evolver")
        child = package(self.a / "nested", "nested")
        self.assertEqual(len(self.scan()["targets"]), 2)
        for path in (self.optimizer, fake, fake_link, self.project, runtime, legacy,
                     Path("../meta"), Path("skills/missing"), Path("skills/a\nx"), Path("skills/$(x)")):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.scan(path)
        with self.assertRaisesRegex(ValueError, "overlapping"):
            self.scan(self.a, child)

    def test_no_external_or_cyclic_link_followed(self):
        outside = package(self.root / "external", "external")
        link = self.a.parent / "escape"
        link.symlink_to(outside, target_is_directory=True)
        cycle = self.a.parent / "cycle"
        cycle.symlink_to(cycle, target_is_directory=True)
        (self.project / "AGENTS.md").symlink_to(outside / "SKILL.md")
        (self.project / ".codex").symlink_to(outside, target_is_directory=True)
        result = self.scan()
        self.assertEqual(len(result["targets"]), 2)
        self.assertEqual(result["rule_files"], [])
        for path in (link, cycle):
            with self.assertRaises(ValueError):
                self.scan(path)

    def test_sensitive_files_and_unsafe_package_contents(self):
        secret = write(self.a / ".env", "SECRET")
        with self.assertRaisesRegex(ValueError, "sensitive"):
            self.scan()
        secret.unlink()
        (self.a / "linked").symlink_to(self.b / "SKILL.md")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.scan()

    def test_mirrored_history_sanitized_attribution_and_limit(self):
        old = dict(round_id="first", timestamp="2025-01-01T00:00:00Z", skill_modified=False)
        new = dict(round_id="../../DO_NOT_ECHO", timestamp="2025-01-02T00:00:00Z",
                   rolled_back_by_meta_gate=False, summary_excerpt="DO_NOT_ECHO",
                   validation_errors=["DO_NOT_ECHO"], audit_report="/DO_NOT_ECHO",
                   modified_files=["a:SKILL.md", "a:scripts/parse.py", "rsi_skill:SKILL.md",
                                   "b:../../DO_NOT_ECHO", "other:SKILL.md", "b:/DO_NOT_ECHO", None],
                   git_commit={"commit_sha": "DO_NOT_ECHO", "diff": "DO_NOT_ECHO"})
        write(self.log, "\n".join([json.dumps(new), "", "{", "[]", json.dumps(old)]))
        write(self.mirror, new)
        history = self.scan(self.b, self.a)["history"]
        self.assertNotIn("DO_NOT_ECHO", json.dumps(history))
        first, second = history["trajectory"]
        self.assertFalse(first["skill_modified"])
        self.assertEqual(second["target_file_counts"], [0, 2])
        self.assertEqual(second["optimizer_file_count"], 1)
        self.assertEqual(second["unattributed_file_count"], 4)
        self.assertEqual(second["validation_error_count"], 1)
        self.assertFalse(second["rolled_back"])
        self.assertRegex(second["summary_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.scan(self.b, self.a, window=1)["history"]["trajectory"], [second])
        write(self.mirror, dict(new, modified_files=["b:SKILL.md"]))
        conflict = self.scan(window=1)["history"]["trajectory"][0]
        self.assertTrue(conflict["conflict"])
        self.assertNotIn("target_file_counts", conflict)

    def test_only_summary_flags_no_raw_verdict_or_external_files_opened(self):
        arena = self.workspace / "workflow_turing_arena_private"
        forbidden = {write(self.project / ".env", "secret"), write(self.project / "AGENTS.md", "policy")}
        for i in range(1, 4):
            folder = arena / f"round_{i:02d}"
            summary = write(folder / "round_summary.json", dict(round_id=f"DO_NOT_ECHO{i}",
                            judge_caught_synthetic=i == 1, final_passed=i == 2, notes="DO_NOT_ECHO"))
            os.utime(summary, (i, i))
            for filename in ("sealed_mapping.json", "judge_verdict.json"):
                forbidden.add(write(folder / filename, "DO_NOT_ECHO"))
        outside = write(self.root / "secret.json", dict(round_id="fake", final_passed=True))
        forbidden.add(outside)
        self.log.parent.mkdir()
        self.log.symlink_to(outside)
        self.mirror.hardlink_to(outside)
        (arena / "round_04").symlink_to(arena / "round_01", target_is_directory=True)
        original = Path.open

        def guarded(path, *args, **kwargs):
            self.assertNotIn(path.resolve(), forbidden)
            self.assertNotEqual(path, self.mirror)
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", guarded):
            history = self.scan(window=2)["history"]
        self.assertNotIn("DO_NOT_ECHO", json.dumps(history))
        self.assertEqual(history["trajectory"], [])
        self.assertEqual([row["passed"] for row in history["rounds"]], [True, False])

    def test_empty_window_skips_history_and_invalid_windows_fail(self):
        write(self.log, dict(round_id="abc", skill_modified=True))
        with patch("evo_discovery._records", side_effect=AssertionError):
            self.assertEqual(self.scan(window=0)["history"], dict(window=0, trajectory=[], rounds=[]))
        for invalid in (-1, True, 1.0):
            with self.assertRaises(ValueError):
                self.scan(window=invalid)


if __name__ == "__main__":
    unittest.main()
