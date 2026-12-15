"""仅在临时目录内构造样例，验证增量拦截与匿名化。"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_hygiene import inspect_change


HEADER = "---\nname: demo\ndescription: >-\n  离线示例\n---\n"
SAMPLE = "Only the original evaluator knows this unusual clue"
LABEL = "LABEL_Z47"
FEEDBACK = "片尾人物朝向与之前出现的画面完全不符"


class HygieneTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.parent, self.child = root / "parent", root / "child"
        self.both("SKILL.md", HEADER)
        self.plan = {"protected_texts": [f"本轮记录。{FEEDBACK}。另有问题。"],
                     "splits": {"validation": [{"id": "case_1801", "input": {"query": [SAMPLE]}}],
                                "test": [{"id": "x", "expected": {"answer": LABEL}}]}}

    def put(self, rel, text, root=None):
        path = (root or self.child) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def both(self, rel, text):
        self.put(rel, text, self.parent)
        self.put(rel, text)

    def inspect(self):
        return inspect_change(self.parent, self.child, self.plan)

    def test_nested_samples_labels_ids_and_verdict_are_redacted(self):
        for value in (SAMPLE.upper(), LABEL, "case_1801", " \u200b".join(FEEDBACK)):
            with self.subTest(value=value):
                self.put("references/rule.md", "适用条件\n" + value)
                issues = self.inspect()
                self.assertTrue(issues)
                for detail in (value, SAMPLE, LABEL, FEEDBACK, "rule.md"):
                    self.assertNotIn(detail, repr(issues))

    def test_inner_plan_and_escaped_json(self):
        self.plan = {"splits": {"train": [{"id": "z", "inner": self.plan}]}}
        self.put("templates/nested/prior.json", json.dumps({"rule": FEEDBACK}))
        self.assertTrue(self.inspect())

    def test_escaped_legacy_text_is_counted_once_and_new_copy_is_rejected(self):
        self.both("entries.json", json.dumps({FEEDBACK: True}))
        self.both("scripts/rules.py", "text = " + ascii(FEEDBACK))
        self.put("entries.json", json.dumps({FEEDBACK: True}, ensure_ascii=False))
        self.put("scripts/rules.py", "text = " + repr(FEEDBACK))
        self.assertEqual(self.inspect(), [])
        self.put("scripts/rules.py", f"text = {FEEDBACK!r}\n# {FEEDBACK}")
        self.assertTrue(self.inspect())

    def test_json_wrapped_trace_and_binary_asset_name(self):
        self.plan = {"protected_texts": [json.dumps({"trace": FEEDBACK}), LABEL]}
        self.put("notes.txt", FEEDBACK)
        self.assertTrue(self.inspect())
        self.put("notes.txt", "已概括")
        (self.child / f"{LABEL}.bin").write_bytes(b"\xff")
        issues = self.inspect()
        self.assertTrue(issues)
        self.assertNotIn(LABEL, repr(issues))

    def test_static_python_literals_without_execution_or_diagnostic_output(self):
        marker = self.child / "executed"
        expressions = ("'LABEL_' 'Z47'", "'LABEL' + '_' + 'Z47'",
                       "''.join(['LABEL', '_Z47'])", """f"LABEL_{'Z47'}" """,
                       repr(FEEDBACK).encode("unicode-escape").decode("ascii"))
        for expression in expressions:
            with self.subTest(expression=expression):
                self.put("scripts/nested/run.py", f"open({str(marker)!r}, 'w')\nout = {expression}\n")
                self.assertTrue(any("protected" in issue for issue in self.inspect()))
                self.assertFalse(marker.exists())
        self.put(f"scripts/{LABEL}.py", f"if 3 is 4: print({FEEDBACK!r})\nreturn 1\n")
        output = io.StringIO()
        with contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            issues = self.inspect()
        self.assertEqual(output.getvalue(), "")
        self.assertTrue(any("Python" in issue for issue in issues))
        self.assertNotIn(FEEDBACK, repr(issues))
        self.assertNotIn(LABEL, repr(issues))

    def test_parent_defects_do_not_veto_general_fix_but_copying_again_does(self):
        legacy = HEADER + FEEDBACK + "\n[old](references/missing.md)\n第 4 轮评委指出一个问题\n"
        self.both("SKILL.md", legacy)
        self.both("scripts/old.py", "def broken(\n")
        self.put("scripts/old.py", "# 旧脚本\ndef broken(\n")
        self.put("SKILL.md", legacy + "先处理前后空白，再统一大小写。\n")
        self.assertEqual(self.inspect(), [])
        self.put("SKILL.md", legacy + FEEDBACK)
        self.assertTrue(self.inspect())
        self.put("SKILL.md", legacy.replace(FEEDBACK, SAMPLE))
        self.assertTrue(self.inspect())
        self.put("SKILL.md", HEADER)
        self.put("scripts/old.py", "return 1")
        self.assertTrue(self.inspect())

    def test_raw_judge_feedback_without_plan_data(self):
        self.plan = {}
        self.put("rules.txt", "第12轮评委指出这个特例")
        self.assertTrue(self.inspect())
        self.put("rules.txt", "评审时对比多轮结果，汇总共性问题。")
        self.assertEqual(self.inspect(), [])

    def test_ordinary_short_words_and_offline_mapping_are_not_stopwords(self):
        self.plan = {"protected_texts": ["通过", "stock", "chilled", "zip", "execute"],
                     "splits": {"train": [{"id": "a", "input": " milk ", "expected": "chilled"}]}}
        doc = HEADER + '\n```json\n{"stock":{"milk":"chilled"},"normalize": [%s]}\n```\n'
        self.both("SKILL.md", doc % "")
        self.put("SKILL.md", doc % '"strip"' + "通过后执行 execute。\n")
        self.assertEqual(self.inspect(), [])

    def test_local_links_include_unmodified_sources_and_ignore_remote_links(self):
        self.both("assets/a b.txt", "safe")
        self.both("references/guide.md", '[asset](../assets/a%20b.txt#x "file")\n')
        self.put("SKILL.md", HEADER + "[remote](https://example.org) [here](#self)\n"
                 "[guide](references/guide.md#top)\n```md\n[demo](missing.md)\n```\n")
        self.assertEqual(self.inspect(), [])
        (self.child / "assets/a b.txt").unlink()
        self.assertTrue(self.inspect())
        self.put("assets/a b.txt", "safe")
        for link in ("[guide](../private.md)", "`scripts/missing.py`", "[demo]: missing.md"):
            with self.subTest(link=link):
                self.put("SKILL.md", HEADER + link)
                self.assertTrue(self.inspect())

    def test_bad_python_and_json(self):
        self.put("scripts/x.py", "return 3")
        self.put("data/x.json", "{")
        self.assertEqual(len(self.inspect()), 2)
        self.put("scripts/x.py", "print('ok')")
        self.put("data/x.json", "{}")
        self.assertEqual(self.inspect(), [])

    def test_front_matter_aliases_blocks_and_legacy_missing_description(self):
        for defect in ("name: other\ndescription: x", "name: demo",
                       "name: demo\ndescription: |-", "name: demo\ndescription: '  '",
                       "name: demo\ndescription: a\ndescription: b",
                       "name: demo\nmetadata:\n  description: nested"):
            with self.subTest(defect=defect):
                self.put("SKILL.md", "---\n" + defect + "\n---\n")
                self.assertTrue(self.inspect())
        self.put("SKILL.md", '\ufeff---\n"name": demo\n"description": |\n  示例\n---\n')
        self.assertEqual(self.inspect(), [])
        self.both("SKILL.md", "---\nname: demo\n---\n")
        self.put("SKILL.md", "---\nname: demo\n---\n改动说明")
        self.assertEqual(self.inspect(), [])


if __name__ == "__main__":
    unittest.main()
