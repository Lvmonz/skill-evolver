"""临时合成回执测试。只验证复核逻辑，模拟声明绝不作为实际效果证据。"""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evo_evidence import verify_promotion, _policy, _check_report
from evo_protocol import prepare, initialize, read, write
from evoctl import run_locked


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.run_dir = self.root / "experiment"
        self.policy = self.package("policy")
        self.script = self.root / "fake.py"
        self.script.write_text("raise AssertionError('use mock only')\n", encoding="utf-8")
        self.execution = dict(evidence_mode="measured", runner="test-double", revision="1", verifier="fixture")
        self.roles = dict.fromkeys(["review", "propose", "select"], "fake.py")

    def package(self, name):
        dest = self.root / name
        dest.mkdir()
        (dest / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: 临时合成夹具\n---\n", encoding="utf-8")
        return dest

    def experiment(self):
        splits = {"train": [], "validation": [], "test": []}
        for i, split in enumerate(["train", "validation", *(["test"] * 5)]):
            pkg = self.package(f"pkg{i}")
            cases = {s: [{"id": s + "1", "input": f"{i}-{s}-a"},
                         {"id": s + "2", "input": f"{i}-{s}-b", "critical": True, "activate": False}]
                     for s in splits}
            write(self.root / f"{i}.json", dict(kind="task", goal="临时任务", budget=1, min_gain=.05,
                  splits=cases, execution=self.execution, adapters=dict(self.roles, evaluate="fake.py")))
            splits[split].append(dict(id=pkg.name, skill=pkg.name, plan=f"{i}.json"))
        path = self.root / "meta.json"
        write(path, dict(kind="meta", goal="测试复核", budget=1, inner_budget=1, min_gain=.05,
                         repeats=2, execution=self.execution, adapters=self.roles, splits=splits))
        initialize(self.run_dir, path, self.policy, None, "copy")
        with patch("evo_protocol.subprocess.run", side_effect=self.response):
            return run_locked(self.run_dir, True)

    def response(self, args, **kwargs):
        req = read(Path(args[-2]))
        reply = dict(request_id=req["request_id"])
        if req["role"] == "propose":
            rule = "revised" if req["kind"] == "meta" else (
                "better" if "revised" in (Path(req["optimizer_dir"]) / "SKILL.md").read_text() else "partial")
            with (Path(req["drafts"][0]) / "SKILL.md").open("a") as stream:
                stream.write(rule + "\n")
            reply.update(activated=True, proposer="example-A",
                         candidates=[dict(observation="失败", change=rule,
                                          predicted_effect="提升", falsifying_outcome="不变")])
        elif req["role"] == "evaluate":
            data = (Path(req["skill_dir"]) / "SKILL.md").read_text()
            value = 1 if "better" in data else .5 if "partial" in data else 0
            reply["trials"] = [dict(case_id=c["id"], evidence="mock", activated=c.get("activate", True),
                                    repeat=1, reward=value if c.get("activate", True) else 1)
                               for c in req["cases"]]
        elif req["role"] == "review":
            reply.update(approved=True, reviewer="example-B", candidate_hash=req["candidate_hash"], reason="示例")
        else:
            reply.update(selected="i000-c1", action="stop", reason="完成")
        write(Path(args[-1]), reply)
        return SimpleNamespace(returncode=0)

    def test_replay_requires_pinned_sources_exact_snapshots_and_all_receipts(self):
        result = self.experiment()
        chosen = Path(result["skill_dir"])
        verify = lambda: verify_promotion(self.run_dir, self.policy, chosen)
        with patch("subprocess.run", side_effect=AssertionError("replay must not run an adapter")):
            proof = verify()
        self.assertEqual(proof["wins"], 5)
        self.assertEqual(proof["losses"], 0)
        self.assertEqual(proof["test_gain"], .25)
        with self.assertRaisesRegex(ValueError, "candidate differs"):
            verify_promotion(self.run_dir, self.policy, self.policy)
        (self.policy / "extra.md").write_text("new")
        with self.assertRaisesRegex(ValueError, "baseline differs"):
            verify()
        (self.policy / "extra.md").unlink()
        receipt = chosen.parent / "review" / "receipt.json"
        original = receipt.read_bytes()
        receipt.unlink()
        with self.assertRaisesRegex(ValueError, "incomplete evidence"):
            verify()
        with self.assertRaisesRegex(ValueError, "incomplete evidence"):
            run_locked(self.run_dir, True)
        self.assertFalse(receipt.exists())
        receipt.write_bytes(original)
        self.script.write_text("changed")
        with self.assertRaisesRegex(ValueError, "adapter evidence changed"):
            verify()

    def test_self_review_is_ineligible_even_with_positive_scores(self):
        initial = self.response

        def self_review(args, **kwargs):
            proc = initial(args, **kwargs)
            dst = Path(args[-1])
            if "reviewer" in read(dst):
                write(dst, dict(read(dst), reviewer=" EXAMPLE-a "))
            return proc
        with patch.object(self, "response", self_review), self.assertRaisesRegex(ValueError, "ineligible selection"):
            self.experiment()

    def test_demo_and_insufficient_evidence_are_rejected(self):
        base = ROOT / "examples/offline"
        initialize(self.run_dir, base / "meta.json", base / "optimizer", None, "copy")
        with self.assertRaisesRegex(ValueError, "measured evidence"):
            verify_promotion(self.run_dir, self.policy, self.policy)
        plan = prepare(base / "meta.json", self.run_dir)
        plan.update(execution=self.execution, repeats=2)
        with self.assertRaisesRegex(ValueError, "offline demo"):
            _policy(plan)
        delta = dict(eligible=True, improved=True, wins=4, losses=0)
        with self.assertRaisesRegex(ValueError, "five distinct"):
            _check_report(dict(promotable=True, optimizer_activated=True, validation=delta, test=delta))
