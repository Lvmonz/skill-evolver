#!/usr/bin/env python3
"""
Multi-Modal Industrial Blind Arena, Pure 0->1 Workflow Gate & Dual-Loop Codex Persistent RSI Engine (v4.0)

Subcommands:
1. `validate-prompts <genome.json>`:
   Enforces Doctrine Zero (zero external reference-asset upload / anti-cloning) + 6 Industrial Prompt Standards.
2. `validate-canvas <canvas_json>`:
   Verifies exported RunningHub (rhTV) canvas is a 100% pure 0->1 self-contained generative DAG (zero external reference uploads).
3. `pre-veto --modality <video|audio|music> --ref <original> --cand <candidate> [--model-code <id>] [--ledger <ledger.json>]`:
   Deterministic pre-arena Hard Spec Veto (eliminates duration-truncated, clipped, or brickwalled models before judging).
4. `multi-blind-rank --modality <video|audio|music> --ref <original> --cands <modelA=pathA> ... --round-id <tag> [--ledger <ledger.json>]`:
   Wide-pool anonymized swap-debiased blind tournament + Successive Halving elimination + pure 0->1 collaboration role profiling.
5. `blind-judge --modality <video|audio|music> --ref <original> --cand <remake> --round-id <tag> [--out-dir <dir>]`:
   Swap-debiased Dual Codex 6.3 Blind Judge (`Order 1` & `Order 2`) evaluating same-genre commercial craft & De-AI authenticity.
6. `validate-skill [--skill-dir <dir>] [--workspace <dir>]`:
   Deterministic Meta-Gate protecting SKILL.md, references/, and scripts/ during Outer-Loop self-evolution.
7. `meta-skill-evolve --round-id <tag> --workspace <dir> [--skill-dir <dir>]`:
   Runs/resumes the Persistent Meta-Skill Subagent (`gpt-6.3-astra` Persistent Mode) to audit & hot-patch the Skill with atomic rollback.
8. `creator-step --round-id <tag> --workspace <dir> (--prompt <str> | --prompt-file <file>)`:
   Runs/resumes the Persistent Creator Subagent (`gpt-6.3-astra` Persistent Mode) with automatic hot-injection of newly evolved Skill deltas.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from graphlib import CycleError, TopologicalSorter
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

AXIS_WEIGHTS = {
    "axis_1_deep_texture": 0.25,
    "axis_2_identity_world": 0.20,
    "axis_3_physics_dynamics": 0.20,
    "axis_4_structure_emotion": 0.20,
    "axis_5_sync_coherence": 0.15,
}

# ==============================================================================
# 1. DOCTRINE ZERO & INDUSTRIAL-GRADE PROMPT / CANVAS VALIDATORS
# ==============================================================================

BANNED_MICRO_PATTERNS = [
    r"\d+(?:\.\d+)?\s*(?:ms|毫秒|秒|s\b|帧|frames?|px|像素|dB|分贝)",
    r"第\s*\d+\s*(?:帧|秒|小节)",
    r"亮度\s*(?:从\s*)?\d+",
    r"\b\d{1,2}:\d{2}(?:\.\d+)?\b",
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
    r"(?:ids?|urls?|paths?)$", re.I)
MEDIA_LITERAL = re.compile(
    r"(?:https?|file|blob)://|data:(?:audio|image|video)/|(?:canvas_media_upload|upload_media|ref_anchor|"
    r"stems_demucs|/project/plugin/transfer|原曲参考锚点)|\.(?:wav|mp3|flac|aac|m4a|mp4|mov|webm|jpe?g|png|webp)\b", re.I)
SECTION_TAG = re.compile(r"\[(?:intro|verse|pre-chorus|chorus|bridge|interlude|outro)(?: \d+)?\]", re.I)
# Only guard known cross-mode mixups. Check the full writable schema live before submission.
SUNO_MODE_GUARDS = {
    "text-music-rhart-audio-suno-v6-custom": ({"weirdness", "audioWeight", "version"}, (None, "m", "f")),
    "text-music-rhart-audio-suno-v6-inspo": ({"weirdnessConstraint", "duration", "make_instrumental"}, (None, "Male", "Female")),
}


def has_media_literal(value: Any, canvas_id: str | None = None) -> bool:
    """Inspect input fields, including hidden media IDs. Ignore generated output metadata."""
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
    """Compare text inputs only. Preserve line order and repeats, ignoring standalone section labels."""
    if isinstance(value, str):
        return [s for line in value.splitlines() if (s := line.strip()) and not SECTION_TAG.fullmatch(s)]
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [s for part in value for s in _lyric_lines(part)]
    raise ValueError("Lyrics must be text, lines or ordered sections.")


def validate_genome_dict(genome: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if has_media_literal(genome):
        errors.append("DOCTRINE ZERO: media literals and external IDs are forbidden in a genome.")

    modality = str(genome.get("modality", "video")).lower()
    invariants = genome.get("hard_invariants", {})
    genes = genome.get("genes", {})

    max_vis = int(invariants.get("max_visual_chars_per_shot", 165))
    max_aud = int(invariants.get("max_audio_chars_per_shot", 65))
    max_seg = int(invariants.get("max_segment_chars", 220))
    payload = genome.get("compiled_rhtv_payload") or {}

    pos_entries: list[tuple[str, str]] = []
    for top_k in ("cast_bible_prompt", "mother_grid_2x3_prompt", "voice_anchor_prompt", "global_style_prompt",
                  "arrangement_arc", "instrumental_motif_prompt"):
        if genes.get(top_k):
            pos_entries.append((top_k, str(genes[top_k])))
    for key in ("tags", "instrumental_prompt"):
        if payload.get(key):
            pos_entries.append((f"compiled.{key}", str(payload[key])))

    units = genes.get("shots") or genes.get("segments") or {}
    if not units:
        errors.append("genes must contain non-empty 'shots' (video) or 'segments' (audio/music).")

    if modality == "music":
        topic = genome["topic"] if isinstance(genome.get("topic"), dict) else {}
        fixed_lyrics = "lyrics" in topic
        model = str(genome.get("model_code") or payload.get("modelCode") or payload.get("model_code") or "")
        variants = payload.get("variants", {"compiled": {"model_code": model, "params": payload.get("params", {})}})
        if not isinstance(variants, dict) or not variants or not all(isinstance(v, dict) for v in variants.values()):
            return errors + ["compiled_rhtv_payload.variants must map route names to objects"]
        # Check shared inputs even when every route overrides them.
        texts = [payload[k] for k in ("structured_lyrics_prompt", "lyrics") if k in payload]
        if "prompt" in payload and ("-suno-" in model or (payload.get("tags") and "lyrics" not in payload)):
            texts.append(payload["prompt"])
        models = set()
        for slot, variant in variants.items():
            code = variant.get("model_code") or variant.get("modelCode") or ""
            params = variant.get("params")
            if not isinstance(params, dict) or not isinstance(code, str) or ("variants" in payload and not code.strip()):
                errors.append(f"{slot}: each variant requires its own model_code and params object")
                continue
            models.add(code)
            fields = {**payload, **params}
            if code in SUNO_MODE_GUARDS:
                foreign, genders = SUNO_MODE_GUARDS[code]
                wrong = foreign.intersection(fields)
                if fields.get("vocalGender") not in genders:
                    wrong.add("vocalGender")
                if wrong:
                    errors.append(f"{slot}: incompatible {sorted(wrong)} for {code}. Check the live schema.")
            for key in ("tags", "instrumental_prompt"):
                if params.get(key):
                    pos_entries.append((f"{slot}.{key}", str(params[key])))
            suno_song = fixed_lyrics and code in SUNO_MODE_GUARDS
            if "title" in topic and (("title" not in fields and suno_song) or
                    any(src.get("title", topic["title"]) != topic["title"] for src in (payload, params))):
                errors.append(f"{slot}: compiled title differs from topic.title")
            if fixed_lyrics and any(src.get(k) in (True, "true") for src in (payload, params)
                                    for k in ("autoLyrics", "make_instrumental")):
                errors.append(f"{slot}: disable autoLyrics and instrumental mode when supplying topic.lyrics")
            texts.extend(params[k] for k in ("structured_lyrics_prompt", "lyrics") if k in params)
            if "-suno-" in code or (fields.get("tags") and "lyrics" not in fields):
                if "prompt" in fields or suno_song:
                    texts.append(fields.get("prompt", ""))
            elif fields.get("prompt"):
                pos_entries.append((f"{slot}.prompt", str(fields["prompt"])))
        dialect = (invariants.get("inline_cues_verified") is True and models == {model}
                   and model.startswith("text-music-rhart-audio-suno-v6-")
                   and re.fullmatch(r"(?:rsi_)?G[1-9]\d*", str(genome.get("round_id"))))
        segments = [s["lyrics"] for s in units.values() if "lyrics" in s]
        try:
            if fixed_lyrics:
                expected = _lyric_lines(topic["lyrics"])
                if not str(topic.get("title") or "").strip() or any(
                        re.match(r"^\[(?:\d+|[a-z]+):", s, re.I) for s in expected):
                    errors.append("Supply topic.title and clean lyrics without timestamp or metadata tags.")
                if not expected or not texts or any(_lyric_lines(t) != expected for t in texts):
                    errors.append("Compiled singing inputs must preserve topic.lyrics in order, including repeated lines.")
                if segments and _lyric_lines(segments) != expected:
                    errors.append("Segment lyrics differ from topic.lyrics.")
            tags = [s.get("tag", "") for s in units.values()]
            if not dialect and any(re.search(r"[\[\]]", SECTION_TAG.sub("", line))
                                   for line in _lyric_lines([texts, segments, tags])):
                errors.append("Lyrics accept only short section tags. Move performance and arrangement cues to style/tags.")
        except ValueError as exc:
            errors.append(str(exc))

    for uk, uv in sorted(units.items()):
        if modality == "video" and "visual_director_prompt" in uv:
            v_txt = str(uv.get("visual_director_prompt", ""))
            a_txt = str(uv.get("native_audio_prompt", ""))
            if len(v_txt) > max_vis:
                errors.append(f"{uk}.visual_director_prompt length {len(v_txt)} > industrial cap {max_vis}")
            if len(a_txt) > max_aud:
                errors.append(f"{uk}.native_audio_prompt length {len(a_txt)} > industrial cap {max_aud}")
            pos_entries.append((f"{uk}.visual", v_txt))
            pos_entries.append((f"{uk}.audio", a_txt))
        else:
            p_txt = str(uv.get("prompt") or uv.get("director_prompt") or uv.get("style_prompt") or "")
            if len(p_txt) > max_seg:
                errors.append(f"{uk} prompt length {len(p_txt)} > industrial cap {max_seg}")
            pos_entries.append((f"{uk}.prompt", p_txt))

    for label, txt in pos_entries:
        for tok in BANNED_POISON_TOKENS:
            if tok.lower() in txt.lower():
                errors.append(f"{label} contains banned digital poison token '{tok}'")
        if label not in ("mother_grid_2x3_prompt", "cast_bible_prompt"):
            for pat in BANNED_MICRO_PATTERNS:
                m = re.search(pat, txt, flags=re.IGNORECASE)
                if m:
                    errors.append(f"{label} contains overfitted micro-management token '{m.group(0)}'")
        if label != "mother_grid_2x3_prompt":
            for npat in PINK_ELEPHANT_NEGATIONS:
                nm = re.search(npat, txt)
                if nm:
                    errors.append(
                        f"{label} contains pink-elephant negation '{nm.group(0)}' in positive prompt; rewrite as positive complementary anchor"
                    )
    return errors


def validate_canvas_dict(canvas_data: dict[str, Any]) -> list[str]:
    """Trace media inputs back to text generators in this graph, including rhTV readbacks."""
    graph = canvas_data if "nodes" in canvas_data else canvas_data.get("data") or {}
    if has_media_literal(canvas_data, graph.get("canvasId")):
        return ["External media, upload trace or cross-canvas reference detected. Use generated edges only."]
    nodes = graph.get("nodes") or []
    if isinstance(nodes, dict):  # Keyed node payloads before submission
        nodes = [dict(n, nodeKey=key) for key, n in nodes.items()]
    by_id = {n.get("nodeKey") or n.get("id"): n for n in nodes}
    if not nodes or not all(by_id) or len(by_id) != len(nodes):
        return ["Canvas requires non-empty nodes with unique IDs."]

    def binding(edge):
        return (edge.get("sourceNodeKey") or edge.get("source"), edge.get("edgeKey"))

    inbound = {key: set() for key in by_id}
    for edge in graph.get("edges") or []:
        dst = edge.get("targetNodeKey") or edge.get("target")
        if binding(edge)[0] not in by_id or dst not in by_id:
            return ["Dangling media edge."]
        inbound[dst].add(binding(edge))
    parents = {key: {src for src, _ in links} for key, links in inbound.items()}
    try:
        order = list(TopologicalSorter(parents).static_order())
    except CycleError:
        return ["Canvas contains a cycle, cannot prove text-only provenance."]

    generated = {}
    for key in order:
        node = by_id[key]
        props = node.get("data") or node.get("properties") or {}
        gen = node.get("generator") or {}
        if isinstance(gen, str):
            gen = {"model": gen}
        model = gen.get("model") or props.get("model") or gen
        code = str(model.get("modelCode") or "") if isinstance(model, dict) else str(model)
        mode = str(model.get("mode") or "") if isinstance(model, dict) else ""
        kind = str(node.get("type") or node.get("nativeType") or "").lower().removeprefix("rh-")
        inputs = props.get("inputs", node.get("inputs"))
        if isinstance(inputs, dict):
            inputs = inputs.get("add", False)
        if inputs is not None and (not isinstance(inputs, list) or
                any(not isinstance(i, dict) or i.get("targetNodeKey", i.get("target", key)) != key for i in inputs)
                or {binding(i) for i in inputs} != inbound[key]):
            return [f"{key}: input bindings disagree with canvas edges."]
        if not code:
            if kind in ("audio", "video", "image", "music"):
                return [f"{key}: media node without generator."]
            continue
        route = (mode or code).lower().replace("_", "-")
        sources = {generated[p] for p in parents[key] if p in generated}
        if code.endswith("-inspo") or route.startswith("audio-"):
            if not sources.intersection({"music", "audio"}):
                return [f"{key}: missing same-canvas generated audio input."]
        elif route.startswith(("text-", "txt2", "t2")) or "-tts-" in route:
            params = gen.get("params", props.get("params", node.get("params", {})))
            if not parents[key] and not any(v and re.search("prompt|text|lyrics|tags", k, re.I) for k, v in params.items()):
                return [f"{key}: missing text seed."]
        elif not sources:
            return [f"{key}: media input requires a same-canvas generated predecessor."]
        generated[key] = kind or route.split("-")[-1]
    return [] if generated else ["Canvas lacks a text-rooted generator."]


# ==============================================================================
# 2. MEDIA NORMALIZATION, HARD SPEC PRE-VETO & DETERMINISTIC PROBES
# ==============================================================================

def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def has_audio_stream(path: Path) -> bool:
    out = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return bool(out)


AUDIO_LAYOUT = "aresample=44100:osf=dbl,aformat=channel_layouts=stereo"


def audio_levels(path: Path) -> dict[str, float]:
    """Measure the same channel layout as the listening copy. No gain or dynamics in this pass."""
    meter = subprocess.run(
        [FFMPEG_BIN, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
         "-af", f"{AUDIO_LAYOUT},ebur128=peak=true:metadata=1:framelog=verbose,"
         "ametadata=mode=print:key=lavfi.r128.I:file=-", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    loudness = re.findall(r"lavfi\.r128\.I=(-?[\d.]+)", meter.stdout)
    peak = re.search(r"True peak:\s*Peak:\s*(-?[\d.]+)", meter.stderr)
    if not loudness or not peak or float(loudness[-1]) <= -70:
        raise ValueError(f"Cannot measure audible program: {path}")
    return {"integrated_lufs": float(loudness[-1]), "true_peak_dbtp": float(peak[1])}


def measure_integrated_lufs(path: Path, default_lufs: float = -18.0) -> float:
    return audio_levels(path)["integrated_lufs"] if has_audio_stream(path) else default_lufs


def normalize_video_specimen(src: Path, dst: Path, target_dur: float, target_lufs: float = -18.0) -> float:
    target_frames = int(round(target_dur * 30))
    orig_lufs = measure_integrated_lufs(src, target_lufs)
    gain_db = max(-20.0, min(20.0, target_lufs - orig_lufs))
    base_vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"

    extra_masks = ""
    wm_size = "240x62"
    wm_expr = "overlay=x='max(0,-10+15.8*t)':y='18+28.0*t'"
    if target_dur > 25.0:
        wm_size = "310x76"
        wm_expr = "overlay=x='max(0,-42+13.65*t)':y='12+28.4*t'"
        extra_masks = (
            ",drawbox=x=75:y=770:w=145:h=430:color=0x1b1b1b@1.0:t=fill:enable='between(t,21.4,23.0)'"
            ",drawbox=x=95:y=620:w=150:h=680:color=0x1b1b1b@1.0:t=fill:enable='between(t,52.6,54.2)'"
        )

    cmd = [
        FFMPEG_BIN, "-y", "-i", str(src),
        "-f", "lavfi", "-t", f"{target_dur:.3f}", "-i", f"color=c=0x1b1b1b:s={wm_size}:r=30",
        "-filter_complex",
        f"[0:v]{base_vf},drawbox=x=0:y=0:w=348:h=160:color=0x1b1b1b@1.0:t=fill{extra_masks}[base];"
        f"[base][1:v]{wm_expr}:shortest=1,format=yuv420p[vout]",
        "-map", "[vout]",
    ]
    if has_audio_stream(src):
        cmd += [
            "-map", "0:a:0",
            "-af", f"{AUDIO_LAYOUT},volume={gain_db:+.2f}dB:precision=double",
            "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
        ]
    else:
        cmd += ["-an"]

    cmd += [
        "-frames:v", str(target_frames), "-t", f"{target_dur:.3f}",
        "-map_metadata", "-1", "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(dst),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.utime(dst, (1765600000, 1765600000))
    return round(gain_db, 2)


def normalize_audio_specimen(src: Path, dst: Path, target_dur: float, target_lufs: float) -> float:
    # Keep target_dur for older callers. Never truncate either independent work to its peer.
    gain_db = round(target_lufs - audio_levels(src)["integrated_lufs"], 3)
    if abs(gain_db) <= 0.05:  # Already at target to the reported tenth of a LU.
        gain_db = 0.0
    subprocess.run(
        [FFMPEG_BIN, "-y", "-v", "error", "-xerror", "-i", str(src), "-map", "0:a:0",
         "-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact",
         "-af", f"{AUDIO_LAYOUT},volume={gain_db:+.3f}dB:precision=double", "-c:a", "pcm_s16le", str(dst)],
        check=True,
    )
    os.utime(dst, (1765600000, 1765600000))
    return gain_db


def audition_copy(wav: Path) -> Path:
    """Transport only. All measurements and spectrograms stay on the full PCM."""
    dst = wav.with_name(wav.stem.replace("Normalized_", "Audition_") + "_320k.mp3")
    subprocess.run(
        [FFMPEG_BIN, "-y", "-v", "error", "-xerror", "-i", str(wav), "-map", "0:a:0",
         "-map_metadata", "-1", "-map_chapters", "-1", "-ar", "44100", "-ac", "2",
         "-c:a", "libmp3lame", "-b:a", "320k", "-write_id3v1", "0", "-id3v2_version", "0", str(dst)],
        check=True,
    )
    os.utime(dst, (1765600000, 1765600000))
    return dst


def analyze_video_probes_and_macro(video_path: Path, label_title: str, out_png: Path) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(video_path))
    n = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    sample_indices = sorted(set(np.linspace(0, n - 1, min(36, n), dtype=int).tolist()))
    is_long = n > 750
    t_indices = (
        [int(n * 0.08), int(n * 0.28), int(n * 0.50), int(n * 0.70), int(n * 0.92)]
        if is_long
        else [int(n * 0.16), int(n * 0.48), int(n * 0.76)]
    )
    boil_starts = [int(i) for i in range(4, max(5, n - 4), max(1, n // 20)) if i + 1 < n]
    needed = set(sample_indices) | set(t_indices) | set(boil_starts) | {i + 1 for i in boil_starts}

    frames_map: dict[int, np.ndarray] = {}
    fi = 0
    while True:
        ok, frm = cap.read()
        if not ok:
            break
        if fi in needed:
            frames_map[fi] = frm
        fi += 1
    cap.release()
    if frames_map:
        max_k = max(frames_map.keys())
    else:
        raise RuntimeError(f"Unable to decode frames from {video_path}")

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
    zones = (
        [("Subject/Fur 1:1", 380, 520), ("Props/AO/Rim 1:1", 360, 1080)]
        if is_long
        else [("Subject/Fur 1:1", 460, 520), ("Material/AO 1:1", 360, 1060), ("Shadow/Grain 1:1", 520, 1440)]
    )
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
    cv2.putText(header, f"{label_title} — 1080p NATIVE 1:1 PIXEL MACRO CROPS", (16, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 230, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), np.vstack([header, *rows_img]))
    os.utime(out_png, (1765600000, 1765600000))

    return {
        "near_black_crush_pct": round(float(np.mean(black_pcts)), 2),
        "highlight_clip_pct": round(float(np.mean(white_pcts)), 2),
        "highlight_rolloff_p99_p90": round(float(np.mean(rolloffs)), 2),
        "native_1080p_laplacian_sharpness": round(float(np.mean(lap_energies)), 3),
        "static_texture_boiling_std": round(float(np.mean(boil_vals)) if boil_vals else 0.0, 3),
    }


def analyze_audio_probes_and_spectrogram(wav_path: Path, label_title: str, out_png: Path) -> dict[str, Any]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype="<i2")
    # Count saturated channel samples before downmix. EBU true peak is a separate dBTP measurement.
    rail_pct = 100.0 * float(np.mean((pcm == -32768) | (pcm == 32767)))
    samples = pcm.astype(np.float32) / 32768.0
    if n_ch > 1:
        stereo = samples.reshape(-1, n_ch)
        mono = np.mean(stereo, axis=1)
        stereo_corr = float(np.corrcoef(stereo[:, 0], stereo[:, 1])[0, 1]) if len(stereo) > 100 else 1.0
    else:
        mono = samples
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
        header, f"{label_title} — 0-16.5kHz STFT SPECTROGRAM & DYNAMIC CREST ENVELOPE",
        (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.70, (0, 230, 255), 2, cv2.LINE_AA,
    )
    cv2.imwrite(str(out_png), np.vstack([header, spec_img, env_canvas]))
    os.utime(out_png, (1765600000, 1765600000))

    return {
        "crest_factor_db": round(crest_db, 2),
        "dynamic_span_p95_p15_db": round(dynamic_span_p95_p15_db, 2),
        "noise_floor_p10_dbfs": round(noise_floor_db, 2),
        "hf_8k_16k_vs_mid_db": round(hf_to_mid_db, 2),
        "pcm_rail_pct": rail_pct,
        **audio_levels(wav_path),
        "stereo_phase_correlation": round(stereo_corr, 3),
    }


def _save_json(path: Path, data: dict[str, Any]) -> None:
    """Interrupted judging must leave the last complete file readable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as td:
        temp = Path(td) / path.name
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)


def _check_registered_inputs(ledger_path: Path | None, round_id: str, pairs: list[tuple[str, Path]],
                             *, ranking: bool = False) -> None:
    if not ledger_path or not ledger_path.is_file():
        return
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    rounds = ledger.get("acceptance_by_round", {})
    active = ledger.get("round_id", round_id)
    if not ranking and round_id == "pre_veto":
        round_id = active
    if round_id != active and rounds.get(active, {}).get("mode") == "same_text":
        raise ValueError(f"Use the registered --round-id {active} for this ledger")
    target = rounds.get(round_id, {})
    pool = {e["model_code"]: e.get(round_id, {}) for e in ledger.get("candidate_pool", []) if e.get("model_code")}
    same_text = ranking and target.get("mode") == "same_text"
    if same_text:
        if not str(target.get("title") or "").strip() or not re.fullmatch(r"[0-9a-f]{64}", str(target.get("clean_body_sha256"))):
            raise ValueError(f"Missing title or invalid clean_body_sha256 for {round_id}")
        eligible = {code for code, run in pool.items() if run.get("participation") == "ENTRANT" and run.get("passed")}
        if missing := eligible - dict(pairs).keys():
            raise ValueError(f"Missing registered entrants for {round_id}: {sorted(missing)}")
    for code, path in pairs:
        run = pool.get(code, {})
        expected = run.get("raw_sha256")
        if same_text:
            contract = run.get("text_contract") or {}
            if not expected or run.get("participation", "ENTRANT") != "ENTRANT" or any(
                    contract.get(k) != target.get(k) for k in ("mode", "title", "clean_body_sha256")):
                raise ValueError(f"{code}: missing primary, non-entrant or mismatched text contract for {round_id}")
        if expected and (not path.is_file() or _file_digest(path).hex() != expected):
            raise ValueError(f"{code}: expected registered native download. For diagnostic copies run pre-veto without --ledger.")


def update_ledger_elimination(ledger_path: Path | None, model_code: str | None, passed: bool, reasons: list[str], round_id: str = "pre_veto") -> None:
    if not ledger_path or not model_code:
        return
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {}
    pool = ledger.setdefault("candidate_pool", [])
    entry = next((e for e in pool if e.get("model_code") == model_code), None)
    if entry is None:
        entry = {"model_code": model_code}
        pool.append(entry)
    entry["last_pre_veto"] = "PASSED" if passed else "FAILED"
    if passed:
        entry.setdefault("status", "ACTIVE_CANDIDATE")
    else:
        entry.update(status="ELIMINATED_PERMANENTLY", eliminated_at=round_id, elimination_reason="; ".join(reasons))
    _save_json(ledger_path, ledger)


def run_pre_arena_hard_spec_veto(
    modality: str, ref_path: Path, cand_path: Path, max_dur_err: float = 0.15,
    model_code: str | None = None, ledger_path: Path | None = None, round_id: str = "pre_veto",
    min_mp3_kbps: int = 0, prepared_dir: Path | None = None,
) -> dict[str, Any]:
    """Check the native stream before any conversion, then measure the fixed-gain PCM."""
    if model_code:
        _check_registered_inputs(ledger_path, round_id, [(model_code, cand_path)])
    reasons: list[str] = []
    metrics: dict[str, Any] = {}

    def finish():
        update_ledger_elimination(ledger_path, model_code, not reasons, reasons, round_id)
        return {"passed": not reasons, "model_code": model_code, "metrics": metrics, "reasons": reasons}

    if min_mp3_kbps < 0 or not 0 <= max_dur_err <= 0.15:
        raise ValueError("Require non-negative bitrate floor and duration tolerance in [0, 0.15]")
    if not cand_path.is_file() or cand_path.stat().st_size < 2048:
        reasons.append(f"Candidate output missing or empty: {cand_path}")
        return finish()
    ref_dur, cand_dur = probe_duration(ref_path), probe_duration(cand_path)
    if not math.isfinite(ref_dur) or ref_dur <= 0 or not math.isfinite(cand_dur):
        raise ValueError("Unmeasurable media duration")
    error = abs(cand_dur - ref_dur) / ref_dur
    metrics.update(ref_duration_sec=round(ref_dur, 2), cand_duration_sec=round(cand_dur, 2),
                   duration_error_pct=round(error * 100, 2))
    if error > max_dur_err and not math.isclose(error, max_dur_err):
        reasons.append(f"Duration distortion {error:.1%} exceeds {max_dur_err:.0%} hard limit")
    if modality == "video":
        return finish()

    streams = json.loads(subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_name,sample_rate,channels,bit_rate", "-of", "json", str(cand_path)]))["streams"]
    if not streams:
        reasons.append("No audio stream")
        return finish()
    stream = metrics["input_stream"] = streams[0]
    if stream["codec_name"] == "mp3" and min_mp3_kbps:
        if not stream.get("bit_rate"):
            raise ValueError("Cannot verify requested MP3 bitrate")
        if int(stream["bit_rate"]) < min_mp3_kbps * 1000:
            reasons.append(f"Native MP3 below requested {min_mp3_kbps} kb/s")
    if reasons:
        return finish()

    with tempfile.TemporaryDirectory(prefix="preveto_") as td:
        folder = prepared_dir or Path(td)
        wav = folder / "Normalized_Cand.wav"
        metrics["gain_db"] = normalize_audio_specimen(cand_path, wav, cand_dur, -14 if modality == "music" else -18)
        metrics.update(analyze_audio_probes_and_spectrogram(wav, "Specimen", folder / "Cand_Probe.png"))
    metrics["true_peak_clip_pct"] = metrics["pcm_rail_pct"]  # Legacy ledger key, never sent to judges.
    if metrics["pcm_rail_pct"] > 0.08:
        reasons.append(f"Severe PCM saturation ({metrics['pcm_rail_pct']:.4f}% > 0.08%)")
    if modality == "music" and metrics["crest_factor_db"] < 9.5:
        reasons.append(f"Dynamic collapse (Crest Factor {metrics['crest_factor_db']:.2f}dB < 9.5dB)")
    return finish()


# ==============================================================================
# 3. SWAP-DEBIASED BLIND ARENA (PAIRWISE TURING & MULTI-CANDIDATE HALVING)
# ==============================================================================

def _required_fields(fields: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}


_VOTE = {"type": "string", "enum": ["Specimen_1_Better", "Same_Tier_Tie", "Specimen_2_Better"]}
_NOTES = {"type": "array", "items": {"type": "string"}}
JUDGE_SCHEMA = _required_fields({
    "probe_warmup_diagnosis": {"type": "string"},
    **{f"specimen_{n}_{field}": spec for n in (1, 2) for field, spec in {
        "review_complete": {"type": "boolean"},
        "hard_veto": _required_fields({"triggered": {"type": "boolean"}, "reasons": _NOTES}),
        "scores_1_to_5": _required_fields({k: {"type": "number", "minimum": 1, "maximum": 5} for k in AXIS_WEIGHTS}),
        "detection_tells": _NOTES,
    }.items()},
    "per_axis_gsb": _required_fields(dict.fromkeys(AXIS_WEIGHTS, _VOTE)),
    "overall_gsb_preference": _VOTE,
    "industrial_optimization_prescriptions": _NOTES,
})


def _check_review(review: dict[str, Any]) -> None:
    if not isinstance(review, dict) or not set(JUDGE_SCHEMA["required"]) <= review.keys():
        raise ValueError("Incomplete judge response")
    if re.search(r"占位分?|暂评|未返回可听|(?:无法|未完整).{0,8}(?:听审|听评|聆听|审看)|"
                 r"(?:仅|只)(?:抽听|抽样试听|听了?片段|看了?探针)|probe.only|sample.only|placeholder",
                 review["probe_warmup_diagnosis"], re.I):
        raise ValueError("Partial or probe-only assessment cannot enter blind ranking")
    for n in (1, 2):
        if review[f"specimen_{n}_review_complete"] is not True:
            raise ValueError("Both specimens require complete sensory review")
        scores = review[f"specimen_{n}_scores_1_to_5"]
        if any(type(scores[k]) not in (float, int) or not 1 <= scores[k] <= 5 for k in AXIS_WEIGHTS):
            raise ValueError("Invalid axis scores")
        veto = review[f"specimen_{n}_hard_veto"]
        if type(veto["triggered"]) is not bool or not isinstance(veto["reasons"], list):
            raise ValueError("Invalid veto")
    if any(v not in _VOTE["enum"] for v in [review["overall_gsb_preference"],
                                               *(review["per_axis_gsb"][k] for k in AXIS_WEIGHTS)]):
        raise ValueError("Invalid vote")


def build_judge_prompt(modality: str, ext: str, opt_s1: dict[str, Any], opt_s2: dict[str, Any]) -> str:
    telemetry = json.dumps({"Specimen_1_Probes": opt_s1, "Specimen_2_Probes": opt_s2}, ensure_ascii=False, indent=2)
    modality_rubric = {
        "video": (
            "当前模态为【AI 视频（音画同出）】。两份匿名样本 `Specimen_1.mp4` 与 `Specimen_2.mp4` 已统一 1080x1920@30fps、单一固定线性增益对齐 -18 LUFS，画面有完全对称的深色盲测脱敏块与轨迹遮罩（严禁计入瑕疵）。\n"
            "请先观察 1080p 1:1 原寸微距板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，再调用 `video_understanding`（开启 `frames` 与 `audio`，若片长超20秒必须分段完整审看全片全部时间窗，严禁只看开头跳过后半段）完整审看并聆听两片。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 光学景深动糊、高光滚降与接触阴影AO、去塑料过锐黑边、静止纹理稳定度、跨镜色温顺滑；"
            "2) axis_2_identity_world(20%): 角色骨相体型与场景道具物理状态跨镜恒定；"
            "3) axis_3_physics_dynamics(20%): 施力重心转移、重力流体碰撞因果与微表情呼吸感（豁免随机粒子轨迹差异）；"
            "4) axis_4_structure_emotion(20%): 前3秒钩子、景别递进、核心事件因果链闭合与留白/爆发节奏比（严禁因动作绝对帧号不同扣分）；"
            "5) axis_5_sync_coherence(15%): 本片内部拟音与自身画面瞬态 +45/-125ms 贴合度与户外空间空气感。"
        ),
        "audio": (
            f"当前模态为【音频 / 配音与声景拟音】。完整听审 Specimen_1.{ext} 与 Specimen_2.{ext}，固定增益对齐 -18 LUFS。\n"
            "请先查看频谱与动态包络板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，并完整聆听两份音频文件。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 频响自然度、无高频金属电音相位伪影、齿音柔和、真实空间空气底声；"
            "2) axis_2_identity_world(20%): 音色统一性与声源距离/空间混响环境恒定性；"
            "3) axis_3_physics_dynamics(20%): 呼吸换气自然度、物理撞击/摩擦起音与余振衰减真实度、动态峰值弹性；"
            "4) axis_4_structure_emotion(20%): 情绪张力递进、重音停顿韵律与叙事感染力；"
            "5) axis_5_sync_coherence(15%): 干声、环境声与动作拟音的多层频段平衡与空间融合度。"
        ),
        "music": (
            f"当前模态为【音乐 / 歌曲与编曲母带】。完整听审 Specimen_1.{ext} 与 Specimen_2.{ext}，固定增益对齐 -14 LUFS。\n"
            "请先查看 0-16.5kHz STFT 频谱与动态包络板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，并完整聆听两首音乐。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 录音室配器频段分离度、无 8kHz+ 金属涂抹电音伪影、温暖模拟饱和滚降与母带通透度（警惕低码率有损发闷伪装模拟温暖）；"
            "2) axis_2_identity_world(20%): 主唱声线统一性、调式和声走向自洽度与混音空间统一性；"
            "3) axis_3_physics_dynamics(20%): 真实乐器微时值律动感(Groove)、原声擦弦/腔体泛音细节、主歌留白到副歌爆发的动态峰值起伏；"
            "4) axis_4_structure_emotion(20%): 曲式递进、旋律感染力与收束。分辨重复段的变化、最后一句落点和器乐尾奏，不能用总时长推断唱段完整。"
            "5) axis_5_sync_coherence(15%): 咬字、词曲重音、伴奏呼应。核听密字句、漏唱跳段和误唱制作指令，逐字未核实须说明。分段区分局部限频与持续劣化。"
        ),
    }[modality]
    if modality in ("music", "audio"):
        modality_rubric += (
            "\n经 shell 回传 Base64 WAV 时，建议用 16 kHz 单声道 16 位、每窗约 20 秒，单次低于 1 MB。"
            "两份各从头连续听完，末窗不足也要听，禁止抽听代替全听。"
            "判断 8 kHz 以上细节或立体声须结合探针，从两份试听文件按 44.1 kHz 双声道复听对应短窗（16 位每窗至多 4 秒）。"
            "高频更强不单独加分。真峰值超零须提示转码风险，不能仅凭读数认定可闻破音。"
        )

    return (
        "你是物理隔离双盲考场中的顶尖品控总监（评委 Subagent）。不要读取任何外部本地 SKILL 文件。\n"
        "两份样本独立制作，可共用歌词、台词或剧本。文本相同不加减分，按各自的咬字、呼吸、表演与编排评价表达质量。"
        "只比较同流派制作水准与可感知瑕疵，禁止按像素、波形或旋律重合度排名。\n"
        f"{modality_rubric}\n\n"
        + ("两份 MP3 仅供试听，探针来自转码前的完整 PCM。不得按试听编码推断音源码率。\n" if ext == "mp3" else "")
        + "两样本各自保留全长。分段连续播放至尾声，仅实际完成审听或审看后才填对应 specimen_X_review_complete=true。"
        "工具失败、仅看探针或漏段必须填 false，该场作废重试。仅报告真实观察，不猜来源。\n"
        f"前置确定性物理探针客观读数：\n{telemetry}\n\n"
        "评审与反馈硬规则：\n"
        "1. Gate 1 独立判定。画面溶变消失、多肢畸变、超185ms严重音画剥离、刺耳破音、严重吞字乱码、反复误唱制作指令或结构中途断裂等硬伤触发 triggered=true，写明实际证据。\n"
        "2. 对每个样本独立按 1.0~5.0（支持 0.5 半分档）打分并给出分轴与总体 GSB（若两者同属商业达标大师水准难分高下，允许判 Same_Tier_Tie）。\n"
        "3. 如果任一样本暴露了 AI 生成感或品质弱项，必须在 `specimen_X_detection_tells` 中明确指出【为什么会被识破的具体破绽证据】，并在 `industrial_optimization_prescriptions` 中给出面向【纯内生 0->1 上游锚点 / 异构模型分工路由 / 极简正向物理与声学口令】的可迁移优化方案（严禁建议上传原片/原曲照抄，严禁开出‘把第282帧移48像素、第1.2秒改音量’这类反工业过拟合微操指令）！"
    )


def _isolated_judge_codex_cmd(room_dir: Path, images: list[Path], schema_p: Path, out_json: Path,
                              prompt: str, modality: str) -> list[str]:
    effort = "medium" if modality in ("music", "audio") else "high"
    cmd = [
        CODEX_BIN, "exec", "-m", "gpt-6.3-astra",
        "-c", f'model_reasoning_effort="{effort}"',
        "--enable", "file_backed_tool_audio",
        "-c", 'approval_policy="never"',
        "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
        "-C", str(room_dir),
    ]
    for server in ("rhTV", "runninghub", "Knowledge", "Dcode", "zentao_delivery", "gitnexus",
                   "gitnexus-hy-space", "openaiDeveloperDocs", "node_repl"):
        cmd += ["-c", f"mcp_servers.{server}.enabled=false"]
    for img in images:
        cmd += ["-i", str(img)]
    cmd += ["--output-schema", str(schema_p), "-o", str(out_json), prompt]
    return cmd


def run_single_judge_room(
    room_tag: str,
    modality: str,
    ext: str,
    s1_media: Path,
    s1_probe_png: Path,
    s1_opt: dict[str, Any],
    s2_media: Path,
    s2_probe_png: Path,
    s2_opt: dict[str, Any],
    out_json: Path,
) -> dict[str, Any]:
    prompt = build_judge_prompt(modality, ext, s1_opt, s2_opt)
    timeout = int(os.environ.get("ARENA_JUDGE_TIMEOUT_SEC", "300"))
    if timeout <= 0:
        raise ValueError("ARENA_JUDGE_TIMEOUT_SEC must be positive")
    for attempt in range(3):
        # A fresh room and a private result file prevent order, model and stale-response leakage.
        with tempfile.TemporaryDirectory(prefix="arena_") as td:
            room = Path(td)
            probes = [room / f"Specimen_{n}_Probe.png" for n in (1, 2)]
            for i, (media, png) in enumerate(((s1_media, s1_probe_png), (s2_media, s2_probe_png))):
                for src, dst in ((media, room / f"Specimen_{i+1}.{ext}"), (png, probes[i])):
                    shutil.copyfile(src, dst)
                    os.utime(dst, (1765600000, 1765600000))
            schema, answer = room / "schema.json", room / "answer.json"
            schema.write_text(json.dumps(JUDGE_SCHEMA), encoding="utf-8")
            cmd = _isolated_judge_codex_cmd(room, probes, schema, answer, prompt, modality)
            try:
                # Tool traces may contain the entire Base64 audition. Read only the private JSON answer.
                with subprocess.Popen(cmd, cwd=room, start_new_session=True,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
                    try:
                        status = proc.wait(timeout=timeout)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        proc.wait()
                        raise
                if status:
                    raise ValueError(f"Judge exited {status}")
                review = json.loads(answer.read_text(encoding="utf-8"))
                _check_review(review)
            except (subprocess.TimeoutExpired, FileNotFoundError, ValueError, KeyError, TypeError) as exc:
                reason = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
                if attempt == 2:
                    raise RuntimeError(f"{room_tag}: no valid review after 3 attempts ({reason})") from None
                print(f"{room_tag}: {reason}, retrying", file=sys.stderr)
                time.sleep(2 ** attempt)
                continue
            _save_json(out_json, review)
            return review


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


def _file_digest(path: Path) -> bytes:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def _pair_digest(paths: list[Path], settings: tuple) -> str:
    digest = hashlib.sha256(json.dumps(settings, sort_keys=True).encode())
    for path in paths:
        digest.update(_file_digest(path))
    return digest.hexdigest()


def run_blind_arena(modality: str, ref_path: Path, cand_path: Path, round_id: str, out_dir: Path,
                    min_mp3_kbps: int = 0, resume: bool = False, verify_only: bool = False) -> dict[str, Any]:
    verdict_p = out_dir / "blind_arena_verdict.json"
    order1, order2 = out_dir / "judge_order1_ref_first.json", out_dir / "judge_order2_cand_first.json"
    settings = (round_id, modality, min_mp3_kbps)
    paths = [Path(__file__), ref_path, cand_path, order1, order2]
    if (resume or verify_only) and verdict_p.is_file() and all(p.is_file() for p in paths):
        try:
            cached = json.loads(verdict_p.read_text(encoding="utf-8"))
            key = cached.pop("cache_key")
            if not cached["gate1_hard_veto"]["needs_review"] and key == _pair_digest(paths, (*settings, cached)):
                return dict(cached, cache_key=key)
        except (KeyError, TypeError, ValueError, AttributeError):
            pass  # Incomplete, outdated or corrupt result. Never trust the folder name alone.
    if verify_only:
        raise ValueError("Unverified blind verdict: check judging script, original inputs, settings and both orders")

    out_dir.mkdir(parents=True, exist_ok=True)
    pre_veto = run_pre_arena_hard_spec_veto(modality, ref_path, cand_path, min_mp3_kbps=min_mp3_kbps,
                                             prepared_dir=out_dir)
    if not pre_veto["passed"]:
        verdict = {"round_id": round_id, "modality": modality, "final_passed": False,
                   "pre_arena_hard_spec_veto": pre_veto, "gate1_hard_veto": {"passed": False}}
        _save_json(verdict_p, verdict)
        return verdict

    ext = "mp4" if modality == "video" else "wav"
    ref_norm, cand_norm = (out_dir / f"Normalized_{name}.{ext}" for name in ("Ref", "Cand"))
    ref_png, cand_png = (out_dir / f"{name}_Probe.png" for name in ("Ref", "Cand"))
    if modality == "video":
        ref_gain = normalize_video_specimen(ref_path, ref_norm, probe_duration(ref_path))
        cand_gain = normalize_video_specimen(cand_path, cand_norm, probe_duration(cand_path))
        ref_opt = analyze_video_probes_and_macro(ref_norm, "Specimen", ref_png)
        cand_opt = analyze_video_probes_and_macro(cand_norm, "Specimen", cand_png)
    else:
        ref_gain = normalize_audio_specimen(ref_path, ref_norm, probe_duration(ref_path), -14 if modality == "music" else -18)
        ref_opt = analyze_audio_probes_and_spectrogram(ref_norm, "Specimen", ref_png)
        cand_gain = pre_veto["metrics"]["gain_db"]
        cand_opt = {k: pre_veto["metrics"][k] for k in ref_opt}  # No model/codec identity in the room.
        if max(ref_norm.stat().st_size, cand_norm.stat().st_size) > 10 * 1024**2:
            ref_norm, cand_norm = audition_copy(ref_norm), audition_copy(cand_norm)
            ext = "mp3"

    ref = (ref_norm, ref_png, ref_opt)
    cand = (cand_norm, cand_png, cand_opt)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_single_judge_room, "order1", modality, ext, *ref, *cand, order1)
        f2 = pool.submit(run_single_judge_room, "order2", modality, ext, *cand, *ref, order2)
        r1, r2 = f1.result(), f2.result()

    cand_scores = {
        k: round((float(r1["specimen_2_scores_1_to_5"][k]) + float(r2["specimen_1_scores_1_to_5"][k])) / 2.0, 2)
        for k in AXIS_WEIGHTS
    }
    ref_scores = {
        k: round((float(r1["specimen_1_scores_1_to_5"][k]) + float(r2["specimen_2_scores_1_to_5"][k])) / 2.0, 2)
        for k in AXIS_WEIGHTS
    }
    cand_w = round(sum(cand_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)
    ref_w = round(sum(ref_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)

    v1 = map_vote(r1["overall_gsb_preference"], s1_is_cand=False)
    v2 = map_vote(r2["overall_gsb_preference"], s1_is_cand=True)
    overall_gsb = combine_votes(v1, v2)
    axis_gsb = {
        k: combine_votes(map_vote(r1["per_axis_gsb"][k], False), map_vote(r2["per_axis_gsb"][k], True))
        for k in AXIS_WEIGHTS
    }

    veto1 = bool(r1["specimen_2_hard_veto"]["triggered"])
    veto2 = bool(r2["specimen_1_hard_veto"]["triggered"])
    veto_reasons = list(dict.fromkeys(reason for v in (r1["specimen_2_hard_veto"], r2["specimen_1_hard_veto"])
                                     if v["triggered"] for reason in v["reasons"]))

    turing_tie_or_win = overall_gsb in ("REMAKE_BETTER", "TIE", "REMAKE_EDGE_OR_TIE")
    final_passed = not (veto1 or veto2) and turing_tie_or_win

    verdict = {
        "modality": modality,
        "round_id": round_id,
        "final_passed": final_passed,
        "audition_format": ext,
        "pre_arena_hard_spec_veto": pre_veto,
        "gate1_hard_veto": {
            "passed": not (veto1 or veto2),
            "confirmed_by_both_orders": veto1 and veto2,
            "needs_review": veto1 != veto2,
            "veto_reasons": veto_reasons,
        },
        "deterministic_physical_probes": {
            "fixed_linear_gain_db": {"reference": ref_gain, "candidate": cand_gain},
            "candidate_metrics": cand_opt,
            "reference_metrics": ref_opt,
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
        "creator_optimization_prescriptions": list(
            dict.fromkeys(r1["industrial_optimization_prescriptions"] + r2["industrial_optimization_prescriptions"])
        ),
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
) -> dict[str, Any]:
    """Evaluates all surviving candidate models against the reference quality benchmark and halves the pool."""
    out_dir.mkdir(parents=True, exist_ok=True)
    eliminated_pre: list[dict[str, Any]] = []
    eliminated_hard: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    folders = [re.sub(r"[^A-Za-z0-9_.-]+", "_", mc) for mc, _ in cand_pairs]
    if len(set(folders)) != len(folders) or any(s in ("", ".", "..") for s in folders):
        raise ValueError("Candidate IDs must resolve to distinct subdirectories")
    _check_registered_inputs(ledger_path, round_id, cand_pairs, ranking=True)
    # One pair at a time. Do not halve or mutate the ledger until both rooms of every pair are valid.
    for (model_code, cpath), folder in zip(cand_pairs, folders):
        verdict = run_blind_arena(modality, ref_path, cpath, f"{round_id}_{model_code}", out_dir / folder,
                                  min_mp3_kbps=min_mp3_kbps, resume=True)
        pv, gate = verdict["pre_arena_hard_spec_veto"], verdict["gate1_hard_veto"]
        if not pv["passed"]:
            eliminated_pre.append(dict(pv, model_code=model_code))
            continue
        if gate["needs_review"]:
            raise RuntimeError(f"{model_code}: conflicting hard veto, recheck before ranking")
        if not gate["passed"]:
            eliminated_hard.append({"model_code": model_code, "reasons": gate["veto_reasons"]})
            continue
        g2 = verdict["gate2_swap_debiased_gsb"]
        ax = g2["candidate_5axis_scores"]
        best_axis = max(ax.items(), key=lambda kv: kv[1])[0]
        results.append({
            "model_code": model_code,
            "candidate_path": str(cpath),
            "audition_format": verdict["audition_format"],
            "weighted_score": g2["candidate_weighted_score_1_to_5"],
            "overall_gsb": g2["debiased_overall_gsb"],
            "final_passed": verdict["final_passed"],
            "axis_scores": ax,
            "strongest_axis": best_axis,
            "detection_tells": verdict["why_candidate_was_detected"],
            "prescriptions": verdict["creator_optimization_prescriptions"],
        })

    results.sort(key=lambda r: (r["final_passed"], r["weighted_score"]), reverse=True)
    keep_n = max(1, math.ceil(len(results) / 2)) if results else 0
    kept = results[:keep_n]
    halved_out = results[keep_n:]

    if ledger_path:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {"candidate_pool": []}
        pool_map = {e.get("model_code"): e for e in ledger.setdefault("candidate_pool", []) if e.get("model_code")}
        acceptance = ledger.setdefault("acceptance_by_round", {}).setdefault(round_id, {})
        ranking = []
        for rank, item in enumerate([*results, *eliminated_pre, *eliminated_hard], 1):
            mc = item["model_code"]
            ent = pool_map.setdefault(mc, {"model_code": mc})
            skipped = item in eliminated_pre
            ent["last_pre_veto"] = "FAILED" if skipped else "PASSED"
            run = ent.setdefault(round_id, {})
            run.update(passed=not skipped, blind_status="SKIPPED_PRE_VETO" if skipped else "COMPLETED")
            raw = run.get("raw_sha256")
            result = dict(rank=rank if rank <= len(results) else None, model_code=mc,
                          score=item.get("weighted_score"), gsb=item.get("overall_gsb"),
                          pool_pair_passed=item.get("final_passed"), raw_sha256=raw)
            ent["last_pool_result"] = dict(result, round_id=round_id)
            if result["rank"] is not None:
                ranking.append(result)
            # Only an independent decision for this exact primary can set the release result.
            final = acceptance.get("final_verdict") or {}
            ent["final_passed"] = (final.get("final_passed") if raw and isinstance(final, dict)
                                   and final.get("raw_sha256") == raw else None)
            ent["last_blind_score"] = item.get("weighted_score")
            ent["last_overall_gsb"] = item.get("overall_gsb")
            ent["strongest_axis"] = item.get("strongest_axis")
            if item in kept:
                ent["status"] = "ACTIVE_CHAMPION" if len(kept) == 1 else "ACTIVE_SURVIVOR"
                ent.pop("eliminated_at", None)
                ent.pop("elimination_reason", None)
            else:
                ent["status"] = "ELIMINATED_PERMANENTLY"
                ent["eliminated_at"] = round_id
                ent["elimination_reason"] = ("Successive halving" if item in halved_out else
                                             "; ".join(item["reasons"]) or "Confirmed hard veto")
        acceptance["pool_ranking"] = ranking
        ledger.update(candidate_pool=list(pool_map.values()), last_tournament_round=round_id,
                      last_pre_veto_round=round_id, blind_status="COMPLETED",
                      pre_veto_eliminated=[r["model_code"] for r in eliminated_pre],
                      pre_veto_survivors=[r["model_code"] for r in results + eliminated_hard])
        _save_json(ledger_path, ledger)

    summary = {
        "round_id": round_id,
        "modality": modality,
        "pre_veto_eliminated": eliminated_pre,
        "hard_veto_eliminated": eliminated_hard,
        "surviving_promoted": kept,
        "halving_eliminated": halved_out,
    }
    _save_json(out_dir / "multi_blind_tournament_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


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

    # Anti-overfitting check: disallow leaking current workspace specific output media titles into global Skill
    banned_asset_names: set[str] = set()
    if workspace_dir and (workspace_dir / "output").exists():
        for p in (workspace_dir / "output").iterdir():
            if p.is_file():
                stem_head = p.stem.split("_")[0].strip()
                if len(stem_head) >= 4:
                    banned_asset_names.add(stem_head)
    for md_p in [skill_dir / "SKILL.md", *(skill_dir / "references").glob("*.md")]:
        if md_p.exists():
            content = md_p.read_text(encoding="utf-8")
            for asset_tok in banned_asset_names:
                if asset_tok in content:
                    errors.append(f"{md_p.name} overfitted to current workspace asset name '{asset_tok}'. Keep Skill rules universal!")

    # In-memory Python syntax check (never writes __pycache__ into read-only directories)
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
            ud = difflib.unified_diff(old_txt.splitlines(), new_txt.splitlines(), fromfile=f"a/{rel}",
                                      tofile=f"b/{rel}", n=0, lineterm="")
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
    """Executes or resumes a Codex `gpt-6.3-astra` Persistent Mode thread and saves its session UUID."""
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
        # Fallback to fresh persistent session if prior session expired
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
    """
    Outer-Loop Persistent Meta-Skill Subagent (Git Worktree Isolated):
    Evolves ONLY `<workspace_dir>/.skill_worktrees/aigc-reverse-forge` (`rsi/*` branch), NEVER global `main`!
    """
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
        "1. 审阅本轮工作区产出（`workspace/rsi/model_tournament_ledger.json`、本轮基因组与运行报告、`workspace/blind_eval/` 下的盲评裁决），对照本 Worktree 中的技能文件（`SKILL.md`、`references/*.md`、`scripts/multimodal_blind_arena.py`）。\n"
        "2. 重点审计本轮是否暴露了【通用 SKILL 控制机制盲区】而非单片提示词措辞问题：\n"
        "   - 是否有违背『第零铁律（严禁上传原素材照抄 / 严禁用 DTW 或 MSE 照抄指标排座次 / 必须 100% 纯内生 0->1 工作流）』的苗头？\n"
        "   - 前期可用模型扩筛是否遗漏了高潜力模型家族，或漏拦了低码率/砍时长的劣质模型？\n"
        "   - 是否发现了新的 `rhTV` 模型参数 Schema 陷阱、新型数码毒药词/粉红大象句式、或更好的多模型 0->1 异构协同连接模式？\n"
        "   - 如果你在上一轮修改过本分支 Skill，检查该修改在本轮是否产生了正向控制效果。\n"
        f"3. 若本轮暴露了跨选题通用的控制优化点，请仅在本任务专属 Worktree `{active_wt}` 中精炼编辑对应文件（严禁把当前具体作品名、歌词或单片秒数写进 Skill！保持精简不膨胀！不要自行执行 git push main！），并在修改后运行：\n"
        f"   `python3 {active_wt / 'scripts/multimodal_blind_arena.py'} validate-skill --skill-dir {active_wt} --workspace {workspace_dir}`\n"
        "   确认 100% 通过！若本轮 Skill 控制机制已非常严密无需改动，请明确说明原因。"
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
        # Never cut through a rule or hide the last changed file in a large hot reload.
        preview = diff_txt if len(diff_txt) <= 12000 else "\n".join(
            line for line in diff_txt.splitlines() if line.startswith("+++ b/"))
        delta_doc = (
            f"# 🔥 Hot-Reloaded Skill Evolution Delta (Worktree Branch `{wt_info['branch_name']}` · Commit `{commit_info.get('commit_sha', 'local')[:8]}` after `{round_id}`)\n"
            f"Meta-Skill Persistent Session `{sid}` updated your isolated task worktree `{active_wt}`. "
            "You MUST re-read any modified Skill/reference files from YOUR task worktree below and enforce these upgraded rules immediately:\n\n"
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
    """Inner-Loop Persistent Creator Subagent: bound to isolated task worktree and hot-loads latest branch Skill delta."""
    wt_info = resolve_or_bootstrap_worktree(workspace_dir)
    active_wt = Path(wt_info["worktree_path"]).resolve()
    rsi_dir = workspace_dir / "workspace" / "rsi"
    hot_delta_path = rsi_dir / "hot_reload_skill_delta_latest.md"
    hot_prefix = ""
    if hot_delta_path.exists():
        hot_prefix = (
            "====================================================================\n"
            "【外环本分支 Meta-Skill 热更新强制生效通知（Isolated Worktree Hot-Reload Active）】\n"
            f"本任务专属隔离技能 Worktree `{active_wt}`（分支 `{wt_info['branch_name']}`）刚在上一轮复盘中完成了升级！\n"
            f"请一律读取本任务专属 `{active_wt}/SKILL.md` 及 `{active_wt}/references/`（严禁读取全局只读 main 旧副本），在本轮 100% 按以下新规执行：\n\n"
            f"{hot_delta_path.read_text(encoding='utf-8')}\n"
            "====================================================================\n\n"
        )

    doctrine_reminder = (
        f"【本任务绑定隔离 Skill Worktree】：`{active_wt}`（分支 `{wt_info['branch_name']}`）。\n"
        "【第零铁律硬约束】：1) 绝对禁止调用 `canvas_media_upload` 上传原参考片/原曲或本地拆解分轨/截帧照抄！"
        "`rhTV` 媒体必须 100% 同画布纯文生 `0->1`。逆向验收默认将可用原歌词、台词或剧本及标题放在顶层 `topic`，换题只替换文本。"
        "禁止按像素、波形或旋律相似度排名。池内首名须另核决胜裁决才能放行。\n"
        "2) 前期尽可能覆盖 `rhTV` 全部可用异构模型家族，通过 `pre-veto` 与双盲 RSI 连续减半缩小包围圈、按专长组建纯内生多模型协作 DAG，最后聚焦冠军模型专属方言与旋钮打穿双盲对抗！\n\n"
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
    parser = argparse.ArgumentParser(description="Multi-Modal Industrial Blind Arena & Dual-Loop Persistent RSI Engine v4.0")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-prompts", help="Validate genome JSON against Doctrine Zero & Industrial Prompt Standards")
    p_val.add_argument("genome_path", type=Path)

    p_can = sub.add_parser("validate-canvas", help="Validate exported rhTV canvas JSON for pure 0->1 zero-upload compliance")
    p_can.add_argument("canvas_path", type=Path)

    p_veto = sub.add_parser("pre-veto", help="Run deterministic Hard Spec Pre-Veto before blind evaluation")
    p_veto.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_veto.add_argument("--ref", type=Path, required=True)
    p_veto.add_argument("--cand", type=Path, required=True)
    p_veto.add_argument("--model-code", default=None)
    p_veto.add_argument("--ledger", type=Path, default=None)
    p_veto.add_argument("--round-id", default="pre_veto")
    p_veto.add_argument("--max-dur-err", type=float, default=0.15)

    p_multi = sub.add_parser("multi-blind-rank", help="Run multi-candidate blind tournament & Successive Halving")
    p_multi.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_multi.add_argument("--ref", type=Path, required=True)
    p_multi.add_argument("--cands", nargs="+", required=True, help="Pairs of modelCode=/path/to/candidate.ext")
    p_multi.add_argument("--round-id", default=f"tournament_{uuid.uuid4().hex[:6]}")
    p_multi.add_argument("--ledger", type=Path, default=None)
    p_multi.add_argument("--out-dir", type=Path, default=None)

    p_jud = sub.add_parser("blind-judge", help="Run parallel swap-debiased Codex 6.3 blind evaluation")
    p_jud.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_jud.add_argument("--ref", type=Path, required=True)
    p_jud.add_argument("--cand", type=Path, required=True)
    p_jud.add_argument("--round-id", default=f"round_{uuid.uuid4().hex[:6]}")
    p_jud.add_argument("--out-dir", type=Path, default=None)
    p_jud.add_argument("--verify-only", action="store_true",
                       help="Verify an existing pair offline without writes or new judges. Exit 0 only for a verified pass.")
    for command in (p_veto, p_multi, p_jud):
        command.add_argument("--min-mp3-kbps", type=int, default=0,
                             help="Enforce the selected native MP3 tier on original downloads before WAV conversion")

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

    v_pr = vcs_sub.add_parser("submit-pr", aliases=["submit-mr"], help="Phase 5: Push isolated rsi/* branch and submit Pull Request for the human owner")
    v_pr.add_argument("--workspace", type=Path, default=Path.cwd())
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
        res = run_pre_arena_hard_spec_veto(
            args.modality, args.ref.resolve(), args.cand.resolve(),
            max_dur_err=args.max_dur_err, model_code=args.model_code,
            min_mp3_kbps=args.min_mp3_kbps,
            ledger_path=args.ledger.resolve() if args.ledger else None, round_id=args.round_id,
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
        )

    elif args.cmd == "blind-judge":
        out_d = args.out_dir or (Path.cwd() / "workspace" / "blind_eval" / args.round_id)
        try:
            verdict = run_blind_arena(args.modality, args.ref.resolve(), args.cand.resolve(), args.round_id, out_d.resolve(),
                                      min_mp3_kbps=args.min_mp3_kbps, verify_only=args.verify_only)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
        if not verdict["final_passed"]:
            sys.exit(1)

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
                args.workspace.resolve(), validate_skill_directory, args.title, args.rationale, dry_run=args.dry_run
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
