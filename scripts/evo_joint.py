"""联合实验。各包从冻结原版出发，全部选定后才做终测和组合消融。"""
from __future__ import annotations

from pathlib import Path

from evo_discovery import discover
from evo_hygiene import _samples
from evo_protocol import (canonical, controller_hash, digest, exchange, file_hash,
                          freeze, prepare, read, require, text, write)
from evo_score import compare, score
from evo_store import checked_path, snapshot_hash as skill_hash
from evoctl import Run, read_config, seal


def _integration(spec, resolve):
    require(isinstance(spec, dict) and set(spec) <= {
        "cases", "adapter", "repeats", "timeout", "min_gain", "execution"
    }, "invalid integration plan")
    cases = spec.get("cases")
    require(isinstance(cases, list) and cases, "missing integration cases")
    for case in cases:
        require(isinstance(case, dict) and set(case) <= {"id", "input", "expected", "activate", "critical"}
                and text(case.get("id")) and "input" in case and "expected" in case
                and all(type(case.get(flag, True)) is bool for flag in ("activate", "critical")),
                "bad integration case")
    plan = dict(kind="task", splits={"test": cases}, grading="exact", adapters={},
                repeats=spec.get("repeats", 1), timeout=spec.get("timeout", 120),
                min_gain=spec.get("min_gain", 0), max_regression=0, execution=spec.get("execution", {}))
    require(isinstance(plan["execution"], dict)
            and all(type(plan[k]) is int and plan[k] > 0 for k in ("repeats", "timeout"))
            and type(plan["min_gain"]) in (int, float) and 0 <= plan["min_gain"] <= 1,
            "invalid integration limits")
    if "adapter" in spec:
        path = resolve(spec["adapter"])
        require(path.is_file() and path.suffix == ".py", "expected a Python adapter")
        plan["adapters"]["integrate"] = dict(path=str(path), sha256=file_hash(path))
    return plan


def _partition(plans, integration, hashes):
    ids, inputs, packages = set(), set(), set(hashes)

    def visit(plan):
        for cases in plan["splits"].values():
            for case in cases:
                require(case["id"] not in ids, "duplicate joint case id")
                ids.add(case["id"])
                if "inner" in case:
                    require(case["seed_hash"] not in packages, "joint task reused in meta evaluation")
                    packages.add(case["seed_hash"])
                    visit(case["inner"])
                else:
                    key = digest(case["input"])
                    require(key not in inputs, "reused joint input")
                    inputs.add(key)

    for plan in [*plans, integration]:
        visit(plan)
    # 不向提案人下发这些文本。跨包抄写其他任务的答案也必须被预检发现。
    private = sorted({s for p in [*plans, integration] for s in _samples(p)})
    for plan in plans:
        plan["protected_texts"] = private
        if plan["kind"] == "meta":
            for cases in plan["splits"].values():
                for case in cases:
                    case["inner"]["protected_texts"] = private


def init_joint(root, path, backend):
    root, path = checked_path(root), checked_path(path)
    require(not root.exists(), "workspace already exists, use run to resume")
    require(backend in ("copy", "git"), "unsupported backend")
    spec = read(path)

    def resolve(value):
        require(text(value), "expected input path")
        src = checked_path(path.parent / value)
        require(src.exists(), "missing joint input")
        return src

    require(set(spec) <= {"kind", "goal", "project", "optimizer", "targets", "meta_plan",
                          "integration", "history_window"} and spec.get("kind") == "joint"
            and text(spec.get("goal")), "invalid joint plan")
    targets = spec.get("targets")
    require(isinstance(targets, list) and targets and all(
        isinstance(t, dict) and set(t) == {"skill", "plan", "reason"} and text(t["reason"])
        for t in targets), "explicit targets with attribution reasons required")
    optimizer = resolve(spec["optimizer"])
    paths = [resolve(t["skill"]) for t in targets]
    found = discover(resolve(spec["project"]), optimizer, paths, spec.get("history_window", 5))
    require(len(found["targets"]) == len(paths), "duplicate joint targets")
    packages = [*found["targets"], found["optimizer"]]
    require(all(not root.is_relative_to(src) for src in [*paths, optimizer]),
            "workspace must be outside all Skill packages")
    plans = [prepare(resolve(t["plan"]), root) for t in targets]
    meta = prepare(resolve(spec["meta_plan"]), root)
    require(all(p["kind"] == "task" for p in plans) and meta["kind"] == "meta",
            "joint requires task plans and one meta plan")
    plans.append(meta)
    integration = _integration(spec["integration"], resolve)
    _partition(plans, integration, [p["sha256"] for p in packages])
    names = [p["name"] for p in packages]
    joint = dict(goal=spec["goal"], packages=names, history=found["history"],
                 attribution={names[i]: t["reason"] for i, t in enumerate(targets)})
    root.mkdir(parents=True, mode=0o700)
    jobs = []
    for index, (pkg, plan) in enumerate(zip(packages, plans, strict=True), 1):
        folder = f"jobs/{index:03d}"
        context = dict(joint, focus=pkg["name"])
        job = freeze(root / folder, plan, Path(pkg["path"]),
                     optimizer if plan["kind"] == "task" else None, backend, context)
        cfg = read_config(root / folder)
        require(cfg["seed_hash"] == pkg["sha256"] and
                cfg.get("optimizer_hash", found["optimizer"]["sha256"]) == found["optimizer"]["sha256"],
                "package changed during joint initialization")
        jobs.append(dict(name=pkg["name"], role=plan["kind"], directory=folder, plan_id=job["plan_id"]))
    plan = dict(kind="joint", goal=spec["goal"], jobs=jobs, integration=integration,
                history=found["history"], rule_files=found["rule_files"])
    cfg = dict(version=5, plan=plan, backend=backend, controller=controller_hash())
    write(root / "context.json", cfg)
    write(root / "lock.json", {"sha256": digest(cfg)})
    return dict(kind="joint", workspace=str(root), plan_id=digest(cfg), goal=plan["goal"], jobs=jobs)


def job_config(root, job):
    cfg = read_config(root / job["directory"])
    require(digest(cfg) == job["plan_id"] and cfg["plan"]["kind"] == job["role"]
            and cfg["joint"]["focus"] == job["name"], "joint job changed")
    return cfg


def _check_packages(packages):
    for package in packages:
        require(skill_hash(Path(package["skill_dir"])) == package["sha256"],
                "joint package changed")


def _measure(folder, plan, packages, ident, allow):
    def validate(answer):
        require("output" in answer and text(answer.get("evidence"))
                and type(answer.get("activated")) is bool
                and answer.get("status", "ok") in ("ok", "timeout", "verifier_error"),
                "invalid integration reply")
        _check_packages(packages)

    trials = []
    _check_packages(packages)
    for i, case in enumerate(plan["splits"]["test"], 1):
        for r in range(1, plan["repeats"] + 1):
            body = dict(kind="joint", packages=packages, plan_id=ident, execution=plan["execution"],
                        input=case["input"], repeat=r)
            answer = exchange(folder / f"trial-{i:03d}-{r}", "integrate", body, plan, allow, validate)
            correct = canonical(answer["output"]) == canonical(case["expected"])
            trials.append(dict(case_id=case["id"], repeat=r, status=answer.get("status", "ok"),
                               activated=answer["activated"], reward=int(correct),
                               evidence=answer["evidence"]))
    report = score(plan, "test", trials)
    seal(folder / "score.json", report)
    return report


def _ablate(root, plan, seeds, selected, ident, allow):
    # 相同组合只测一次。相同分数不能掩盖某个样例或触发行为退化。
    cache, checks = {}, {}

    def measure(indices):
        packages = [b if i in indices else a for i, (a, b) in enumerate(zip(seeds, selected, strict=True))]
        key = digest(packages)
        if key not in cache:
            cache[key] = _measure(root / "integration" / key, plan, packages, ident, allow)
        return cache[key]

    indices = set(range(len(seeds)))
    before, after = measure(set()), measure(indices)
    checks["combined"] = compare(plan, before, after)
    failures = []
    if not checks["combined"]["improved"]:
        failures.append("no joint gain")
    for i, package in enumerate(selected):
        name = package["name"]
        single = measure({i})
        omission = measure(indices - {i})
        checks["single/" + name] = compare(plan, before, single)
        checks["omit/" + name] = compare(plan, before, omission)
        checks["vs_single/" + name] = compare(plan, single, after)
        checks["contribution/" + name] = compare(plan, omission, after)
    for label, check in checks.items():
        failures.extend(f"{label}: {reason}" for reason in check["reasons"])
    return dict(seed=before["score"], selected=after["score"], comparisons=checks,
                guard_failures=failures, variants=len(cache))


def run_joint(root, cfg, allow):
    plan, ident = cfg["plan"], digest(cfg)
    jobs = plan["jobs"]
    require(all(j["directory"] == f"jobs/{i:03d}" for i, j in enumerate(jobs, 1)),
            "invalid joint job directory")
    # 每个目标独立使用原版优化器。先冻结全体选择，再开启任一外层终测。
    choices, signals = [], []
    for job in jobs:
        run = Run(root / job["directory"], job_config(root, job), allow,
                  signals=signals if job["role"] == "meta" else None)
        summary = run.run(selection_only=True)
        if job["role"] == "task" and ("seed", "train") in run.scores:
            training = run.scores["seed", "train"]
            signals.append(dict(name=job["name"], seed_train=training["score"],
                                activation_issues=len(training["activation_issues"]),
                                verifier_issues=len(training["verifier_issues"])))
        choices.append(dict(name=job["name"], sha256=summary["sha256"], decision=digest(summary)))
    seal(root / "selection.json", dict(plan_id=ident, choices=choices))

    reports, seeds, selected, failures = [], [], [], []
    for job in jobs:
        base = root / job["directory"]
        report = Run(base, job_config(root, job), allow,
                     signals=signals if job["role"] == "meta" else None).run()
        pkg = dict(name=job["name"], role=job["role"])
        reports.append(dict(**pkg, **report))
        seeds.append(dict(**pkg, skill_dir=str(base / "seed" / "skill"), sha256=report["seed_hash"]))
        selected.append(dict(**pkg, skill_dir=report["skill_dir"], sha256=report["selected_hash"]))
        if not report["promotable"]:
            failures.append(f"{job['name']}: retain_seed")
    integration = _ablate(root, plan["integration"], seeds, selected, ident, allow)
    failures.extend(integration["guard_failures"])
    _check_packages(seeds + selected)
    result = dict(kind="joint", goal=plan["goal"], plan_id=ident, jobs=reports, integration=integration,
                  guard_failures=failures, promotable=not failures,
                  status="retain_seed" if failures else "review_candidate")
    seal(root / "result.json", result)
    verify_status(root, cfg, result)
    return result


def verify_status(root, cfg, result):
    require(result == read(root / "result.json") and result["plan_id"] == digest(cfg),
            "joint result changed")
    selection = read(root / "selection.json")
    require(selection["plan_id"] == digest(cfg), "joint selection changed")
    for job, choice, report in zip(cfg["plan"]["jobs"], selection["choices"], result["jobs"], strict=True):
        job_config(root, job)
        base = root / job["directory"]
        require(choice["decision"] == digest(read(base / "selection.json"))
                and choice["sha256"] == report["selected_hash"] == skill_hash(Path(report["skill_dir"]))
                and report == dict(read(base / "result.json"), name=job["name"], role=job["role"]),
                "joint result or selected package changed")
