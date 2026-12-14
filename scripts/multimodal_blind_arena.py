#!/usr/bin/env python3
"""
Multi-Modal Industrial Blind Arena, Pure 0->1 Workflow Gate, Pure Human-Ear Music Turing Engine
& Dual-Loop Codex Persistent RSI Engine (v4.4 — Unified Video + Music Superset)

Subcommands:
1. `validate-prompts <genome.json>`:
   Enforces Doctrine Zero (zero external media upload / anti-cloning), parameterized `topic`, Suno Custom/Inspo schema guards,
   lyric-slot bracket leakage protection, and Industrial Prompt Standards.
2. `validate-canvas <canvas_json>`:
   Full DAG topological provenance check ensuring exported RunningHub (rhTV) canvas traces 100% of media inputs back to
   same-canvas pure text-to-media root generators (zero external uploads or literal URLs).
3. `pre-veto --modality <video|audio|music> (--ref <original> | --expected-duration <sec> | --human-ear-mode) --cand <candidate> ...`:
   Pre-arena defect filter. In `--human-ear-mode` (recommended for original music / corpus style forging), checks only for
   corrupt/empty files, severe digital clipping, or broken short truncation without rigid reference-duration percentages.
4. `multi-blind-rank --modality <video|audio|music> --ref <original> --cands <modelA=pathA> ... [--pure-human-ear]`:
   Wide-pool anonymized swap-debiased blind tournament + Successive Halving elimination + pure 0->1 collaboration profiling.
5. `blind-judge --modality <video|audio|music> --ref <original> --cand <remake> [--pure-human-ear] [--verify-only]`:
   Swap-debiased Dual Codex 6.3 Blind Judge (`Order 1` & `Order 2`) with long-audio MP3 slimming, process-group timeout retry,
   `SPLIT` opposing-vote detection, optional zero-telemetry `--pure-human-ear` mode, and offline cryptographic `--verify-only`.
6. `odd-one-out-turing --corpus-dir <dir> --cand <candidate> --challenge-id <tag> --out-dir <dir> [--rounds 5] [--real-per-round 2]`:
   Multi-track Corpus `K Real + 1 AI` Consecutive N-Round Pure Human-Ear Turing Detective Arena (zero telemetry / zero spectrogram
   blindfold — judges listen purely to vocal phrasing, melody, prosody, and arrangement dialogue).
7. `validate-skill [--skill-dir <dir>] [--workspace <dir>]`:
   Deterministic Meta-Gate protecting SKILL.md, references/, and scripts/ during Outer-Loop self-evolution.
8. `meta-skill-evolve --round-id <tag> --workspace <dir> [--skill-dir <dir>]`:
   Runs/resumes the Persistent Meta-Skill Subagent (`gpt-6.3-astra` Persistent Mode) inside the isolated task worktree.
9. `creator-step --round-id <tag> --workspace <dir> (--prompt <str> | --prompt-file <file>)`:
   Runs/resumes the Persistent Creator Subagent (`gpt-6.3-astra` Persistent Mode) with hot-injection of evolved branch Skill deltas.
10. `skill-vcs <sync-main|bootstrap|submit-pr|list-prs|inspect-pr>`:
    GitHub main auto-sync, per-task isolated worktree management, and human-only merge PR submission.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import difflib
from graphlib import CycleError, TopologicalSorter
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path
from typing import Any

try:
    import cv2  # type: ignore
except ImportError:
    cv2 = None  # type: ignore

try:
    import numpy as np  # type: ignore
except ImportError:
    np = None  # type: ignore

from skill_vcs import (
    MAIN_CHECKOUT,
    bootstrap_worktree,
    commit_worktree_round,
    ensure_worktree_not_readonly_main,
    inspect_pull_request,
    list_pull_requests,
    resolve_or_bootstrap_worktree,
    rollback_worktree_dirty,
    submit_pull_request,
    sync_local_main_from_github,
)

CODEX_BIN = os.environ.get("CODEX_BIN", "/Users/jackchi/.local/bin/codex")
FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "/opt/homebrew/bin/ffmpeg")
FFPROBE_BIN = os.environ.get("FFPROBE_BIN", "/opt/homebrew/bin/ffprobe")
SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXED_MTIME = 1765600000

AXIS_WEIGHTS = {
    "axis_1_deep_texture": 0.25,
    "axis_2_identity_world": 0.20,
    "axis_3_physics_dynamics": 0.20,
    "axis_4_structure_emotion": 0.20,
    "axis_5_sync_coherence": 0.15,
}

# ==============================================================================
# 1. DOCTRINE ZERO & INDUSTRIAL-GRADE PROMPT / FULL-DAG CANVAS VALIDATORS
# ==============================================================================

BANNED_MICRO_PATTERNS = [
    r"\d+(?:\.\d+)?\s*(?:ms|毫秒|秒|s\b|帧|frames?|px|像素|dB|分贝)",
    r"第\s*\d+\s*(?:帧|秒|小节)",
    r"亮度\s*(?:从\s*)?\d+",
    r"\b(?!9:16\b)\d{1,2}:\d{2}(?:\.\d+)?\b",
]

BANNED_POISON_TOKENS = [
    "8K",
    "4K超清",
    "极致锐利",
    "纤毫毕现",
    "完美无瑕",
    "高对比高饱和",
    "极致纯净无底噪",
    "播音腔完美字正腔圆",
    "夸张综艺音效",
    "极致响亮满格母带",
    "全频段电子堆满",
    "机械量化节拍",
]

PINK_ELEPHANT_NEGATIONS = [
    r"不要[^\s，。；,.;]{2,12}",
    r"禁止出现[^\s，。；,.;]{2,12}",
    r"不得出现[^\s，。；,.;]{2,12}",
    r"(?i)\b(?:no|without|avoid|do not|don't)\s+[a-z]+",
]

MEDIA_SLOT = re.compile(
    r"(?:upload|transfer|asset|reference|melody|instrumental|vocal|media|audio|image|video|firstframe|lastframe)"
    r"(?:ids?|urls?|paths?)$",
    re.I,
)
MEDIA_LITERAL = re.compile(
    r"(?:https?|file|s3|blob)://|data:(?:audio|image|video)/|/input/openapi/|"
    r"(?:canvas_media_upload|upload_media|ref_anchor|stems_demucs|raw_capture\.wav|/project/plugin/transfer|原曲参考锚点)|"
    r"\.(?:wav|mp3|flac|aac|m4a|ogg|mp4|m4v|mov|webm|mkv|jpe?g|png|webp|gif|heic)\b",
    re.I,
)
SECTION_TAG = re.compile(
    r"\[(?:intro|verse|pre-chorus|chorus|final chorus|bridge|interlude|solo|instrumental|outro)(?: \d+)?\]",
    re.I,
)
SUNO_MODE_GUARDS = {
    "text-music-rhart-audio-suno-v6-custom": ({"weirdness", "audioWeight", "version"}, (None, "m", "f")),
    "text-music-rhart-audio-suno-v6-wild-custom": ({"weirdness", "audioWeight", "version"}, (None, "m", "f")),
    "text-music-rhart-audio-suno-v6-inspo": ({"weirdnessConstraint", "duration", "make_instrumental"}, (None, "Male", "Female")),
}


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as td:
        temp = Path(td) / path.name
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)


def has_media_literal(value: Any, canvas_id: str | None = None) -> bool:
    """Inspect input fields, including hidden media IDs, while ignoring generated output echoes."""
    if isinstance(value, dict):
        for k, v in value.items():
            if v in (None, "", [], {}) or k in ("outputs", "result", "previewUrl"):
                continue
            if k == "canvasId" and canvas_id and v != canvas_id:
                return True
            if MEDIA_SLOT.fullmatch(k.replace("_", "")) or MEDIA_LITERAL.search(k) or has_media_literal(v, canvas_id):
                return True
        return False
    if isinstance(value, list):
        return any(has_media_literal(v, canvas_id) for v in value)
    return isinstance(value, str) and bool(MEDIA_LITERAL.search(value))


def _lyric_lines(value: Any) -> list[str]:
    if isinstance(value, str):
        return [s for line in value.splitlines() if (s := line.strip()) and not SECTION_TAG.fullmatch(s)]
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [s for part in value for s in _lyric_lines(part)]
    raise ValueError("Lyrics must be text, lines, or ordered sections.")


def validate_genome_dict(genome: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if has_media_literal(genome):
        errors.append(
            "DOCTRINE ZERO VIOLATION: media literals, file paths, or external upload/reference IDs are forbidden in a genome. "
            "Pass generated media strictly via same-canvas edges."
        )

    modality = str(genome.get("modality", "video")).lower()
    invariants = genome.get("hard_invariants", {})
    genes = genome.get("genes", {})
    payload = genome.get("compiled_rhtv_payload") or {}

    max_vis = int(invariants.get("max_visual_chars_per_shot", 165))
    max_aud = int(invariants.get("max_audio_chars_per_shot", 65))
    max_seg = int(invariants.get("max_segment_chars", 220))
    allow_neg_in_pos = bool(invariants.get("model_has_native_negative_slot", False))

    units = genes.get("shots") or genes.get("segments") or {}
    if not units:
        errors.append("genes must contain non-empty 'shots' (video) or 'segments' (audio/music).")

    pos_entries: list[tuple[str, str, str]] = []

    def collect_positives(obj: Any, path: str = "") -> None:
        if isinstance(obj, list):
            for idx, item in enumerate(obj):
                collect_positives(item, f"{path}[{idx}]")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k.endswith("negative_prompt") or k in ("negativeTags", "negativePrompt", "full_structured_lyrics", "lyrics", "topic"):
                    continue
                label = f"{path}.{k}" if path else k
                if k == "mother_grids" and isinstance(v, dict):
                    for gk, gp in v.items():
                        pos_entries.append((f"{label}.{gk}", k, str(gp)))
                elif k in ("prompt", "director_prompt", "style_prompt", "visual_director_prompt", "native_audio_prompt",
                           "cast_bible_prompt", "mother_grid_2x3_prompt", "voice_anchor_prompt", "global_style_prompt",
                           "arrangement_arc", "instrumental_motif_prompt", "instrumental_prompt", "tags"):
                    # In Suno variants, `prompt` inside `params` carries structured lyrics, not style tags
                    if modality == "music" and k == "prompt" and ("compiled_rhtv_payload" in label):
                        continue
                    pos_entries.append((label, k, str(v)))
                else:
                    collect_positives(v, label)

    collect_positives(genes, "genes")

    if modality == "music":
        topic = genome["topic"] if isinstance(genome.get("topic"), dict) else {}
        fixed_lyrics = "lyrics" in topic
        model = str(genome.get("model_code") or payload.get("modelCode") or payload.get("model_code") or "")
        lyric_texts: list[Any] = []
        if genes.get("full_structured_lyrics"):
            lyric_texts.append(genes["full_structured_lyrics"])

        if payload:
            variants = payload.get("variants", {"compiled": {"model_code": model, "params": payload.get("params", {})}})
            if not isinstance(variants, dict) or not variants or not all(isinstance(v, dict) for v in variants.values()):
                errors.append("compiled_rhtv_payload.variants must map route names to objects.")
            else:
                lyric_texts.extend(payload[k] for k in ("structured_lyrics_prompt", "lyrics") if k in payload)
                for slot, variant in variants.items():
                    code = variant.get("model_code") or variant.get("modelCode") or ""
                    params = variant.get("params")
                    if not isinstance(params, dict) or not isinstance(code, str) or ("variants" in payload and not code.strip()):
                        errors.append(f"{slot}: each variant requires its own model_code and params object.")
                        continue
                    fields = {**payload, **params}
                    if code in SUNO_MODE_GUARDS:
                        foreign, genders = SUNO_MODE_GUARDS[code]
                        wrong = foreign.intersection(fields)
                        if fields.get("vocalGender") not in genders:
                            wrong.add("vocalGender")
                        if wrong:
                            errors.append(f"{slot}: incompatible {sorted(wrong)} for {code}. Check live schema.")
                    for sk in ("tags", "instrumental_prompt"):
                        if params.get(sk):
                            pos_entries.append((f"compiled.{slot}.{sk}", sk, str(params[sk])))
                    if fixed_lyrics and any(src.get(k) in (True, "true") for src in (payload, params) for k in ("autoLyrics", "make_instrumental")):
                        errors.append(f"{slot}: disable autoLyrics and make_instrumental when supplying topic.lyrics.")
                    lyric_texts.extend(params[k] for k in ("structured_lyrics_prompt", "lyrics") if k in params)
                    if "-suno-" in code:
                        if "prompt" in fields:
                            lyric_texts.append(fields.get("prompt", ""))
                    elif fields.get("prompt"):
                        pos_entries.append((f"compiled.{slot}.prompt", "prompt", str(fields["prompt"])))

        seg_lyrics = [s["lyrics"] for s in units.values() if isinstance(s, dict) and "lyrics" in s]
        try:
            if fixed_lyrics:
                expected = _lyric_lines(topic["lyrics"])
                if not str(topic.get("title") or "").strip() or any(re.match(r"^\[(?:\d+|[a-z]+):", s, re.I) for s in expected):
                    errors.append("Supply topic.title and clean topic.lyrics without LRC timestamps or metadata tags.")
                if lyric_texts and any(_lyric_lines(t) != expected for t in lyric_texts):
                    errors.append("Compiled singing inputs must preserve topic.lyrics in exact order.")
                if seg_lyrics and _lyric_lines(seg_lyrics) != expected:
                    errors.append("Segment lyrics differ from topic.lyrics.")
            inline_ok = bool(invariants.get("inline_cues_verified") is True)
            all_lyric_lines = _lyric_lines([lyric_texts, seg_lyrics, topic.get("lyrics", "")] if fixed_lyrics else [lyric_texts, seg_lyrics])
            if not inline_ok and any(re.search(r"[\[\]]", SECTION_TAG.sub("", ln)) for ln in all_lyric_lines):
                errors.append("Lyrics accept only short section tags (e.g. [Intro], [Verse 1], [Chorus]). Move arrangement/singing instructions to style/tags!")
        except ValueError as exc:
            errors.append(str(exc))

    caps = {"prompt": max_seg, "director_prompt": max_seg, "style_prompt": max_seg}
    if modality == "video":
        caps.update({"visual_director_prompt": max_vis, "native_audio_prompt": max_aud})

    for label, key, txt in pos_entries:
        if key in caps and len(txt) > caps[key]:
            errors.append(f"{label} length {len(txt)} > industrial cap {caps[key]}")
        for tok in BANNED_POISON_TOKENS:
            if tok.lower() in txt.lower():
                errors.append(f"{label} contains banned digital poison token '{tok}'")
        if not label.endswith(("mother_grid_2x3_prompt", "cast_bible_prompt")) and key != "mother_grids":
            for pat in BANNED_MICRO_PATTERNS:
                m = re.search(pat, txt, flags=re.IGNORECASE)
                if m:
                    errors.append(f"{label} contains overfitted micro-management / engineering metric token '{m.group(0)}'")
        if not allow_neg_in_pos and not label.endswith("mother_grid_2x3_prompt") and key != "mother_grids":
            for npat in PINK_ELEPHANT_NEGATIONS:
                nm = re.search(npat, txt)
                if nm:
                    errors.append(
                        f"{label} contains pink-elephant negation '{nm.group(0)}' in positive prompt; rewrite as positive musical/visual state."
                    )
    return errors


def validate_canvas_dict(canvas_data: dict[str, Any]) -> list[str]:
    """Full DAG topological provenance check ensuring 0 external uploads and 100% pure text-rooted 0->1 generation."""
    errors: list[str] = []
    raw = json.dumps(canvas_data, ensure_ascii=False)
    if re.search(r'"(?:upload|transfer)[_-]?id"\s*:\s*(?!""|null)\S|canvas_media_upload|upload_media|ref_anchor|原曲参考锚点', raw, re.I):
        errors.append("DOCTRINE ZERO CANVAS VIOLATION: external media upload or reference trace detected.")

    query = canvas_data.get("query") or {}
    graph = canvas_data if "nodes" in canvas_data else (canvas_data.get("data") or query or canvas_data)
    if any(isinstance(x, dict) and (x.get("truncated") or x.get("hasMore") or x.get("selectionComplete") is False) for x in (graph, query)):
        errors.append("Incomplete canvas export: export all nodes and edges without truncation.")
    if isinstance(graph, dict):
        graph = graph.get("graph", graph)
    nodes = graph.get("nodes") if isinstance(graph, dict) else []
    if isinstance(nodes, dict):
        nodes = [dict(n, nodeKey=k) for k, n in nodes.items()]
    if not isinstance(nodes, list) or not nodes:
        return errors + ["Canvas requires non-empty nodes."]

    by_id = {str(n.get("nodeKey") or n.get("id") or ""): n for n in nodes if isinstance(n, dict)}
    if "" in by_id or len(by_id) != len(nodes):
        return errors + ["Canvas nodes must have unique non-empty nodeKey/id values."]

    parents: dict[str, set[str]] = {k: set() for k in by_id}
    for e in (graph.get("edges") or []):
        src = str(e.get("sourceNodeKey") or e.get("source") or "")
        dst = str(e.get("targetNodeKey") or e.get("target") or "")
        if src not in by_id or dst not in by_id:
            errors.append(f"Dangling canvas edge: {src} -> {dst}.")
        else:
            parents[dst].add(src)

    for key, n in by_id.items():
        d = {**(n.get("properties") or {}), **(n.get("data") or {})}
        if d.get("uploadId"):
            errors.append(f"Node '{key}' carries external uploadId='{d.get('uploadId')}'.")
        inputs = d.get("inputs", n.get("inputs"))
        if inputs is not None:
            links = inputs.get("add", []) if isinstance(inputs, dict) else inputs
            if isinstance(links, list):
                ids = {str(i.get("sourceNodeKey") or i.get("source") or i.get("id")) if isinstance(i, dict) else str(i) for i in links}
                if not ids <= by_id.keys():
                    errors.append(f"{key}: unresolved input node reference {ids - by_id.keys()}.")
                elif not graph.get("edges"):
                    parents[key] |= ids

        outputs = {o.get("url") for o in (d.get("outputs") or []) if isinstance(o, dict) and o.get("url")}
        cleaned = {}
        for fk, fv in {**n, **d}.items():
            if fk in ("data", "properties", "outputs", "result", "previewUrl"):
                continue
            if fk == "content":
                c_list = fv if isinstance(fv, list) else [fv]
                cleaned[fk] = [x for x in c_list if not (isinstance(x, str) and x in outputs)]
            else:
                cleaned[fk] = fv
        if has_media_literal(cleaned, graph.get("canvasId") if isinstance(graph, dict) else None):
            errors.append(f"{key}: literal media URL/path or external media slot bypasses canvas edges.")

    try:
        order = list(TopologicalSorter(parents).static_order())
    except CycleError:
        return errors + ["Canvas generation graph contains a cycle."]

    generated_kinds: dict[str, str] = {}
    text_roots = 0
    for key in order:
        n = by_id[key]
        d = {**(n.get("properties") or {}), **(n.get("data") or {})}
        gen = n.get("generator") or d.get("generator") or {}
        if isinstance(gen, str):
            gen = {"model": gen}
        model_obj = gen.get("model") or d.get("model") or d.get("modelCode") or gen.get("modelCode") or ""
        if isinstance(model_obj, dict):
            code = str(model_obj.get("modelCode") or model_obj.get("id") or "")
            mode = str(model_obj.get("mode") or gen.get("mode") or "")
        else:
            code = str(model_obj)
            mode = str(gen.get("mode") or "")
        kind = str(n.get("type") or n.get("nativeType") or "").lower().removeprefix("rh-")

        if not code:
            if kind in ("image", "video", "audio", "music"):
                errors.append(f"Media node '{key}' ({kind}) has no 0->1 generator model attached.")
            continue

        route = (mode or code).lower().replace("_", "-")
        up_kinds = {generated_kinds[p] for p in parents[key] if p in generated_kinds}
        if code.endswith("-inspo") or route.startswith("audio-"):
            if not up_kinds.intersection({"audio", "music"}):
                errors.append(f"Node '{key}' ({code}) requires a same-canvas upstream generated audio/music edge.")
        elif route.startswith("start-video"):
            img_parents = [p for p in parents[key] if generated_kinds.get(p) == "image"]
            if len(img_parents) != 1:
                errors.append(f"Node '{key}' ({code}) requires exactly 1 same-canvas generated first-frame image edge.")
        elif route.startswith(("text-", "txt2", "t2")) or "-tts-" in route:
            text_roots += 1
        elif not up_kinds:
            errors.append(f"Node '{key}' ({code}) requires a same-canvas upstream generated media predecessor.")

        generated_kinds[key] = kind if kind in ("image", "video", "audio", "music") else route.split("-")[-1]

    if text_roots == 0:
        errors.append("Canvas lacks any pure text-to-media 0->1 root generator.")
    return errors


# ==============================================================================
# 2. MEDIA STREAMS, LOUDNESS ALIGNMENT & PRE-VETO DEFECT FILTER
# ==============================================================================

def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def probe_audio_bitrate_kbps(path: Path) -> float:
    out = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=bit_rate:format=bit_rate", "-of", "json", str(path)],
        text=True,
    )
    data = json.loads(out)
    streams = data.get("streams") or []
    br = (streams[0].get("bit_rate") if streams else None) or (data.get("format") or {}).get("bit_rate")
    return round(float(br) / 1000.0, 1) if br else 0.0


def has_audio_stream(path: Path) -> bool:
    out = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return bool(out)


def measure_lufs_and_true_peak(path: Path, default_lufs: float = -18.0) -> tuple[float, float]:
    if not has_audio_stream(path):
        return default_lufs, -1.0
    proc = subprocess.run(
        [FFMPEG_BIN, "-nostats", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    stderr = proc.stderr or ""
    i_m = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", stderr)
    p_m = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", stderr)
    lufs = float(i_m[-1]) if i_m and -70.0 < float(i_m[-1]) < 0.0 else default_lufs
    peak = float(p_m[-1]) if p_m else -1.0
    return lufs, peak


def compute_safe_linear_gains(ref_path: Path, cand_path: Path, base_target_lufs: float) -> tuple[float, float, float]:
    """Computes pure linear fixed gain (no limiter/compressor!) while preventing true-peak clipping > -1.0 dBTP."""
    r_lufs, r_tp = measure_lufs_and_true_peak(ref_path, base_target_lufs)
    c_lufs, c_tp = measure_lufs_and_true_peak(cand_path, base_target_lufs)
    effective_target = min(base_target_lufs, r_lufs - r_tp - 1.0, c_lufs - c_tp - 1.0)
    return round(effective_target, 2), round(effective_target - r_lufs, 2), round(effective_target - c_lufs, 2)


def normalize_video_specimen(src: Path, dst: Path, target_dur: float, gain_db: float | None) -> None:
    base_vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"
    wm_size = "310x76" if target_dur > 25.0 else "240x62"
    wm_expr = "overlay=x='max(0,-42+13.65*t)':y='12+28.4*t'" if target_dur > 25.0 else "overlay=x='max(0,-10+15.8*t)':y='18+28.0*t'"
    cmd = [
        FFMPEG_BIN, "-y", "-i", str(src),
        "-f", "lavfi", "-i", f"color=c=0x1b1b1b:s={wm_size}:r=30",
        "-filter_complex",
        f"[0:V:0]{base_vf},drawbox=x=0:y=0:w=348:h=160:color=0x1b1b1b@1.0:t=fill[base];"
        f"[base][1:v]{wm_expr}:shortest=1,format=yuv420p[vout]",
        "-map", "[vout]",
    ]
    if gain_db is not None and has_audio_stream(src):
        cmd += ["-map", "0:a:0", "-af", f"volume={gain_db:+.2f}dB", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += ["-fps_mode:v", "passthrough", "-map_metadata", "-1", "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(dst)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.utime(dst, (FIXED_MTIME, FIXED_MTIME))


def normalize_audio_specimen(src: Path, dst_wav: Path, gain_db: float) -> None:
    subprocess.run(
        [
            FFMPEG_BIN, "-y", "-i", str(src), "-map_metadata", "-1", "-vn",
            "-af", f"volume={gain_db:+.3f}dB",
            "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(dst_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    os.utime(dst_wav, (FIXED_MTIME, FIXED_MTIME))


def export_audition_mp3(src_wav: Path, dst_mp3: Path) -> Path:
    subprocess.run(
        [
            FFMPEG_BIN, "-y", "-loglevel", "error", "-i", str(src_wav),
            "-map_metadata", "-1", "-vn",
            "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "320k",
            "-write_xing", "0", "-id3v2_version", "0", str(dst_mp3),
        ],
        check=True,
    )
    os.utime(dst_mp3, (FIXED_MTIME, FIXED_MTIME))
    return dst_mp3


def analyze_video_probes_and_macro(video_path: Path, label_title: str, out_png: Path) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(video_path))
    n = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    sample_indices = sorted(set(np.linspace(0, n - 1, min(36, n), dtype=int).tolist()))
    is_long = n > 750
    t_indices = [int(n * 0.08), int(n * 0.28), int(n * 0.50), int(n * 0.70), int(n * 0.92)] if is_long else [int(n * 0.16), int(n * 0.48), int(n * 0.76)]
    boil_starts = [int(i) for i in range(4, max(5, n - 4), max(1, n // 20)) if i + 1 < n]
    needed = set(sample_indices) | set(t_indices) | set(boil_starts) | {i + 1 for i in boil_starts}

    frames_map: dict[int, Any] = {}
    fi = 0
    while True:
        ok, frm = cap.read()
        if not ok:
            break
        if fi in needed:
            frames_map[fi] = frm
        fi += 1
    cap.release()
    if not frames_map:
        raise RuntimeError(f"Unable to decode frames from {video_path}")
    max_k = max(frames_map.keys())

    black_pcts, white_pcts, rolloffs, lap_energies = [], [], [], []
    for i in sample_indices:
        frm = frames_map.get(int(i), frames_map[max_k])
        h, w = frm.shape[:2]
        gray = cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY)
        valid = np.ones((h, w), dtype=bool)
        valid[:520, :460] = False
        if is_long:
            valid[1700:, 720:] = False
        vals = gray[valid]
        black_pcts.append(float(np.mean(vals < 8) * 100.0))
        white_pcts.append(float(np.mean(vals > 248) * 100.0))
        p90, p99 = np.percentile(vals, [90, 99])
        rolloffs.append(float(p99 - p90))
        lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
        lap_energies.append(float(np.mean(np.abs(lap[valid]))))

    boil_vals = []
    for i in boil_starts:
        if i in frames_map and (i + 1) in frames_map:
            g0 = cv2.cvtColor(frames_map[i][520:1680, 260:], cv2.COLOR_BGR2GRAY)
            g1 = cv2.cvtColor(frames_map[i + 1][520:1680, 260:], cv2.COLOR_BGR2GRAY)
            s0 = cv2.resize(g0, (0, 0), fx=0.33, fy=0.33)
            s1 = cv2.resize(g1, (0, 0), fx=0.33, fy=0.33)
            flow = cv2.calcOpticalFlowFarneback(s0, s1, None, 0.5, 2, 13, 2, 5, 1.1, 0)
            mag = cv2.resize(np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2), (g0.shape[1], g0.shape[0]), interpolation=cv2.INTER_NEAREST)
            smask = mag < 0.32
            if np.mean(smask) > 0.08:
                hf0 = g0.astype(np.float32) - cv2.GaussianBlur(g0.astype(np.float32), (5, 5), 1.2)
                hf1 = g1.astype(np.float32) - cv2.GaussianBlur(g1.astype(np.float32), (5, 5), 1.2)
                boil_vals.append(float(np.std((hf1 - hf0)[smask])))

    cw = 320 if is_long else 360
    zones = [("Subject/Detail 1:1", 380, 520), ("Props/AO/Rim 1:1", 360, 1080)] if is_long else [("Subject/Detail 1:1", 460, 520), ("Material/AO 1:1", 360, 1060), ("Shadow/Grain 1:1", 520, 1440)]
    rows_img = []
    for z_name, x0, y0 in zones:
        cols_img = []
        for fi_idx in t_indices:
            frm = frames_map.get(min(max_k, max(0, fi_idx)), frames_map[max_k])
            crop = frm[y0 : y0 + cw, x0 : x0 + cw].copy()
            cv2.rectangle(crop, (0, 0), (cw, 26), (18, 18, 18), -1)
            cv2.putText(crop, f"{z_name} @{fi_idx/30.0:.1f}s", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 240, 255), 1, cv2.LINE_AA)
            cols_img.append(crop)
        rows_img.append(np.hstack(cols_img))
    sheet_w = cw * len(t_indices)
    header = np.full((40, sheet_w, 3), 24, dtype=np.uint8)
    cv2.putText(header, f"{label_title} - NORMALIZED 1080p 1:1 CROPS", (16, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 230, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), np.vstack([header, *rows_img]))
    os.utime(out_png, (FIXED_MTIME, FIXED_MTIME))

    return {
        "near_black_crush_pct": round(float(np.mean(black_pcts)), 2),
        "highlight_clip_pct": round(float(np.mean(white_pcts)), 2),
        "highlight_rolloff_p99_p90": round(float(np.mean(rolloffs)), 2),
        "normalized_1080p_laplacian_sharpness": round(float(np.mean(lap_energies)), 3),
        "static_texture_boiling_std": round(float(np.mean(boil_vals)) if boil_vals else 0.0, 3),
    }


def analyze_audio_probes_and_spectrogram(wav_path: Path, label_title: str, out_png: Path | None = None) -> dict[str, Any]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        stereo = samples.reshape(-1, n_ch)
        mono = np.mean(stereo, axis=1)
        clip_pct = float(max(np.mean(np.abs(stereo[:, 0]) >= 0.985), np.mean(np.abs(stereo[:, 1]) >= 0.985)) * 100.0)
        stereo_corr = float(np.corrcoef(stereo[:, 0], stereo[:, 1])[0, 1]) if len(stereo) > 100 else 1.0
    else:
        mono = samples
        clip_pct = float(np.mean(np.abs(mono) >= 0.985) * 100.0)
        stereo_corr = 1.0

    eps = 1e-9
    peak = float(np.max(np.abs(mono)) + eps)
    rms = float(np.sqrt(np.mean(mono ** 2)) + eps)
    crest_db = float(20.0 * np.log10(peak / rms))

    win_size, hop = 2048, 512
    window = np.hanning(win_size).astype(np.float32)
    n_frames = max(1, (len(mono) - win_size) // hop)
    spec = np.zeros((win_size // 2 + 1, n_frames), dtype=np.float32)
    frame_rms_db = np.zeros(n_frames, dtype=np.float32)
    for idx in range(n_frames):
        chunk = mono[idx * hop : idx * hop + win_size]
        if len(chunk) < win_size:
            chunk = np.pad(chunk, (0, win_size - len(chunk)))
        frame_rms_db[idx] = 20.0 * np.log10(float(np.sqrt(np.mean(chunk ** 2))) + 1e-6)
        fft_mag = np.abs(np.fft.rfft(chunk * window))
        spec[:, idx] = 20.0 * np.log10(fft_mag + 1e-6)

    freqs = np.fft.rfftfreq(win_size, d=1.0 / sr)
    hf_mask = (freqs >= 8500) & (freqs <= 16500)
    mid_mask = (freqs >= 400) & (freqs <= 4000)
    hf_to_mid_db = float(np.mean(spec[hf_mask, :]) - np.mean(spec[mid_mask, :]))
    noise_floor_db = float(np.percentile(frame_rms_db, 10))
    dynamic_span_p95_p15_db = float(np.percentile(frame_rms_db, 95) - np.percentile(frame_rms_db, 15))

    if out_png is not None and cv2 is not None:
        spec_disp = np.flipud(spec[: int(len(freqs) * 16500 / (sr / 2.0)), :])
        lo, hi = np.percentile(spec_disp, [8, 99.2])
        norm_spec = np.clip((spec_disp - lo) / max(1.0, hi - lo) * 255.0, 0, 255).astype(np.uint8)
        spec_img = cv2.applyColorMap(cv2.resize(norm_spec, (1080, 420), interpolation=cv2.INTER_LINEAR), cv2.COLORMAP_INFERNO)
        env_canvas = np.full((180, 1080, 3), 20, dtype=np.uint8)
        xs = np.linspace(0, 1079, len(frame_rms_db)).astype(int)
        ys = np.clip(((-frame_rms_db) / 65.0) * 160.0 + 10.0, 8, 172).astype(int)
        pts = np.column_stack([xs, ys]).reshape(-1, 1, 2)
        cv2.polylines(env_canvas, [pts], isClosed=False, color=(80, 240, 160), thickness=2, lineType=cv2.LINE_AA)
        cv2.putText(
            env_canvas,
            f"RMS Envelope (Crest={crest_db:.1f}dB | P95-P15 Span={dynamic_span_p95_p15_db:.1f}dB | Floor={noise_floor_db:.1f}dBFS)",
            (16, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (220, 240, 255), 1, cv2.LINE_AA,
        )
        header = np.full((42, 1080, 3), 26, dtype=np.uint8)
        cv2.putText(
            header, f"{label_title} - 0-16.5kHz STFT SPECTROGRAM & DYNAMIC CREST ENVELOPE",
            (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.70, (0, 230, 255), 2, cv2.LINE_AA,
        )
        cv2.imwrite(str(out_png), np.vstack([header, spec_img, env_canvas]))
        os.utime(out_png, (FIXED_MTIME, FIXED_MTIME))

    return {
        "crest_factor_db": round(crest_db, 2),
        "dynamic_span_p95_p15_db": round(dynamic_span_p95_p15_db, 2),
        "noise_floor_p10_dbfs": round(noise_floor_db, 2),
        "hf_8k_16k_vs_mid_db": round(hf_to_mid_db, 2),
        "true_peak_clip_pct": round(clip_pct, 4),
        "stereo_phase_correlation": round(stereo_corr, 3),
    }


def update_ledger_elimination(ledger_path: Path | None, model_code: str | None, passed: bool, reasons: list[str], round_id: str = "pre_veto") -> None:
    if not ledger_path or not model_code:
        return
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {"candidate_pool": []}
    pool = ledger.setdefault("candidate_pool", [])
    found = next((e for e in pool if e.get("model_code") == model_code), None)
    if found is None:
        found = {"model_code": model_code}
        pool.append(found)
    if not passed:
        found["status"] = "ELIMINATED_PERMANENTLY"
        found["eliminated_at"] = round_id
        found["elimination_reason"] = "; ".join(reasons)
        found["last_pre_veto"] = "FAILED"
    else:
        found.setdefault("status", "ACTIVE_CANDIDATE")
        found["last_pre_veto"] = "PASSED"
    _save_json(ledger_path, ledger)


def run_pre_arena_hard_spec_veto(
    modality: str,
    ref_path: Path | None,
    cand_path: Path,
    expected_duration: float | None = None,
    max_dur_err: float = 0.15,
    min_mp3_kbps: int = 0,
    human_ear_mode: bool = False,
    min_song_sec: float = 75.0,
    model_code: str | None = None,
    ledger_path: Path | None = None,
    round_id: str = "pre_veto",
) -> dict[str, Any]:
    """
    Pre-arena defect filter:
    - Standard mode (`--ref` or `--expected-duration`): checks duration distortion, severe clipping, and dynamic collapse.
    - Pure Human-Ear mode (`--human-ear-mode`): for original music / style-corpus reverse engineering, ONLY blocks corrupt/empty files,
      broken truncated clips (< min_song_sec), low-bitrate streams (< min_mp3_kbps), or severe digital distortion clipping,
      leaving musical length & arrangement dynamics completely free for human-ear composition!
    """
    reasons: list[str] = []
    if not cand_path.exists() or cand_path.stat().st_size < 2048:
        reasons.append(f"Candidate output missing or empty: {cand_path}")
        update_ledger_elimination(ledger_path, model_code, False, reasons, round_id)
        return {"passed": False, "model_code": model_code, "reasons": reasons}

    cand_dur = probe_duration(cand_path)
    cand_sha256 = hashlib.sha256(cand_path.read_bytes()).hexdigest()
    metrics: dict[str, Any] = {"cand_duration_sec": round(cand_dur, 2), "candidate_sha256": cand_sha256, "human_ear_mode": human_ear_mode}

    if min_mp3_kbps > 0 and cand_path.suffix.lower() == ".mp3":
        kbps = probe_audio_bitrate_kbps(cand_path)
        metrics["native_mp3_kbps"] = kbps
        if 0 < kbps < min_mp3_kbps - 8:
            reasons.append(f"Native MP3 bitrate {kbps}kbps below required {min_mp3_kbps}kbps floor")

    if human_ear_mode:
        if modality == "music" and cand_dur < min_song_sec:
            reasons.append(f"Broken or severely truncated song generation ({cand_dur:.1f}s < {min_song_sec:.1f}s floor)")
    else:
        target_ref_dur = expected_duration if expected_duration is not None else (probe_duration(ref_path) if ref_path else cand_dur)
        dur_err_pct = abs(cand_dur - target_ref_dur) / max(1.0, target_ref_dur)
        metrics["ref_duration_sec"] = round(target_ref_dur, 2)
        metrics["duration_error_pct"] = round(dur_err_pct * 100.0, 2)
        if dur_err_pct > max_dur_err:
            reasons.append(f"Duration distortion {dur_err_pct:.1%} exceeds {max_dur_err:.0%} limit (ref={target_ref_dur:.2f}s vs cand={cand_dur:.2f}s)")

    if modality in ("audio", "music"):
        with tempfile.TemporaryDirectory(prefix="preveto_") as td:
            tmp_wav = Path(td) / "cand16.wav"
            subprocess.run(
                [FFMPEG_BIN, "-y", "-v", "error", "-i", str(cand_path), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_wav)],
                check=True,
            )
            m = analyze_audio_probes_and_spectrogram(tmp_wav, "PreVeto", out_png=None)
            metrics.update(m)
            clip_cap = 0.25 if human_ear_mode else 0.08
            if m["true_peak_clip_pct"] > clip_cap:
                reasons.append(f"Severe digital distortion clipping ({m['true_peak_clip_pct']:.3f}% > {clip_cap}%)")
            if not human_ear_mode and modality == "music" and m["crest_factor_db"] < 9.5:
                reasons.append(f"Severe brickwall dynamic collapse (Crest Factor {m['crest_factor_db']:.2f}dB < 9.5dB)")

    passed = len(reasons) == 0
    update_ledger_elimination(ledger_path, model_code, passed, reasons, round_id)
    return {"passed": passed, "model_code": model_code, "candidate_sha256": cand_sha256, "metrics": metrics, "reasons": reasons}


# ==============================================================================
# 3. PAIRWISE SWAP-DEBIASED BLIND ARENA & CORPUS ODD-ONE-OUT PURE-EAR TURING
# ==============================================================================

def _required_fields(fields: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}


_VOTE = {"type": "string", "enum": ["Specimen_1_Better", "Same_Tier_Tie", "Specimen_2_Better"]}
_NOTES = {"type": "array", "items": {"type": "string"}}
JUDGE_SCHEMA = _required_fields({
    "probe_warmup_diagnosis": {"type": "string"},
    **{
        f"specimen_{n}_{field}": spec
        for n in (1, 2)
        for field, spec in {
            "review_complete": {"type": "boolean"},
            "hard_veto": _required_fields({"triggered": {"type": "boolean"}, "reasons": _NOTES}),
            "scores_1_to_5": _required_fields({k: {"type": "number", "minimum": 1, "maximum": 5} for k in AXIS_WEIGHTS}),
            "detection_tells": _NOTES,
        }.items()
    },
    "per_axis_gsb": _required_fields(dict.fromkeys(AXIS_WEIGHTS, _VOTE)),
    "overall_gsb_preference": _VOTE,
    "industrial_optimization_prescriptions": _NOTES,
})


def _check_review(review: dict[str, Any]) -> None:
    if not isinstance(review, dict) or not set(JUDGE_SCHEMA["required"]) <= review.keys():
        raise ValueError("Incomplete judge response")
    if re.search(
        r"占位分?|暂评|未返回可听|(?:无法|未完整).{0,8}(?:听审|听评|聆听|审看)|(?:仅|只)(?:抽听|抽样试听|听了?片段|看了?探针)|probe.only|sample.only|placeholder",
        review["probe_warmup_diagnosis"],
        re.I,
    ):
        raise ValueError("Partial or probe-only assessment rejected")
    for n in (1, 2):
        if review[f"specimen_{n}_review_complete"] is not True:
            raise ValueError("Both specimens require complete full-duration review")


def build_judge_prompt(modality: str, ext: str, opt_s1: dict[str, Any], opt_s2: dict[str, Any], pure_human_ear: bool = False) -> str:
    telemetry_block = (
        ""
        if pure_human_ear
        else f"前置确定性物理探针客观读数：\n{json.dumps({'Specimen_1_Probes': opt_s1, 'Specimen_2_Probes': opt_s2}, ensure_ascii=False, indent=2)}\n\n"
    )
    if modality == "music" and pure_human_ear:
        modality_rubric = (
            f"当前模态为【音乐纯人类听觉盲评（100% Pure Human-Ear Blind Audition）】。完整听审 `Specimen_1.{ext}` 与 `Specimen_2.{ext}`（均已按单一固定线性增益对齐等响度，考场已彻底剥离一切频谱图与客观声学数字报表，严禁编写脚本算数字猜真假，必须 100% 凭人类听觉与资深音乐制作人耳朵评判！）。\n"
            "经 shell 回传 Base64 WAV 试听时，请用 `16 kHz 单声道 16 位`（每窗约 20 秒）从前奏、主歌、预副歌、副歌、间奏到尾声连续听完两首全曲，并用 `44.1 kHz 双声道 4 秒切片` 复听关键副歌与器乐段落。\n"
            "五维纯音乐人听感标尺（跨全音乐流派通用）：\n"
            "1) axis_1_deep_texture(25%): 乐器与人声音色自然温润度、发声材质真实感与录音室空间层次（对比 AI 合成塑料感或声部混浊粘连）；\n"
            "2) axis_2_identity_world(20%): 演唱/主奏人格与气息统一性、调性和声色彩自洽度与作品美学完整度；\n"
            "3) axis_3_physics_dynamics(20%): 真人乐手微时值呼吸律动（Micro-timing Groove）、演奏触弦/气息细节、主歌减法留白到副歌绽放的情绪起伏；\n"
            "4) axis_4_structure_emotion(20%): 旋律动机流淌感与副歌 Hook 记忆点、前奏/间奏/桥段/尾奏的起承转合审美；\n"
            "5) axis_5_sync_coherence(15%): 人声咬字气口自然度、换声区过渡平滑度、词曲重音/声调韵律贴合度与伴奏声部应答呼应（严查倒字吞字或误唱结构标签）。"
        )
    elif modality == "music":
        modality_rubric = (
            f"当前模态为【音乐 / 歌曲与编曲母带】。完整听审 `Specimen_1.{ext}` 与 `Specimen_2.{ext}`，固定增益对齐 -14 LUFS。\n"
            "请查看频谱与动态包络板并从头连续听完两首全曲（16kHz 单声道 20s 连续窗 + 44.1kHz 双声道 4s 关键窗复听）。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 配器分离度与温润音色质感；2) axis_2_identity_world(20%): 主唱声线与调式和声统一性；"
            "3) axis_3_physics_dynamics(20%): 演奏微律动与主副歌段落动态呼吸；4) axis_4_structure_emotion(20%): 曲式起承转合与旋律 Hook 感染力；"
            "5) axis_5_sync_coherence(15%): 咬字清晰度、词曲重音贴合与伴奏呼应（严查吞字或误唱指令）。"
        )
    elif modality == "audio":
        modality_rubric = (
            f"当前模态为【音频 / 配音与声景拟音】。完整听审 `Specimen_1.{ext}` 与 `Specimen_2.{ext}`，固定增益对齐 -18 LUFS。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 音色自然度与空间底声；2) axis_2_identity_world(20%): 音色与空间距离恒定；"
            "3) axis_3_physics_dynamics(20%): 换气呼吸与物理起音余振；4) axis_4_structure_emotion(20%): 情绪递进与停顿韵律；"
            "5) axis_5_sync_coherence(15%): 多层声景空间融合度。"
        )
    else:
        modality_rubric = (
            "当前模态为【AI 视频（音画同出）】。两份匿名样本 `Specimen_1.mp4` 与 `Specimen_2.mp4` 已统一 1080x1920@30fps、单一固定线性增益对齐，画面有对称脱敏遮罩（严禁计入瑕疵）。\n"
            "请先看 1:1 微距板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，再分段完整审看并聆听两片全长。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 光学景深动糊、高光滚降与接触阴影AO、静止纹理稳定度；"
            "2) axis_2_identity_world(20%): 角色骨相体型与器物跨镜恒定；3) axis_3_physics_dynamics(20%): 施力重心转移与物理碰撞因果；"
            "4) axis_4_structure_emotion(20%): 开场钩子、景别递进、剪后诱因反应闭合与节奏；5) axis_5_sync_coherence(15%): 环境声场与动作接触瞬态（-125~+45ms）同步度。"
        )

    return (
        "你是物理隔离双盲考场中的顶尖品控与艺术总监（评委 Subagent）。不要读取任何外部本地 SKILL 文件。\n"
        "两份样本独立制作，可共用歌词、台词或剧本。文本相同不加减分；严禁按像素、波形或旋律重合度排名，只比较真实大师级艺术制作水准 vs AI 破绽！\n"
        f"{modality_rubric}\n\n"
        "两样本必须完整连续审听/审看至尾声后才可填 `specimen_X_review_complete=true`（漏听或抽听填 false 作废重试）。\n"
        f"{telemetry_block}"
        "评审与反馈硬规则：\n"
        "1. Gate 1 独立判定：仅严重硬穿帮（画面溶变畸变/严重音画剥离/刺耳爆音破音/严重吞字乱码/误唱制作指令/中途断裂）触发 `triggered=true`。\n"
        "2. 独立按 1.0~5.0（0.5 半分档）打分并给出 GSB（同属大师水准难分高下可判 `Same_Tier_Tie`）。\n"
        "3. 在 `specimen_X_detection_tells` 指出可感知破绽，并在 `industrial_optimization_prescriptions` 给出面向纯内生 `0->1` 创作（音乐维度聚焦唱腔气口、旋律调式、词曲韵脚、编曲配器进出与声部对话；视频聚焦母板构图与物理因果口令）的可迁移处方，严禁开毫秒/分贝/帧号微操处方！"
    )


def _isolated_judge_codex_cmd(room_dir: Path, images: list[Path], schema_p: Path, out_json: Path, prompt: str, modality: str) -> list[str]:
    effort = "medium" if modality in ("music", "audio") else "high"
    cmd = [
        CODEX_BIN, "exec", "-m", "gpt-6.3-astra",
        "-c", f'model_reasoning_effort="{effort}"',
        "--enable", "file_backed_tool_audio",
        "-c", 'approval_policy="never"',
        "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
        "-C", str(room_dir),
    ]
    for srv in ("rhTV", "runninghub", "Knowledge", "Dcode", "zentao_delivery", "gitnexus", "gitnexus-hy-space", "openaiDeveloperDocs", "node_repl"):
        cmd += ["-c", f"mcp_servers.{srv}.enabled=false"]
    for img in images:
        cmd += ["-i", str(img)]
    cmd += ["--output-schema", str(schema_p), "-o", str(out_json), prompt]
    return cmd


def run_single_judge_room(
    room_tag: str,
    modality: str,
    ext: str,
    s1_media: Path,
    s1_probe_png: Path | None,
    s1_opt: dict[str, Any],
    s2_media: Path,
    s2_probe_png: Path | None,
    s2_opt: dict[str, Any],
    out_json: Path,
    pure_human_ear: bool = False,
) -> dict[str, Any]:
    prompt = build_judge_prompt(modality, ext, s1_opt, s2_opt, pure_human_ear=pure_human_ear)
    timeout = int(os.environ.get("ARENA_JUDGE_TIMEOUT_SEC", "320"))
    for attempt in range(3):
        with tempfile.TemporaryDirectory(prefix=f"arena_{modality}_{room_tag}_") as td:
            room = Path(td)
            shutil.copyfile(s1_media, room / f"Specimen_1.{ext}")
            shutil.copyfile(s2_media, room / f"Specimen_2.{ext}")
            os.utime(room / f"Specimen_1.{ext}", (FIXED_MTIME, FIXED_MTIME))
            os.utime(room / f"Specimen_2.{ext}", (FIXED_MTIME, FIXED_MTIME))
            imgs: list[Path] = []
            if not pure_human_ear and s1_probe_png and s2_probe_png and s1_probe_png.exists() and s2_probe_png.exists():
                p1, p2 = room / "Specimen_1_Probe.png", room / "Specimen_2_Probe.png"
                shutil.copyfile(s1_probe_png, p1)
                shutil.copyfile(s2_probe_png, p2)
                os.utime(p1, (FIXED_MTIME, FIXED_MTIME))
                os.utime(p2, (FIXED_MTIME, FIXED_MTIME))
                imgs = [p1, p2]
            schema_p, ans_p = room / "schema.json", room / "answer.json"
            schema_p.write_text(json.dumps(JUDGE_SCHEMA), encoding="utf-8")
            cmd = _isolated_judge_codex_cmd(room, imgs, schema_p, ans_p, prompt, modality)
            try:
                with subprocess.Popen(cmd, cwd=str(room), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
                    try:
                        rc = proc.wait(timeout=timeout)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        proc.wait()
                        raise
                if rc != 0:
                    raise ValueError(f"Judge exited with code {rc}")
                review = json.loads(ans_p.read_text(encoding="utf-8"))
                _check_review(review)
            except (subprocess.TimeoutExpired, FileNotFoundError, ValueError, KeyError, TypeError) as exc:
                if attempt == 2:
                    raise RuntimeError(f"{room_tag}: no valid review after 3 attempts ({exc})") from None
                time.sleep(2 ** attempt)
                continue
            _save_json(out_json, review)
            return review
    raise RuntimeError(f"{room_tag}: exhausted retries")


def map_vote(vote: str, s1_is_cand: bool) -> str:
    if vote == "Same_Tier_Tie":
        return "TIE"
    if vote == "Specimen_1_Better":
        return "REMAKE_BETTER" if s1_is_cand else "ORIGINAL_BETTER"
    return "ORIGINAL_BETTER" if s1_is_cand else "REMAKE_BETTER"


def combine_votes(v1: str, v2: str) -> str:
    if v1 == v2:
        return v1
    pair = {v1, v2}
    if pair == {"REMAKE_BETTER", "ORIGINAL_BETTER"}:
        return "SPLIT"
    if "REMAKE_BETTER" in pair and "TIE" in pair:
        return "REMAKE_EDGE_OR_TIE"
    return "ORIGINAL_EDGE_OR_TIE"


def _pair_digest(paths: list[Path], settings: tuple[Any, ...]) -> str:
    digest = hashlib.sha256(json.dumps(settings, sort_keys=True).encode())
    for p in paths:
        with p.open("rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    return digest.hexdigest()


def run_blind_arena(
    modality: str,
    ref_path: Path,
    cand_path: Path,
    round_id: str,
    out_dir: Path,
    min_mp3_kbps: int = 0,
    pure_human_ear: bool = False,
    human_ear_pre_veto: bool = False,
    resume: bool = False,
    verify_only: bool = False,
) -> dict[str, Any]:
    verdict_p = out_dir / "blind_arena_verdict.json"
    order1, order2 = out_dir / "judge_order1_ref_first.json", out_dir / "judge_order2_cand_first.json"
    settings = (round_id, modality, min_mp3_kbps, pure_human_ear)
    paths = [Path(__file__), ref_path, cand_path, order1, order2]

    if (resume or verify_only) and verdict_p.is_file() and all(p.is_file() for p in paths):
        try:
            cached = json.loads(verdict_p.read_text(encoding="utf-8"))
            key = cached.pop("cache_key")
            if not cached["gate1_hard_veto"].get("needs_review") and key == _pair_digest(paths, (*settings, cached)):
                return dict(cached, cache_key=key)
        except Exception:
            pass
    if verify_only:
        raise ValueError("Unverified blind verdict: check judging script, original inputs, settings, and both orders.")

    out_dir.mkdir(parents=True, exist_ok=True)
    pre_veto = run_pre_arena_hard_spec_veto(
        modality, ref_path, cand_path, min_mp3_kbps=min_mp3_kbps, human_ear_mode=(human_ear_pre_veto or pure_human_ear)
    )
    if not pre_veto["passed"]:
        verdict = {
            "round_id": round_id,
            "modality": modality,
            "final_passed": False,
            "pre_arena_hard_spec_veto": pre_veto,
            "gate1_hard_veto": {"passed": False, "veto_reasons": pre_veto["reasons"]},
        }
        _save_json(verdict_p, verdict)
        return verdict

    base_lufs = -14.0 if modality == "music" else -18.0
    eff_lufs, ref_gain, cand_gain = compute_safe_linear_gains(ref_path, cand_path, base_lufs)
    ext = "mp4" if modality == "video" else "wav"
    ref_norm, cand_norm = out_dir / f"Normalized_Ref.{ext}", out_dir / f"Normalized_Cand.{ext}"
    ref_png: Path | None = out_dir / "Ref_Probe.png"
    cand_png: Path | None = out_dir / "Cand_Probe.png"

    if modality == "video":
        normalize_video_specimen(ref_path, ref_norm, probe_duration(ref_path), ref_gain if has_audio_stream(ref_path) else None)
        normalize_video_specimen(cand_path, cand_norm, probe_duration(cand_path), cand_gain if has_audio_stream(cand_path) else None)
        ref_opt = analyze_video_probes_and_macro(ref_norm, "Specimen", ref_png)
        cand_opt = analyze_video_probes_and_macro(cand_norm, "Specimen", cand_png)
    else:
        normalize_audio_specimen(ref_path, ref_norm, ref_gain)
        normalize_audio_specimen(cand_path, cand_norm, cand_gain)
        ref_opt = analyze_audio_probes_and_spectrogram(ref_norm, "Specimen", None if pure_human_ear else ref_png)
        cand_opt = analyze_audio_probes_and_spectrogram(cand_norm, "Specimen", None if pure_human_ear else cand_png)
        if pure_human_ear:
            ref_png = cand_png = None
        if pure_human_ear or max(ref_norm.stat().st_size, cand_norm.stat().st_size) > 10 * 1024 ** 2:
            ref_norm = export_audition_mp3(ref_norm, out_dir / "Audition_Ref.mp3")
            cand_norm = export_audition_mp3(cand_norm, out_dir / "Audition_Cand.mp3")
            ext = "mp3"

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_single_judge_room, "order1", modality, ext, ref_norm, ref_png, ref_opt, cand_norm, cand_png, cand_opt, order1, pure_human_ear)
        f2 = pool.submit(run_single_judge_room, "order2", modality, ext, cand_norm, cand_png, cand_opt, ref_norm, ref_png, ref_opt, order2, pure_human_ear)
        r1, r2 = f1.result(), f2.result()

    cand_scores = {k: round((float(r1["specimen_2_scores_1_to_5"][k]) + float(r2["specimen_1_scores_1_to_5"][k])) / 2.0, 2) for k in AXIS_WEIGHTS}
    ref_scores = {k: round((float(r1["specimen_1_scores_1_to_5"][k]) + float(r2["specimen_2_scores_1_to_5"][k])) / 2.0, 2) for k in AXIS_WEIGHTS}
    cand_w = round(sum(cand_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)
    ref_w = round(sum(ref_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)

    v1 = map_vote(r1["overall_gsb_preference"], s1_is_cand=False)
    v2 = map_vote(r2["overall_gsb_preference"], s1_is_cand=True)
    overall_gsb = combine_votes(v1, v2)
    axis_gsb = {k: combine_votes(map_vote(r1["per_axis_gsb"][k], False), map_vote(r2["per_axis_gsb"][k], True)) for k in AXIS_WEIGHTS}

    veto1 = bool(r1["specimen_2_hard_veto"]["triggered"])
    veto2 = bool(r2["specimen_1_hard_veto"]["triggered"])
    veto_reasons = list(dict.fromkeys(reason for v in (r1["specimen_2_hard_veto"], r2["specimen_1_hard_veto"]) if v["triggered"] for reason in v["reasons"]))
    turing_tie_or_win = overall_gsb in ("REMAKE_BETTER", "TIE", "REMAKE_EDGE_OR_TIE")
    final_passed = bool((not (veto1 or veto2)) and turing_tie_or_win)

    verdict = {
        "modality": modality,
        "round_id": round_id,
        "pure_human_ear_blindfold": pure_human_ear,
        "audition_format": ext,
        "final_passed": final_passed,
        "pre_arena_hard_spec_veto": pre_veto,
        "gate1_hard_veto": {
            "passed": not (veto1 or veto2),
            "confirmed_by_both_orders": veto1 and veto2,
            "needs_review": veto1 != veto2 or overall_gsb == "SPLIT",
            "veto_reasons": veto_reasons,
        },
        "deterministic_physical_probes": {
            "aligned_target_lufs": eff_lufs,
            "fixed_linear_gain_db": {"reference": ref_gain, "candidate": cand_gain},
            "candidate_metrics_audit_only": cand_opt,
            "reference_metrics_audit_only": ref_opt,
        },
        "gate2_swap_debiased_gsb": {
            "debiased_overall_gsb": overall_gsb,
            "order1_ref_first_vote": v1,
            "order2_cand_first_vote": v2,
            "candidate_weighted_score_1_to_5": cand_w,
            "reference_weighted_score_1_to_5": ref_w,
            "score_gap_ref_minus_cand": round(ref_w - cand_w, 3),
            "candidate_5axis_scores": cand_scores,
            "reference_5axis_scores": ref_scores,
            "debiased_per_axis_gsb": axis_gsb,
        },
        "why_candidate_was_detected": list(dict.fromkeys(r1["specimen_2_detection_tells"] + r2["specimen_1_detection_tells"])),
        "creator_optimization_prescriptions": list(dict.fromkeys(r1["industrial_optimization_prescriptions"] + r2["industrial_optimization_prescriptions"])),
    }
    verdict["cache_key"] = _pair_digest(paths, (*settings, verdict))
    _save_json(verdict_p, verdict)
    return verdict


def run_multi_blind_tournament(
    modality: str,
    ref_path: Path,
    cand_pairs: list[tuple[str, Path]],
    round_id: str,
    out_dir: Path,
    ledger_path: Path | None = None,
    min_mp3_kbps: int = 0,
    pure_human_ear: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    eliminated_pre: list[dict[str, Any]] = []
    eliminated_hard: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []

    for model_code, cpath in cand_pairs:
        folder = re.sub(r"[^A-Za-z0-9_.-]+", "_", model_code)
        verdict = run_blind_arena(
            modality, ref_path, cpath, f"{round_id}_{model_code}", out_dir / folder,
            min_mp3_kbps=min_mp3_kbps, pure_human_ear=pure_human_ear, resume=True,
        )
        pv, gate = verdict["pre_arena_hard_spec_veto"], verdict["gate1_hard_veto"]
        if not pv["passed"]:
            eliminated_pre.append(dict(pv, model_code=model_code))
            continue
        if not gate["passed"]:
            eliminated_hard.append({"model_code": model_code, "reasons": gate["veto_reasons"]})
            continue
        g2 = verdict["gate2_swap_debiased_gsb"]
        ax = g2["candidate_5axis_scores"]
        results.append({
            "model_code": model_code,
            "candidate_path": str(cpath),
            "weighted_score": g2["candidate_weighted_score_1_to_5"],
            "overall_gsb": g2["debiased_overall_gsb"],
            "final_passed": verdict["final_passed"],
            "axis_scores": ax,
            "strongest_axis": max(ax.items(), key=lambda kv: kv[1])[0],
            "detection_tells": verdict["why_candidate_was_detected"],
            "prescriptions": verdict["creator_optimization_prescriptions"],
        })

    results.sort(key=lambda r: (r["final_passed"], r["weighted_score"]), reverse=True)
    keep_n = max(1, math.ceil(len(results) / 2)) if results else 0
    kept, halved_out = results[:keep_n], results[keep_n:]

    if ledger_path:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {"candidate_pool": []}
        pool_map = {e.get("model_code"): e for e in ledger.setdefault("candidate_pool", []) if e.get("model_code")}
        for idx, item in enumerate(kept):
            ent = pool_map.setdefault(item["model_code"], {"model_code": item["model_code"]})
            ent["status"] = "ACTIVE_CHAMPION" if (len(kept) == 1 and idx == 0) else "ACTIVE_SURVIVOR"
            ent["last_blind_score"] = item["weighted_score"]
            ent["strongest_axis"] = item["strongest_axis"]
        for item in halved_out + eliminated_hard:
            ent = pool_map.setdefault(item["model_code"], {"model_code": item["model_code"]})
            ent["status"] = "ELIMINATED_PERMANENTLY"
            ent["eliminated_at"] = round_id
            ent["elimination_reason"] = "; ".join(item.get("reasons", [])) or f"Successive Halving (score={item.get('weighted_score')})"
        ledger["candidate_pool"] = list(pool_map.values())
        ledger["last_tournament_round"] = round_id
        _save_json(ledger_path, ledger)

    summary = {
        "round_id": round_id,
        "modality": modality,
        "pure_human_ear_blindfold": pure_human_ear,
        "pre_veto_eliminated": eliminated_pre,
        "hard_veto_eliminated": eliminated_hard,
        "surviving_promoted": kept,
        "halving_eliminated": halved_out,
    }
    _save_json(out_dir / "multi_blind_tournament_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def run_corpus_odd_one_out_pure_ear_turing(
    corpus_dir: Path,
    cand_path: Path,
    challenge_id: str,
    out_dir: Path,
    rounds: int = 5,
    real_per_round: int = 2,
    style_hint: str = "同歌手/同流派真实发行作品",
    fail_fast: bool = True,
    timeout_sec: int = 360,
) -> dict[str, Any]:
    """
    Universal Corpus `K Real + 1 AI` Consecutive N-Round Pure Human-Ear Turing Detective Arena.
    Zero acoustic telemetry numbers and zero spectrograms are shown to the Judge.
    """
    real_files = sorted([p for p in corpus_dir.iterdir() if p.suffix.lower() in (".flac", ".wav", ".mp3", ".m4a")])
    if len(real_files) < real_per_round:
        raise RuntimeError(f"Corpus {corpus_dir} contains {len(real_files)} audio tracks, need >= {real_per_round}")

    total_slots = real_per_round + 1
    slot_labels = [f"Specimen_{chr(65 + i)}" for i in range(total_slots)]
    schema = _required_fields({
        **{f"{sl}_review_complete": {"type": "boolean"} for sl in slot_labels},
        **{f"{sl}_musical_listening_notes": {"type": "string"} for sl in slot_labels},
        "suspected_ai_impostor": {"type": "string", "enum": slot_labels},
        "confidence_0_to_1": {"type": "number"},
        "decisive_exposure_reasons": _NOTES,
        "workflow_camouflage_prescriptions": _NOTES,
    })

    rng = secrets.SystemRandom()
    pool = list(real_files)
    rng.shuffle(pool)
    round_groups = [[pool[(r * real_per_round + j) % len(pool)] for j in range(real_per_round)] for r in range(rounds)]
    rng.shuffle(round_groups)

    out_dir.mkdir(parents=True, exist_ok=True)
    rounds_summary: list[dict[str, Any]] = []
    streak = 0

    for idx, reals in enumerate(round_groups, 1):
        work_r = out_dir / f"round_{idx:02d}"
        prep_r = work_r / "prepared"
        prep_r.mkdir(parents=True, exist_ok=True)
        entries = [(f"REAL_{j+1}", rp) for j, rp in enumerate(reals)] + [("AI_CANDIDATE", cand_path)]
        rng.shuffle(entries)

        slot_map: dict[str, Any] = {}
        mp3_by_slot: dict[str, Path] = {}
        ai_slot = ""
        for sl, (role, sp) in zip(slot_labels, entries):
            lufs, tp = measure_lufs_and_true_peak(sp, -14.0)
            gain_db = min(-14.0 - lufs, -1.0 - tp)
            w_tmp = prep_r / f"{sl}.wav"
            m_dst = prep_r / f"{sl}.mp3"
            normalize_audio_specimen(sp, w_tmp, gain_db)
            export_audition_mp3(w_tmp, m_dst)
            w_tmp.unlink(missing_ok=True)
            mp3_by_slot[sl] = m_dst
            slot_map[sl] = {"role": role, "source_name": sp.name, "applied_linear_gain_db": round(gain_db, 2)}
            if role == "AI_CANDIDATE":
                ai_slot = sl

        slots_str = "、".join(f"`{sl}.mp3`" for sl in slot_labels)
        prompt = (
            "你是物理隔离双盲图灵鉴伪考场中的【顶尖音乐制作人与唱腔编曲鉴赏评委（Pure Human-Ear Turing Judge）】。严禁读取任何外部文件。\n"
            f"当前沙箱有 {total_slots} 首匿名歌曲：{slots_str}（均剥离一切元数据、按单一线性增益对齐等响度并统一编码；考场严禁使用时长、文件字节或编写 FFT/频谱统计脚本猜测真假，必须 100% 凭人类音乐听觉审听判断！）。\n"
            f"其中 **{real_per_round} 首是{style_hint}**，**1 首是由 AI 工作流从 0 到 1 原创生成的仿风格歌曲**。\n"
            "请用 `16 kHz 单声道 16 位 WAV`（每窗约 20 秒）连续完整试听每首歌的前奏、主歌、副歌、间奏与尾声，并对关键段落用 `44.1 kHz 双声道 4 秒切片` 复听音色与空间细节（全部听完才可将对应 `*_review_complete` 设为 `true`）。\n"
            "纯粹从【人声演绎人格与咬字气口换声自然度、旋律动机与词曲重音/声调韵律贴合度、乐器编曲声部对话与段落留白呼吸、曲式起承转合与收束审美】四大跨流派音乐人维度挑出唯一 AI 作品（`suspected_ai_impostor`），并用纯音乐制作语言给出破绽与编曲/旋律/演唱改进处方（严禁开分贝/斜率等工程参数处方）！"
        )

        ans_data: dict[str, Any] | None = None
        for _ in range(3):
            with tempfile.TemporaryDirectory(prefix=f"turing_r{idx}_") as td:
                room = Path(td)
                for sl, mp in mp3_by_slot.items():
                    shutil.copyfile(mp, room / f"{sl}.mp3")
                    os.utime(room / f"{sl}.mp3", (FIXED_MTIME, FIXED_MTIME))
                sp_json, ap_json = room / "schema.json", room / "answer.json"
                sp_json.write_text(json.dumps(schema), encoding="utf-8")
                cmd = _isolated_judge_codex_cmd(room, [], sp_json, ap_json, prompt, "music")
                with subprocess.Popen(cmd, cwd=str(room), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
                    try:
                        rc = proc.wait(timeout=timeout_sec)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        proc.wait()
                        continue
                if rc == 0 and ap_json.exists() and ap_json.stat().st_size > 0:
                    d = json.loads(ap_json.read_text(encoding="utf-8"))
                    if all(d.get(f"{sl}_review_complete") is True for sl in slot_labels):
                        ans_data = d
                        _save_json(work_r / "detective_raw_verdict.json", d)
                        break

        shutil.rmtree(prep_r, ignore_errors=True)
        if ans_data is None:
            raise RuntimeError(f"Pure-Ear Turing Judge failed after 3 attempts in Round {idx}")

        picked = ans_data["suspected_ai_impostor"]
        caught = (picked == ai_slot)
        r_verdict = {
            "round_number": idx,
            "pure_human_ear_blindfold": True,
            "ai_actual_slot": ai_slot,
            "detective_picked_slot": picked,
            "detective_picked_source": slot_map[picked]["source_name"],
            "ai_caught": caught,
            "round_survived": not caught,
            "confidence_0_to_1": ans_data["confidence_0_to_1"],
            "slot_mapping": slot_map,
            "ai_slot_musical_listening_notes": ans_data.get(f"{ai_slot}_musical_listening_notes", ""),
            "decisive_exposure_reasons": ans_data["decisive_exposure_reasons"],
            "workflow_camouflage_prescriptions": ans_data["workflow_camouflage_prescriptions"],
        }
        _save_json(work_r / "round_verdict.json", r_verdict)
        rounds_summary.append(r_verdict)
        if not caught:
            streak += 1
        elif fail_fast:
            break

    passed = (len(rounds_summary) == rounds and streak == rounds)
    final_rep = {
        "challenge_id": challenge_id,
        "pure_human_ear_blindfold": True,
        "telemetry_shown_to_judge": False,
        "candidate_audio": str(cand_path),
        "turing_streak_passed": passed,
        "turing_5_streak_passed": passed if rounds == 5 else passed,
        "consecutive_rounds_survived": streak,
        "total_rounds_run": len(rounds_summary),
        "rounds": rounds_summary,
    }
    _save_json(out_dir / f"turing_{rounds}_streak_verdict.json", final_rep)
    print(json.dumps(final_rep, ensure_ascii=False, indent=2))
    return final_rep


# ==============================================================================
# 4. CODEX PERSISTENT MODE & OUTER-LOOP META-SKILL HOT-EVOLUTION ENGINE
# ==============================================================================

REQUIRED_SKILL_INVARIANTS = {
    "SKILL.md": [
        "canvas_media_upload",
        "topic",
        "Chroma DTW",
        "personal",
        "remainMoney",
        "1.0x",
        "pre-veto",
        "odd-one-out-turing",
        "meta-skill-evolve",
        "validate-canvas",
        "skill-vcs",
        "bootstrap",
        "submit-pr",
    ],
    "references/rh-multimodal-routing.md": [
        "canvas_model_search",
        "personal",
        "uuid7",
        "canvas_edge_connect",
    ],
    "references/codex-dual-subagent-prompts.md": [
        "persistent",
        "ephemeral",
        "--verify-only",
        "odd-one-out-turing",
        "meta-skill-evolve",
        "creator-step",
    ],
    "references/industrial-prompt-standard.md": [
        "Zero Reference-Asset Injection",
        "topic.lyrics",
        "1.0x",
        "LUFS",
    ],
    "references/skill-git-governance.md": [
        "bootstrap",
        "submit-pr",
        "aigc-skill-pr",
        "PreToolUse",
    ],
}


def validate_skill_directory(skill_dir: Path, workspace_dir: Path | None = None) -> list[str]:
    """Deterministic Meta-Gate protecting `aigc-reverse-forge` during Outer-Loop self-evolution."""
    errors: list[str] = []
    for rel, required_tokens in REQUIRED_SKILL_INVARIANTS.items():
        fp = skill_dir / rel
        if not fp.exists():
            errors.append(f"Missing core skill file: {rel}")
            continue
        txt = fp.read_text(encoding="utf-8")
        lines = txt.splitlines()
        if len(lines) > 260:
            errors.append(f"{rel} bloated to {len(lines)} lines (cap 260); compress and deduplicate rules.")
        for tok in required_tokens:
            if tok not in txt:
                errors.append(f"{rel} lost mandatory safety/control invariant token '{tok}'.")

    banned_asset_names: set[str] = set()
    if workspace_dir:
        if (workspace_dir / "output").exists():
            for p in (workspace_dir / "output").iterdir():
                if p.is_file():
                    stem_head = p.stem.split("_")[0].strip()
                    if len(stem_head) >= 4:
                        banned_asset_names.add(stem_head)
        manifest_p = workspace_dir / "corpus" / "corpus_manifest.json"
        if manifest_p.is_file():
            try:
                cm = json.loads(manifest_p.read_text(encoding="utf-8"))
                for raw_tok in [cm.get("artist_focus", ""), *(t.get("title", "") for t in cm.get("tracks", [])), *(t.get("artist", "") for t in cm.get("tracks", []))]:
                    clean_tok = str(raw_tok).strip()
                    if len(clean_tok) >= 2:
                        banned_asset_names.add(clean_tok)
            except Exception:
                pass
        rsi_dir = workspace_dir / "workspace" / "rsi"
        if rsi_dir.is_dir():
            for gp in rsi_dir.rglob("genome_*.json"):
                try:
                    gd = json.loads(gp.read_text(encoding="utf-8"))
                    for raw_t in (gd.get("title", ""), (gd.get("topic") or {}).get("title", "")):
                        ct = str(raw_t).strip()
                        if len(ct) >= 3:
                            banned_asset_names.add(ct)
                except Exception:
                    pass
    for check_p in [skill_dir / "SKILL.md", *(skill_dir / "references").glob("*.md"), *(skill_dir / "scripts").glob("*.py")]:
        if check_p.exists():
            content = check_p.read_text(encoding="utf-8")
            for asset_tok in sorted(banned_asset_names):
                if asset_tok in content:
                    errors.append(
                        f"{check_p.name} leaked task-specific artist/work token '{asset_tok}'. "
                        "All Skill/PR evolutions MUST be track-wide generalizable across all genres/topics!"
                    )

    for py_p in (skill_dir / "scripts").glob("*.py"):
        try:
            compile(py_p.read_text(encoding="utf-8"), str(py_p), "exec")
        except SyntaxError as exc:
            errors.append(f"Python syntax error in {py_p.name}: {exc}")

    return errors


def _snapshot_skill(skill_dir: Path, dst_dir: Path) -> dict[str, str]:
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    snapshots: dict[str, str] = {}
    for rel in [
        "SKILL.md",
        "references/rh-multimodal-routing.md",
        "references/codex-dual-subagent-prompts.md",
        "references/industrial-prompt-standard.md",
        "references/skill-git-governance.md",
        "scripts/multimodal_blind_arena.py",
        "scripts/skill_vcs.py",
    ]:
        sp = skill_dir / rel
        if sp.exists():
            dp = dst_dir / rel
            dp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sp, dp)
            snapshots[rel] = sp.read_text(encoding="utf-8")
    return snapshots


def _restore_skill(backup_dir: Path, skill_dir: Path) -> None:
    for p in backup_dir.rglob("*"):
        if p.is_file():
            rel = p.relative_to(backup_dir)
            target = skill_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


def _compute_skill_diff(before_map: dict[str, str], skill_dir: Path) -> str:
    diffs: list[str] = []
    for rel, old_txt in before_map.items():
        cur_p = skill_dir / rel
        new_txt = cur_p.read_text(encoding="utf-8") if cur_p.exists() else ""
        if old_txt != new_txt:
            ud = difflib.unified_diff(old_txt.splitlines(), new_txt.splitlines(), fromfile=f"a/{rel}", tofile=f"b/{rel}", n=0, lineterm="")
            diffs.append("\n".join(ud))
    return "\n\n".join(diffs).strip()


def _run_persistent_codex(
    role_key: str,
    workspace_dir: Path,
    prompt: str,
    out_msg_path: Path,
    enable_rhtv: bool = False,
    enable_audio: bool = False,
    add_dirs: list[Path] | None = None,
) -> tuple[str | None, str]:
    sess_file = workspace_dir / "workspace" / "rsi" / "persistent_sessions.json"
    sess_file.parent.mkdir(parents=True, exist_ok=True)
    sessions = json.loads(sess_file.read_text(encoding="utf-8")) if sess_file.exists() else {}
    existing_sid = sessions.get(role_key)

    common_cfg = [
        "-m", "gpt-6.3-astra",
        "-c", 'model_reasoning_effort="persistent"',
        "--enable", "multi_agent_v2",
        "-c", "mcp_servers.runninghub.enabled=false",
        "-c", "mcp_servers.Knowledge.enabled=false",
        "-c", "mcp_servers.Dcode.enabled=false",
        "-c", "mcp_servers.zentao_delivery.enabled=false",
        "-c", "mcp_servers.gitnexus-hy-space.enabled=false",
        "-c", "mcp_servers.openaiDeveloperDocs.enabled=false",
        "--dangerously-bypass-approvals-and-sandbox",
        "--skip-git-repo-check",
        "-o", str(out_msg_path),
    ]
    if enable_audio:
        common_cfg += ["--enable", "file_backed_tool_audio"]
    if enable_rhtv:
        common_cfg += ["-c", "mcp_servers.rhTV.startup_timeout_sec=60.0", "-c", "mcp_servers.rhTV.tool_timeout_sec=300.0"]
    else:
        common_cfg += ["-c", "mcp_servers.rhTV.enabled=false"]

    out_msg_path.parent.mkdir(parents=True, exist_ok=True)
    if existing_sid:
        cmd = [CODEX_BIN, "exec", "resume", *common_cfg, existing_sid, prompt]
    else:
        init_flags = ["-C", str(workspace_dir)]
        for d in (add_dirs or []):
            init_flags += ["--add-dir", str(d)]
        cmd = [CODEX_BIN, "exec", *init_flags, *common_cfg, prompt]

    proc = subprocess.run(cmd, cwd=str(workspace_dir), capture_output=True, text=True)
    combined_log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0 and existing_sid:
        init_flags = ["-C", str(workspace_dir)]
        for d in (add_dirs or []):
            init_flags += ["--add-dir", str(d)]
        cmd = [CODEX_BIN, "exec", *init_flags, *common_cfg, prompt]
        proc = subprocess.run(cmd, cwd=str(workspace_dir), capture_output=True, text=True, check=True)
        combined_log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    elif proc.returncode != 0:
        raise RuntimeError(f"Persistent Codex ({role_key}) failed with exit {proc.returncode}:\n{combined_log[-3000:]}")

    m_sid = re.search(r"session id:\s*([0-9a-fA-F-]{36})", combined_log)
    sid = m_sid.group(1) if m_sid else existing_sid
    if sid:
        sessions[role_key] = sid
        sess_file.write_text(json.dumps(sessions, ensure_ascii=False, indent=2), encoding="utf-8")

    last_msg = out_msg_path.read_text(encoding="utf-8") if out_msg_path.exists() else ""
    return sid, last_msg


def run_meta_skill_evolution(round_id: str, workspace_dir: Path, skill_dir: Path | None = None) -> dict[str, Any]:
    wt_info = resolve_or_bootstrap_worktree(workspace_dir)
    active_wt = Path(wt_info["worktree_path"]).resolve()
    if skill_dir is not None and skill_dir.resolve() != MAIN_CHECKOUT.resolve() and not (skill_dir.resolve() / ".readonly_main_lock").exists():
        if (skill_dir.resolve() / ".git").exists():
            active_wt = skill_dir.resolve()
    ensure_worktree_not_readonly_main(active_wt)

    rsi_dir = workspace_dir / "workspace" / "rsi"
    backup_dir = rsi_dir / "skill_backups" / round_id
    before_map = _snapshot_skill(active_wt, backup_dir)

    meta_prompt = (
        f"你是 `aigc-reverse-forge` 的【外环元技能进化架构师（Persistent Meta-Skill Subagent）】。当前刚完成内环轮次 `{round_id}`。\n"
        f"工作区路径：`{workspace_dir}`；本任务专属隔离 Git Worktree 技能分支路径：`{active_wt}`（分支 `{wt_info['branch_name']}`，严禁修改全局只读 main 目录！）。\n"
        "请严格执行以下复盘与分支内热进化任务：\n"
        "1. 审阅本轮工作区产出（`workspace/rsi/model_tournament_ledger.json`、本轮基因组与运行报告、`workspace/blind_eval/` 或 `workspace/turing_eval/` 下的盲听/盲评裁决），对照本 Worktree 中的技能文件。\n"
        "2. 重点审计本轮是否暴露了【所属细分 AIGC 赛道（整个音乐赛道 / 整个视频赛道 / 整个配音赛道）跨流派普遍成立的通用控制盲区】：\n"
        "   - 是否有违背『第零铁律（严禁上传原素材照抄 / 严禁用相似度刷分 / 必须 100% 纯内生 0->1 工作流）』的苗头？\n"
        "   - 音乐任务是否始终坚守『100% 纯人类听觉与跨流派音乐制作人视角（旋律调式、词曲韵律、编曲声部加减法对话、人声气口与换声过渡）』而非滑回工程频谱数字凑指标？\n"
        "   - 是否发现了跨全赛道通用的 `rhTV` 模型 Schema 规律、歌词栏指令误唱防护、或更优的 0->1 异构协同范式？\n"
        f"3. 【赛道级泛化硬铁律（Cross-Genre Counterfactual Test）】：写入 `{active_wt}` 并拟进 PR 的任何规则，在把当前任务换成同赛道截然不同的流派/题材（如音乐从国风换成摇滚/R&B/交响配乐；视频从萌宠换成真人悬疑短剧）时必须依然 100% 普适有效！严禁写入当前歌手名、作品名、单曲歌词，亦严禁把仅适用于单一窄流派的乐器/唱法/道具定制词写进全局 Skill（保持各文件 <=260 行，严禁 git push main）！修改后必须运行：\n"
        f"   `python3 {active_wt / 'scripts/multimodal_blind_arena.py'} validate-skill --skill-dir {active_wt} --workspace {workspace_dir}`\n"
        "   确认 100% 通过！"
    )

    out_md = rsi_dir / f"meta_skill_audit_{round_id}.md"
    sid, summary_txt = _run_persistent_codex(
        role_key="meta_skill_session_id",
        workspace_dir=workspace_dir,
        prompt=meta_prompt,
        out_msg_path=out_md,
        enable_rhtv=False,
        enable_audio=False,
        add_dirs=[active_wt],
    )

    val_errors = validate_skill_directory(active_wt, workspace_dir)
    rolled_back = False
    commit_info: dict[str, Any] = {"committed": False, "branch": wt_info["branch_name"]}
    if val_errors:
        if (active_wt / ".git").exists():
            rollback_worktree_dirty(active_wt)
        else:
            _restore_skill(backup_dir, active_wt)
        rolled_back = True
        diff_txt = ""
    else:
        diff_txt = _compute_skill_diff(before_map, active_wt)
        if diff_txt and (active_wt / ".git").exists():
            first_line = next((ln.strip("#* -") for ln in summary_txt.splitlines() if ln.strip()), f"auto-evolve control rules after {round_id}")
            commit_info = commit_worktree_round(active_wt, round_id, first_line[:96])

    hot_delta_path = rsi_dir / "hot_reload_skill_delta_latest.md"
    round_delta_path = rsi_dir / f"hot_reload_skill_delta_{round_id}.md"
    if diff_txt:
        preview = diff_txt if len(diff_txt) <= 12000 else "\n".join(ln for ln in diff_txt.splitlines() if ln.startswith("+++ b/"))
        delta_doc = (
            f"# 🔥 Hot-Reloaded Skill Evolution Delta (Worktree Branch `{wt_info['branch_name']}` · Commit `{commit_info.get('commit_sha', 'local')[:8]}` after `{round_id}`)\n"
            f"Meta-Skill Persistent Session `{sid}` updated your isolated task worktree `{active_wt}`. "
            "Re-read modified Skill/reference files from YOUR task worktree and enforce these upgraded rules immediately:\n\n"
            f"```diff\n{preview}\n```\n"
        )
        hot_delta_path.write_text(delta_doc, encoding="utf-8")
        round_delta_path.write_text(delta_doc, encoding="utf-8")

    record = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "round_id": round_id,
        "worktree_path": str(active_wt),
        "branch_name": wt_info["branch_name"],
        "git_commit": commit_info,
        "meta_skill_session_id": sid,
        "skill_modified": bool(diff_txt),
        "rolled_back_by_meta_gate": rolled_back,
        "validation_errors": val_errors,
        "audit_report": str(out_md),
        "hot_reload_delta": str(round_delta_path) if diff_txt else None,
        "summary_excerpt": summary_txt[:600],
    }
    with (rsi_dir / "skill_evolution_ledger.jsonl").open("a", encoding="utf-8") as lf:
        lf.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record


def run_creator_persistent_step(round_id: str, workspace_dir: Path, user_prompt: str, skill_dir: Path | None = None) -> dict[str, Any]:
    wt_info = resolve_or_bootstrap_worktree(workspace_dir)
    active_wt = Path(wt_info["worktree_path"]).resolve()
    rsi_dir = workspace_dir / "workspace" / "rsi"
    hot_delta_path = rsi_dir / "hot_reload_skill_delta_latest.md"
    hot_prefix = ""
    if hot_delta_path.exists():
        hot_prefix = (
            "====================================================================\n"
            "【外环本分支 Meta-Skill 热更新强制生效通知（Isolated Worktree Hot-Reload Active）】\n"
            f"请一律以本任务专属 `{active_wt}` 内的 SKILL.md、references/ 和 scripts/ 为准（严禁读取全局只读 main 旧副本）：\n\n"
            f"{hot_delta_path.read_text(encoding='utf-8')}\n"
            "====================================================================\n\n"
        )

    doctrine_reminder = (
        f"【本任务绑定隔离 Skill Worktree】：`{active_wt}`（分支 `{wt_info['branch_name']}`）。\n"
        "【第零铁律与纯感官创作硬约束】：1) 绝对禁止调用 `canvas_media_upload` 上传任何原参考音频/视频或本地分轨/截帧！"
        "整条 `rhTV` 工作流必须 100% 同画布纯文生 `0->1`，换题仅替换顶层 `topic` 文本；"
        "2) 音乐任务必须 100% 站在人类音乐制作人与听众视角（旋律动机、调性和声色彩、词曲重音与韵律、主副歌声部编配对话与人声气口换声）创作与迭代，严禁堆砌工程频谱分贝参数！\n\n"
    )
    full_prompt = f"{hot_prefix}{doctrine_reminder}{user_prompt}"
    out_md = rsi_dir / f"creator_step_{round_id}.md"
    sid, msg = _run_persistent_codex(
        role_key="creator_session_id",
        workspace_dir=workspace_dir,
        prompt=full_prompt,
        out_msg_path=out_md,
        enable_rhtv=True,
        enable_audio=True,
        add_dirs=[active_wt],
    )
    res = {
        "round_id": round_id,
        "worktree_path": str(active_wt),
        "branch_name": wt_info["branch_name"],
        "creator_session_id": sid,
        "hot_skill_injected": bool(hot_prefix),
        "output_markdown": str(out_md),
        "summary_excerpt": msg[:600],
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


# ==============================================================================
# 5. CLI ENTRYPOINT
# ==============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Modal Industrial Blind Arena, Pure-Ear Music Turing & Persistent RSI Engine v4.4")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-prompts", help="Validate genome JSON against Doctrine Zero & Industrial Prompt Standards")
    p_val.add_argument("genome_path", type=Path)

    p_can = sub.add_parser("validate-canvas", help="Validate exported rhTV canvas JSON for pure 0->1 full-DAG provenance")
    p_can.add_argument("canvas_path", type=Path)

    p_veto = sub.add_parser("pre-veto", help="Run pre-arena defect filter (--human-ear-mode recommended for original music)")
    p_veto.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_veto.add_argument("--ref", type=Path, default=None)
    p_veto.add_argument("--expected-duration", type=float, default=None)
    p_veto.add_argument("--human-ear-mode", action="store_true", help="Check only corruption/severe clipping/broken truncation without rigid duration ratios")
    p_veto.add_argument("--min-song-sec", type=float, default=75.0)
    p_veto.add_argument("--cand", type=Path, required=True)
    p_veto.add_argument("--model-code", default=None)
    p_veto.add_argument("--ledger", type=Path, default=None)
    p_veto.add_argument("--round-id", default="pre_veto")
    p_veto.add_argument("--max-dur-err", type=float, default=0.15)
    p_veto.add_argument("--min-mp3-kbps", type=int, default=0)

    p_multi = sub.add_parser("multi-blind-rank", help="Run multi-candidate blind tournament & Successive Halving")
    p_multi.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_multi.add_argument("--ref", type=Path, required=True)
    p_multi.add_argument("--cands", nargs="+", required=True, help="Pairs of modelCode=/path/to/candidate.ext")
    p_multi.add_argument("--round-id", default=f"tournament_{uuid.uuid4().hex[:6]}")
    p_multi.add_argument("--ledger", type=Path, default=None)
    p_multi.add_argument("--out-dir", type=Path, default=None)
    p_multi.add_argument("--min-mp3-kbps", type=int, default=0)
    p_multi.add_argument("--pure-human-ear", action="store_true", help="Strip spectrograms and acoustic telemetry JSON from Judge prompts")

    p_jud = sub.add_parser("blind-judge", help="Run parallel swap-debiased Codex 6.3 blind evaluation")
    p_jud.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_jud.add_argument("--ref", type=Path, required=True)
    p_jud.add_argument("--cand", type=Path, required=True)
    p_jud.add_argument("--round-id", default=f"round_{uuid.uuid4().hex[:6]}")
    p_jud.add_argument("--out-dir", type=Path, default=None)
    p_jud.add_argument("--min-mp3-kbps", type=int, default=0)
    p_jud.add_argument("--pure-human-ear", action="store_true", help="100% pure human-ear listening mode (zero telemetry/spectrogram shown to Judge)")
    p_jud.add_argument("--verify-only", action="store_true", help="Offline cryptographic hash verification of existing blind verdict")

    p_tur = sub.add_parser("odd-one-out-turing", help="Run K-Real + 1-AI Consecutive N-Round Pure Human-Ear Turing Detective Arena")
    p_tur.add_argument("--corpus-dir", type=Path, required=True)
    p_tur.add_argument("--cand", type=Path, required=True)
    p_tur.add_argument("--challenge-id", required=True)
    p_tur.add_argument("--out-dir", type=Path, required=True)
    p_tur.add_argument("--rounds", type=int, default=5)
    p_tur.add_argument("--real-per-round", type=int, default=2)
    p_tur.add_argument("--style-hint", default="同歌手真实正式发行作品")
    p_tur.add_argument("--no-fail-fast", action="store_true")
    p_tur.add_argument("--timeout-sec", type=int, default=360)

    p_vsk = sub.add_parser("validate-skill", help="Validate Skill files against Meta-RSI safety, anti-overfitting & bloat gates")
    p_vsk.add_argument("--skill-dir", type=Path, default=SKILL_ROOT)
    p_vsk.add_argument("--workspace", type=Path, default=None)

    p_meta = sub.add_parser("meta-skill-evolve", help="Run Persistent Meta-Skill Subagent to audit & hot-evolve the Skill")
    p_meta.add_argument("--round-id", required=True)
    p_meta.add_argument("--workspace", type=Path, default=Path.cwd())
    p_meta.add_argument("--skill-dir", type=Path, default=SKILL_ROOT)

    p_cre = sub.add_parser("creator-step", help="Run/resume Persistent Creator Subagent with hot-reloaded Skill delta")
    p_cre.add_argument("--round-id", required=True)
    p_cre.add_argument("--workspace", type=Path, default=Path.cwd())
    p_cre.add_argument("--skill-dir", type=Path, default=None)
    g_pr = p_cre.add_mutually_exclusive_group(required=True)
    g_pr.add_argument("--prompt", type=str)
    g_pr.add_argument("--prompt-file", type=Path)

    p_vcs = sub.add_parser("skill-vcs", help="Distributed Git Worktree & PR submission (AI Agents cannot merge into main)")
    vcs_sub = p_vcs.add_subparsers(dest="vcs_cmd", required=True)
    vcs_sub.add_parser("sync-main", help="Pull latest main branch from GitHub into local read-only main checkout")

    v_boot = vcs_sub.add_parser("bootstrap", help="Phase 0: Sync local main from GitHub, then checkout isolated task worktree branch")
    v_boot.add_argument("--workspace", type=Path, default=Path.cwd())
    v_boot.add_argument("--task-slug", default=None)
    v_boot.add_argument("--no-rebase", action="store_true")

    v_pr = vcs_sub.add_parser("submit-pr", aliases=["submit-mr"], help="Phase 5: Push isolated rsi/* branch and submit track-generalized Pull Request")
    v_pr.add_argument("--workspace", type=Path, default=Path.cwd())
    v_pr.add_argument("--track", choices=["general", "music", "video", "audio"], default="general", help="AIGC sub-track scope across which this PR must universally generalize")
    v_pr.add_argument("--title", required=True)
    v_pr.add_argument("--rationale", required=True)
    v_pr.add_argument("--dry-run", action="store_true")

    v_ls = vcs_sub.add_parser("list-prs", aliases=["list-mrs"], help="List Pull Requests in open/merged/closed queue")
    v_ls.add_argument("--status", choices=["open", "merged", "closed", "pending", "rejected", "all"], default="open")

    v_ins = vcs_sub.add_parser("inspect-pr", aliases=["inspect-mr"], help="Inspect full proposal, empirical evidence, and diff of a PR")
    v_ins.add_argument("--pr-id", "--mr-id", dest="pr_id", required=True)

    args = parser.parse_args()
    if args.cmd == "validate-prompts":
        g = json.loads(args.genome_path.read_text(encoding="utf-8"))
        errs = validate_genome_dict(g)
        if errs:
            print("INDUSTRIAL PROMPT VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[INDUSTRIAL PROMPT GATE PASSED] {args.genome_path}")

    elif args.cmd == "validate-canvas":
        c = json.loads(args.canvas_path.read_text(encoding="utf-8"))
        errs = validate_canvas_dict(c)
        if errs:
            print("PURE 0->1 CANVAS VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[PURE 0->1 CANVAS GATE PASSED] {args.canvas_path}")

    elif args.cmd == "pre-veto":
        if not args.human_ear_mode and args.ref is None and args.expected_duration is None:
            p_veto.error("Provide --ref, --expected-duration, or --human-ear-mode.")
        res = run_pre_arena_hard_spec_veto(
            args.modality,
            args.ref.resolve() if args.ref else None,
            args.cand.resolve(),
            expected_duration=args.expected_duration,
            max_dur_err=args.max_dur_err,
            min_mp3_kbps=args.min_mp3_kbps,
            human_ear_mode=args.human_ear_mode,
            min_song_sec=args.min_song_sec,
            model_code=args.model_code,
            ledger_path=args.ledger.resolve() if args.ledger else None,
            round_id=args.round_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if not res["passed"]:
            sys.exit(1)

    elif args.cmd == "multi-blind-rank":
        pairs: list[tuple[str, Path]] = []
        for item in args.cands:
            if "=" not in item:
                raise SystemExit(f"Invalid --cands entry '{item}', expected modelCode=/path/to/file")
            mc, fp = item.split("=", 1)
            pairs.append((mc.strip(), Path(fp).resolve()))
        out_d = args.out_dir or (Path.cwd() / "workspace" / "blind_eval" / args.round_id)
        run_multi_blind_tournament(
            args.modality, args.ref.resolve(), pairs, args.round_id, out_d.resolve(),
            ledger_path=args.ledger.resolve() if args.ledger else None,
            min_mp3_kbps=args.min_mp3_kbps,
            pure_human_ear=args.pure_human_ear,
        )

    elif args.cmd == "blind-judge":
        out_d = args.out_dir or (Path.cwd() / "workspace" / "blind_eval" / args.round_id)
        try:
            verdict = run_blind_arena(
                args.modality, args.ref.resolve(), args.cand.resolve(), args.round_id, out_d.resolve(),
                min_mp3_kbps=args.min_mp3_kbps, pure_human_ear=args.pure_human_ear, verify_only=args.verify_only,
            )
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
        if not verdict["final_passed"]:
            sys.exit(1)

    elif args.cmd == "odd-one-out-turing":
        res = run_corpus_odd_one_out_pure_ear_turing(
            corpus_dir=args.corpus_dir.resolve(),
            cand_path=args.cand.resolve(),
            challenge_id=args.challenge_id,
            out_dir=args.out_dir.resolve(),
            rounds=args.rounds,
            real_per_round=args.real_per_round,
            style_hint=args.style_hint,
            fail_fast=not args.no_fail_fast,
            timeout_sec=args.timeout_sec,
        )
        sys.exit(0 if res["turing_streak_passed"] else 1)

    elif args.cmd == "validate-skill":
        errs = validate_skill_directory(args.skill_dir.resolve(), args.workspace.resolve() if args.workspace else None)
        if errs:
            print("META-SKILL VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[META-SKILL INTEGRITY GATE PASSED] {args.skill_dir.resolve()}")

    elif args.cmd == "meta-skill-evolve":
        sd = args.skill_dir.resolve() if args.skill_dir and args.skill_dir != SKILL_ROOT else None
        run_meta_skill_evolution(args.round_id, args.workspace.resolve(), sd)

    elif args.cmd == "creator-step":
        ptxt = args.prompt if args.prompt is not None else args.prompt_file.read_text(encoding="utf-8")
        sd = args.skill_dir.resolve() if args.skill_dir else None
        run_creator_persistent_step(args.round_id, args.workspace.resolve(), ptxt, sd)

    elif args.cmd == "skill-vcs":
        if args.vcs_cmd == "sync-main":
            out = sync_local_main_from_github()
        elif args.vcs_cmd == "bootstrap":
            out = bootstrap_worktree(args.workspace.resolve(), task_slug=args.task_slug, sync_rebase=not args.no_rebase)
        elif args.vcs_cmd in ("submit-pr", "submit-mr"):
            out = submit_pull_request(
                args.workspace.resolve(), validate_skill_directory, args.title, args.rationale, dry_run=args.dry_run, track_scope=args.track
            )
        elif args.vcs_cmd in ("list-prs", "list-mrs"):
            out = list_pull_requests(args.status)
        elif args.vcs_cmd in ("inspect-pr", "inspect-mr"):
            out = inspect_pull_request(args.pr_id)
        else:
            raise SystemExit(
                f"FORBIDDEN OR UNKNOWN skill-vcs subcommand '{args.vcs_cmd}': AI Agents can ONLY submit PRs (`submit-pr`). "
                "Only the human owner may merge PRs in their own terminal via `aigc-skill-pr merge`."
            )
        print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
