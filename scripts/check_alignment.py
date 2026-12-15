"""独立核对阶段 0 记录及声明的文件。不能证明用户身份或判断内容质量。"""
import argparse
import hashlib
import json
from pathlib import Path


def require(ok, key):
    if not ok:
        raise ValueError(f"请检查 {key}")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(path):
    raw = path.read_bytes()
    obj = json.loads(raw)
    require(isinstance(obj, dict), "record")
    for key in ("objective", "primary_metric", "acceptance_and_stop", "domain_basis",
                "goal_confirmation_ref", "rubric_decision_ref"):
        require(nonempty(obj.get(key)), key)
    for key in ("secondary_metrics", "hard_constraints"):
        rows = obj.get(key)
        require(isinstance(rows, list) and all(map(nonempty, rows)), key)
    require(obj["hard_constraints"], "hard_constraints")
    require(obj.get("unresolved_blockers") == [], "unresolved_blockers")
    require(obj.get("rubric_decision") in ("confirmed", "delegated"), "rubric_decision")
    if obj["rubric_decision"] == "delegated":
        require(nonempty(obj.get("delegation_scope")), "delegation_scope")
    files = obj.get("files")
    require(isinstance(files, dict) and isinstance(files.get("dependencies"), list), "files")
    names = [files.get(k) for k in ("rubric", "calibration", "plan")] + files["dependencies"]
    root = path.parent.resolve()
    seen = {path.resolve()}
    hashes = {}
    for name in names:
        require(nonempty(name) and not Path(name).is_absolute(), "文件相对路径")
        target = (root / name).resolve(strict=True)
        require(target.is_relative_to(root) and target not in seen and target.is_file(), name)
        seen.add(target)
        data = target.read_bytes()
        require(data.strip(), name)
        hashes[name] = digest(data)
    return {"record_sha256": digest(raw), "files": hashes}


def check(action, path):
    lock = path.with_name("alignment.lock.json")
    current = snapshot(path)
    if action == "freeze":
        with lock.open("x", encoding="utf-8") as stream:
            json.dump(current, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
    else:
        require(action == "verify", "操作")
        expected = json.loads(lock.read_bytes())
        require(expected == current, "目标记录或声明文件有变动，暂停选版并核对原件")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "verify"])
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        check(args.action, args.record)
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"未通过：{error}\n")
    print("记录检查通过。仍需核对用户答复、授权范围和实际计划。")
