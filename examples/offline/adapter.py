"""Local deterministic stand-ins for offline roles. No Skill code is executed.

This demo interprets one declarative block inside each SKILL.md. It exercises
the exchange protocol, not native model activation or independent AI review.
"""
import json
from pathlib import Path
import sys


OPS = {"strip": str.strip, "casefold": str.casefold}


def package(folder):
    content = (Path(folder) / "SKILL.md").read_text(encoding="utf-8")
    prefix, block = content.split("```json\n")
    data, suffix = block.split("\n```", 1)
    return prefix, json.loads(data), suffix


def lookup(rules, item):
    if item["scope"] != rules["scope"]:
        return False, None
    key = item["key"]
    for op in rules["normalize"]:
        key = OPS[op](key)
    return True, rules["mapping"].get(key)


def execute(req):
    """Run one input. The external controller owns the reference and score."""
    if req["kind"] != "task":
        raise ValueError("meta scores require inner task experiments")
    _, rules, _ = package(req["skill_dir"])
    activated, output = lookup(rules, req["input"])
    evidence = {"scope": rules["scope"], "applied": rules["normalize"] if activated else []}
    return {"output": output, "activated": activated, "evidence": json.dumps(evidence)}


def integrate(req):
    """用同一组冻结包执行一个请求。单包和组合查询都走原有 lookup 规则。"""
    tasks, policy = {}, None
    for entry in req["packages"]:
        _, rules, _ = package(entry["skill_dir"])
        if entry["role"] == "meta" and policy is None:
            policy = rules
        elif entry["role"] == "task" and rules["scope"] not in tasks:
            tasks[rules["scope"]] = rules
        else:
            raise ValueError("ambiguous package role or lookup scope")

    item = req["input"]
    scope = item["scope"]
    applied, output = {}, None
    if scope == "diagnose" and policy is not None:
        # 输出能解释差异的已启用操作。未获启用的扩展不能用来答题。
        applied[scope] = policy["diagnostics"]
        output = [op for op in applied[scope] if OPS[op](item["observed"]) == item["canonical"]]
    elif scope == "dispatch" or scope in tasks:
        fields = item["fields"] if scope == "dispatch" else {scope: item["key"]}
        values = {}
        for field, key in fields.items():
            if field in tasks:
                applied[field] = tasks[field]["normalize"]
                _, values[field] = lookup(tasks[field], {"scope": field, "key": key})
        output = values if scope == "dispatch" else values.get(scope)
    return {"output": output, "activated": bool(applied), "evidence": json.dumps({"applied": applied})}


def diagnose(task, policy, train):
    """Try each allowed operation on concrete failed training examples."""
    changes = []
    for op in policy["diagnostics"]:
        if op in task["normalize"]:
            continue
        revised = dict(task, normalize=task["normalize"] + [op])
        for case in train["cases"].values():
            for trial in case["trials"]:
                if trial["status"] != "ok" or trial["reward"]:
                    continue
                trace = json.loads(trial["evidence"])
                active, actual = lookup(revised, trace["input"])
                if active and actual == trace["expected"] and op not in changes:
                    changes.append(op)
    return changes


def propose(req):
    prefix, parent, suffix = package(req["parent_dir"])
    _, policy, _ = package(req["optimizer_dir"])
    train = req["train"]
    stop = {"activated": True, "candidates": [], "reason": "No further supported repair."}
    if not req["drafts"] or train["issues"] or train["score"] >= 1:
        return stop
    if req["kind"] == "meta":
        # Try the next allowed diagnostic if any inner run still missed cases.
        if not any(t["reward"] < 1 for c in train["cases"].values() for t in c["trials"]):
            return stop
        key = "diagnostics"
        additions = [op for op in policy["extensions"] if op not in parent[key]][:1]
    else:
        key = "normalize"
        additions = diagnose(parent, policy, train)
    if not additions:
        return stop
    parent[key].extend(additions)
    draft = Path(req["drafts"][0]) / "SKILL.md"
    body = prefix + "```json\n" + json.dumps(parent, indent=2) + "\n```" + suffix
    draft.write_text(body, encoding="utf-8")
    proposal = {
        "observation": f"Training {req['kind']} score {train['score']:.4f}, unresolved lookups remain.",
        "change": f"Extend {key} with {', '.join(additions)}. Keep original scope and mappings.",
        "predicted_effect": "Better held-out lookups with the same activation behavior.",
        "falsifying_outcome": "Validation gain is nonpositive or any negative control activates.",
    }
    return {"activated": True, "candidates": [proposal]}


def review(req):
    """A fresh process checks allowlisted changes independently of the proposal."""
    prefix, old, suffix = package(req["parent_dir"])
    new_prefix, new, new_suffix = package(req["candidate_dir"])
    key = "diagnostics" if req["kind"] == "meta" else "normalize"
    prev, updated = old.pop(key), new.pop(key, None)
    allowed = old["extensions"] if req["kind"] == "meta" else OPS
    valid = (
        req["changed_paths"] == ["SKILL.md"]
        and (prefix, old, suffix) == (new_prefix, new, new_suffix)
        and isinstance(updated, list) and updated[:len(prev)] == prev
        and len(updated) > len(prev) and all(isinstance(op, str) and op in OPS for op in updated)
        and len(set(updated)) == len(updated)
        and all(op in allowed for op in updated[len(prev):])
    )
    # Do not equate a syntactic change with successful evaluation.
    cmp = req["comparison"]
    approved = valid and cmp["eligible"] and cmp["improved"]
    return {
        "reviewer": "offline-check", "approved": approved, "candidate_hash": req["candidate_hash"],
        "reason": "Only supported operations added, with validated gain." if approved else
                  "Invalid policy change or no eligible improvement.",
        "progress_evidence": f"Paired gain {cmp['gain']:.4f}" if approved else "",
    }


def select(req):
    allowed = [opt for opt in req["options"] if opt["eligible"]]
    # Ties stay with the parent in this small deterministic demo.
    best = max(allowed, key=lambda opt: (opt["score"], opt["id"] == req["parent_id"]))
    done = best["score"] >= 1 or not req["remaining"] or best["id"] == req["parent_id"]
    return {"selected": best["id"], "action": "stop" if done else "continue",
            "reason": "Highest eligible score, preferring the parent on a tie."}


def main():
    src, dst = map(Path, sys.argv[1:])
    req = json.loads(src.read_text(encoding="utf-8"))
    handlers = {"execute": execute, "propose": propose, "review": review, "select": select,
                "integrate": integrate}
    reply = handlers[req["role"]](req)
    reply["request_id"] = req["request_id"]
    dst.write_text(json.dumps(reply, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
