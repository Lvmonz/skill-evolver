"""用临时工作区和手工回执验证预检发生在候选评测之前。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_protocol import initialize, read, write
from evoctl import allowed_policy_path, run_locked


class PreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.ws = root / "workspace"
        self.secret = "只应保存在终测计划中的独立样例"
        seed, optimizer = root / "seed", root / "optimizer"
        for folder in (seed, optimizer):
            folder.mkdir()
            (folder / "SKILL.md").write_text(
                f"---\nname: {folder.name}\ndescription: 检查输入\n---\n", encoding="utf-8")
        plan = dict(kind="task", goal="提高正确率", width=2, budget=2, splits={
            "train": [{"id": "a", "input": "练习"}],
            "validation": [{"id": "b", "input": "验证"}],
            "test": [{"id": "c", "input": self.secret}]})
        write(root / "plan.json", plan)
        initialize(self.ws, root / "plan.json", seed, optimizer, "copy")

    def request(self, role):
        status = run_locked(self.ws, False)
        self.assertEqual(status["role"], role)
        req = read(Path(status["request"]))
        self.reply = Path(status["reply"])
        self.request_id = req["request_id"]
        return req

    def answer(self, **fields):
        write(self.reply, dict(request_id=self.request_id, **fields))

    def evaluate(self, split, reward, expected_dir, evidence="临时测试记录"):
        req = self.request("evaluate")
        self.assertEqual(req["split"], split)
        self.assertEqual(Path(req["skill_dir"]), expected_dir)
        self.answer(trials=[dict(case_id=req["cases"][0]["id"], repeat=1, reward=reward,
                                 status="ok", activated=True, evidence=evidence)])

    def test_reject_contaminated_sibling_before_validation_and_selection(self):
        seed = self.ws / "seed" / "skill"
        self.evaluate("validation", .2, seed)
        self.evaluate("train", .3, seed)
        req = self.request("propose")
        self.assertNotIn(self.secret, str(req))
        bad, good = map(Path, req["drafts"])
        for path, text in ((bad, self.secret), (good, "先清理空白字符，再校验字段。")):
            with (path / "SKILL.md").open("a", encoding="utf-8") as stream:
                stream.write(text)
        self.answer(activated=True, candidates=[
            dict(observation="检查失败", change=change, predicted_effect="通过",
                 falsifying_outcome="仍然失败") for change in ("硬编码", "规范化")])

        self.evaluate("validation", .8, good)
        review = self.request("review")
        self.assertEqual(Path(review["candidate_dir"]), good)
        self.assertNotIn(self.secret, str(review))
        self.answer(candidate_hash=review["candidate_hash"], approved=True,
                    reviewer="independent", reason="通过")
        selection = self.request("select")
        self.assertNotIn(self.secret, str(selection))
        options = {entry["id"]: entry for entry in selection["options"]}
        self.assertTrue(options["i000-c1"]["blocked"])
        self.assertFalse(options["i000-c1"]["eligible"])
        self.assertTrue(options["i000-c2"]["eligible"])
        self.answer(selected="i000-c1", action="stop", reason="强行改选")
        with self.assertRaisesRegex(ValueError, "ineligible"):
            run_locked(self.ws, False)
        self.assertFalse((self.ws / "selection.json").exists())
        self.assertFalse((self.reply.parent / "receipt.json").exists())

        self.answer(selected="i000-c2", action="stop", reason="选择通过预检的候选")
        self.evaluate("test", .1, seed)
        self.evaluate("test", .9, good)
        result = run_locked(self.ws, False)
        self.assertEqual(result["status"], "review_candidate")
        self.assertEqual(result["selected"], "i000-c2")
        self.assertEqual(result["used"], 2)
        self.assertEqual(run_locked(self.ws, False), result)
        for folder in ("train", "validation", "review", "test"):
            self.assertFalse((bad.parent / folder).exists())

    def test_backtracking_never_runs_a_blocked_child_as_a_failed_example(self):
        seed = self.ws / "seed" / "skill"
        self.evaluate("validation", .2, seed)
        trace = "训练评审者详细记录了这个独特的失败过程"
        self.evaluate("train", .3, seed, json.dumps({"trace": trace}))
        req = self.request("propose")
        bad = Path(req["drafts"][0])
        with (bad / "SKILL.md").open("a", encoding="utf-8") as stream:
            stream.write(trace)
        self.answer(activated=True, candidates=[dict(observation="失败", change=self.secret,
                    predicted_effect="通过", falsifying_outcome="未通过")])
        selection = self.request("select")
        self.assertNotIn(trace, str(selection))
        self.assertNotIn(self.secret, str(selection))
        self.answer(selected="seed", action="continue", reason="回到父包")
        retry = self.request("propose")
        self.assertEqual(retry["remaining"], 1)
        self.assertEqual(retry["failed_children"], [])
        self.assertNotIn(self.secret, str(retry))
        self.assertFalse((bad.parent / "train").exists())


class PolicyPathTests(unittest.TestCase):
    def test_only_policy_markdown_can_evolve(self):
        for rel in ("SKILL.md", "references/reviewer-policy.md", "references/notes.md"):
            self.assertTrue(allowed_policy_path(rel), rel)
        for rel in ("scripts/evoctl.py", "scripts/evo_hygiene.py", "tests/example.py",
                    "VERSION.json", "README.md", "references/sub/task.md", "references/tool.py",
                    "references/../SKILL.md", "/references/notes.md", "references/experiments.md",
                    "references/roles.md", "references/joint.md", "references/meta.md",
                    "references/skill-git-governance.md", "references/SKILL-GIT-GOVERNANCE.md"):
            self.assertFalse(allowed_policy_path(rel), rel)


if __name__ == "__main__":
    unittest.main()
