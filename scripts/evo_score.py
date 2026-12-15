"""Offline Skill∞ scoring. Compare matched executions, not single best runs.

A score measures outcomes. Eligibility separately guards activation, verification,
and case regressions. A caller must check both eligibility and improvement.
"""
from __future__ import annotations

import math
from fractions import Fraction
from statistics import stdev


def _number(value, name: str, *, unit: bool = False) -> Fraction:
    if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        raise ValueError(f"{name} must be a finite number")
    if value < 0 or (unit and value > 1):
        raise ValueError(f"{name} out of range")
    # Compare decimal rewards at thresholds exactly, e.g. 0.3 - 0.2 >= 0.1.
    return Fraction(str(value))


def _integer(value, name: str, lo: int = 1, hi: int | None = None) -> int:
    if type(value) is not int or value < lo or (hi is not None and value > hi):
        raise ValueError(f"{name} must be an integer in the allowed range")
    return value


def _text(value, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _cases(plan: dict, split: str) -> dict:
    if not isinstance(plan, dict) or plan.get("kind") not in ("task", "meta"):
        raise ValueError("kind must be task or meta")
    if split not in ("train", "validation", "test") or not isinstance(plan.get("splits"), dict):
        raise ValueError("invalid split")
    specs = plan["splits"].get(split)
    if not isinstance(specs, list) or not specs:
        raise ValueError(f"empty or missing split {split}")
    cases = {}
    for spec in specs:
        if not isinstance(spec, dict):
            raise ValueError("case must be an object")
        cid = _text(spec.get("id"), "case id")
        if cid in cases:
            raise ValueError(f"duplicate case {cid}")
        flags = {"activate": spec.get("activate", True), "critical": spec.get("critical", False)}
        if any(type(v) is not bool for v in flags.values()):
            raise ValueError(f"{cid}: activate and critical must be boolean")
        cases[cid] = dict(flags, trials=[])
    return cases


def _value(row: dict) -> Fraction:
    reward = _number(row.get("reward"), "reward", unit=True)
    baseline = _number(row.get("baseline", 0), "baseline", unit=True)
    if row["status"] == "verifier_error":
        return Fraction(0)  # No valid measurement. The entire comparison is blocked.
    return (reward if row["status"] == "ok" else 0) - baseline


def _case_means(cases: dict) -> dict[str, Fraction]:
    return {
        cid: sum(_value(r) for r in c["trials"]) / len(c["trials"])
        for cid, c in cases.items()
    }


def score(plan: dict, split: str, trials: list[dict]) -> dict:
    """Return a JSON-safe macro-average over a complete case × repeat grid.

    A timeout earns zero end reward (minus the seed in meta mode). A verifier
    error has zero contribution and blocks selection. Inner guard failures
    preserve the measured gain but prevent promotion of that optimizer.
    The caller must check the provenance of evidence references.
    """
    cases = _cases(plan, split)
    repeats = _integer(plan.get("repeats"), "repeats")
    budget = _integer(plan.get("inner_budget"), "inner_budget") if plan["kind"] == "meta" else None
    _number(plan.get("min_gain"), "min_gain")
    _number(plan.get("max_regression"), "max_regression")
    if not isinstance(trials, list):
        raise ValueError("trials must be a list")
    seen = set()
    for raw in trials:
        if not isinstance(raw, dict):
            raise ValueError("trial must be an object")
        cid = _text(raw.get("case_id"), "case_id")
        repeat = _integer(raw.get("repeat"), "repeat", 1, repeats)
        if cid not in cases:
            raise ValueError(f"unexpected case {cid}")
        if (cid, repeat) in seen:
            raise ValueError(f"duplicate trial {cid}/{repeat}")
        seen.add((cid, repeat))
        status = raw.get("status", "ok")
        if status not in ("ok", "timeout", "verifier_error"):
            raise ValueError(f"{cid}/{repeat}: invalid status")
        if "activated" not in raw or (raw["activated"] is not None and type(raw["activated"]) is not bool):
            raise ValueError(f"{cid}/{repeat}: activated must be boolean or null")
        row = dict(case_id=cid, repeat=repeat, status=status, reward=raw.get("reward"),
                   activated=raw["activated"], evidence=_text(raw.get("evidence"), "evidence"))
        if budget is not None:
            row["baseline"] = raw.get("baseline")
            row["candidates_used"] = _integer(raw.get("candidates_used"), "candidates_used", 0, budget)
            failures = raw.get("inner_guard_failures", [])
            if not isinstance(failures, list):
                raise ValueError(f"{cid}/{repeat}: inner_guard_failures must be a list")
            row["inner_guard_failures"] = [_text(f, "inner guard failure") for f in failures]
        row["value"] = float(_value(row))
        cases[cid]["trials"].append(row)

    activation_issues, verifier_issues, inner_guard_issues = [], [], []
    for cid, case in cases.items():
        rows = case["trials"]
        if len(rows) != repeats:
            raise ValueError(f"missing trial for {cid}: expected {repeats}, got {len(rows)}")
        rows.sort(key=lambda r: r["repeat"])
        for row in rows:
            label = f"{cid}/{row['repeat']}"
            if row["status"] == "verifier_error":
                verifier_issues.append(f"{label}: verifier_error")
            for failure in row.get("inner_guard_failures", []):
                inner_guard_issues.append(f"{label}: inner guard: {failure}")
            if row["activated"] is not case["activate"]:
                reason = "unknown" if row["activated"] is None else "mismatch"
                activation_issues.append(f"{label}: activation {reason} (expected {case['activate']})")
    means = _case_means(cases)
    for cid, mean in means.items():
        cases[cid]["score"] = float(mean)
    return {
        "kind": plan["kind"], "split": split, "repeats": repeats, "inner_budget": budget,
        "score": float(sum(means.values()) / len(means)), "cases": cases,
        "verifier_issues": verifier_issues, "activation_issues": activation_issues,
        "inner_guard_issues": inner_guard_issues,
        "issues": verifier_issues + activation_issues + inner_guard_issues,
    }


def _checked(plan: dict, report: dict) -> dict:
    """Recompute from observations, including failures, after JSON round trips."""
    try:
        rows = [r for case in report["cases"].values() for r in case["trials"]]
        rebuilt = score(plan, report["split"], rows)
    except (KeyError, AttributeError, TypeError) as exc:
        raise ValueError("invalid score report") from exc
    if any(report.get(k) != v for k, v in rebuilt.items()):
        raise ValueError("score report disagrees with trials or plan")
    return rebuilt


def compare(plan: dict, parent: dict, child: dict) -> dict:
    """Compare paired case means. A repaired parent activation error is allowed.

    Equal meta budgets are ceilings, not spending targets. Pairwise seed scores
    must also match; this alone does not establish the identity of seed files.
    """
    parent, child = _checked(plan, parent), _checked(plan, child)
    if parent["split"] != child["split"]:
        raise ValueError("cannot compare different splits")
    before, after = _case_means(parent["cases"]), _case_means(child["cases"])
    deltas = {cid: after[cid] - before[cid] for cid in before}
    gain = sum(deltas.values()) / len(deltas)
    blockers = [f"parent {s}" for s in parent["verifier_issues"]] + child["verifier_issues"]
    if plan["kind"] == "meta":
        for cid, case in parent["cases"].items():
            for a, b in zip(case["trials"], child["cases"][cid]["trials"], strict=True):
                if a["baseline"] != b["baseline"]:
                    blockers.append(f"{cid}/{a['repeat']}: seed baseline mismatch")
    reasons = blockers + child["activation_issues"] + child["inner_guard_issues"]
    limit = _number(plan["max_regression"], "max_regression")
    for cid, delta in deltas.items():
        if delta < 0 and child["cases"][cid]["critical"]:
            reasons.append(f"{cid}: critical regression")
        elif delta < -limit:
            reasons.append(f"{cid}: regression exceeds max_regression")

    # A descriptive standard error across cases. Repeats are not independent cases.
    n = len(deltas)
    se = stdev(deltas.values()) / math.sqrt(n) if n > 1 else None
    return {
        "eligible": not reasons, "comparable": not blockers, "reasons": reasons,
        "gain": float(gain), "tie": gain == 0,
        "improved": gain > 0 and gain >= _number(plan["min_gain"], "min_gain"),
        "case_gains": {cid: float(d) for cid, d in deltas.items()},
        "wins": sum(d > 0 for d in deltas.values()), "losses": sum(d < 0 for d in deltas.values()),
        "ties": sum(d == 0 for d in deltas.values()), "paired_case_se": se,
    }
