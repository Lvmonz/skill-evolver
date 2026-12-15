"""阶段 0 使用合成记录，测试不读取用户数据。"""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_alignment import check


class AlignmentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "record.json"
        template = Path(__file__).resolve().parents[1] / "references/alignment/record.json"
        self.data = json.loads(template.read_text(encoding="utf-8"))
        self.data.update(objective="对账表", primary_metric="每份报告正确字段占比，越高越好",
                         hard_constraints=["金额单位不可错"], acceptance_and_stop="两轮或全对",
                         domain_basis="数据字典", goal_confirmation_ref="用户决定一",
                         rubric_decision="confirmed", rubric_decision_ref="用户决定二")
        self.data["files"]["dependencies"] = ["judge.py"]
        for name in ("plan.json", "calibration.md", "rubric.md", "judge.py"):
            (self.root / name).write_text("{}", encoding="utf-8")
        self.save()

    def save(self, **updates):
        self.data.update(updates)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def test_record_not_overwritten(self):
        check("freeze", self.path)
        check("verify", self.path)
        self.save(primary_metric="审核通过率")
        with self.assertRaises(FileExistsError):
            check("freeze", self.path)
        with self.assertRaises(ValueError):
            check("verify", self.path)

    def test_missing_decisions(self):
        for field, bad in [("goal_confirmation_ref", " "), ("rubric_decision_ref", ""),
                           ("rubric_decision", "pending"), ("hard_constraints", []),
                           ("unresolved_blockers", ["待定"])]:
            with self.subTest(field=field):
                initial = self.data[field]
                self.save(**{field: bad})
                with self.assertRaises(ValueError):
                    check("freeze", self.path)
                self.save(**{field: initial})

    def test_delegated_scope(self):
        self.save(rubric_decision="delegated")
        with self.assertRaises(ValueError):
            check("freeze", self.path)
        self.save(delegation_scope="只委托格式细则")
        check("freeze", self.path)
        check("verify", self.path)

    def test_dependency_drift(self):
        check("freeze", self.path)
        for name in ("plan.json", "calibration.md", "rubric.md", "judge.py"):
            with self.subTest(name=name):
                path = self.root / name
                path.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    check("verify", self.path)
                path.write_bytes(b"{}")

    def test_external_reference(self):
        with tempfile.TemporaryDirectory() as other:
            (self.root / "rubric.md").unlink()
            (self.root / "rubric.md").symlink_to(Path(other) / "other")
            (Path(other) / "other").write_bytes(b"other")
            with self.assertRaises(ValueError):
                check("freeze", self.path)
