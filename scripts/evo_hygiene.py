"""只读比较父包和候选。仅报告新增问题的类别，绝不输出路径、样例、判词或异常原文。"""
from __future__ import annotations

import ast
from collections import Counter
from io import StringIO
import json
from pathlib import Path
import posixpath
import re
import tokenize
import unicodedata
from urllib.parse import unquote
import warnings

from evo_store import _manifest, checked_path, skill_name


_PRIVATE = "candidate contains protected example, label or feedback"
_JUDGE = "candidate hardcodes round-specific judge feedback"
_LINK = "broken local Skill reference"
_DESC = "missing or invalid Skill description"
_SYNTAX = "invalid Python syntax"
_MARKDOWN = {".md", ".markdown", ".mdx"}
_PYTHON = {".py", ".pyi", ".pyw"}
_ROUND = re.compile(
    r"第\s*\d+\s*轮(?:评委|评审|裁判)(?:指出|反馈|识破|判定)"
    r"|\bround[ _#-]*\d+\s+(?:judge|reviewer)(?:'s)?\s+(?:feedback|verdict|said)\b"
    r"|\bpast_caught_tells_to_eliminate\b", re.I)


def _compact(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[\s\u200b-\u200f\u2060\ufeff]", "", value)


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _strings(item)


def _samples(plan):
    # 只读冻结内容，不打开计划中的任何文件，也不把目标或工具约定当作答案。
    yield from _strings(plan.get("protected_texts", []))
    for group in plan.get("splits", {}).values():
        for case in group:
            for field in ("id", "input", "expected"):
                yield from _strings(case.get(field))
            if "inner" in case:
                yield from _samples(case["inner"])


def _protected(plan):
    # 短通用词及单字标签不作禁词。分句可识别从长判词中单独抄录的一段。
    samples = set(_samples(plan))
    # exact 轨迹可能是包含多字段的 JSON 字符串，单独保护其中的判词。
    for value in tuple(samples):
        if value.lstrip().startswith(("{", "[")):
            try:
                samples.update(_strings(json.loads(value)))
            except (ValueError, RecursionError):
                pass
    result = set()
    for sample in samples:
        for piece in [sample, *re.split(r"[。！？!?\n]+|\.\s+", sample)]:
            key = _compact(piece)
            if (len(key) >= 16 or len(re.findall(r"[\u3400-\u9fff]", key)) >= 8
                    or (len(key) >= 8 and re.fullmatch(r"[\w.-]+", key)
                        and re.search(r"[-_.\d]", key))):
                result.add(key)
    return result


def _literal(node):
    # 只折叠语法树中的字面量。绝不导入候选模块或调用候选表达式。
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return node.value
        if isinstance(node.value, bytes):
            return node.value.decode("utf-8", errors="replace")
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _literal(node.left), _literal(node.right)
        if left is not None and right is not None:
            return left + right
    elif isinstance(node, ast.JoinedStr):
        parts = [_literal(p.value if isinstance(p, ast.FormattedValue) else p) for p in node.values]
        if None not in parts:
            return "".join(parts)
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
          and node.func.attr == "join" and len(node.args) == 1
          and isinstance(node.args[0], (ast.Tuple, ast.List))):
        separator = _literal(node.func.value)
        parts = [_literal(item) for item in node.args[0].elts]
        # 不允许很长的分隔串在静态分析时被大量复制。
        if separator is not None and len(separator) <= 8 and None not in parts:
            return separator.join(parts)
    return None


def _python_texts(source):
    # 语法解析不会检查所有编译期错误，如函数外的 return。
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # 编译器警告有时会附上私有源码行。
        compile(source, "<skill>", "exec", dont_inherit=True)
        tree = ast.parse(source)
    # 字符串只计解码后的内容，避免把转义改成原文误算为新增污染。
    for item in tokenize.generate_tokens(StringIO(source).readline):
        if item.type in (tokenize.COMMENT, tokenize.NAME):
            yield item.string
    pending = [tree]
    while pending:
        node = pending.pop()
        value = _literal(node)
        if value is None:
            pending.extend(ast.iter_child_nodes(node))
        else:
            yield value


def _description(text):
    # 名称与分隔符由 skill_name 校验。这里仅检查顶层描述，兼容 YAML 折叠块。
    lines = text.splitlines()
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() in ("---", "...")), 0)
    body = lines[1:end]
    indices = [i for i, line in enumerate(body)
               if re.match(r"""(?:description|'description'|"description")\s*:""", line)]
    if len(indices) != 1:
        return False
    index = indices[0]
    value = body[index].split(":", 1)[1].strip()
    if value.startswith("#"):
        value = ""
    if not value or re.fullmatch(r"[>|][+\d-]*(?:\s+#.*)?", value):
        for line in body[index + 1:]:
            if line.strip() and not line.lstrip().startswith("#"):
                return line.startswith(" ")
        return False
    if value[0] in "\"'":
        match = re.fullmatch(r"""(['"])(.*)\1(?:\s+#.*)?""", value)
        return bool(match and match[2].strip())
    return re.split(r"\s+#", value)[0].casefold() not in ("null", "~", "[]", "{}")


# 只解析 Markdown 文档链接和明确指向包内资源的行内代码，不检查示例代码里的假路径。
_LINKS = re.compile(
    r"""(?:\]\(\s*|^[ \t]*\[[^\]\n]+\]:[ \t]*)(?:<([^>\n]+)>|([^\s)]+))"""
    r"""|`((?:\.{1,2}/)*(?:references|scripts|templates|assets|examples)/[\w./-]+\.\w+)`""", re.M)


def _outside_fences(text):
    marker = ""
    for line in text.splitlines():
        if marker:
            closing = line.strip()
            if closing.startswith(marker) and not closing.strip(marker[0]):
                marker = ""
        elif match := re.match(r"^[ \t]{0,3}(`{3,}|~{3,})", line):
            marker = match[1]
        else:
            yield line


def _broken(text, rel, files):
    for match in _LINKS.finditer("\n".join(_outside_fences(text))):
        target = match[1] or match[2] or match[3]
        if re.match(r"(?:[a-zA-Z][\w+.-]*:|//)", target):
            continue
        path = unquote(re.split(r"[?#]", target)[0])
        if not path:
            continue
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(rel), path))
        if resolved in files or (match[3] and path in files):
            continue
        yield path


def _findings(root, rel, files, protected):
    results = Counter()
    suffix = Path(rel).suffix.lower()
    data = (root / rel).read_bytes()
    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        if suffix in _PYTHON | _MARKDOWN | {".json", ".txt", ".toml", ".yaml", ".yml", ".sh"}:
            results[("invalid text encoding", "")] += 1
        source = ""  # 二进制资产仍检查文件名
    if rel == "SKILL.md" and not _description(source):
        results[(_DESC, "")] += 1
    if suffix in _MARKDOWN:
        results.update((_LINK, path) for path in _broken(source, rel, files))

    # 脚本检查注释、标识符和常量。JSON 同时检查键和值，保留重复的键。
    texts = [rel, source]
    if suffix in _PYTHON:
        try:
            texts = [rel, *_python_texts(source)]
        except SyntaxError as error:
            results[(_SYNTAX, (error.msg, error.text))] += 1
        except (ValueError, RecursionError, tokenize.TokenError):
            results[(_SYNTAX, "")] += 1
    elif suffix == ".json":
        try:
            texts = [rel, *_strings(json.loads(source, object_pairs_hook=list))]
        except (ValueError, RecursionError) as error:
            results[("invalid JSON syntax", getattr(error, "msg", ""))] += 1
    text = "\0".join(texts)
    results.update((_JUDGE, _compact(m[0])) for m in _ROUND.finditer(text))
    compact = _compact(text)
    for key in protected:
        count = compact.count(key)
        if count:
            results[(_PRIVATE, key)] = count
    return results


def _paths(manifest):
    return set(manifest) | {p.as_posix() for rel in manifest for p in Path(rel).parents}


def inspect_change(parent: Path, child: Path, plan: dict) -> list[str]:
    """返回增量静态检查结果。命中明细只在内存中用于比较，不写入评测记录。"""
    try:
        parent, child = checked_path(parent), checked_path(child)
        before, after = _manifest(parent), _manifest(child)
        issues = set()
        if skill_name(parent) != skill_name(child):
            issues.add("renamed Skill")
        protected = _protected(plan)
        old_paths, new_paths = _paths(before), _paths(after)
        removed = bool(old_paths - new_paths)
        for rel in after:
            # 删除文件可能破坏未修改文档中的链接。其余未变文件无需读取。
            if before.get(rel) == after[rel] and not (removed and Path(rel).suffix.lower() in _MARKDOWN):
                continue
            findings = _findings(child, rel, new_paths, protected)
            if findings and rel in before:
                findings -= _findings(parent, rel, old_paths, protected)
            issues.update(reason for reason, _ in findings)
        return sorted(issues)
    except (OSError, ValueError, RecursionError):
        return ["invalid Skill package or front matter"]
