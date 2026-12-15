"""Frozen plans and file-based, resumable role exchanges for evoctl.

Only the experiment owner's explicitly approved adapters are executable. A
workspace is an audit log, not a sandbox. Trust boundaries are described in
references/experiments.md.
"""
from __future__ import annotations

import hashlib
from contextvars import ContextVar
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from evo_store import checked_path, copy_skill, skill_hash, skill_name

SPLITS = ("train", "validation", "test")
ROLES = {"execute", "evaluate", "propose", "review", "select"}
ROOT = Path(__file__).resolve().parents[1]
CONTROLLER_FILES = ("scripts/evoctl.py", "scripts/evo_protocol.py",
                    "scripts/evo_score.py", "scripts/evo_store.py", "scripts/evo_joint.py",
                    "scripts/evo_discovery.py", "scripts/evo_hygiene.py", "scripts/evo_evidence.py",
                    "scripts/skill_vcs.py", "scripts/multimodal_blind_arena.py")
REPLAY = ContextVar("read_only_evidence", default=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(data):
    return hashlib.sha256(canonical(data).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def controller_hash():
    return digest({name: file_hash(ROOT / name) for name in CONTROLLER_FILES})


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), f"duplicate JSON key in {path.name}")
        return obj
    require(not path.is_symlink(), f"symlink at {path}")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(data, dict), f"{path.name} must contain an object")
    canonical(data)  # reject NaN and Infinity
    return data


def write(path, data):
    require(not REPLAY.get(), f"incomplete evidence: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as f:
        f.write(json.dumps(data, ensure_ascii=False, sort_keys=True,
                           allow_nan=False, indent=2) + "\n")
    os.replace(f.name, path)


def prepare(plan_path, workspace, nested=False):
    """Resolve all declared inputs before the first trial, including inner plans."""
    p = read(plan_path)
    require(set(p) <= {"kind", "goal", "target", "budget", "width", "patience",
                        "timeout", "repeats", "inner_budget", "min_gain", "max_regression",
                        "splits", "adapters", "execution", "grading", "protected_texts"}, "unknown plan key")
    kind = p.get("kind")
    require(kind in ("task", "meta") and text(p.get("goal")), "need kind and goal")
    require(not nested or kind == "task", "inner plans must target task skills")
    defaults = dict(width=2, patience=3, timeout=120, repeats=1, min_gain=0,
                    max_regression=0, adapters={}, execution={})
    p = {**defaults, **p}
    require(isinstance(p["execution"], dict), "execution must be an object")
    require(isinstance(p.get("protected_texts", []), list)
            and all(map(text, p.get("protected_texts", []))), "invalid protected_texts")
    for key in ("budget", "width", "patience", "timeout", "repeats"):
        require(type(p.get(key)) is int and p[key] > 0, f"invalid {key}")
    require(p["width"] <= 2, "width must be 1 or 2")
    if kind == "meta":
        require("grading" not in p, "meta scores must come from inner runs")
        require(type(p.get("inner_budget")) is int and p["inner_budget"] > 0,
                "meta requires a positive inner_budget")
    else:
        require("inner_budget" not in p, "inner_budget only applies to meta")
        require(p.setdefault("grading", "external") in ("exact", "external"), "unknown grading")
    for key in ("target", "min_gain", "max_regression"):
        if key in p:
            low = -1 if key == "target" and kind == "meta" else 0
            require(type(p[key]) in (float, int) and math.isfinite(p[key])
                    and low <= p[key] <= (1 if key == "target" else 2), f"invalid {key}")

    def external(path):
        require(text(path), "expected input path")
        f = checked_path(plan_path.parent / path).resolve(strict=True)
        require(not f.is_relative_to(workspace), "experiment input inside workspace")
        return f

    adapters = p["adapters"]
    require(isinstance(adapters, dict) and set(adapters) <= ROLES, "invalid adapters")
    require(kind != "meta" or not {"execute", "evaluate"}.intersection(adapters),
            "meta scores must come from inner runs")
    if kind == "task":
        wrong = "evaluate" if p["grading"] == "exact" else "execute"
        require(wrong not in adapters, f"unexpected {wrong} for {p['grading']} grading")
    for role, name in adapters.items():
        path = external(name)
        require(path.is_file() and path.suffix == ".py", "expected a Python adapter")
        adapters[role] = {"path": str(path), "sha256": file_hash(path)}

    splits = p.get("splits")
    require(isinstance(splits, dict) and set(splits) == set(SPLITS),
            "need train, validation and test splits")
    ids, examples, tasks = set(), set(), set()
    for cases in splits.values():
        require(isinstance(cases, list) and cases, "empty split")
        for case in cases:
            require(isinstance(case, dict) and text(case.get("id")), "case needs id")
            require(case["id"] not in ids, "overlapping case id")
            ids.add(case["id"])
            for flag in ("activate", "critical"):
                require(type(case.get(flag, True)) is bool, f"invalid {flag}")
            if kind == "task":
                require(set(case) <= {"id", "activate", "critical", "input", "expected"},
                        "unknown task case key")
                require("input" in case, "case needs input")
                require(p["grading"] != "exact" or "expected" in case,
                        "exact grading needs expected for every input")
                example = digest(case["input"])
                require(example not in examples, "duplicate case input")
                examples.add(example)
            else:
                require(set(case) <= {"id", "critical", "skill", "plan"}, "invalid meta case")
                src, config = external(case["skill"]), external(case["plan"])
                require(not workspace.is_relative_to(src), "workspace inside inner skill")
                seed = skill_hash(src)
                skill_name(src)
                inner = prepare(config, workspace, nested=True)
                require(seed not in tasks, "reused task skill across meta cases")
                tasks.add(seed)
                for group in inner["splits"].values():
                    for row in group:
                        fingerprint = digest(row["input"])
                        require(fingerprint not in examples, "reused input across meta cases")
                        examples.add(fingerprint)
                inner["budget"] = p["inner_budget"]
                case.update(skill=str(src), seed_hash=seed, inner=inner)
                del case["plan"]
    return p


def initialize(workspace, plan_path, skill, optimizer, backend):
    workspace, skill = checked_path(workspace), checked_path(skill)
    if optimizer is not None:
        optimizer = checked_path(optimizer)
    require(not workspace.exists(), "workspace already exists, use run to resume")
    require(backend in ("git", "copy"), "unsupported backend")
    plan = prepare(plan_path, workspace)
    if plan["kind"] == "meta":
        require(optimizer is None, "a meta run uses the parent as optimizer")
    else:
        optimizer = optimizer or ROOT
    for src in (skill, optimizer):
        if src is not None:
            require(not workspace.is_relative_to(src), "workspace must be outside skill")
            skill_name(src)
    return freeze(workspace, plan, skill, optimizer, backend)


def freeze(workspace, plan, skill, optimizer, backend, joint=None):
    workspace.mkdir(parents=True, mode=0o700)
    manifest = {"version": 5, "plan": plan, "backend": backend, "controller": controller_hash(),
                "seed_hash": copy_skill(skill, workspace / "seed" / "skill")}
    if joint:
        manifest["joint"] = joint
    if plan["kind"] == "meta":
        for split, cases in plan["splits"].items():
            for index, case in enumerate(cases, 1):
                dest = workspace / "inputs" / split / str(index)
                require(copy_skill(Path(case["skill"]), dest) == case["seed_hash"],
                        "inner seed changed during initialization")
                case["skill"] = str(dest)
    if optimizer:
        manifest["optimizer_hash"] = copy_skill(optimizer, workspace / "optimizer")
    write(workspace / "context.json", manifest)
    write(workspace / "lock.json", {"sha256": digest(manifest)})
    return {"workspace": str(workspace), "kind": plan["kind"],
            "goal": plan["goal"], "adapters": plan["adapters"], "plan_id": digest(manifest)}


class Waiting(Exception):
    def __init__(self, request):
        self.request = request


def exchange(folder, role, body, plan, allow, check=None):
    """Use a fresh process per role. Resume by replaying verified immutable receipts."""
    folder = checked_path(folder)
    if REPLAY.get():
        require(all((folder / name).is_file() for name in ("request.json", "reply.json", "receipt.json")),
                f"incomplete evidence at {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    req, reply = folder / "request.json", folder / "reply.json"
    receipt, started = folder / "receipt.json", folder / "started.json"
    request = {"role": role, **body}
    request_id = digest(request)
    request["request_id"] = request_id
    if req.exists():
        require(read(req) == request, f"request changed at {req}")
    else:
        write(req, request)
    adapter = plan["adapters"].get(role)
    if REPLAY.get() and adapter:
        require(file_hash(checked_path(Path(adapter["path"]))) == adapter["sha256"]
                and read(started) == {"request_id": request_id}, "adapter evidence changed")
    sealed = receipt.exists()
    if sealed:
        require(reply.exists(), f"missing sealed reply at {folder}")
    elif adapter:
        require(not started.exists(), f"interrupted adapter at {folder}, inspect before retry")
        require(not reply.exists(), f"unsealed adapter reply at {folder}")
    if not reply.exists():
        if not adapter or not allow:
            raise Waiting({"request": str(req), "reply": str(reply), "role": role,
                           "adapter": adapter, "needs_approval": bool(adapter)})
        script = Path(adapter["path"])
        require(file_hash(script) == adapter["sha256"], f"adapter changed: {script}")
        write(started, {"request_id": request_id})
        # No inherited login credentials, CLI sessions or shell expansion.
        with tempfile.TemporaryDirectory() as temp:
            env = {"HOME": temp, "TMPDIR": temp, "PATH": os.defpath,
                   "LANG": "en_US.UTF-8"}
            output = Path(temp) / "response.json"
            proc = subprocess.run([sys.executable, "-I", str(script), str(req), str(output)],
                                  cwd=temp, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=plan["timeout"], check=False)
            if proc.returncode != 0:
                (folder / "adapter-error.log").write_bytes(proc.stderr[-4096:])
                raise ValueError(f"{role} failed, inspect {folder}")
            require(output.is_file(), f"adapter did not produce a response for {req}")
            answer = read(output)
    else:
        answer = read(reply)
    require(answer.get("request_id") == request_id, f"stale {role} reply")
    fingerprint = {"request": request_id, "response": digest(answer)}
    if sealed:
        require(read(receipt) == fingerprint, f"sealed reply changed at {folder}")
    if check:
        check(answer)
    if not sealed:
        if adapter:
            write(reply, answer)
        write(receipt, fingerprint)
    return answer
