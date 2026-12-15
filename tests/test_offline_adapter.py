"""Exercise the deterministic fixtures through actual isolated role exchanges."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "offline"
sys.path.insert(0, str(ROOT / "scripts"))
from evo_protocol import digest, exchange, initialize, prepare, read
from evoctl import Run, run_locked
from evo_store import changed_paths, copy_skill, skill_hash


class OfflineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ws = Path(temp.name).resolve()
        self.task = prepare(EXAMPLE / "task.json", self.ws)
        self.optimizer = EXAMPLE / "optimizer"
        self.seq = 0

    def exchange(self, p, role, **args):
        self.seq += 1
        body = dict(kind=p["kind"], **args)
        return exchange(self.ws / str(self.seq), role, body, p, allow=True)

    def evaluate(self, p, split, skill):
        self.seq += 1
        folder = self.ws / str(self.seq)
        config = dict(plan=p, backend="copy",
                      seed_hash=copy_skill(skill, folder / "seed" / "skill"),
                      optimizer_hash=copy_skill(self.optimizer, folder / "optimizer"))
        engine = Run(folder, config, True)
        return engine.evaluate(engine.seed, split)

    def draft(self, p, parent, optimizer, train):
        candidate = self.ws / f"draft-{self.seq}"
        shutil.copytree(parent, candidate)
        out = self.exchange(p, "propose", optimizer_dir=str(optimizer), parent_dir=str(parent),
                            drafts=[str(candidate)], train=train, goal=p["goal"], remaining=1, history=[])
        self.assertTrue(out["activated"])
        return candidate, out["candidates"][0]

    def review(self, p, parent, child, train, proposal, comparison):
        reply = self.exchange(p, "review", parent_dir=str(parent), candidate_dir=str(child),
                              changed_paths=changed_paths(parent, child), proposal=proposal,
                              candidate_hash=skill_hash(child), train=train, comparison=comparison)
        self.assertEqual(reply["candidate_hash"], skill_hash(child))
        return reply["approved"]

    def test_exact_execution_gets_one_unlabeled_input(self):
        root = self.ws / "task"
        initialize(root, EXAMPLE / "task.json", EXAMPLE / "skill", self.optimizer, "copy")
        result = run_locked(root, True)
        self.assertEqual(result["status"], "review_candidate")
        self.assertAlmostEqual(result["seed_test"], 1 / 3)
        self.assertAlmostEqual(result["selected_test"], 2 / 3)
        folder = root / "seed" / "validation" / "trial-001-1"
        request = read(folder / "request.json")
        self.assertEqual(set(request), {"role", "request_id", "execution", "kind", "plan_id",
                                        "skill_dir", "candidate_hash", "input", "repeat"})
        case = self.task["splits"]["validation"][0]
        self.assertEqual(request["role"], "execute")
        self.assertEqual(request["input"], case["input"])
        self.assertEqual(request["execution"], {})
        self.assertNotIn(case["expected"], json.dumps(request))
        self.assertNotIn(case["id"], json.dumps(request))
        reply = read(folder / "reply.json")
        self.assertEqual(set(reply), {"request_id", "output", "activated", "evidence"})
        self.assertEqual(reply["request_id"], request["request_id"])
        for split in ("train", "validation", "test"):
            report = read(root / "seed" / split / "score.json")
            for sample in report["cases"].values():
                trace = json.loads(sample["trials"][0]["evidence"])
                self.assertEqual("expected" in trace, split == "train")

    def test_optimizer_changes_transfer_to_unseen_skills(self):
        experiment = self.ws / "meta"
        initialize(experiment, EXAMPLE / "meta.json", self.optimizer, None, "copy")
        result = run_locked(experiment, True)
        self.assertEqual(result["status"], "review_candidate")
        self.assertEqual(result["used"], 1)
        self.assertNotEqual(result["seed_hash"], result["selected_hash"])
        self.assertAlmostEqual(result["seed_validation"], 1 / 3)
        self.assertAlmostEqual(result["selected_validation"], 2 / 3)
        self.assertAlmostEqual(result["seed_test"], 1 / 3)
        self.assertAlmostEqual(result["selected_test"], 2 / 3)

        # Inspect actual test executions. Both optimizers worked from the same
        # seed with one candidate each. Only the revised one repaired both keys.
        for package, expected in (("seed", 2 / 3), ("chosen", 1)):
            path = experiment / "seed" if package == "seed" else Path(result["skill_dir"]).parent
            inner = read(path / "test" / "inner-001-1" / "result.json")
            self.assertEqual(inner["used"], 1)
            self.assertEqual(inner["seed_hash"], skill_hash(EXAMPLE / "inventory"))
            self.assertAlmostEqual(inner["seed_test"], 1 / 3)
            self.assertAlmostEqual(inner["selected_test"], expected)
        original = experiment / "seed" / "test" / "inner-001-1" / "seed" / "test" / "score.json"
        shared = Path(result["skill_dir"]).parent / "test" / "inner-001-1" / "seed" / "test"
        self.assertEqual(read(shared / "source.json"), {"path": str(original), "sha256": digest(read(original))})
        self.assertEqual(read(shared / "score.json"), read(original))
        self.assertFalse(list(shared.glob("trial-*")))
        self.assertEqual(result, run_locked(experiment, False))

    def test_reviewer_rejects_mapping_edit_and_selector_skips_ineligible(self):
        parent = EXAMPLE / "skill"
        train = self.evaluate(self.task, "train", parent)
        draft, proposal = self.draft(self.task, parent, self.optimizer, train)
        updated = self.evaluate(self.task, "train", draft)
        doc = draft / "SKILL.md"
        doc.write_text(doc.read_text().replace("email_address", "unexpected"), encoding="utf-8")
        result = self.evaluate(self.task, "train", draft)
        self.assertLess(result["score"], updated["score"])
        fake = {"eligible": True, "improved": True, "gain": 1}
        self.assertFalse(self.review(self.task, parent, draft, train, proposal, fake))
        selected = self.exchange(self.task, "select", parent_id="seed", remaining=1, history=[],
                                 options=[{"id": "tampered", "score": 1, "eligible": False},
                                          {"id": "seed", "score": train["score"], "eligible": True}])
        self.assertEqual(selected["selected"], "seed")

    def test_negative_control_activation_is_observed(self):
        skill = EXAMPLE / "skill"
        cases = self.task["splits"]["validation"]
        cases[-1]["activate"] = True  # A changed expectation must not influence the router.
        report = self.evaluate(self.task, "validation", skill)
        self.assertFalse(report["cases"][cases[-1]["id"]]["trials"][0]["activated"])
        self.assertTrue(report["activation_issues"])


if __name__ == "__main__":
    unittest.main()
