"""Adversarial protocol checks against temporary deterministic fixtures only."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evo_protocol import initialize, prepare, read, write
from evoctl import run_locked, status


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        lab = Path(temp.name).resolve()
        self.example = lab / "input"
        shutil.copytree(ROOT / "examples" / "offline", self.example)
        self.task = self.example / "task.json"
        self.meta = self.example / "meta.json"
        self.adapter = self.example / "adapter.py"
        self.workspace = lab / "new experiment"
        self.optimizer = self.example / "optimizer"
        self.skill = self.example / "skill"

    def start(self, backend="copy"):
        initialize(self.workspace, self.task, self.skill, self.optimizer, backend)

    def test_disjoint_inputs_across_all_meta_tasks_even_when_renamed(self):
        path = self.example / "inventory.json"
        inv = read(path)
        inv["splits"]["test"][1]["input"] = read(self.task)["splits"]["train"][0]["input"]
        write(path, inv)
        with self.assertRaisesRegex(ValueError, "reused input"):
            prepare(self.meta, self.workspace)

    def test_inner_guard_failure_cannot_promote_a_better_average(self):
        # Simulate a case-sensitive exception and three genuine improvements.
        path = self.example / "inventory.json"
        inv = read(path)
        cases = inv["splits"]["test"]
        cases[1].update(critical=True, expected=None)
        for key in ("Cup", "CuP", "cuP"):
            cases.append(dict(id=key, input={"scope": "stock", "key": key}, expected="kitchen"))
        write(path, inv)
        write(self.meta, dict(read(self.meta), target=.45))
        initialize(self.workspace, self.meta, self.optimizer, None, "copy")
        result = run_locked(self.workspace, True)
        self.assertTrue(result["target_met"])
        self.assertTrue(result["test"]["improved"])
        self.assertAlmostEqual(result["selected_test"], .5)
        self.assertTrue(any("critical regression" in r for r in result["guard_failures"]))
        self.assertEqual(result["status"], "retain_seed")

    def test_old_optimizer_fix_cannot_be_lost_even_if_raw_seed_also_failed(self):
        path = self.example / "inventory.json"
        inv = read(path)
        doc = self.example / "inventory/SKILL.md"
        doc.write_text(doc.read_text().replace('"bolt":', '"Bolt": "special", "bolt":'))
        cases = inv["splits"]["test"]
        cases[0].update(critical=True, input=dict(scope="stock", key=" Bolt "), expected="special")
        for key in ("Cup", "CuP", "cuP"):
            cases.append(dict(id=key, input=dict(scope="stock", key=key), expected="kitchen"))
        write(path, inv)
        initialize(self.workspace, self.meta, self.optimizer, None, "copy")
        result = run_locked(self.workspace, True)
        self.assertTrue(result["test"]["improved"])
        self.assertTrue(result["target_met"])
        self.assertTrue(any("vs incumbent: stock-3a: critical regression" in r
                            for r in result["guard_failures"]))
        self.assertEqual(result["status"], "retain_seed")

    def test_invalid_plans_fail_before_making_a_workspace(self):
        task = read(self.task)
        for change in (dict(budget=True), dict(width=3), dict(timeout=0), dict(target=1.1),
                       dict(adapters={"evaluate": "adapter.py"}), dict(typo=True)):
            write(self.task, dict(task, **change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.start()
            self.assertFalse(self.workspace.exists())
        del task["splits"]["test"][0]["expected"]
        write(self.task, task)
        with self.assertRaisesRegex(ValueError, "expected"):
            self.start()

    def test_failed_process_cannot_leave_a_reusable_reply(self):
        self.adapter.write_text(self.adapter.read_text() + "\nraise SystemExit(7)\n")
        self.start()
        with self.assertRaisesRegex(ValueError, "execute failed"):
            run_locked(self.workspace, True)
        for allow in (False, True):
            with self.assertRaisesRegex(ValueError, "interrupted adapter"):
                run_locked(self.workspace, allow)
        self.assertFalse(list(self.workspace.rglob("reply.json")))
        self.assertFalse(list(self.workspace.rglob("receipt.json")))

    def test_no_execution_without_flag_and_no_manual_override(self):
        self.start()
        self.assertEqual(status(self.workspace)["status"], "initialized")
        pending = run_locked(self.workspace, False)
        self.assertEqual(status(self.workspace), pending)
        self.assertTrue(pending["needs_approval"])
        self.assertFalse(list(self.workspace.rglob("started.json")))
        write(Path(pending["reply"]), dict(request_id=read(Path(pending["request"]))["request_id"],
                                          output="incorrect", activated=True, evidence="manual"))
        with self.assertRaisesRegex(ValueError, "unsealed adapter reply"):
            run_locked(self.workspace, True)

    def test_frozen_controller_adapter_and_plan(self):
        self.start()
        with patch("evoctl.controller_hash", return_value="changed"):
            with self.assertRaisesRegex(ValueError, "controller code changed"):
                run_locked(self.workspace, True)
        self.adapter.write_text("# replacement\n")
        with self.assertRaisesRegex(ValueError, "adapter changed"):
            run_locked(self.workspace, True)
        path = self.workspace / "context.json"
        cfg = read(path)
        cfg["plan"]["goal"] = "different"
        write(path, cfg)
        with self.assertRaisesRegex(ValueError, "modified experiment plan"):
            run_locked(self.workspace, False)

    def test_default_optimizer_and_source_isolation(self):
        initialize(self.workspace, self.task, self.skill, None, "copy")
        self.assertTrue((self.workspace / "optimizer/references/reviewer-policy.md").is_file())
        frozen = self.workspace / "seed/skill/SKILL.md"
        self.skill.joinpath("SKILL.md").write_text("changed after init")
        self.assertNotEqual(frozen.read_text(), "changed after init")
        frozen.write_text("changed inside workspace")
        with self.assertRaisesRegex(ValueError, "modified frozen node"):
            run_locked(self.workspace, False)

    @unittest.skipUnless(shutil.which("git"), "requires local Git")
    def test_worktree_review_and_sealed_candidate(self):
        self.start("git")
        result = run_locked(self.workspace, True)
        chosen = Path(result["skill_dir"])
        self.assertTrue((chosen / ".git").is_file())
        self.assertFalse((self.skill / ".git").exists())
        self.assertEqual(result["status"], "review_candidate")
        self.assertEqual(status(self.workspace), result)
        self.assertEqual(run_locked(self.workspace, False), result)
        review = read(chosen.parent / "review/request.json")
        self.assertEqual(review["optimizer_dir"], str(self.workspace / "optimizer"))
        self.assertEqual(review["optimizer_hash"], read(self.workspace / "context.json")["optimizer_hash"])
        with (chosen / "SKILL.md").open("a") as f:
            f.write("tampered")
        with self.assertRaisesRegex(ValueError, "selected package changed"):
            status(self.workspace)
        with self.assertRaisesRegex(ValueError, "changed record"):
            run_locked(self.workspace, False)


if __name__ == "__main__":
    unittest.main()
