"""Deterministic tests for the offline task and meta scoring contract."""
import json
from pathlib import Path
import sys
import unittest
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evo_score import compare, score


def plan(**overrides):
    return dict({
        "kind": "task", "repeats": 1, "min_gain": 0, "max_regression": 0,
        "splits": {"validation": [{"id": "a"}]},
    }, **overrides)


def trial(reward=1, **overrides):
    return dict({
        "case_id": "a", "repeat": 1, "reward": reward, "activated": True, "evidence": "trace:a",
    }, **overrides)


def run(p, *trials):
    return score(p, "validation", list(trials))


class TestScore(unittest.TestCase):
    def test_complete_grid_macro_average_and_order(self):
        p = plan(repeats=2, splits={"validation": [{"id": "a"}, {"id": "b", "activate": False}]})
        rows = [trial(.2, repeat=2), trial(.9, case_id="b", activated=False),
                trial(1, repeat=2, case_id="b", activated=False), trial(0)]
        before = deepcopy(rows)
        s = score(p, "validation", rows)
        self.assertEqual(s["score"], .525)
        self.assertEqual(s["cases"]["a"]["score"], .1)
        self.assertEqual(s["cases"]["a"]["trials"][0]["repeat"], 1)
        self.assertEqual(s["issues"], [])
        self.assertEqual(s, run(p, *reversed(rows)))
        self.assertEqual(before, rows)

    def test_incomplete_or_invalid_trial(self):
        for field in trial():
            row = trial()
            del row[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                run(plan(), row)
        for field, values in {
            "case_id": ["unknown", "", True], "repeat": [0, 2, 1.0, False],
            "activated": [0, 1, "false"], "status": [None, "failed"],
            "evidence": [None, "", "  ", {}],
            "reward": [True, "1", None, -1, 1.1, float("inf"), float("nan")],
        }.items():
            for val in values:
                with self.subTest(invalid=field, value=val), self.assertRaises(ValueError):
                    run(plan(), {**trial(), field: val})
        for rows in ([], [trial(), trial()], [None], None):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                score(plan(), "validation", rows)

    def test_reject_invalid_plans(self):
        for override in (
            {"kind": "anything"}, {"repeats": True}, {"repeats": 0}, {"min_gain": -1},
            {"max_regression": float("nan")}, {"splits": {}}, {"splits": {"validation": []}},
            {"splits": {"validation": [{"id": "a"}, {"id": "a"}]}},
            {"splits": {"validation": [{"id": "a", "activate": 1}]}},
            {"splits": {"validation": [{"id": "a", "critical": None}]}},
        ):
            with self.subTest(plan=override), self.assertRaises(ValueError):
                run(plan(**override), trial())

    def test_activation_and_negative_controls(self):
        for expected in (True, False):
            p = plan(splits={"validation": [{"id": "a", "activate": expected}]})
            valid = run(p, trial(activated=expected))
            for observed in (not expected, None):
                bad = run(p, trial(0, activated=observed))
                self.assertTrue(bad["activation_issues"])
                self.assertFalse(compare(p, valid, bad)["eligible"])
                self.assertTrue(compare(p, bad, valid)["eligible"])

    def test_verifier_failure_blocks_in_both_directions(self):
        p = plan(max_regression=1)
        valid = run(p, trial())
        error = run(p, trial(1, status="verifier_error"))
        self.assertEqual(error["score"], 0)
        self.assertTrue(error["verifier_issues"])
        for a, b in ((error, valid), (valid, error)):
            verdict = compare(p, a, b)
            self.assertFalse(verdict["eligible"])
            self.assertFalse(verdict["comparable"])
        spoof = deepcopy(error)
        spoof["issues"] = []
        with self.assertRaises(ValueError):
            compare(p, spoof, valid)

    def test_timeouts_are_not_dropped(self):
        p = plan(repeats=2)
        self.assertEqual(run(p, trial(), trial(repeat=2, status="timeout"))["score"], .5)
        m = plan(kind="meta", inner_budget=1)
        t = trial(status="timeout", baseline=.4, candidates_used=1)
        self.assertEqual(run(m, t)["score"], -.4)

    def test_threshold_tie_and_eligibility_are_separate(self):
        p = plan(min_gain=.1)
        a = run(p, trial(.2))
        for value, tie, improved in ((.2, True, False), (.29, False, False), (.3, False, True)):
            result = compare(p, a, run(p, trial(value)))
            self.assertTrue(result["eligible"])
            self.assertEqual(result["tie"], tie)
            self.assertEqual(result["improved"], improved)
            self.assertIsNone(result["paired_case_se"])
        self.assertFalse(compare(plan(), a, a)["improved"])

    def test_regression_gates_apply_to_individual_cases(self):
        for critical, limit, eligible in ((False, .1, True), (False, .09, False), (True, 1, False)):
            p = plan(max_regression=limit, splits={"validation": [{"id": "a", "critical": critical}, {"id": "b"}]})
            a = run(p, trial(.3), trial(0, case_id="b"))
            b = run(p, trial(.2), trial(.5, case_id="b"))
            outcome = compare(p, a, b)
            self.assertEqual(outcome["eligible"], eligible)
            self.assertTrue(outcome["improved"])
            self.assertEqual(outcome["case_gains"], {"a": -.1, "b": .5})
            self.assertAlmostEqual(outcome["paired_case_se"], .3)
            self.assertEqual((outcome["wins"], outcome["losses"]), (1, 1))

    def test_different_splits_are_not_paired(self):
        p = plan(splits={"validation": [{"id": "a"}], "test": [{"id": "a"}]})
        with self.assertRaises(ValueError):
            compare(p, run(p, trial()), score(p, "test", [trial()]))

    def test_meta_exact_per_repeat_seed_and_budget(self):
        p = plan(kind="meta", repeats=2, inner_budget=2)
        first = trial(.5, baseline=.3, candidates_used=0)
        second = trial(.1, repeat=2, baseline=.5, candidates_used=2)
        a = run(p, first, second)
        self.assertEqual(a["score"], -.1)
        b = run(p, dict(second, reward=.7, candidates_used=1), first)
        good = compare(p, json.loads(json.dumps(a)), b)
        self.assertEqual(good["gain"], .3)
        self.assertTrue(good["eligible"])
        swapped = run(p, dict(first, baseline=.5), dict(second, baseline=.3))
        mismatch = compare(p, a, swapped)
        self.assertFalse(mismatch["comparable"])
        self.assertFalse(mismatch["eligible"])
        self.assertIn("baseline", mismatch["reasons"][0])
        with self.assertRaises(ValueError):
            compare(dict(p, inner_budget=3), a, b)

    def test_meta_requires_bounded_seed_and_usage(self):
        p = plan(kind="meta", inner_budget=2)
        row = trial(baseline=.1, candidates_used=1)
        for field, values in {
            "baseline": [None, float("nan"), -1, 2, True],
            "candidates_used": [None, -1, 3, 1.0, False],
        }.items():
            for v in values:
                with self.subTest(field=field, value=v), self.assertRaises(ValueError):
                    run(p, {**row, field: v})
        with self.assertRaises(ValueError):
            run(plan(kind="meta"), row)

    def test_meta_preserves_gains_and_blocks_inner_guard_failures(self):
        p = plan(kind="meta", inner_budget=1, repeats=2)
        first = trial(.4, baseline=.2, candidates_used=1)
        second = dict(first, repeat=2)
        clean = run(p, first, second)
        failures = ["x: critical regression", "y: regression exceeds max_regression", "exploratory tie"]
        bad = run(p, dict(second, reward=.8, inner_guard_failures=failures), first)
        self.assertEqual(bad["score"], .4)
        self.assertEqual(bad["inner_guard_issues"], [f"a/2: inner guard: {s}" for s in failures])
        self.assertEqual(bad["issues"], bad["inner_guard_issues"])
        cmp = compare(p, clean, json.loads(json.dumps(bad)))
        self.assertEqual(cmp["gain"], .2)
        self.assertTrue(cmp["improved"])
        self.assertTrue(cmp["comparable"])
        self.assertFalse(cmp["eligible"])
        self.assertEqual(cmp["reasons"], bad["inner_guard_issues"])
        fixed = run(p, first, dict(second, reward=.9, inner_guard_failures=[]))
        self.assertTrue(compare(p, bad, fixed)["eligible"])

    def test_inner_guard_input_only_applies_to_meta_trials(self):
        p = plan(kind="meta", inner_budget=1)
        for invalid in (None, "reason", {}, [None], ["  "], [False]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                run(p, trial(baseline=0, candidates_used=1, inner_guard_failures=invalid))
        normal = run(plan(), trial())
        self.assertEqual(normal, run(plan(), trial(inner_guard_failures=["not a meta run"])))


if __name__ == "__main__":
    unittest.main()
