"""End-to-end manual exchanges using only temporary files and synthetic scores."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_protocol import initialize, read, write
from evo_store import skill_hash
from evoctl import run_locked


class ManualTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.workspace = self.root / "workspace"
        self.selection = self.workspace / "selection.json"
        self.seed = self.root / "seed"
        self.optimizer = self.root / "optimizer"
        for skill in (self.seed, self.optimizer):
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                f"---\nname: {skill.name}\ndescription: >-\n  Offline fixture\n---\nOriginal\n",
                encoding="utf-8")
        self.frozen = None

    def start(self, **settings):
        splits = {
            "train": [{"id": "train-a", "input": "training prompt"}],
            "validation": [{"id": "val-b", "input": "validation prompt"}],
            "test": [{"id": "guard", "critical": True, "input": "hidden guard"},
                     {"id": "new", "input": "hidden example"}],
        }
        plan = dict(kind="task", budget=1, width=1, goal="repair examples", splits=splits)
        plan.update(settings)
        path = self.root / "plan.json"
        write(path, plan)
        initialize(self.workspace, path, self.seed, self.optimizer, "copy")

    def request(self, role):
        status = run_locked(self.workspace, False)
        self.assertEqual(status["status"], "waiting", status)
        self.assertEqual(status["role"], role)
        self.assertIsNone(status["adapter"])
        request = read(Path(status["request"]))
        self.reply = Path(status["reply"])
        if request.get("split") == "test":
            # The decision must already be fixed before *any* test is scored.
            snapshot = self.selection.read_bytes()
            if self.frozen is None:
                self.frozen = snapshot
            self.assertEqual(self.frozen, snapshot)
        else:
            self.assertFalse(self.selection.exists())
            self.assertNotIn("hidden guard", str(request))
            self.assertNotIn("hidden example", str(request))
        self.rid = request["request_id"]
        return request

    def answer(self, **fields):
        write(self.reply, {"request_id": self.rid, **fields})

    def evaluate(self, split, *rewards):
        req = self.request("evaluate")
        self.assertEqual(req["split"], split)
        self.assertEqual(len(req["cases"]), len(rewards))
        self.assertEqual(req["candidate_hash"], skill_hash(Path(req["skill_dir"])))
        self.answer(trials=[dict(case_id=case["id"], repeat=1, activated=True,
                                 reward=value, status="ok", evidence="offline " + case["id"])
                            for case, value in zip(req["cases"], rewards, strict=True)])
        return req["candidate_hash"]

    def propose(self, train=.3):
        self.evaluate("train", train)
        req = self.request("propose")
        drafts = list(map(Path, req["drafts"]))
        self.assertEqual(len(set(drafts)), len(drafts))
        candidates = []
        for draft in drafts:
            self.assertEqual(skill_hash(draft), req["parent_hash"])
            with (draft / "SKILL.md").open("a", encoding="utf-8") as f:
                f.write(f"Try {draft.parent.name} for {req['parent_id']}\n")
            candidates.append(dict(observation="a failed", change="add " + draft.parent.name,
                                   predicted_effect="a passes", falsifying_outcome="a fails"))
        self.assertEqual(req["parent_hash"], skill_hash(Path(req["parent_dir"])))
        self.answer(activated=True, candidates=candidates)
        return req

    def review(self, approved=True, progress=None):
        req = self.request("review")
        self.assertEqual(req["changed_paths"], ["SKILL.md"])
        answer = dict(candidate_hash=req["candidate_hash"], approved=approved,
                      reviewer="offline-reviewer", reason="approved" if approved else "unusable")
        if progress is not None:
            answer["progress_evidence"] = progress
        self.answer(**answer)
        return req

    def select(self, selected, action="stop"):
        req = self.request("select")
        self.answer(selected=selected, action=action, reason="checked the candidate records")
        return {entry["id"]: entry for entry in req["options"]}

    def finish(self, status):
        result = run_locked(self.workspace, False)
        self.assertEqual(result["status"], status)
        self.assertEqual(result["promotable"], status == "review_candidate")
        self.assertEqual(self.frozen, self.selection.read_bytes())
        self.assertEqual(read(self.selection)["selected"], result["selected"])
        self.assertEqual(run_locked(self.workspace, False), result)
        return result

    def test_two_siblings_rejected_higher_score_cannot_be_selected(self):
        self.start(width=2, budget=2)
        original = self.evaluate("validation", .2)
        proposal = self.propose()
        self.assertEqual(len(proposal["drafts"]), 2)
        first = self.evaluate("validation", 1)
        r1 = self.review(approved=False)
        second = self.evaluate("validation", .8)
        r2 = self.review()
        self.assertNotEqual(first, second)
        self.assertEqual((r1["parent_hash"], r2["parent_hash"]), (original, original))
        self.assertEqual((r1["candidate_hash"], r2["candidate_hash"]), (first, second))
        options = self.select("i000-c1")
        self.assertFalse(options["i000-c1"]["eligible"])
        self.assertTrue(options["i000-c2"]["eligible"])
        with self.assertRaises(ValueError):
            run_locked(self.workspace, False)
        self.assertFalse(self.selection.exists())
        self.assertFalse((self.reply.parent / "receipt.json").exists())
        self.answer(selected="i000-c2", action="stop", reason="use approved sibling")
        self.assertEqual(self.evaluate("test", 1, 0), original)
        self.assertEqual(self.evaluate("test", 1, 1), second)
        result = self.finish("review_candidate")
        self.assertEqual(result["selected_hash"], second)
        self.assertEqual(result["used"], 2)

    def test_backtrack_to_seed_stops_at_patience(self):
        self.start(budget=4, patience=1)
        original = self.evaluate("validation", .2)
        self.propose()
        revised = self.evaluate("validation", .7)
        self.review()
        self.select("i000-c1", "continue")
        self.assertEqual(self.propose()["parent_hash"], revised)
        self.evaluate("validation", .5)
        self.review()
        self.select("seed", "continue")
        self.assertEqual(self.evaluate("test", 1, 0), original)
        result = self.finish("retain_seed")
        self.assertEqual(result["used"], 2)
        self.assertEqual(result["selected"], "seed")
        self.assertEqual(result["stop_reason"], "no progress")

    def test_tie_requires_real_progress_even_with_positive_review(self):
        self.start()
        self.evaluate("validation", .2)
        self.propose(train=.3)
        self.evaluate("validation", .2)
        self.evaluate("train", .3)
        self.review(progress="claimed improvement despite flat training")
        entry = self.select("seed")["i000-c1"]
        self.assertFalse(entry["eligible"])
        self.evaluate("test", 1, 0)
        self.finish("retain_seed")

    def test_supported_tie_is_exploratory_even_when_better_than_seed(self):
        self.start(budget=2)
        self.evaluate("validation", .2)
        self.propose()
        self.evaluate("validation", .7)
        self.review()
        self.select("i000-c1", "continue")
        self.propose(train=.4)
        self.evaluate("validation", .7)
        self.evaluate("train", .9)
        self.review(progress="train-a improved from .4 to .9")
        entry = self.select("i001-c1")["i001-c1"]
        self.assertTrue(entry["eligible"])
        self.assertTrue(entry["exploratory"])
        self.evaluate("test", 1, 0)
        self.evaluate("test", 1, 1)
        result = self.finish("retain_seed")
        self.assertTrue(result["validation"]["improved"])
        self.assertTrue(result["test"]["improved"])

    def test_heldout_critical_regression_blocks_positive_average(self):
        self.start(max_regression=1)
        self.evaluate("validation", .2)
        self.propose()
        self.evaluate("validation", .9)
        self.review()
        self.select("i000-c1")
        self.evaluate("test", .8, 0)
        self.evaluate("test", .6, 1)
        result = self.finish("retain_seed")
        self.assertTrue(result["test"]["improved"])
        self.assertFalse(result["test"]["eligible"])
        self.assertIn("guard: critical regression", result["test"]["reasons"])

    def test_selection_cannot_be_rewritten_after_first_test_request(self):
        self.start()
        self.evaluate("validation", .2)
        self.propose()
        self.evaluate("validation", .9)
        self.review()
        self.select("i000-c1")
        original = self.evaluate("test", 1, 0)
        selection = read(self.selection)
        self.assertEqual(selection["selected"], "i000-c1")
        write(self.selection, dict(selection, selected="seed", sha256=original))
        with self.assertRaises(ValueError):
            run_locked(self.workspace, False)
        self.assertFalse((self.workspace / "result.json").exists())

    def test_target_one_requires_both_validation_and_test(self):
        self.start(target=1)
        self.evaluate("validation", .2)
        self.propose()
        self.evaluate("validation", 1)
        self.review()
        self.select("i000-c1")
        self.evaluate("test", 1, 0)
        self.evaluate("test", 1, .9)
        result = self.finish("retain_seed")
        self.assertTrue(result["test"]["improved"])
        self.assertFalse(result["target_met"])

    def test_invalid_manual_scores_can_be_corrected_until_sealed(self):
        self.start(target=1)
        req = self.request("evaluate")
        self.answer(trials=[])
        with self.assertRaises(ValueError):
            run_locked(self.workspace, False)
        receipt = self.reply.parent / "receipt.json"
        self.assertFalse(receipt.exists())
        row = dict(case_id=req["cases"][0]["id"], repeat=1, activated=True,
                   status="ok", reward=1, evidence="manual validation")
        self.answer(trials=[row])
        first_reply = self.reply
        self.evaluate("test", 1, 1)
        self.assertTrue(receipt.exists())
        self.finish("retain_seed")
        write(first_reply, dict(request_id=req["request_id"], trials=[dict(row, reward=.4)]))
        with self.assertRaises(ValueError):
            run_locked(self.workspace, False)


if __name__ == "__main__":
    unittest.main()
