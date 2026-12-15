"""自动提案的额外条件。回放审核原始证据，不执行生成、评测或 Git 操作。"""
from __future__ import annotations

import os
from pathlib import Path

from evo_protocol import ROOT, REPLAY, file_hash, read, require, text
from evo_store import checked_path, skill_hash
from evoctl import read_config, run_locked


def _policy(plan, *, inner=False):
    env = plan["execution"]
    require(env.get("evidence_mode") == "measured"
            and all(text(env.get(k)) for k in ("runner", "revision", "verifier")),
            "measured evidence with runner, revision and verifier required")
    demo = file_hash(ROOT / "examples/offline/adapter.py")
    require(all(a["sha256"] != demo for a in plan["adapters"].values()),
            "the offline demo is not promotion evidence")
    require(plan["max_regression"] == 0 and plan["min_gain"] > 0,
            "set positive min_gain and zero regression tolerance before measuring")
    require(inner or plan["repeats"] >= 2, "at least two outer repeats required")
    for split, cases in plan["splits"].items():
        if plan["kind"] == "meta":
            for case in cases:
                _policy(case["inner"], inner=True)
        elif split != "train":
            require(any(c.get("activate") is False and c.get("critical") for c in cases)
                    and any(c.get("activate", True) for c in cases),
                    "include positive and critical negative controls")


def _check_report(report):
    require(report["promotable"] is True and report["optimizer_activated"] is True,
            "retained or inactive candidate")
    for split in ("validation", "test"):
        delta = report[split]
        require(delta["eligible"] and delta["improved"] and delta["losses"] == 0,
                "a positive paired result without regressions is required")
    # 0 负时，独立且正负等概率的非平局中，全部为正的单侧概率是 2**(-wins)。
    # 这里按任务计数，不把同一输入的多次采样当作多份独立证据。
    require(report["test"]["wins"] >= 5, "need five distinct held-out wins per promoted package")


def _complete_trials(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {"skill", "optimizer", "inputs", ".evo-store"}]
        if "score.json" not in files:
            continue
        report = read(Path(folder) / "score.json")
        if report["split"] == "train":
            continue
        for case in report["cases"].values():
            for trial in case["trials"]:
                require(trial["status"] == "ok", "timeout or verifier error during evaluation")
                if report["kind"] == "meta":
                    require(trial["activated"] is True, "missing optimizer activation in comparison")


def verify_promotion(workspace: Path, baseline: Path, candidate: Path) -> dict:
    """核验拟提交的优化器完整快照。仅返回可用于 PR 的数值和摘要。"""
    root, baseline, candidate = map(checked_path, (workspace, baseline, candidate))
    cfg = read_config(root)
    plan = cfg["plan"]
    require("joint" not in cfg and plan["kind"] in ("meta", "joint"),
            "optimizer publication requires a top-level meta or joint experiment")
    if plan["kind"] == "joint":
        from evo_joint import job_config
        for job in plan["jobs"]:
            _policy(job_config(root, job)["plan"])
        _policy(plan["integration"])
    else:
        _policy(plan)
    require(read(root / "status.json").get("status") == "review_candidate",
            "no completed recommendation")
    token = REPLAY.set(True)
    try:
        result = run_locked(root, False)
    finally:
        REPLAY.reset(token)
    require(result["promotable"] is True, "no promotable result")
    _complete_trials(root)
    stats = dict(mode=plan["kind"], plan_id=result["plan_id"], controller=cfg["controller"])
    if plan["kind"] == "joint":
        for report in result["jobs"]:
            _check_report(report)
        comparisons = result["integration"]["comparisons"]
        require(comparisons["combined"]["wins"] >= 5, "insufficient joint wins")
        for name, comparison in comparisons.items():
            if name.startswith("contribution/"):
                require(comparison["improved"], "no marginal contribution in joint experiment")
        stats.update(joint_gain=comparisons["combined"]["gain"], packages=len(result["jobs"]))
        result = next(r for r in result["jobs"] if r["role"] == "meta")
    _check_report(result)
    require(skill_hash(baseline) == result["seed_hash"], "baseline differs from measured seed")
    require(skill_hash(candidate) == result["selected_hash"], "candidate differs from measured selection")
    stats.update(baseline=result["seed_hash"], candidate=result["selected_hash"],
                 validation_gain=result["validation"]["gain"], test_gain=result["test"]["gain"],
                 wins=result["test"]["wins"], losses=result["test"]["losses"], ties=result["test"]["ties"])
    return stats
