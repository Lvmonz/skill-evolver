"""用临时目录验证多包选择、封存、组合和消融，不接触实际项目。"""
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evo_joint import init_joint
from evo_protocol import digest, read, write
from evo_store import skill_hash
from evoctl import Run, run_locked, status


class JointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="joint test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src = shutil.copytree(ROOT / "examples/offline", self.root / "example")
        self.work = self.root / "experiment"
        self.path = self.src / "joint.json"
        self.spec = read(self.path)

    def start(self, spec=None):
        write(self.path, self.spec if spec is None else spec)
        return init_joint(self.work, self.path, "copy")

    def test_explicit_attribution_and_independent_cases_are_required(self):
        depot = read(self.src / "depot.json")["splits"]["test"][0]
        inner = read(self.src / "inventory.json")["splits"]["validation"][0]
        for flag, message in [
            ("missing", "attribution"), ("blank", "attribution"),
            ("duplicate", "duplicate joint targets"), ("meta", "joint task reused"),
            ("case", "duplicate joint case id"), ("outer", "reused joint input"),
            ("inner", "reused joint input"),
        ]:
            with self.subTest(flag=flag):
                spec = deepcopy(self.spec)
                target, other = spec["targets"]
                case = spec["integration"]["cases"][0]
                if flag == "missing":
                    del target["reason"]
                elif flag == "blank":
                    target["reason"] = "   "
                elif flag == "duplicate":
                    target["skill"] = other["skill"]
                elif flag == "meta":
                    target["skill"] = "skill"
                elif flag == "case":
                    case["id"] = depot["id"]
                else:
                    case["input"] = (inner if flag == "inner" else depot)["input"]
                with self.assertRaisesRegex(ValueError, message):
                    self.start(spec)
                self.assertFalse(self.work.exists())

    def test_subjob_cannot_run_or_overwrite_its_attribution(self):
        job = self.start()["jobs"][0]
        directory = self.work / job["directory"]
        with self.assertRaisesRegex(ValueError, "top-level joint"):
            run_locked(directory, False)
        context = read(directory / "context.json")
        context["joint"]["attribution"][job["name"]] = "new rationale"
        write(directory / "context.json", context)
        write(directory / "lock.json", dict(sha256=digest(context)))
        with self.assertRaisesRegex(ValueError, "joint job changed"):
            run_locked(self.work, False)
        self.assertFalse((self.work / "selection.json").exists())

    def test_wait_resume_ablations_replay_and_tamper_detection(self):
        jobs = self.start()["jobs"]
        self.assertEqual([job["role"] for job in jobs], ["task", "task", "meta"])
        self.assertEqual(status(self.work)["status"], "initialized")
        waiting = run_locked(self.work, False)
        self.assertEqual(waiting["status"], "waiting")
        self.assertTrue(waiting["needs_approval"])
        self.assertEqual(waiting, status(self.work))
        self.assertEqual(waiting, run_locked(self.work, False))
        self.assertFalse(Path(waiting["reply"]).exists())
        self.assertFalse((self.work / "selection.json").exists())

        # 只有各包都选择完，才能打开任一外层终测。元技能的内部试验可先自行终测。
        directories = {self.work / job["directory"] for job in jobs}
        tested = set()
        original = Run.evaluate

        def monitored(run, node, split):
            if split == "test" and run.root in directories:
                selection = read(self.work / "selection.json")
                self.assertEqual(len(selection["choices"]), len(jobs))
                tested.add(run.root)
            return original(run, node, split)

        with patch.object(Run, "evaluate", monitored):
            result = run_locked(self.work, True)
        self.assertEqual(tested, directories)
        self.assertEqual(result["status"], "review_candidate")
        self.assertEqual(status(self.work), result)
        self.assertTrue(result["promotable"])
        self.assertEqual(result["guard_failures"], [])
        self.assertTrue(all(job["promotable"] for job in result["jobs"]))
        report = result["integration"]
        self.assertEqual((report["seed"], report["selected"], report["variants"]), (0.2, 1, 8))
        self.assertEqual(report["comparisons"]["combined"]["gain"], 0.8)
        for job in jobs:
            name = job["name"]
            self.assertEqual(report["comparisons"]["single/" + name]["gain"], 0.2)
            self.assertEqual(report["comparisons"]["contribution/" + name]["gain"],
                             0.2 if job["role"] == "meta" else 0.4)
            request = read(self.work / job["directory"] / "iterations/i000/propose/request.json")
            self.assertEqual(request["joint"]["focus"], name)
            self.assertEqual(request["joint"]["attribution"][jobs[0]["name"]],
                             self.spec["targets"][0]["reason"])

        requests = list((self.work / "integration").glob("*/trial-*/request.json"))
        self.assertEqual(len(requests), 8 * len(self.spec["integration"]["cases"]))
        for path in requests:
            req = read(path)
            self.assertEqual(req["role"], "integrate")
            self.assertFalse({"activate", "expected", "id", "split", "goal", "joint"} & req.keys())
            self.assertEqual(len(req["packages"]), 3)
            for entry in req["packages"]:
                self.assertEqual(entry["sha256"], skill_hash(Path(entry["skill_dir"])))

        with patch("evo_protocol.subprocess.run", side_effect=AssertionError("unexpected execution")):
            self.assertEqual(run_locked(self.work, False), result)
        reply_path = requests[0].with_name("reply.json")
        reply = read(reply_path)
        write(reply_path, dict(reply, evidence="changed"))
        with self.assertRaises(ValueError):
            run_locked(self.work, False)
        write(reply_path, reply)
        changed = Path(result["jobs"][0]["skill_dir"]) / "SKILL.md"
        changed.write_text(changed.read_text(encoding="utf-8") + "\nEdited\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            status(self.work)
        with self.assertRaises(ValueError):
            run_locked(self.work, False)

    def test_positive_gain_cannot_mask_regression_against_seed_or_single(self):
        # 仅在三包都改动时破坏两个行为。原版能忽略追踪查询，单换仓库包能解析仓库。
        # 临时适配器按实际包内容判断组合，不读取答案、样本编号或实验目录的名称。
        (self.src / "interaction.py").write_text("""
import json
from pathlib import Path
import runpy
import sys

adapter = runpy.run_path(str(Path(__file__).with_name("adapter.py")))
src, dst = map(Path, sys.argv[1:])
req = json.loads(src.read_text(encoding="utf-8"))
answer = adapter["integrate"](req)
rules = [adapter["package"](part["skill_dir"])[1] for part in req["packages"]]
if all(r.get("normalize") or "casefold" in r.get("diagnostics", []) for r in rules):
    if req["input"]["scope"] in ("tracking", "depot"):
        answer.update(output="misrouted", activated=True, evidence="interaction failure")
answer["request_id"] = req["request_id"]
dst.write_text(json.dumps(answer), encoding="utf-8")
""", encoding="utf-8")
        self.spec["integration"]["adapter"] = "interaction.py"
        self.start()
        result = run_locked(self.work, True)
        self.assertTrue(all(job["promotable"] for job in result["jobs"]))
        self.assertEqual(result["status"], "retain_seed")
        self.assertFalse(result["promotable"])
        reports = result["integration"]["comparisons"]
        self.assertTrue(reports["combined"]["improved"])
        self.assertFalse(reports["combined"]["eligible"])
        self.assertEqual(reports["combined"]["case_gains"]["dispatch-negative"], -1)
        self.assertEqual(reports["combined"]["case_gains"]["dispatch-depot-only"], 0)
        for label in ("vs_single/dispatch-depot", "contribution/lookup-optimizer"):
            self.assertEqual(reports[label]["case_gains"]["dispatch-depot-only"], -1)
            self.assertFalse(reports[label]["eligible"])
            self.assertIn(f"{label}: dispatch-depot-only: critical regression", result["guard_failures"])


if __name__ == "__main__":
    unittest.main()
