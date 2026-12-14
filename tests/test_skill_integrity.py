"""Offline regression tests for the optimizer and director evidence boundary."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import multimodal_blind_arena as arena


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def ballot(ids):
    return dict(director_previsualization_review="review", confidence_0_to_1=0.75,
                suspicion_ranking_most_to_least_synthetic=ids, predicted_synthetic_specimen=ids[0],
                core_directorial_gaps=[], generalizable_principle_prescriptions=[])


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ws = Path(temp.name)
        self.content = self.ws / "skills" / "content"
        self.log = self.ws / "workspace" / "rsi"
        write(self.content / "SKILL.md", "# Content\n")

    def check(self, **kwargs):
        return arena.validate_skill_directory(SKILL, self.ws, check_related_skills=True, **kwargs)

    def test_scans_runtime_literals_including_repair_and_does_not_execute(self):
        script = self.content / "scripts" / "writer.py"
        write(script, "raise AssertionError()\n")
        self.assertEqual(self.check(), [])
        label = "A" * 20
        for bad in (f"❌ 错误『{label}』 → ✅ 正确『{label}』", "『X』字最多 3", "#99 第 2 镜"):
            write(script, 'def repair(x):\n    return f"{x}' + bad + '"\n')
            self.assertTrue(any("writer.py" in error and "Zero-One-Shot" in error for error in self.check()))
        write(script, "return")
        self.assertTrue(any("syntax error" in e for e in self.check()))

    def test_rejects_copied_feedback_even_outside_standard_verdict_folder(self):
        comment = "private_verdict_" + "x" * 18
        path = self.ws / "arbitrary.json"
        write(path, {"core_directorial_gaps": [comment]})
        write(self.content / "scripts" / "writer.py", f"PROMPT = {comment!r}")
        write(self.content / "references" / "b.md", comment)
        write(self.content / "templates" / "numeric_priors.json", {"prior": [comment]})
        errors = self.check(verdict_file=path)
        self.assertEqual(len([e for e in errors if "verbatim" in e]), 3)
        self.assertNotIn(comment, str(errors))

    def test_case_title_and_single_sentence_leak_are_blocked_without_echoing(self):
        verdict = self.ws / "trial" / "judge_verdict.json"
        title, note = "topic_" + "a" * 20, "fragment_" + "b" * 24
        write(verdict.with_name("round_summary.json"), {"chosen_plot": title})
        write(verdict, {"core_directorial_gaps": ["first。 " + note + "。 last"]})
        write(self.content / "references" / "a.md", title)
        write(self.content / "references" / "b.md", note)
        errors = self.check(verdict_file=verdict)
        self.assertTrue(any("a.md" in e and "asset name" in e for e in errors))
        self.assertTrue(any("b.md" in e and "verbatim" in e for e in errors))
        self.assertFalse(any(text in str(errors) for text in (title, note)))

    def test_prior_guard_does_not_read_frozen_artifacts_as_instructions(self):
        path = self.content / "templates" / "corpus_statistical_priors.json"
        write(path, {"frames": [33, 60]})
        write(path.with_name("archive.json"), {"unrelated": "#88 第 9 镜"})
        self.assertEqual(self.check(), [])
        write(path, {"past_caught_tells" + "_to_eliminate": []})
        self.assertTrue(any("priors.json" in e for e in self.check()))

    def test_dual_ledgers_are_joined_and_legacy_rounds_are_not_lost(self):
        old = {"round_id": "A", "timestamp": "2025-01-01T00:00:00+00:00", "modified_files": []}
        new = dict(old, round_id="B", timestamp="2025-01-02T00:00:00+00:00")
        write(self.log / "skill_evolution_ledger.jsonl", json.dumps(old) + "\n" + json.dumps(new))
        write(self.log / "skill_optimization_trajectory.jsonl", json.dumps(new))
        arena_dir = self.ws / "workspace" / "workflow_turing_arena_a"
        write(arena_dir / "arena_evolution_ledger.json",
              {"co_evolutions": [{"after_round": 1, "meta_skill_commit": {"diff": "+++ b/SKILL.md"}}]})
        entries = list(map(str, range(12)))
        write(arena_dir / "round_01" / "round_summary.json", {"detection_tells": entries, "judge_caught_synthetic": True})
        current = self.ws / "current.json"
        write(current, {"generalizable_principle_prescriptions": entries})
        ctx = arena._load_recent_feedback_and_trajectory(self.ws, current)
        changes = ctx["prior_skill_optimization_trajectory"]
        self.assertEqual(len(changes), 3)
        self.assertEqual(changes[0]["modified_files"], [])
        self.assertEqual(changes[-1]["modified_files"], ["rsi_skill:SKILL.md"])
        first, second = ctx["recent_judge_feedback_history"]
        self.assertEqual((first["feedback"], first["passed"]), (entries, False))
        self.assertEqual((second["prescriptions"], second["passed"]), (entries, None))

    def test_old_hot_diff_never_enters_either_creator(self):
        sentinel = "retired_secret"
        write(self.log / "hot_reload_skill_delta_latest.md", "-" + sentinel)
        pointer = dict(worktree_path=str(SKILL), branch_name="rsi/test")
        for engine in ("codex", "agy"):
            with patch.object(arena, "resolve_or_bootstrap_worktree", return_value=pointer), \
                    patch.object(arena, "AGY_BIN", sys.executable), redirect_stdout(io.StringIO()), \
                    patch.object(arena, "_run_persistent_" + engine, return_value=("id", "OK")) as runner:
                record = arena.run_creator_persistent_step("next", self.ws, "USER_TASK", creator_cli=engine)
                prompt = runner.call_args.kwargs["prompt"]
                self.assertTrue(record["hot_skill_injected"])
                self.assertIn("USER_TASK", prompt)
                self.assertNotIn(sentinel, prompt)

    def test_optimizer_uses_references_and_restores_rejected_prior(self):
        worktree = self.ws / "meta"
        arena._snapshot_skill(SKILL, worktree)
        pointer = dict(worktree_path=str(worktree), branch_name="rsi/test")
        prior = self.content / "templates" / "numeric_priors.json"
        write(prior, {"frames": [90]})
        evidence = self.ws / "workspace" / "workflow_turing_arena_a" / "round_01"
        raw = "sensitive_verdict_" + "Z" * 25
        verdict = evidence / "judge_verdict.json"
        write(verdict, {"core_directorial_gaps": [raw]})
        write(evidence / "round_summary.json", {"judge_caught_synthetic": True, "round_id": "A"})
        before = (worktree / "SKILL.md").read_text()
        original = "# Content\n"
        write(self.content / "SKILL.md", original)

        def optimizer(**kwargs):
            self.assertIn(str(verdict), kwargs["prompt"])
            self.assertNotIn(raw, kwargs["prompt"])
            self.assertIn('"passed": false', kwargs["prompt"])
            write(worktree / "SKILL.md", before + "\n# Metadata\n")
            write(self.content / "SKILL.md", "# General\n")
            write(prior, {"str": raw})
            return "id", "result"

        with patch.object(arena, "resolve_or_bootstrap_worktree", return_value=pointer), \
                patch.object(arena, "commit_worktree_round", side_effect=AssertionError), \
                patch.object(arena, "_run_persistent_codex", side_effect=optimizer), redirect_stdout(io.StringIO()):
            record = arena.run_meta_skill_evolution("B", self.ws, verdict_file=verdict)
        self.assertTrue(record["rolled_back_by_meta_gate"])
        self.assertFalse(record["skill_modified"])
        self.assertIsNone(record["hot_reload_delta"])
        self.assertEqual((worktree / "SKILL.md").read_text(), before)
        self.assertEqual((self.content / "SKILL.md").read_text(), original)
        self.assertEqual(json.loads(prior.read_text()), {"frames": [90]})
        self.assertTrue(any("verbatim" in err for err in record["validation_errors"]))

    def test_successful_optimizer_does_not_publish_removed_text_to_creators(self):
        worktree = self.ws / "meta"
        arena._snapshot_skill(SKILL, worktree)
        pointer = dict(worktree_path=str(worktree), branch_name="rsi/test")
        write(self.content / "SKILL.md", "# Previously_Removed\n")

        def optimizer(**kwargs):
            write(self.content / "SKILL.md", "# Revised\n")
            return "id", "result"

        with patch.object(arena, "resolve_or_bootstrap_worktree", return_value=pointer), \
                patch.object(arena, "commit_worktree_round", side_effect=AssertionError), \
                patch.object(arena, "_run_persistent_codex", side_effect=optimizer), redirect_stdout(io.StringIO()):
            record = arena.run_meta_skill_evolution("A", self.ws)
        self.assertFalse(record["rolled_back_by_meta_gate"])
        self.assertEqual(record["modified_files"], ["content:SKILL.md"])
        for path in (self.log / "hot_reload_skill_delta_latest.md", Path(record["hot_reload_delta"])):
            self.assertIn("content:SKILL.md", path.read_text())
            self.assertNotIn("Previously_Removed", path.read_text())
        self.assertIn("Previously_Removed", (self.log / "skill_backups/A/changes.diff").read_text())
        self.assertEqual(len(arena._load_recent_feedback_and_trajectory(self.ws)["prior_skill_optimization_trajectory"]), 1)

    def test_rubrics_follow_modality_and_keep_weights(self):
        for medium, ext in (("music", "wav"), ("audio", "wav"), ("video", "mp4")):
            text = arena.build_judge_prompt(medium, ext, {}, {})
            for axis, weight in arena.AXIS_WEIGHTS.items():
                self.assertIn(f"{axis} ({weight:.0%})", text)
            self.assertIn("Specimen_1." + ext, text)
            self.assertEqual("video_understanding" in text, medium == "video")
            self.assertIn("185ms", text)
            self.assertNotIn("预副歌", text)
        self.assertIn("-125 至 +45ms", arena.build_judge_prompt("video", "mp4", {}, {}))

    def test_reject_ambiguous_ballots(self):
        ids = ["Specimen_1", "Specimen_2"]
        for change in (dict(director_previsualization_review=" "), dict(predicted_synthetic_specimen=ids[1]), dict(confidence_0_to_1=1.1),
                       dict(suspicion_ranking_most_to_least_synthetic=ids[:1] * 2),
                       dict(core_directorial_gaps=None)):
            with self.assertRaises(ValueError):
                arena._check_director_vote({**ballot(ids), **change}, ids)

    def test_cross_panel_receives_only_anonymous_copies(self):
        folder = self.ws / "sealed"
        ids = [f"Specimen_{i+1}" for i in range(5)]
        for sid in ids:
            write(folder / f"{sid}.json", {})
        write(folder / "mapping.json", {"private": True})
        rooms = []

        def fake(cmd, **kwargs):
            codex = "-C" in cmd
            room = Path(cmd[cmd.index("-C") + 1] if codex else kwargs["cwd"])
            rooms.append(room)
            self.assertFalse((room / "mapping.json").exists())
            self.assertEqual({p.stem for p in room.glob("Specimen_*")}, set(ids))
            self.assertEqual(len({p.stat().st_mtime_ns for p in room.glob("Specimen_*")}), 1)
            if codex:
                write(Path(cmd[cmd.index("-o") + 1]), dict(ballot(ids), core_directorial_gaps=["X"]))
                return SimpleNamespace(returncode=0)
            alt = dict(ballot(ids[::-1]), core_directorial_gaps=["Y"])
            return SimpleNamespace(stdout=json.dumps({"structured_output": alt}))

        votes = {}
        with patch.object(arena, "AGY_BIN", sys.executable), patch.object(arena.subprocess, "run", side_effect=fake):
            verdict = arena.run_director_odd_one_out_judge(folder, self.ws / "out.json", judge_cli="cross",
                                                          panel_votes=votes)
        self.assertEqual(votes["codex_predicted"], ids[0])
        self.assertEqual(votes["agy_predicted"], ids[-1])
        self.assertEqual(verdict["predicted_synthetic_specimen"], ids[0])
        self.assertEqual(verdict["core_directorial_gaps"], ["X"])
        self.assertIn("Y", verdict["director_previsualization_review"])
        self.assertEqual(len(set(rooms)), 2)
        self.assertFalse(any(p.exists() for p in rooms))


if __name__ == "__main__":
    unittest.main()
