#!/usr/bin/env python3
"""Local, agent-independent Skill optimization. No deployment or model SDK."""
from __future__ import annotations

import argparse
import fcntl
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

from evo_hygiene import inspect_change
from evo_protocol import (REPLAY, ROOT, Waiting, canonical, controller_hash,
                          digest, exchange, initialize, read, require, text, write)
from evo_score import compare, score
from evo_store import (changed_paths, checked_path, copy_skill, create_candidate,
                       snapshot_hash as skill_hash, skill_name)


def allowed_policy_path(rel: str) -> bool:
    path = Path(rel)
    return rel == "SKILL.md" or (path.parent == Path("references")
                                 and path.suffix == ".md"
                                 and path.name.casefold() not in {"skill-git-governance.md",
                                     "experiments.md", "roles.md", "joint.md", "meta.md"})


def seal(path, obj):
    """Replaying a previously completed phase must give exactly the same record."""
    if path.exists():
        require(digest(read(path)) == digest(obj), f"changed record: {path}")
    else:
        write(path, obj)


class Run:
    def __init__(self, root, config, allow, shared_seed=None, signals=None):
        self.root = root
        self.config = config
        self.ident = digest(config)
        self.plan = config["plan"]
        self.kind = self.plan["kind"]
        self.backend = config["backend"]
        self.allow = allow
        self.history = []
        self.used = 0
        self.activated = []
        self.nodes = {}
        self.scores = {}
        self.shared_seed = shared_seed
        self.signals = signals
        self.inner_seeds = {}
        self.inner_outcomes = {}
        self.seed = self.node("seed", root / "seed", config["seed_hash"])
        self.optimizer = root / "optimizer" if self.kind == "task" else None
        self.verify()

    def node(self, name, folder, fingerprint):
        node = dict(id=name, skill_dir=str(folder / "skill"), sha256=fingerprint)
        self.nodes[name] = node
        return node

    def verify(self):
        for node in self.nodes.values():
            require(skill_hash(Path(node["skill_dir"])) == node["sha256"],
                    f"modified frozen node {node['id']}")
        if self.optimizer:
            require(skill_hash(self.optimizer) == self.config["optimizer_hash"],
                    "modified optimizer")

    def ask(self, folder, role, check, **body):
        body.update(kind=self.kind, plan_id=self.ident, execution=self.plan["execution"])
        if role not in ("evaluate", "execute"):
            body.update(goal=self.plan["goal"], target=self.plan.get("target"))
            if "joint" in self.config:
                body["joint"] = self.config["joint"]
                if self.signals:
                    body["task_training"] = self.signals

        def validate(answer):
            self.verify()
            check(answer)
        return exchange(folder, role, body, self.plan, self.allow, check=validate)

    def policy(self, parent):
        if self.optimizer:
            return dict(optimizer_dir=str(self.optimizer), optimizer_hash=self.config["optimizer_hash"])
        return dict(optimizer_dir=parent["skill_dir"], optimizer_hash=parent["sha256"])

    def inner_trials(self, node, split, folder):
        # An outer score can only come from actually optimizing task packages.
        trials = []
        for i, spec in enumerate(self.plan["splits"][split]):
            for r in range(1, self.plan["repeats"] + 1):
                sub = folder / f"inner-{i+1:03d}-{r}"
                seed_dir = sub / "seed" / "skill"
                if not seed_dir.exists():
                    require(not REPLAY.get(), "missing inner seed")
                    require(copy_skill(Path(spec["skill"]), seed_dir) == spec["seed_hash"],
                            "inner seed has changed since init")
                if not (sub / "optimizer").exists():
                    require(not REPLAY.get(), "missing inner optimizer")
                    copy_skill(Path(node["skill_dir"]), sub / "optimizer")
                cfg = dict(plan=spec["inner"], backend=self.backend, seed_hash=spec["seed_hash"],
                           optimizer_hash=node["sha256"], outer_id=self.ident, repeat=r)
                seal(sub / "context.json", cfg)
                # Pair optimizer versions against one measured task baseline per repeat.
                key = (split, i, r)
                inner = Run(sub, cfg, self.allow, self.inner_seeds.get(key))
                result = inner.run()
                chosen = inner.scores[result["selected"], "test"]
                failures = list(result["guard_failures"])
                if node == self.seed:
                    self.inner_outcomes[key] = chosen
                    self.inner_seeds[key] = {
                        s: (report, str(seed_dir.parent / s / "score.json"))
                        for (n, s), report in inner.scores.items() if n == "seed"
                    }
                else:
                    # 旧优化器曾修好的具体案例也必须保住，不能只看对裸业务包的平均增益。
                    against_old = compare(inner.plan, self.inner_outcomes[key], chosen)
                    failures.extend("vs incumbent: " + reason for reason in against_old["reasons"])
                # Measure the selected version even on a loss. Never clamp negative gains.
                trials.append(dict(case_id=spec["id"], repeat=r,
                                   reward=result["selected_test"], baseline=result["seed_test"],
                                   activated=result["optimizer_activated"],
                                   evidence=str(sub / "result.json"),
                                   status="ok" if result["test_valid"] else "verifier_error",
                                   inner_guard_failures=failures,
                                   candidates_used=result["used"]))
        return trials

    def exact_trials(self, node, split, folder):
        """Never include labels, split, activation expectations or targets in executor input."""
        def validate(reply):
            require("output" in reply and text(reply.get("evidence")), "missing output or evidence")
            require("activated" in reply and (reply["activated"] is None
                    or type(reply["activated"]) is bool), "invalid activation")
            require(reply.get("status", "ok") in ("ok", "timeout", "verifier_error"), "bad status")

        trials = []
        for i, case in enumerate(self.plan["splits"][split], 1):
            for r in range(1, self.plan["repeats"] + 1):
                reply = self.ask(folder / f"trial-{i:03d}-{r}", "execute", validate,
                                 input=case["input"], repeat=r, skill_dir=node["skill_dir"],
                                 candidate_hash=node["sha256"])
                status = reply.get("status", "ok")
                correct = canonical(case["expected"]) == canonical(reply["output"])
                evidence = dict(input=case["input"], output=reply["output"], trace=reply["evidence"])
                if split == "train":
                    evidence["expected"] = case["expected"]
                trials.append(dict(case_id=case["id"], repeat=r, status=status,
                                   reward=int(correct and status == "ok"),
                                   activated=reply["activated"], evidence=canonical(evidence)))
        return trials

    def evaluate(self, node, split):
        key = node["id"], split
        if key in self.scores:
            return self.scores[key]
        folder = Path(node["skill_dir"]).parent / split
        if node == self.seed and self.shared_seed is not None:
            result, source = self.shared_seed[split]
            seal(folder / "source.json", dict(path=source, sha256=digest(result)))
        elif self.kind == "meta":
            result = score(self.plan, split, self.inner_trials(node, split, folder))
        elif self.plan["grading"] == "exact":
            result = score(self.plan, split, self.exact_trials(node, split, folder))
        else:
            def validate(answer):
                nonlocal result
                result = score(self.plan, split, answer.get("trials"))
            self.ask(folder, "evaluate", validate, skill_dir=node["skill_dir"],
                     candidate_hash=node["sha256"], split=split,
                     cases=self.plan["splits"][split], repeats=self.plan["repeats"])
        seal(folder / "score.json", result)
        self.scores[key] = result
        return result

    def propose(self, folder, parent, train):
        failed_children = []
        for iteration in self.history:
            if iteration["parent"] == parent["id"]:
                for entry in iteration["batch"]:
                    if entry["gain"] <= 0 and not entry.get("blocked"):
                        child = self.nodes[entry["id"]]
                        failed_children.append(dict(id=child["id"], proposal=child["proposal"],
                                                    train=self.evaluate(child, "train")))
        count = min(self.plan["width"], self.plan["budget"] - self.used)
        slots = [folder / f"c{i+1}" / "skill" for i in range(count)]
        for path in slots:
            if not path.exists():
                require(not REPLAY.get(), "missing candidate")
                create_candidate(self.root, Path(parent["skill_dir"]), path, self.backend)
            else:
                skill_hash(path)  # reject redirected or unsafe drafts before handing them off

        def validate(answer):
            proposals = answer.get("candidates")
            require(isinstance(proposals, list) and len(proposals) <= count, "bad candidate count")
            require(answer.get("activated") is True, "optimizer activation unconfirmed")
            if self.plan["execution"].get("evidence_mode") == "measured":
                require(text(answer.get("proposer")), "measured trials require a proposer")
            require(proposals or text(answer.get("reason")), "need a reason to stop")
            for i, path in enumerate(slots):
                if i >= len(proposals):
                    require(skill_hash(path) == parent["sha256"], "modified draft without a proposal")
                    continue
                item = proposals[i]
                require(isinstance(item, dict) and all(text(item.get(k)) for k in
                        ("observation", "change", "predicted_effect", "falsifying_outcome")),
                        "incomplete hypothesis")
                require(skill_name(path) == skill_name(Path(parent["skill_dir"])), "renamed skill")

        reply = self.ask(folder / "propose", "propose", validate, parent_id=parent["id"],
                         parent_hash=parent["sha256"], parent_dir=parent["skill_dir"],
                         **self.policy(parent), drafts=list(map(str, slots)), train=train,
                         remaining=self.plan["budget"] - self.used, history=self.history,
                         failed_children=failed_children)
        self.activated.append(True)
        nodes = []
        for i, item in enumerate(reply["candidates"]):
            path = slots[i]
            stamp = skill_hash(path)
            node = self.node(f"{folder.name}-c{i+1}", path.parent, stamp)
            changes = changed_paths(Path(parent["skill_dir"]), path)
            node.update(parent_id=parent["id"], parent_hash=parent["sha256"],
                        proposal=item, changed_paths=changes, proposer=reply.get("proposer"))
            seal(path.parent / "proposal.json", node)
            nodes.append(node)
        return nodes, reply.get("reason")

    def preflight(self, node, parent):
        before, after = Path(parent["skill_dir"]), Path(node["skill_dir"])
        traces = [trial["evidence"] for (_, split), report in self.scores.items() if split == "train"
                  for case in report["cases"].values() for trial in case["trials"]]
        private = self.plan.get("protected_texts", []) + traces
        reasons = inspect_change(before, after, dict(self.plan, protected_texts=private))
        if self.kind == "meta" or skill_name(before) == skill_name(ROOT):
            if not all(map(allowed_policy_path, node["changed_paths"])):
                reasons.append("protected controller, tests or governance")
        if not reasons:
            return None
        verdict = dict(id=node["id"], parent_id=parent["id"], sha256=node["sha256"],
                       score=None, gain=0, blocked=True, eligible=False, exploratory=False,
                       reasons=reasons)
        seal(after.parent / "assessment.json", dict(verdict=verdict))
        return verdict

    def assess(self, node, parent, train):
        # Reviewers see paired deltas, not the validation labels or raw cases.
        before = self.evaluate(parent, "validation")
        after = self.evaluate(node, "validation")
        metrics = compare(self.plan, before, after)
        vs_seed = compare(self.plan, self.evaluate(self.seed, "validation"), after)
        folder = Path(node["skill_dir"]).parent
        candidate_train = None
        if metrics["tie"] and metrics["eligible"] and node["changed_paths"]:
            candidate_train = self.evaluate(node, "train")

        def validate(review):
            require(review.get("candidate_hash") == node["sha256"] and text(review.get("reason"))
                    and text(review.get("reviewer")) and type(review.get("approved")) is bool,
                    "review must identify reviewer, version, verdict and reason")

        review = self.ask(folder / "review", "review", validate, **self.policy(parent),
                          parent_dir=parent["skill_dir"], candidate_train=candidate_train,
                          candidate_dir=node["skill_dir"], parent_hash=parent["sha256"],
                          candidate_hash=node["sha256"], proposal=node["proposal"],
                          changed_paths=node["changed_paths"], train=train, comparison=metrics)
        # No score can promote a non-change, unreviewed revision or a guarded regression.
        reasons = list(metrics["reasons"])
        if not node["changed_paths"]:
            reasons.append("empty change")
        if not review["approved"]:
            reasons.append("review rejected")
        if text(node["proposer"]) and node["proposer"].strip().casefold() == review["reviewer"].strip().casefold():
            reasons.append("self review")
        if not vs_seed["eligible"]:
            reasons.append("seed guard failed")
        progress = False
        if candidate_train and not reasons and text(review.get("progress_evidence")):
            # A tie can be explored only with an actual new training rollout.
            delta = compare(self.plan, train, candidate_train)
            progress = delta["eligible"] and delta["wins"] > 0
        if not metrics["improved"] and not progress:
            reasons.append("no supported improvement")
        verdict = dict(id=node["id"], parent_id=parent["id"], sha256=node["sha256"],
                       score=after["score"], eligible=not reasons, exploratory=progress,
                       gain=metrics["gain"], reasons=reasons)
        seal(folder / "assessment.json", dict(verdict=verdict, comparison=metrics,
                                             vs_seed=vs_seed, review=review))
        return verdict

    def run(self, selection_only=False):
        p, seed = self.plan, self.seed
        baseline = self.evaluate(seed, "validation")
        require(not baseline["verifier_issues"], "invalid baseline verifier")
        options = {"seed": dict(id="seed", sha256=seed["sha256"], score=baseline["score"],
                                eligible=True, exploratory=False)}
        parent, stale, best = seed, 0, baseline["score"]
        stop = None
        while not stop:
            current = self.evaluate(parent, "validation")
            if ("target" in p and current["score"] >= p["target"]
                    and not current["issues"] and not options[parent["id"]]["exploratory"]):
                stop = "target reached on validation"
                break
            folder = self.root / "iterations" / f"i{len(self.history):03d}"
            train = self.evaluate(parent, "train")
            require(not train["verifier_issues"], "invalid training verifier")
            candidates, reason = self.propose(folder, parent, train)
            if not candidates:
                stop = "optimizer stopped: " + reason
                break
            self.used += len(candidates)
            blocked = {n["id"]: self.preflight(n, parent) for n in candidates}
            ready = [n for n in candidates if not blocked[n["id"]]]
            # Only independent, external evaluators can run concurrently. No shared
            # editor, no in-place change and no execution of a submitted CLI.
            if (len(ready) == 2 and self.kind == "task" and self.allow
                    and {"evaluate", "execute"}.intersection(p["adapters"])):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    list(pool.map(lambda n: self.evaluate(n, "validation"), ready))
            batch = [blocked[n["id"]] or self.assess(n, parent, train) for n in candidates]
            for entry in batch:
                options[entry["id"]] = entry
            remaining = p["budget"] - self.used

            def validate(answer):
                selected = answer.get("selected")
                require(isinstance(selected, str) and selected in options and options[selected]["eligible"],
                        "ineligible selection")
                require(answer.get("action") in ("continue", "stop") and text(answer.get("reason")),
                        "invalid selection")

            choice = self.ask(folder / "select", "select", validate, options=list(options.values()),
                              remaining=remaining, parent_id=parent["id"], history=self.history,
                              **self.policy(parent))
            selected = choice.get("selected")
            record = dict(parent=parent["id"], batch=batch, choice=choice, remaining=remaining)
            seal(folder / "decision.json", record)
            self.history.append(dict(record, choice={k: choice[k] for k in ("selected", "action")}))
            parent = self.nodes[selected]
            value = options[selected]["score"]
            stale = 0 if value > best else stale + 1
            best = max(value, best)
            if choice["action"] == "stop":
                stop = "selected stop"
            elif remaining == 0:
                stop = "candidate budget exhausted"
            elif stale >= p["patience"]:
                stop = "no progress"
        # The terminal choice is immutable before the first test request.
        validation = self.evaluate(parent, "validation")
        summary = dict(plan_id=self.ident, selected=parent["id"], sha256=parent["sha256"],
                       used=self.used, stop_reason=stop, history=self.history)
        seal(self.root / "selection.json", summary)
        if selection_only:
            return summary
        test_base = self.evaluate(seed, "test")
        test_final = self.evaluate(parent, "test")
        heldout = compare(p, test_base, test_final)
        val = compare(p, baseline, validation)
        target_met = (all(s["score"] >= p["target"] for s in (validation, test_final))
                      if "target" in p else None)
        guard_failures = [f"{phase}: {reason}" for phase, report in
                          (("validation", val), ("test", heldout)) for reason in report["reasons"]]
        if options[parent["id"]]["exploratory"]:
            guard_failures.append("exploratory tie")
        if self.kind == "meta" and min(validation["score"], test_final["score"]) <= 0:
            guard_failures.append("no positive downstream gain")
        promotable = (target_met is not False and not guard_failures
                      and val["improved"] and heldout["improved"])
        result = dict(kind=self.kind, goal=p["goal"], plan_id=self.ident,
                      selected=parent["id"], skill_dir=parent["skill_dir"],
                      seed_hash=seed["sha256"], selected_hash=parent["sha256"],
                      used=self.used, stop_reason=stop, target_met=target_met,
                      seed_validation=baseline["score"], selected_validation=validation["score"],
                      seed_test=test_base["score"], selected_test=test_final["score"],
                      test_valid=heldout["comparable"], guard_failures=guard_failures,
                      optimizer_activated=bool(self.activated) and all(self.activated),
                      validation=val, test=heldout, promotable=promotable,
                      status="review_candidate" if promotable else "retain_seed")
        self.verify()
        seal(self.root / "result.json", result)
        return result


def read_config(root):
    cfg = read(root / "context.json")
    require(digest(cfg) == read(root / "lock.json")["sha256"], "modified experiment plan")
    require(cfg["controller"] == controller_hash(), "controller code changed since init")
    return cfg


def status(root):
    root = checked_path(root)
    cfg = read_config(root)
    path = root / "status.json"
    if not path.exists():
        return {"status": "initialized", "goal": cfg["plan"]["goal"]}
    result = read(path)
    if cfg["plan"]["kind"] == "joint" and result["status"] != "waiting":
        from evo_joint import verify_status
        verify_status(root, cfg, result)
        return result
    if result["status"] != "waiting":
        selected = read(root / "selection.json")
        require(result == read(root / "result.json") and result["plan_id"] == digest(cfg)
                and result["selected_hash"] == selected["sha256"]
                and skill_hash(Path(result["skill_dir"])) == selected["sha256"],
                "result or selected package changed, replay the experiment")
    return result


def run_locked(root, allow):
    root = checked_path(root)
    with (root / "lock.json").open("r") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # 已完成的实验只能回放，即使再次传入执行授权也不补跑丢失的终测。
        complete = (root / "result.json").exists() and (root / "status.json").exists()
        token = REPLAY.set(REPLAY.get() or (complete and read(root / "status.json")["status"] != "waiting"))
        try:
            return _advance(root, allow and not REPLAY.get())
        finally:
            REPLAY.reset(token)


def _advance(root, allow):
    cfg = read_config(root)
    require("joint" not in cfg, "use the top-level joint workspace")
    try:
        if cfg["plan"]["kind"] == "joint":
            from evo_joint import run_joint
            result = run_joint(root, cfg, allow)
        else:
            result = Run(root, cfg, allow).run()
    except Waiting as wait:
        require(not REPLAY.get(), "incomplete evidence")
        result = dict(status="waiting", **wait.request)
    require(read_config(root) == cfg, "experiment plan changed")
    if REPLAY.get():
        require(result == read(root / "status.json"), "stale experiment status")
    else:
        write(root / "status.json", result)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    inventory = sub.add_parser("discover")
    inventory.add_argument("--project", type=Path, required=True)
    inventory.add_argument("--optimizer", type=Path, default=ROOT)
    inventory.add_argument("--target-skills", nargs="+", type=Path, default=[])
    inventory.add_argument("--history-window", type=int, default=5)
    for verb in ["init", "joint-init", "run", "status", "verify"]:
        parser = sub.add_parser(verb)
        parser.add_argument("--workspace", type=Path, required=True)
        if verb in ("init", "joint-init"):
            parser.add_argument("--plan", type=Path, required=True)
            parser.add_argument("--backend", choices=("copy", "git"), default="copy")
        if verb == "init":
            parser.add_argument("--skill", type=Path, required=True)
            parser.add_argument("--optimizer", type=Path)
        if verb == "verify":
            parser.add_argument("--baseline", type=Path, required=True)
            parser.add_argument("--candidate", type=Path, required=True)
        if verb == "run":
            parser.add_argument("--allow-adapters", action="store_true",
                                help="run the trusted Python adapters pinned at init")
    args = cli.parse_args()
    root = args.workspace.absolute() if hasattr(args, "workspace") else None
    if args.command == "discover":
        from evo_discovery import discover
        result = discover(args.project, args.optimizer, args.target_skills, args.history_window)
    elif args.command == "joint-init":
        from evo_joint import init_joint
        result = init_joint(root, args.plan.absolute(), args.backend)
    elif args.command == "verify":
        from evo_evidence import verify_promotion
        result = verify_promotion(root, args.baseline, args.candidate)
    elif args.command == "init":
        result = initialize(root, args.plan.absolute(), args.skill.absolute(),
                            args.optimizer.absolute() if args.optimizer else None, args.backend)
    elif args.command == "status":
        result = status(root)
    else:
        result = run_locked(root, args.allow_adapters)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)
