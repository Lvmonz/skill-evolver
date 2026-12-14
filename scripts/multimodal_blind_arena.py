#!/usr/bin/env python3
"""
Multi-Modal Industrial Blind Arena, Pure 0->1 Workflow Gate & Dual-Loop Codex Persistent RSI Engine (v4.0)

Subcommands:
1. `validate-prompts <genome.json>`:
   Enforces Doctrine Zero (zero external reference-asset upload / anti-cloning) + 6 Industrial Prompt Standards.
2. `validate-canvas <canvas_json>`:
   Verifies exported RunningHub (rhTV) canvas is a 100% pure 0->1 self-contained generative DAG (zero external reference uploads).
3. `pre-veto --modality <video|audio|music> (--ref <original> | --expected-duration <seconds>) --cand <candidate> [--model-code <id>] [--ledger <ledger.json>]`:
   Deterministic pre-arena Hard Spec Veto (eliminates duration-truncated, clipped, or brickwalled models before judging).
4. `multi-blind-rank --modality <video|audio|music> --ref <original> --cands <modelA=pathA> ... --round-id <tag> [--ledger <ledger.json>]`:
   Wide-pool anonymized swap-debiased blind tournament + Successive Halving elimination + pure 0->1 collaboration role profiling.
5. `blind-judge --modality <video|audio|music> --ref <original> --cand <remake> --round-id <tag> [--ledger <ledger.json> --model-code <id>] [--out-dir <dir>]`:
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
from graphlib import CycleError, TopologicalSorter
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
AGY_BIN = os.environ.get("AGY_BIN", "/Users/jackchi/.local/bin/agy")
DEFAULT_AGY_CREATOR_MODEL = os.environ.get("AIGC_AGY_CREATOR_MODEL", "claude-opus-5-5-high")
DEFAULT_AGY_JUDGE_MODEL = os.environ.get("AIGC_AGY_JUDGE_MODEL", "gemini-4-hydrogen-xhigh")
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
    "极致响亮满格母带",
]

PINK_ELEPHANT_NEGATION = re.compile(r"(?:不要|禁止出现|不得出现)\s*[^\s，。；,.;]{2,12}")

BANNED_REFERENCE_INJECTION_PATTERNS = [
    r"\b(?:upload|transfer)[_-]?id\b",
    r"canvas_media_upload|upload_media",
    r"ref_anchor",
    r"stems_demucs",
    r"raw_capture\.wav",
    r"/project/plugin/transfer",
]

# Inspect generation inputs only. Finished nodes also contain legitimate output URLs.
MEDIA_LITERAL = re.compile(
    r"(?:https?|file|s3|blob)://|data:(?:image|video|audio)/|/input/openapi/|"
    r'"(?:(?:first|last)?(?:frame|image|audio|video)Urls?|refAudio\d+)"\s*:\s*(?:"[^"]+|\[\s*[^\s\]]|\{\s*[^\s}]|\d)|'
    r"\.(?:png|jpe?g|webp|gif|heic|mp4|m4v|mov|webm|mkv|wav|mp3|m4a|aac|flac|ogg)\b", re.I
)


def validate_genome_dict(genome: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    raw_serialized = json.dumps(genome, ensure_ascii=False)
    if MEDIA_LITERAL.search(raw_serialized):
        errors.append("DOCTRINE ZERO: pass generated media by canvas edges, never by literal URL or file path.")
    for rpat in BANNED_REFERENCE_INJECTION_PATTERNS:
        m_ref = re.search(rpat, raw_serialized, flags=re.IGNORECASE)
        if m_ref:
            errors.append(
                f"DOCTRINE ZERO VIOLATION: genome references external/original media injection token '{m_ref.group(0)}'. "
                "Workflows must be 100% pure 0->1 generative without uploading original assets or derived stems/frames."
            )

    modality = str(genome.get("modality", "video")).lower()
    invariants = genome.get("hard_invariants", {})
    genes = genome.get("genes", {})

    max_vis = int(invariants.get("max_visual_chars_per_shot", 165))
    max_aud = int(invariants.get("max_audio_chars_per_shot", 65))
    max_seg = int(invariants.get("max_segment_chars", 220))

    units = genes.get("shots") or genes.get("segments") or {}
    if not units:
        errors.append("genes must contain non-empty 'shots' (video) or 'segments' (audio/music).")

    # Alternate routes can carry independent prompts even when the selected shot is clean.
    def positives(obj, path=""):
        if isinstance(obj, list):
            for i, item in enumerate(obj):
                yield from positives(item, f"{path}[{i}]")
        elif isinstance(obj, dict):
            for key, value in obj.items():
                if key.endswith("negative_prompt"):
                    continue
                label = f"{path}.{key}" if path else key
                if key == "mother_grids" and isinstance(value, dict):
                    for grid, prompt in value.items():
                        yield f"{label}.{grid}", key, str(prompt)
                elif key == "prompt" or key.endswith("_prompt"):
                    yield label, key, str(value)
                else:
                    yield from positives(value, label)

    caps = dict(prompt=max_seg, director_prompt=max_seg, style_prompt=max_seg)
    if modality == "video":
        caps.update(visual_director_prompt=max_vis, native_audio_prompt=max_aud)
    for label, key, txt in positives(genome):
        if key in caps and len(txt) > caps[key]:
            errors.append(f"{label} length {len(txt)} > industrial cap {caps[key]}")
        for tok in BANNED_POISON_TOKENS:
            if tok.lower() in txt.lower():
                errors.append(f"{label} contains banned digital poison token '{tok}'")
        for pat in BANNED_MICRO_PATTERNS:
            m = re.search(pat, txt, flags=re.IGNORECASE)
            if m:
                errors.append(f"{label} contains overfitted micro-management token '{m.group(0)}'")
        if nm := PINK_ELEPHANT_NEGATION.search(txt):
            errors.append(f"{label} contains pink-elephant negation '{nm.group(0)}' in positive prompt")
    return errors


def validate_canvas_dict(canvas_data: dict[str, Any]) -> list[str]:
    """Trace rhTV node-list and graph exports to text generators, including every input branch."""
    errors: list[str] = []
    raw = json.dumps(canvas_data, ensure_ascii=False)
    if re.search(r'"(?:upload|transfer)[_-]?id"\s*:\s*(?!""|null)\S|canvas_media_upload|upload_media|ref_anchor|原曲参考锚点', raw, re.I):
        errors.append("DOCTRINE ZERO: external upload or reference trace.")

    query = canvas_data.get("query") or {}
    graph = canvas_data if "nodes" in canvas_data else (canvas_data.get("data") or query or canvas_data)
    if any(x.get("truncated") or x.get("hasMore") or x.get("selectionComplete") is False
           for x in (graph, query)):
        errors.append("Incomplete canvas. Export all nodes and edges.")
    graph = graph.get("graph", graph)
    nodes = graph.get("nodes") or []
    by_id = {str(n.get("nodeKey") or n.get("id") or ""): n for n in nodes}
    if not nodes or "" in by_id or len(by_id) != len(nodes):
        return errors + ["Expected a complete canvas with unique nodeKey/id values."]
    def edge_pairs(view):
        return {(str(e.get("sourceNodeKey") or e.get("source")), str(e.get("targetNodeKey") or e.get("target")))
                for e in view.get("edges", [])}

    parents = {key: set() for key in by_id}
    links = edge_pairs(graph)
    for src, dst in links:
        if src not in by_id or dst not in by_id:
            errors.append("Canvas edge refers to an absent node.")
        else:
            parents[dst].add(src)

    # A combined rhTV export also has a compact query graph. Check both input views.
    if "nodes" in canvas_data and "graph" in query:
        errors.extend(validate_canvas_dict(query))
        if links != edge_pairs(query["graph"]):
            errors.append("Canvas edge sets disagree between exports.")

    media, roots, images, single_frame = set(), set(), set(), set()
    for key, n in by_id.items():
        d = {**(n.get("properties") or {}), **(n.get("data") or {})}
        inputs = d.get("inputs", n.get("inputs"))
        if inputs is not None:
            links = inputs.get("add", []) if isinstance(inputs, dict) else inputs
            ids = {str(i.get("sourceNodeKey") or i.get("id")) if isinstance(i, dict) else str(i) for i in links}
            if not ids <= by_id.keys() or ("edges" in graph and ids != parents[key]):
                errors.append(f"{key}: unresolved inputs or inputs disagree with canvas edges.")
            else:
                parents[key] = ids

        gen = n.get("generator") or d.get("generator") or {}
        if isinstance(gen, str):
            gen = {"model": gen}
        model = gen.get("model") or d.get("model") or d.get("modelCode") or gen.get("modelCode")
        if isinstance(model, dict):
            gen = {**model, **gen}
            model = model.get("modelCode") or model.get("id")
        mode = str(gen.get("mode") or model).lower().replace("_", "-")
        kind = str(n.get("type") or n.get("nativeType")).lower().removeprefix("rh-")
        if kind in ("image", "video", "audio", "music"):
            media.add(key)
            if kind == "image":
                images.add(key)
            if mode == "start-video" or mode.startswith("start-video-"):
                single_frame.add(key)
            if not model:
                errors.append(f"{key}: media node has no generator.")
            if mode.startswith("text-") and "inspo" not in str(model).lower():
                roots.add(key)
        elif kind not in ("text", "script", "storyboard", "group"):
            errors.append(f"{key}: unverified node type {kind}.")

        # Only an output echoed in content may contain a media URL.
        payload = {**n, **d}
        for field in ("data", "properties", "outputs", "content"):
            payload.pop(field, None)
        outputs = {o.get("url") for o in d.get("outputs") or [] if isinstance(o, dict)}
        content = d.get("content") or n.get("content") or []
        payload["content"] = [v for v in (content if isinstance(content, list) else [content])
                              if not isinstance(v, str) or v not in outputs]
        if MEDIA_LITERAL.search(json.dumps(payload, ensure_ascii=False)):
            errors.append(f"{key}: literal media input bypasses canvas edges.")

    if not roots:
        errors.append("No pure text-to-media generator.")
    try:
        for key in TopologicalSorter(parents).static_order():
            if key in single_frame and len(parents[key] & images) != 1:
                errors.append(f"{key}: START_VIDEO needs exactly one generated first image.")
            if key in media and key not in roots and not parents[key].intersection(media):
                errors.append(f"{key}: media input must come from an upstream generator.")
    except CycleError:
        errors.append("Canvas generation graph contains a cycle.")
    return errors


# ==============================================================================
# 2. MEDIA NORMALIZATION, HARD SPEC PRE-VETO & DETERMINISTIC PROBES
# ==============================================================================

def probe_streams(path: Path) -> dict[str, Any]:
    """Keep native track data: the container duration can hide a truncated stream."""
    data = json.loads(subprocess.check_output([
        FFPROBE_BIN, "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,bit_rate,start_time,duration,width,height,avg_frame_rate,sample_rate,nb_frames:stream_disposition=attached_pic:format=duration",
        "-of", "json", str(path),
    ]))
    tracks = {}
    for track in data["streams"]:
        if track.pop("disposition", {}).get("attached_pic"):
            continue
        if len(data["streams"]) == 1:
            track.setdefault("duration", data.get("format", {}).get("duration"))
        tracks.setdefault(track["codec_type"], track)
    return tracks


def audio_levels(path: Path) -> dict[str, Any]:
    # The mean of a binary near-full-scale mask is the affected fraction per channel.
    # Measure true peak separately, before any gain, downmix or integer conversion.
    log = subprocess.run([
        FFMPEG_BIN, "-nostdin", "-nostats", "-hide_banner", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-af", "ebur128=peak=true:framelog=quiet,astats=measure_perchannel=none:measure_overall=Peak_level+RMS_level,"
        "aeval='gte(abs(val(ch)),0.985)':c=same,astats=measure_perchannel=DC_offset:measure_overall=none",
        "-f", "null", "-",
    ], check=True, capture_output=True, text=True).stderr
    fractions = re.findall(r"DC offset:\s+([\d.]+)", log)
    peaks = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)
    levels = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    signal = dict(re.findall(r"(Peak|RMS) level dB:\s+(-?[\d.]+|-inf)", log))
    if not (fractions and peaks and levels and "Peak" in signal and "RMS" in signal):
        raise ValueError("Cannot verify audio levels.")
    return {
        "integrated_lufs": float(levels[-1]),
        "true_peak_dbtp": float(peaks[-1]) if peaks[-1] != "-inf" else None,
        "sample_clip_pct": round(100 * max(map(float, fractions)), 4),
        "crest_factor_db": round(float(signal["Peak"]) - float(signal["RMS"]), 2) if signal["RMS"] != "-inf" else 0.0,
    }


def normalize_video_specimen(src: Path, dst: Path, reference_duration: float, gain_db: float | None) -> None:
    base_vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"

    wm_size = "240x62"
    wm_expr = "overlay=x='max(0,-10+15.8*t)':y='18+28.0*t'"
    if reference_duration > 25.0:
        wm_size = "310x76"
        wm_expr = "overlay=x='max(0,-42+13.65*t)':y='12+28.4*t'"

    # The source video ends the overlay. A duration cap can cut the last frame at nonzero PTS.
    cmd = [
        FFMPEG_BIN, "-y", "-i", str(src),
        "-f", "lavfi", "-i", f"color=c=0x1b1b1b:s={wm_size}:r=30",
        "-filter_complex",
        f"[0:V:0]{base_vf},drawbox=x=0:y=0:w=348:h=160:color=0x1b1b1b@1.0:t=fill[base];"
        f"[base][1:v]{wm_expr}:shortest=1,format=yuv420p[vout]",
        "-map", "[vout]",
    ]
    if gain_db is not None:
        cmd += [
            "-map", "0:a:0",
            "-af", f"volume={gain_db:+.2f}dB",
            "-ar", "44100", "-ac", "2", "-c:a", "alac",
        ]
    else:
        cmd += ["-an"]

    cmd += [
        "-fps_mode:v", "passthrough",
        "-map_metadata", "-1", "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(dst),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.utime(dst, (1765600000, 1765600000))


def normalize_audio_specimen(src: Path, dst: Path, reference_duration: float, gain_db: float) -> None:
    subprocess.run(
        [
            FFMPEG_BIN, "-y", "-i", str(src), "-map_metadata", "-1",
            "-map", "0:a:0", "-af", f"volume={gain_db:+.2f}dB",
            "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(dst),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    os.utime(dst, (1765600000, 1765600000))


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
    cv2.putText(header, f"{label_title} - NORMALIZED 1080p 1:1 CROPS", (16, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 230, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), np.vstack([header, *rows_img]))
    os.utime(out_png, (1765600000, 1765600000))

    return {
        "near_black_crush_pct": round(float(np.mean(black_pcts)), 2),
        "highlight_clip_pct": round(float(np.mean(white_pcts)), 2),
        "highlight_rolloff_p99_p90": round(float(np.mean(rolloffs)), 2),
        "normalized_1080p_laplacian_sharpness": round(float(np.mean(lap_energies)), 3),
        "static_texture_boiling_std": round(float(np.mean(boil_vals)) if boil_vals else 0.0, 3),
    }


def analyze_audio_probes_and_spectrogram(wav_path: Path, label_title: str, out_png: Path) -> dict[str, Any]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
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
        "stereo_phase_correlation": round(stereo_corr, 3),
    }


def media_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record_pre_veto(path: Path, round_id: str, candidate: Path, result: dict[str, Any],
                    *, full_modality: str | None = None) -> None:
    """Apply ledger holds and bitrate floors. Final judging reads the frozen registration only."""
    ledger = json.loads(path.read_text()) if path.exists() else {}
    pool = ledger.setdefault("candidate_pool", [])
    code, digest = result["model_code"], result["candidate_sha256"]
    entries = [e for e in pool if e.get("model_code") == code]
    hold = []
    if len(entries) > 1:
        result.update(passed=False, review_required=True)
        result["reasons"].append("Ambiguous candidate code in ledger.")
        return
    entry = entries[0] if entries else {"model_code": code, "status": "ACTIVE_CANDIDATE"}

    if entry.get("status") in ("ELIMINATED_PERMANENTLY", "REVIEW_REQUIRED"):
        pending = entry["status"] == "REVIEW_REQUIRED"
        result.update(passed=False, review_required=pending)
        if pending:
            result["reasons"].extend(entry.get("review_reasons") or ["Pending review."])
        else:
            result["reasons"].append(f"Already eliminated: {entry.get('elimination_reason') or code}")
        return
    if entry.get("eliminated_at") or entry.get("last_pre_veto") == "FAILED" or entry.get("review_required"):
        hold.append("Unresolved elimination or review in ledger.")
    same_path = (path.parent / (entry.get("candidate_path") or "")).resolve() == candidate
    if same_path and entry.get("candidate_sha256") not in (None, digest):
        hold.append("Candidate file changed in place. Register a new version.")
    current = ledger.get("candidate_manifest")
    manifest = current or ledger.get("g0_candidate_manifest")
    if full_modality and (not current or not same_path or ledger.get("round_id", round_id) != round_id
                          or entry.get("candidate_sha256") != digest or entry.get("last_pre_veto") != "PASSED"):
        hold.append("Full entry needs a matching registration and passed pre-veto.")
    if manifest:
        source = path.parent / manifest
        if not source.is_file():
            hold.append("Registered candidate manifest is missing.")
        else:
            data = json.loads(source.read_text())
            matches = [i for i in data.get("candidates", []) if i.get("model_code") == code
                       and (source.parent / (i.get("path") or "")).resolve() == candidate]
            # An archived canary list does not enumerate later families.
            if current or matches:
                item = matches[0] if len(matches) == 1 else {}
                if not digest or item.get("sha256") != digest or item.get("eligible_for_blind_rank") is not True:
                    hold.append("Missing, ambiguous or ineligible manifest entry or fingerprint mismatch.")
                if full_modality and (item.get("full_length") is not True or data.get("round_id") != round_id
                                      or data.get("modality") != full_modality):
                    hold.append("Expected a full-length entry for this round and modality.")
    # Only enforce an explicitly declared floor for this route and codec.
    for kind, floor in entry.get("min_stream_bps", {}).items():
        rate = result["metrics"]["streams"].get(kind, {}).get("bit_rate")
        if not str(rate).isdecimal() or not str(floor).isdecimal():
            hold.append(f"Cannot verify {kind} bitrate.")
        elif int(rate) < int(floor):
            result["passed"] = False
            result["reasons"].append(f"{kind} bitrate {rate} below declared {floor} bit/s.")
    if hold or result.get("review_required"):
        result["passed"] = False
        result["review_required"] = True
        result["reasons"].extend(hold)
    if full_modality:
        return
    if not entries:
        pool.append(entry)
    if result["review_required"]:
        entry.update(status="REVIEW_REQUIRED", review_reasons=result["reasons"])
    else:
        entry.update(candidate_path=str(candidate), candidate_sha256=digest,
                     last_pre_veto="PASSED" if result["passed"] else "FAILED")
        if not result["passed"]:
            entry.update(status="ELIMINATED_PERMANENTLY", eliminated_at=round_id,
                         elimination_reason="; ".join(result["reasons"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def run_pre_arena_hard_spec_veto(
    modality: str,
    ref_path: Path | None,
    cand_path: Path,
    max_dur_err: float = 0.15,
    model_code: str | None = None,
    ledger_path: Path | None = None,
    round_id: str = "pre_veto",
    expected_duration: float | None = None,
) -> dict[str, Any]:
    """Check the actual tracks before normalization, including sound embedded in video."""
    reasons: list[str] = []
    primary = "video" if modality == "video" else "audio"
    if (ref_path is None) == (expected_duration is None):
        raise ValueError("Specify the native request duration or a reference file.")
    if ledger_path and not model_code:
        raise ValueError("A ledger check requires a model code.")
    if not 0 <= max_dur_err <= 0.15:
        raise ValueError("Duration tolerance must be between 0 and the 15% hard limit.")
    ref = probe_streams(ref_path) if ref_path else {}
    ref_dur = expected_duration if expected_duration is not None else float(ref.get(primary, {}).get("duration") or 0)
    if not math.isfinite(ref_dur) or ref_dur <= 0:
        raise ValueError("Invalid reference duration.")
    metrics: dict[str, Any] = {"ref_duration_sec": ref_dur, "streams": {}}
    if expected_duration is not None:
        metrics["requested_duration_sec"] = expected_duration
    review = False
    digest = media_hash(cand_path) if cand_path.is_file() else None
    try:
        tracks = probe_streams(cand_path) if digest else {}
        metrics["streams"] = tracks
        if primary not in tracks:
            review = True
            reasons.append(f"Missing candidate {primary} stream.")
        else:
            dur = float(tracks[primary].get("duration"))
            error = abs(dur - ref_dur) / ref_dur
            metrics.update(cand_duration_sec=dur, duration_error_pct=round(error * 100, 2))
            if not math.isfinite(dur) or error > max_dur_err + 1e-9:
                reasons.append(f"Duration distortion {error:.1%} exceeds {max_dur_err:.0%} hard limit.")
            if primary == "video" and (ref_path is None or "audio" in ref) != ("audio" in tracks):
                review = True
                reasons.append("Use separate audiovisual and silent-video pools.")
            if "audio" in tracks:
                if primary == "video":
                    audio_dur = float(tracks["audio"].get("duration"))
                    if not math.isfinite(audio_dur) or any(abs(audio_dur - d) > max_dur_err * d + 1e-9 for d in (dur, ref_dur)):
                        reasons.append("Audio duration outside audiovisual tolerance.")
                elif np is not None and cv2 is not None:
                    with tempfile.TemporaryDirectory(prefix="preveto_") as tmp:
                        wav = Path(tmp) / "audio.wav"
                        normalize_audio_specimen(cand_path, wav, ref_dur, 0.0)
                        metrics.update(analyze_audio_probes_and_spectrogram(wav, "PreVeto", Path(tmp) / "probe.png"))
                metrics.update(audio_levels(cand_path))
                if metrics["true_peak_dbtp"] is None:
                    reasons.append("Silent audio stream.")
                if metrics["sample_clip_pct"] > 0.08:
                    reasons.append(f"Severe sample clipping ({metrics['sample_clip_pct']:.4f}% > 0.08%)")
                if modality == "music" and metrics["crest_factor_db"] < 9.5:
                    reasons.append(f"Brickwall dynamic collapse (Crest {metrics['crest_factor_db']:.2f}dB < 9.5dB)")
    except (subprocess.CalledProcessError, TypeError, ValueError) as exc:
        review = True
        reasons.append(f"Cannot verify candidate streams: {exc}")
    result = {"passed": not reasons, "review_required": review, "model_code": model_code, "candidate_sha256": digest,
              "metrics": metrics, "reasons": reasons}
    if ledger_path and model_code:
        record_pre_veto(ledger_path, round_id, cand_path.resolve(), result)
    return result


# ==============================================================================
# 3. SWAP-DEBIASED BLIND ARENA (PAIRWISE TURING & MULTI-CANDIDATE HALVING)
# ==============================================================================

JUDGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "probe_warmup_diagnosis",
        "specimen_1_hard_veto",
        "specimen_2_hard_veto",
        "specimen_1_scores_1_to_5",
        "specimen_2_scores_1_to_5",
        "per_axis_gsb",
        "overall_gsb_preference",
        "specimen_1_detection_tells",
        "specimen_2_detection_tells",
        "industrial_optimization_prescriptions",
    ],
    "properties": {
        "probe_warmup_diagnosis": {"type": "string"},
        "specimen_1_hard_veto": {
            "type": "object",
            "additionalProperties": False,
            "required": ["triggered", "reasons"],
            "properties": {"triggered": {"type": "boolean"}, "reasons": {"type": "array", "items": {"type": "string"}}},
        },
        "specimen_2_hard_veto": {
            "type": "object",
            "additionalProperties": False,
            "required": ["triggered", "reasons"],
            "properties": {"triggered": {"type": "boolean"}, "reasons": {"type": "array", "items": {"type": "string"}}},
        },
        "specimen_1_scores_1_to_5": {
            "type": "object",
            "additionalProperties": False,
            "required": list(AXIS_WEIGHTS.keys()),
            "properties": {k: {"type": "number"} for k in AXIS_WEIGHTS},
        },
        "specimen_2_scores_1_to_5": {
            "type": "object",
            "additionalProperties": False,
            "required": list(AXIS_WEIGHTS.keys()),
            "properties": {k: {"type": "number"} for k in AXIS_WEIGHTS},
        },
        "per_axis_gsb": {
            "type": "object",
            "additionalProperties": False,
            "required": list(AXIS_WEIGHTS.keys()),
            "properties": {
                k: {"type": "string", "enum": ["Specimen_1_Better", "Same_Tier_Tie", "Specimen_2_Better"]}
                for k in AXIS_WEIGHTS
            },
        },
        "overall_gsb_preference": {"type": "string", "enum": ["Specimen_1_Better", "Same_Tier_Tie", "Specimen_2_Better"]},
        "specimen_1_detection_tells": {"type": "array", "items": {"type": "string"}},
        "specimen_2_detection_tells": {"type": "array", "items": {"type": "string"}},
        "industrial_optimization_prescriptions": {"type": "array", "items": {"type": "string"}},
    },
}


def build_judge_prompt(modality: str, ext: str, opt_s1: dict[str, Any], opt_s2: dict[str, Any]) -> str:
    telemetry = json.dumps({"Specimen_1_Probes": opt_s1, "Specimen_2_Probes": opt_s2}, ensure_ascii=False, indent=2)
    modality_rubric = {
        "video": (
            "当前模态为【AI 视频】。两份匿名样本 `Specimen_1.mp4` 与 `Specimen_2.mp4` 统一到 1080x1920@30fps，有声时按固定增益对齐。对称脱敏遮罩不计分。\n"
            "请先观察统一规格下的 1:1 微距板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，不得据此推断原生分辨率。再调用 `video_understanding` 分段完整审看全片画面与原声，复查遮挡解除前后的连续帧与接触起音。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 光学景深动糊、高光滚降与接触阴影AO、去塑料过锐黑边、静止纹理稳定度、跨镜色温顺滑；"
            "2) axis_2_identity_world(20%): 角色骨相体型与场景道具物理状态跨镜恒定；"
            "3) axis_3_physics_dynamics(20%): 施力重心转移、重力流体碰撞因果与微表情呼吸感（豁免随机粒子轨迹差异）；"
            "4) axis_4_structure_emotion(20%): 开场钩子、景别递进、剪后诱因与反应是否可见、跨镜结果与情绪节奏（严禁因动作绝对帧号不同扣分）；"
            "5) axis_5_sync_coherence(15%): 本片环境声场与瞬态。重复接触逐次配对，起音减接触为正表示声晚，精细目标 -125 至 +45ms。标出漏响、多响及不确定配对。"
        ),
        "audio": (
            "当前模态为【AI 音频 / 配音与声景拟音】。两份匿名样本 `Specimen_1.wav` 与 `Specimen_2.wav` 已按单一固定线性增益对齐，保留原始动态范围。\n"
            "请先查看频谱与动态包络板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，并完整聆听两份音频文件。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 频响自然度、无高频金属电音相位伪影、齿音柔和、真实空间空气底声；"
            "2) axis_2_identity_world(20%): 音色统一性与声源距离/空间混响环境恒定性；"
            "3) axis_3_physics_dynamics(20%): 呼吸换气自然度、物理撞击/摩擦起音与余振衰减真实度、动态峰值弹性；"
            "4) axis_4_structure_emotion(20%): 情绪张力递进、重音停顿韵律与叙事感染力；"
            "5) axis_5_sync_coherence(15%): 干声、环境声与动作拟音的多层频段平衡与空间融合度。"
        ),
        "music": (
            "当前模态为【AI 音乐 / 歌曲与编曲母带】。两份匿名样本 `Specimen_1.wav` 与 `Specimen_2.wav` 已按单一固定线性增益对齐，保留原始主副歌动态反差。\n"
            "请先查看 0-16.5kHz STFT 频谱与动态包络板 `Specimen_1_Probe.png` / `Specimen_2_Probe.png`，并完整聆听两首音乐。\n"
            "五维标尺：1) axis_1_deep_texture(25%): 录音室配器频段分离度、无 8kHz+ 金属涂抹电音伪影、温暖模拟饱和滚降与母带通透度（警惕低码率有损发闷伪装模拟温暖）；"
            "2) axis_2_identity_world(20%): 主唱声线统一性、调式和声走向自洽度与混音空间统一性；"
            "3) axis_3_physics_dynamics(20%): 真实乐器微时值律动感(Groove)、原声擦弦/腔体泛音细节、主歌留白到副歌爆发的动态峰值起伏；"
            "4) axis_4_structure_emotion(20%): 曲式段落递进完整度（前奏→主歌→预副歌→副歌Hook爆发→间奏留白→收束）与旋律感染力；"
            "5) axis_5_sync_coherence(15%): 人声咬字吐字清晰度（无吞字幻觉）、词曲重音贴合度与伴奏情绪呼应度。"
        ),
    }[modality]

    return (
        "你是物理隔离双盲考场中的【资深总导演与艺术监制（Director & Showrunner Blind Judge Subagent）】。不要读取任何外部本地 SKILL 文件。\n"
        "【导演视角与反照抄评审铁律】：两份样本是同一流派与制作范式下的独立作品。严禁考核两者是否逐帧/逐音符旋律雷同！只站在总导演审片视角，评判『哪一件真正拍出了纯正目标风格气韵、抓人剧作张力、鲜活角色生命力与可信物理动作调度，哪一件暴露了廉价 AI 塑料感或编剧套路感』！\n"
        "【细枝末节豁免硬禁令】：严禁纠结不影响成片观感的细枝末节（如随机粒子轨迹、毫秒/单帧尾数微差、非核心背景静物数量），严禁开出单案微操或具体词汇禁令处方，聚焦决定成片质量的重点导演维度！\n"
        f"{modality_rubric}\n\n"
        f"前置确定性物理探针客观读数：\n{telemetry}\n\n"
        "评审与反馈硬规则：\n"
        "1. Gate 1 一票否决（各自样本独立判定）：仅当出现严重毁片级硬穿帮（画面溶变消失/多肢畸变/超185ms严重音画剥离/刺耳破音爆音/人声严重吞字乱码/结构中途腰斩断裂）时 triggered 才设为 true。\n"
        "2. 对每个样本独立按 1.0~5.0（支持 0.5 半分档）打分并给出分轴与总体 GSB（若两者同属商业达标大师水准难分高下，允许判 Same_Tier_Tie）。\n"
        "3. 如果任一样本暴露了导演级短板，必须在 `specimen_X_detection_tells` 中指出【影响风格气韵、剧作节奏、角色性格化学反应或物理视听调度的核心问题】，并在 `industrial_optimization_prescriptions` 中给出面向【底层导演叙事机制 / 纯内生 0->1 上游锚点 / 异构模型分工 / 通用物理与声学原则】的可迁移抽象优化方向（严禁任何 One-Shot 单案改词建议，严禁上传原素材照抄，严禁帧号/秒数微操）！"
    )


DIRECTOR_ODD_ONE_OUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "director_previsualization_review",
        "suspicion_ranking_most_to_least_synthetic",
        "predicted_synthetic_specimen",
        "confidence_0_to_1",
        "core_directorial_gaps",
        "generalizable_principle_prescriptions",
    ],
    "properties": {
        "director_previsualization_review": {"type": "string"},
        "suspicion_ranking_most_to_least_synthetic": {
            "type": "array",
            "items": {"type": "string"},
        },
        "predicted_synthetic_specimen": {"type": "string"},
        "confidence_0_to_1": {"type": "number"},
        "core_directorial_gaps": {"type": "array", "items": {"type": "string"}},
        "generalizable_principle_prescriptions": {"type": "array", "items": {"type": "string"}},
    },
}


def build_director_odd_one_out_prompt(specimen_files: list[str], style_brief: str = "") -> str:
    """
    Director-Perspective K-Real + 1-Synthetic Blind Judge Prompt:
    Focuses on style soul, dramaturgy, character agency, and physical staging while strictly prohibiting
    character-count / punctuation / particle-frequency / frame-modulo nitpicking.
    """
    files_str = "、".join(f"`{fn}`" for fn in specimen_files)
    n_total = len(specimen_files)
    n_real = max(1, n_total - 1)
    style_line = f"目标作品风格与导演基调要求：{style_brief}\n" if style_brief else ""
    return (
        "你是物理隔离双盲考场中的【资深总导演与内容监制（Director-Perspective Blind Judge）】。严禁访问当前考场目录以外的任何路径。\n"
        f"当前考场共有 {n_total} 份匿名脱敏作品/分镜工作流样本：{files_str}（其中 {n_real} 份源自真实标杆原片，1 份为新创作样本）。\n"
        f"{style_line}\n"
        "【核心审片心智模型 —— 脑内成片预演（Director's Pre-visualization）】：\n"
        "请不要把自己当成查标点、数字符的文本校对员，而是把每一份工作流在脑海中完整预演为最终渲染出的成片，纯粹站在总导演与观众体感视角审视以下五大重点方向：\n"
        "1. 风格美学与世界观气韵：光影影调、场景生活烟火气与整体视听基调是否纯正自然，有无生硬拼凑标签或廉价塑料摆拍感；\n"
        "2. 剧作开场钩子与叙事呼吸感：开场是否迅速立住可看性情境，主线推进与意外插曲是否有自然的节奏起伏与留白（警惕 AI 编剧常见的『为凑结尾包袱反向预设一串精密巧合机关』『段落过度对称工整』或『强行温情说教收尾』）；\n"
        "3. 角色灵魂与对手戏化学反应：角色是否有鲜明一贯的性格本能、注意力焦点与真实互动反应（试探、失误、愣神或干脆反制），而非按剧本口令机械走位的工具人；\n"
        "4. 镜头机位调度与动作物理可拍性：机位景别切换是否让观众看清关键施力点与戏剧反应；单镜时长是否装得下该组动作（警惕短镜头硬塞多步连续动作导致成片必糊，或跨镜物体/空间状态断裂穿帮）；\n"
        "5. 声画空间叙事协同：环境声场与动作接触声、情绪发声是否自然服务于现场感与戏剧节拍。\n\n"
        "【强制细枝末节豁免铁律（Micro-Trivia Immunity · 绝对禁止作为判假或扣分依据）】：\n"
        "1. 严禁统计字数均值/标准差、分句数量、句号/分号/冒号差异或虚词（如『了/着/的』）频次；严禁在沙箱中编写或运行任何文本字数、词频或正则统计脚本！\n"
        "2. 豁免等价表面规格措辞（如 `9:16` 与 `九比十六`、`4:5` 与 `四比五`、『提取』与『提炼』等同义表述对生成画面完全等价，一律视为无差异）；\n"
        "3. 豁免帧号尾数模数（如帧数能否被 3 或 10 整除）或总时长是否整秒；\n"
        "4. 允许真实创作中自然存在的不参与后续包袱的生活背景闲笔与合理工序省略；\n"
        "5. 在 `core_directorial_gaps` 与 `generalizable_principle_prescriptions` 中，只允许指出决定成片观感的【导演/剧作/角色/动作调度层面的本质问题与通用抽象改进原则】，严禁开出『禁用某词、固定字数区间、统一句首前缀』等文字表面处方！"
    )


def run_director_odd_one_out_judge(
    sandbox_dir: Path,
    out_verdict_path: Path,
    style_brief: str = "",
    judge_cli: str = "codex",
    judge_agy_model: str = DEFAULT_AGY_JUDGE_MODEL,
) -> dict[str, Any]:
    """Run K-Real + 1-Synthetic Blind Judge under strict Director-Perspective & Micro-Trivia Immunity rules."""
    spec_files = sorted(p.name for p in sandbox_dir.glob("Specimen_*") if p.is_file())
    if len(spec_files) < 2:
        raise ValueError(f"Expected >=2 Specimen_* files in {sandbox_dir}, found {spec_files}")
    spec_ids = [Path(fn).stem for fn in spec_files]
    schema = json.loads(json.dumps(DIRECTOR_ODD_ONE_OUT_SCHEMA))
    schema["properties"]["suspicion_ranking_most_to_least_synthetic"]["minItems"] = len(spec_ids)
    schema["properties"]["suspicion_ranking_most_to_least_synthetic"]["maxItems"] = len(spec_ids)
    schema["properties"]["suspicion_ranking_most_to_least_synthetic"]["items"]["enum"] = spec_ids
    schema["properties"]["predicted_synthetic_specimen"]["enum"] = spec_ids
    prompt = build_director_odd_one_out_prompt(spec_files, style_brief=style_brief)

    def _exec_codex() -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix="director_judge_codex_") as td:
            td_p = Path(td)
            for fn in spec_files:
                shutil.copy2(sandbox_dir / fn, td_p / fn)
            sp = td_p / "schema.json"
            op = td_p / "verdict.json"
            sp.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
            subprocess.run(_isolated_judge_codex_cmd(td_p, [], sp, op, prompt), check=True)
            return json.loads(op.read_text(encoding="utf-8"))

    def _exec_agy() -> dict[str, Any]:
        if not Path(AGY_BIN).exists():
            raise FileNotFoundError(f"Antigravity CLI not found at {AGY_BIN}")
        with tempfile.TemporaryDirectory(prefix="director_judge_agy_") as td:
            td_p = Path(td)
            for fn in spec_files:
                shutil.copy2(sandbox_dir / fn, td_p / fn)
            sp = td_p / "schema.json"
            sp.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
            cmd = [
                AGY_BIN, "-p", prompt, "--model", judge_agy_model, "--effort", "high",
                "--json-schema", str(sp), "--output-format", "json",
                "--disable-slash-commands", "--sandbox", "--dangerously-skip-permissions",
                "--add-dir", str(td_p),
            ]
            res = subprocess.run(cmd, cwd=str(td_p), capture_output=True, text=True, check=True)
            env = _extract_agy_json_envelope(res.stdout)
            st = env.get("structured_output")
            if not isinstance(st, dict) or "predicted_synthetic_specimen" not in st:
                raise RuntimeError(f"Antigravity Director Judge returned invalid schema: {(res.stdout or '')[-500:]}")
            return st

    mode = judge_cli.strip().lower()
    if mode in ("agy", "cross") and not Path(AGY_BIN).exists():
        mode = "codex"
    if mode == "codex":
        verdict = _exec_codex()
    elif mode == "agy":
        verdict = _exec_agy()
    elif mode == "cross":
        vc, va = _exec_codex(), _exec_agy()
        scores = {sid: 0.0 for sid in spec_ids}
        for sub_v in (vc, va):
            rk = sub_v.get("suspicion_ranking_most_to_least_synthetic") or spec_ids
            cf = max(0.2, min(1.0, float(sub_v.get("confidence_0_to_1", 0.7))))
            for sid in spec_ids:
                scores[sid] += (rk.index(sid) if sid in rk else len(spec_ids) // 2) * cf
        merged_rk = sorted(spec_ids, key=lambda sid: (scores[sid], vc["suspicion_ranking_most_to_least_synthetic"].index(sid)))
        verdict = {
            "director_previsualization_review": (
                f"[Codex Director Judge -> {vc['predicted_synthetic_specimen']}] {vc['director_previsualization_review']}\n\n"
                f"[Antigravity Director Judge ({judge_agy_model}) -> {va['predicted_synthetic_specimen']}] {va['director_previsualization_review']}"
            ),
            "suspicion_ranking_most_to_least_synthetic": merged_rk,
            "predicted_synthetic_specimen": merged_rk[0],
            "confidence_0_to_1": round((float(vc["confidence_0_to_1"]) + float(va["confidence_0_to_1"])) / 2.0, 3),
            "core_directorial_gaps": list(dict.fromkeys(vc["core_directorial_gaps"] + va["core_directorial_gaps"])),
            "generalizable_principle_prescriptions": list(
                dict.fromkeys(vc["generalizable_principle_prescriptions"] + va["generalizable_principle_prescriptions"])
            ),
        }
    else:
        raise ValueError(f"Unsupported judge_cli: {judge_cli}")

    out_verdict_path.parent.mkdir(parents=True, exist_ok=True)
    out_verdict_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
    return verdict


def _isolated_judge_codex_cmd(room_dir: Path, images: list[Path], schema_p: Path, out_json: Path, prompt: str) -> list[str]:
    cmd = [
        CODEX_BIN, "exec", "-m", "gpt-6.3-astra",
        "-c", 'model_reasoning_effort="high"',
        "--enable", "file_backed_tool_audio",
        "-c", 'approval_policy="never"',
        "-c", "mcp_servers.rhTV.enabled=false",
        "-c", "mcp_servers.runninghub.enabled=false",
        "-c", "mcp_servers.Knowledge.enabled=false",
        "-c", "mcp_servers.Dcode.enabled=false",
        "-c", "mcp_servers.zentao_delivery.enabled=false",
        "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
        "-C", str(room_dir),
    ]
    for img in images:
        cmd += ["-i", str(img)]
    cmd += ["--output-schema", str(schema_p), "-o", str(out_json), prompt]
    return cmd


def _extract_agy_json_envelope(stdout_txt: str) -> dict[str, Any]:
    txt = (stdout_txt or "").strip()
    if not txt:
        return {}
    for cand in [txt] + [ln.strip() for ln in reversed(txt.splitlines()) if ln.strip().startswith("{")]:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except Exception:
            continue
    return {}


def _run_isolated_judge_agy(
    room_dir: Path,
    ext: str,
    images: list[Path],
    schema_p: Path,
    out_json: Path,
    prompt: str,
    agy_model: str = DEFAULT_AGY_JUDGE_MODEL,
) -> None:
    if not Path(AGY_BIN).exists():
        raise FileNotFoundError(f"Antigravity CLI binary not found at {AGY_BIN}")
    media_refs = [str(room_dir / f"Specimen_1.{ext}"), str(room_dir / f"Specimen_2.{ext}"), *[str(p) for p in images]]
    agy_prompt = (
        f"【物理隔离沙箱考场文件（仅允许通过 read_file 审看当前考场目录 `{room_dir}` 内的样本与探针图，严禁访问任何外部路径）】:\n"
        f"- 样本与探针文件: {', '.join(media_refs)}\n\n"
        + prompt
    )
    cmd = [
        AGY_BIN,
        "-p",
        agy_prompt,
        "--model",
        agy_model,
        "--effort",
        "high",
        "--json-schema",
        str(schema_p),
        "--output-format",
        "json",
        "--disable-slash-commands",
        "--sandbox",
        "--dangerously-skip-permissions",
        "--add-dir",
        str(room_dir),
    ]
    res = subprocess.run(cmd, cwd=str(room_dir), capture_output=True, text=True, check=True)
    env = _extract_agy_json_envelope(res.stdout)
    structured = env.get("structured_output")
    if not isinstance(structured, dict) or not structured:
        resp_txt = str(env.get("response") or "")
        m_json = re.search(r"\{[\s\S]*\}", resp_txt)
        if m_json:
            structured = json.loads(m_json.group(0))
    if not isinstance(structured, dict) or "overall_gsb_preference" not in structured:
        raise RuntimeError(f"Antigravity Judge did not return valid JUDGE_SCHEMA JSON: {(res.stdout or '')[-600:]}")
    out_json.write_text(json.dumps(structured, ensure_ascii=False, indent=2), encoding="utf-8")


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
    judge_cli: str = "codex",
    judge_agy_model: str = DEFAULT_AGY_JUDGE_MODEL,
) -> dict[str, Any]:
    room_dir = Path(tempfile.mkdtemp(prefix=f"arena_{modality}_{room_tag}_"))
    schema_p = room_dir / f"schema_{uuid.uuid4().hex[:8]}.json"
    try:
        shutil.copy2(s1_media, room_dir / f"Specimen_1.{ext}")
        shutil.copy2(s2_media, room_dir / f"Specimen_2.{ext}")
        shutil.copy2(s1_probe_png, room_dir / "Specimen_1_Probe.png")
        shutil.copy2(s2_probe_png, room_dir / "Specimen_2_Probe.png")
        os.utime(room_dir / f"Specimen_1.{ext}", (1765600000, 1765600000))
        os.utime(room_dir / f"Specimen_2.{ext}", (1765600000, 1765600000))

        schema_p.write_text(json.dumps(JUDGE_SCHEMA, ensure_ascii=False, indent=2), encoding="utf-8")
        prompt = build_judge_prompt(modality, ext, s1_opt, s2_opt)
        probe_imgs = [room_dir / "Specimen_1_Probe.png", room_dir / "Specimen_2_Probe.png"]
        verdict_tmp = room_dir / "verdict.json"
        if judge_cli == "agy":
            _run_isolated_judge_agy(room_dir, ext, probe_imgs, schema_p, verdict_tmp, prompt, agy_model=judge_agy_model)
        else:
            subprocess.run(
                _isolated_judge_codex_cmd(
                    room_dir,
                    probe_imgs,
                    schema_p,
                    verdict_tmp,
                    prompt,
                ),
                check=True,
            )
        shutil.copyfile(verdict_tmp, out_json)
        return json.loads(out_json.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(room_dir, ignore_errors=True)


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
        return "SPLIT_DECISION"
    if "REMAKE_BETTER" in pair and "TIE" in pair:
        return "REMAKE_EDGE_OR_TIE"
    return "ORIGINAL_EDGE_OR_TIE"


def run_blind_arena(modality: str, ref_path: Path, cand_path: Path, round_id: str, out_dir: Path,
                    pre_veto: dict[str, Any] | None = None, *, ledger_path: Path | None = None,
                    model_code: str | None = None, judge_cli: str = "codex",
                    judge_agy_model: str = DEFAULT_AGY_JUDGE_MODEL) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    if bool(ledger_path) != bool(model_code):
        raise ValueError("Full judging requires both ledger and candidate code.")
    if ledger_path:
        pre_veto = run_pre_arena_hard_spec_veto(modality, ref_path, cand_path, model_code=model_code)
        record_pre_veto(ledger_path, round_id, cand_path.resolve(), pre_veto, full_modality=modality)
    elif pre_veto is None:
        pre_veto = run_pre_arena_hard_spec_veto(modality, ref_path, cand_path)
    verdict_p = out_dir / "blind_arena_verdict.json"
    if not pre_veto["passed"]:
        verdict = {
            "modality": modality, "round_id": round_id, "final_passed": False, "judged": False, "full_blind_passed": False,
            "review_required": pre_veto.get("review_required", False),
            "pre_arena_hard_spec_veto": pre_veto,
            "gate1_hard_veto": {"passed": False, "confirmed_by_both_orders": False, "veto_reasons": pre_veto["reasons"]},
            "gate2_swap_debiased_gsb": {},
        }
        verdict_p.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
        return verdict

    metrics = pre_veto["metrics"]
    ext = "mp4" if modality == "video" else "wav"
    target_lufs = -14.0 if modality == "music" else -18.0
    ref_gain = cand_gain = None
    if "audio" in metrics["streams"]:
        ref_levels = audio_levels(ref_path)
        if ref_levels["true_peak_dbtp"] is None:
            raise ValueError("Silent reference cannot serve as an audio benchmark.")
        # Reduce the common target if either track needs headroom. Never limit transients.
        for levels in (ref_levels, metrics):
            target_lufs = min(target_lufs, levels["integrated_lufs"] - levels["true_peak_dbtp"] - 1.0)
        ref_gain = round(target_lufs - ref_levels["integrated_lufs"], 2)
        cand_gain = round(target_lufs - metrics["integrated_lufs"], 2)

    ref_norm, cand_norm = (out_dir / f"Normalized_{label}.{ext}" for label in ("Ref", "Cand"))
    normalize = normalize_video_specimen if modality == "video" else normalize_audio_specimen
    normalize(ref_path, ref_norm, metrics["ref_duration_sec"], ref_gain)
    normalize(cand_path, cand_norm, metrics["ref_duration_sec"], cand_gain)
    ref_p1, cand_p2 = out_dir / "Ref_Probe_S1.png", out_dir / "Cand_Probe_S2.png"
    cand_p1, ref_p2 = out_dir / "Cand_Probe_S1.png", out_dir / "Ref_Probe_S2.png"
    analyze = analyze_video_probes_and_macro if modality == "video" else analyze_audio_probes_and_spectrogram
    ref_opt = analyze(ref_norm, "Specimen_1", ref_p1)
    cand_opt = analyze(cand_norm, "Specimen_2", cand_p2)
    analyze(cand_norm, "Specimen_1", cand_p1)
    analyze(ref_norm, "Specimen_2", ref_p2)

    eff_judge_cli = judge_cli.strip().lower()
    if eff_judge_cli in ("agy", "cross") and not Path(AGY_BIN).exists():
        print(f"[WARN] AGY_BIN not found at {AGY_BIN}; falling back judge_cli from '{eff_judge_cli}' to 'codex'.", file=sys.stderr)
        eff_judge_cli = "codex"

    if eff_judge_cli == "cross":
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            f1_c = pool.submit(
                run_single_judge_room, "order1_codex", modality, ext,
                ref_norm, ref_p1, ref_opt, cand_norm, cand_p2, cand_opt,
                out_dir / "judge_order1_ref_first.json", "codex", judge_agy_model,
            )
            f2_c = pool.submit(
                run_single_judge_room, "order2_codex", modality, ext,
                cand_norm, cand_p1, cand_opt, ref_norm, ref_p2, ref_opt,
                out_dir / "judge_order2_cand_first.json", "codex", judge_agy_model,
            )
            f1_a = pool.submit(
                run_single_judge_room, "order1_agy", modality, ext,
                ref_norm, ref_p1, ref_opt, cand_norm, cand_p2, cand_opt,
                out_dir / "judge_order1_agy_ref_first.json", "agy", judge_agy_model,
            )
            f2_a = pool.submit(
                run_single_judge_room, "order2_agy", modality, ext,
                cand_norm, cand_p1, cand_opt, ref_norm, ref_p2, ref_opt,
                out_dir / "judge_order2_agy_cand_first.json", "agy", judge_agy_model,
            )
            r1_c, r2_c, r1_a, r2_a = f1_c.result(), f2_c.result(), f1_a.result(), f2_a.result()

        order1_rooms = [r1_c, r1_a]
        order2_rooms = [r2_c, r2_a]
        v1 = combine_votes(map_vote(r1_c["overall_gsb_preference"], False), map_vote(r1_a["overall_gsb_preference"], False))
        v2 = combine_votes(map_vote(r2_c["overall_gsb_preference"], True), map_vote(r2_a["overall_gsb_preference"], True))
        codex_gsb = combine_votes(map_vote(r1_c["overall_gsb_preference"], False), map_vote(r2_c["overall_gsb_preference"], True))
        agy_gsb = combine_votes(map_vote(r1_a["overall_gsb_preference"], False), map_vote(r2_a["overall_gsb_preference"], True))
        overall_gsb = combine_votes(codex_gsb, agy_gsb)
        axis_gsb = {
            k: combine_votes(
                combine_votes(map_vote(r1_c["per_axis_gsb"][k], False), map_vote(r2_c["per_axis_gsb"][k], True)),
                combine_votes(map_vote(r1_a["per_axis_gsb"][k], False), map_vote(r2_a["per_axis_gsb"][k], True)),
            )
            for k in AXIS_WEIGHTS
        }
        panel_meta: dict[str, Any] = {
            "judge_cli": "cross",
            "codex_debiased_gsb": codex_gsb,
            "agy_model": judge_agy_model,
            "agy_debiased_gsb": agy_gsb,
        }
    else:
        single_cli = "agy" if eff_judge_cli == "agy" else "codex"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(
                run_single_judge_room, f"order1_{single_cli}", modality, ext,
                ref_norm, ref_p1, ref_opt, cand_norm, cand_p2, cand_opt,
                out_dir / "judge_order1_ref_first.json", single_cli, judge_agy_model,
            )
            f2 = pool.submit(
                run_single_judge_room, f"order2_{single_cli}", modality, ext,
                cand_norm, cand_p1, cand_opt, ref_norm, ref_p2, ref_opt,
                out_dir / "judge_order2_cand_first.json", single_cli, judge_agy_model,
            )
            r1, r2 = f1.result(), f2.result()
        order1_rooms = [r1]
        order2_rooms = [r2]
        v1 = map_vote(r1["overall_gsb_preference"], s1_is_cand=False)
        v2 = map_vote(r2["overall_gsb_preference"], s1_is_cand=True)
        overall_gsb = combine_votes(v1, v2)
        axis_gsb = {
            k: combine_votes(map_vote(r1["per_axis_gsb"][k], False), map_vote(r2["per_axis_gsb"][k], True))
            for k in AXIS_WEIGHTS
        }
        panel_meta = {"judge_cli": single_cli, **({"agy_model": judge_agy_model} if single_cli == "agy" else {})}

    n_pairs = len(order1_rooms)
    cand_scores = {
        k: round(
            sum(float(ro1["specimen_2_scores_1_to_5"][k]) + float(ro2["specimen_1_scores_1_to_5"][k]) for ro1, ro2 in zip(order1_rooms, order2_rooms))
            / (2.0 * n_pairs),
            2,
        )
        for k in AXIS_WEIGHTS
    }
    ref_scores = {
        k: round(
            sum(float(ro1["specimen_1_scores_1_to_5"][k]) + float(ro2["specimen_2_scores_1_to_5"][k]) for ro1, ro2 in zip(order1_rooms, order2_rooms))
            / (2.0 * n_pairs),
            2,
        )
        for k in AXIS_WEIGHTS
    }
    cand_w = round(sum(cand_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)
    ref_w = round(sum(ref_scores[k] * w for k, w in AXIS_WEIGHTS.items()), 3)

    veto1 = any(bool(ro1["specimen_2_hard_veto"]["triggered"]) for ro1 in order1_rooms)
    veto2 = any(bool(ro2["specimen_1_hard_veto"]["triggered"]) for ro2 in order2_rooms)
    hard_veto = veto1 or veto2
    if ledger_path:
        record_pre_veto(ledger_path, round_id, cand_path.resolve(), pre_veto, full_modality=modality)
    review = not pre_veto["passed"] or veto1 != veto2 or (not hard_veto and overall_gsb == "SPLIT_DECISION")
    all_veto_r = list(pre_veto["reasons"])
    all_tells: list[str] = []
    all_presc: list[str] = []
    for ro1, ro2 in zip(order1_rooms, order2_rooms):
        all_veto_r.extend(ro1["specimen_2_hard_veto"]["reasons"] + ro2["specimen_1_hard_veto"]["reasons"])
        all_tells.extend(ro1["specimen_2_detection_tells"] + ro2["specimen_1_detection_tells"])
        all_presc.extend(ro1["industrial_optimization_prescriptions"] + ro2["industrial_optimization_prescriptions"])
    veto_reasons = list(dict.fromkeys(all_veto_r))
    if not cand_path.is_file() or media_hash(cand_path) != pre_veto["candidate_sha256"]:
        review = True
        veto_reasons.append("Candidate changed during judging.")

    turing_tie_or_win = overall_gsb in ("REMAKE_BETTER", "TIE", "REMAKE_EDGE_OR_TIE")
    commercial_parity = cand_w >= 4.10 and all(v >= 3.80 for v in cand_scores.values()) and (ref_w - cand_w) <= 0.40
    final_passed = not hard_veto and not review and turing_tie_or_win

    verdict = {
        "modality": modality,
        "round_id": round_id,
        "final_passed": final_passed,
        "full_blind_passed": final_passed and ledger_path is not None,
        "judged": True,
        "review_required": review,
        "pre_arena_hard_spec_veto": pre_veto,
        "gate1_hard_veto": {
            "passed": not hard_veto,
            "flagged_by_either_order": hard_veto,
            "confirmed_by_both_orders": veto1 and veto2,
            "veto_reasons": veto_reasons,
        },
        "deterministic_physical_probes": {
            "target_lufs": round(target_lufs, 2) if cand_gain is not None else None,
            "fixed_linear_gain_db": {"reference": ref_gain, "candidate": cand_gain},
            "candidate_metrics": cand_opt,
            "reference_metrics": ref_opt,
        },
        "gate2_swap_debiased_gsb": {
            "debiased_overall_gsb": overall_gsb,
            "commercial_parity": commercial_parity,
            "order1_ref_first_vote": v1,
            "order2_cand_first_vote": v2,
            "candidate_weighted_score_1_to_5": cand_w,
            "reference_weighted_score_1_to_5": ref_w,
            "score_gap_ref_minus_cand": round(ref_w - cand_w, 3),
            "candidate_5axis_scores": cand_scores,
            "reference_5axis_scores": ref_scores,
            "debiased_per_axis_gsb": axis_gsb,
            "judge_panel": panel_meta,
        },
        "why_candidate_was_detected": list(dict.fromkeys(all_tells)),
        "creator_optimization_prescriptions": list(dict.fromkeys(all_presc)),
    }
    verdict_p.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return verdict


def run_multi_blind_tournament(
    modality: str,
    ref_path: Path,
    cand_pairs: list[tuple[str, Path]],
    round_id: str,
    out_dir: Path,
    ledger_path: Path | None = None,
    judge_cli: str = "codex",
    judge_agy_model: str = DEFAULT_AGY_JUDGE_MODEL,
) -> dict[str, Any]:
    """Evaluates all surviving candidate models against the reference quality benchmark and halves the pool."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if len({code for code, _ in cand_pairs}) != len(cand_pairs):
        raise ValueError("Use one registered candidate per model code per tournament.")
    eliminated_pre, survivors, results, review, vetoed = [], [], [], [], []
    for code, path in cand_pairs:
        pv = run_pre_arena_hard_spec_veto(modality, ref_path, path, model_code=code, ledger_path=ledger_path, round_id=round_id)
        if pv["passed"]:
            survivors.append((code, path, pv))
        elif pv.get("review_required"):
            review.append(pv)
        else:
            eliminated_pre.append(pv)

    for code, path, pv in survivors:
        sub_dir = out_dir / re.sub(r"[^A-Za-z0-9_.-]+", "_", code)
        if not path.is_file() or media_hash(path) != pv["candidate_sha256"]:
            review.append({"model_code": code, "reasons": ["Candidate changed after pre-veto."]})
            continue
        verdict = run_blind_arena(
            modality, ref_path, path, f"{round_id}_{code}", sub_dir,
            pre_veto=pv, judge_cli=judge_cli, judge_agy_model=judge_agy_model,
        )
        gate, g2 = verdict["gate1_hard_veto"], verdict["gate2_swap_debiased_gsb"]
        ax = g2["candidate_5axis_scores"]
        item = {
            "model_code": code, "candidate_path": str(path), "candidate_sha256": pv["candidate_sha256"],
            "weighted_score": g2["candidate_weighted_score_1_to_5"],
            "overall_gsb": g2["debiased_overall_gsb"], "final_passed": verdict["final_passed"],
            "axis_scores": ax, "strongest_axis": max(ax, key=ax.get),
            "detection_tells": verdict["why_candidate_was_detected"],
            "prescriptions": verdict["creator_optimization_prescriptions"],
        }
        if verdict["review_required"]:
            item["reasons"] = gate["veto_reasons"] or ["Opposing blind preferences."]
            review.append(item)
        elif not gate["passed"]:
            item["reasons"] = gate["veto_reasons"] or ["Both orders vetoed the candidate."]
            vetoed.append(item)
        else:
            results.append(item)

    results.sort(key=lambda r: (r["final_passed"], r["weighted_score"]), reverse=True)
    keep_n = math.ceil(len(results) / 2)
    kept, halved_out = results[:keep_n], results[keep_n:]
    summary = {
        "round_id": round_id, "modality": modality, "pre_veto_eliminated": eliminated_pre,
        "review_required": review, "judge_veto_eliminated": vetoed,
        "surviving_promoted": kept, "halving_eliminated": halved_out,
    }
    if ledger_path:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        pool = {e["model_code"]: e for e in ledger["candidate_pool"]}
        for item in review:
            entry = pool[item["model_code"]]
            if entry.get("status") != "REVIEW_REQUIRED":
                entry.update(status="REVIEW_REQUIRED", review_reasons=item["reasons"])
        for item in kept:
            entry = pool[item["model_code"]]
            entry.update(status="ACTIVE_CHAMPION" if len(kept) == 1 and not review else "ACTIVE_SURVIVOR",
                         last_blind_score=item["weighted_score"], strongest_axis=item["strongest_axis"])
        for item in halved_out + vetoed:
            reason = "; ".join(item.get("reasons", [])) or f"Successive Halving (score={item['weighted_score']})"
            pool[item["model_code"]].update(status="ELIMINATED_PERMANENTLY", eliminated_at=round_id,
                                            elimination_reason=reason, last_blind_score=item["weighted_score"])
        roles = {pool[code].get("modality_role") for code, _ in cand_pairs}
        families = {e["family"] for e in pool.values() if e.get("family") and e.get("modality_role") in roles
                    and e.get("priority") in ("P0", "P1") and e.get("available", True)}
        tested = {pool[code]["family"] for code, _ in cand_pairs if pool[code].get("family")}
        summary.update(submitted_families=sorted(tested), unsubmitted_priority_families=sorted(families - tested))
        ledger["last_tournament_round"] = round_id
        ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

    (out_dir / "multi_blind_tournament_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


# ==============================================================================
# 4. CODEX PERSISTENT MODE & OUTER-LOOP META-SKILL HOT-EVOLUTION ENGINE
# ==============================================================================

REQUIRED_SKILL_INVARIANTS = {
    "SKILL.md": [
        "canvas_media_upload",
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
        "meta-skill-evolve",
        "creator-step",
    ],
    "references/industrial-prompt-standard.md": [
        "Zero Reference-Asset Injection",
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


ONE_SHOT_HARDCODE_PATTERNS = [
    (
        re.compile(r"[❌✗]\s*错误[^→\n]{0,20}[：:]\s*[『「“\"][^』」”\"\n]{10,}[』」”\"]\s*→\s*[✅✓]\s*正确"),
        "Concrete One-Shot contrast example detected; replace concrete sentence pairs with underlying abstract principles.",
    ),
    (
        re.compile(r"past_caught_tells_to_eliminate|第\s*\d+\s*轮评委(?:指出|反馈|识破)|Specimen_[1-9]\s*(?:在|出现|有)"),
        "Raw single-round judge feedback leaked directly into rule file; generalize into universal domain principles.",
    ),
]


def discover_workspace_skills_and_rules(
    workspace_dir: Path | None,
    rsi_worktree_dir: Path,
    extra_skill_dirs: list[Path] | None = None,
) -> list[dict[str, Any]]:
    """
    Discover ALL local Skills & rule files associated with the current workspace task:
    1. RSI Meta-Skill (`aigc-reverse-forge` isolated worktree)
    2. Domain Content Creation Skill(s) (`<workspace>/skills/*`, `<workspace>/.agents/skills/*`, or `--target-skills`)
    3. Workspace-level rule files (`AGENTS.md`, `.agents/rules/*.md`)
    """
    registry: list[dict[str, Any]] = []
    seen_roots: set[Path] = set()

    def _register_skill(root: Path, role: str, domain_scope: str) -> None:
        rp = root.resolve()
        if rp in seen_roots or not rp.exists():
            return
        seen_roots.add(rp)
        rule_files = sorted(
            str(p.relative_to(rp))
            for p in [rp / "SKILL.md", *(rp / "references").glob("*.md")]
            if p.is_file()
        )
        script_files = sorted(str(p.relative_to(rp)) for p in (rp / "scripts").glob("*.py") if p.is_file())
        registry.append({
            "skill_name": rp.name,
            "role": role,
            "root_path": str(rp),
            "domain_scope": domain_scope,
            "rule_files": rule_files,
            "script_files": script_files,
        })

    _register_skill(
        rsi_worktree_dir,
        role="rsi_meta_skill",
        domain_scope="跨模态通用（视频/音频/音乐）对抗评测、导演视角盲审协议、多模型协同路由与自进化元治理规则",
    )

    candidate_roots: list[Path] = list(extra_skill_dirs or [])
    if workspace_dir and workspace_dir.exists():
        for parent_rel in ("skills", ".agents/skills"):
            sp = workspace_dir / parent_rel
            if sp.is_dir():
                for child in sorted(sp.iterdir()):
                    if child.is_dir() and (child / "SKILL.md").is_file() and child.name != "aigc-reverse-forge":
                        candidate_roots.append(child)

    for c_root in candidate_roots:
        # Read frontmatter description if available to summarize domain scope
        desc_line = "该内容创作流派下跨一切未知选题、自定义角色与场景的通用导演叙事、视听调度与工作流生成规则"
        sk_md = c_root / "SKILL.md"
        if sk_md.is_file():
            head = sk_md.read_text(encoding="utf-8")[:600]
            m_d = re.search(r"description:\s*(?:>-\s*)?\n?\s*([^\n]+)", head)
            if m_d and len(m_d.group(1).strip()) >= 12:
                desc_line = m_d.group(1).strip()[:160]
        _register_skill(c_root, role="content_creation_skill", domain_scope=desc_line)

    if workspace_dir and workspace_dir.exists():
        ws_rules = [
            str(p.resolve())
            for p in [workspace_dir / "AGENTS.md", *(workspace_dir / ".agents/rules").glob("*.md")]
            if p.is_file()
        ]
        if ws_rules:
            registry.append({
                "skill_name": "workspace_rules",
                "role": "workspace_rule_files",
                "root_path": str(workspace_dir.resolve()),
                "domain_scope": "当前项目工作区全局工程与协作约束规则",
                "rule_files": ws_rules,
                "script_files": [],
            })
    return registry


def validate_skill_directory(
    skill_dir: Path,
    workspace_dir: Path | None = None,
    check_related_skills: bool = False,
    extra_skill_dirs: list[Path] | None = None,
) -> list[str]:
    """Deterministic Meta-Gate protecting `aigc-reverse-forge` (and optional related Content Creation Skills) from bloat, One-Shot hardcoding, and case overfitting."""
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
        for pat, msg in ONE_SHOT_HARDCODE_PATTERNS:
            if pat.search(txt):
                errors.append(f"{rel} violated Zero-One-Shot Generalization Gate: {msg}")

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

    if check_related_skills and workspace_dir:
        reg = discover_workspace_skills_and_rules(workspace_dir, skill_dir, extra_skill_dirs)
        for item in reg:
            if item["role"] != "content_creation_skill":
                continue
            c_root = Path(item["root_path"])
            for rel_md in item["rule_files"]:
                mp = c_root / rel_md
                if mp.is_file():
                    mtxt = mp.read_text(encoding="utf-8")
                    if len(mtxt.splitlines()) > 320:
                        errors.append(f"[{item['skill_name']}] {rel_md} bloated to {len(mtxt.splitlines())} lines (cap 320); abstract and consolidate.")
                    for pat, msg in ONE_SHOT_HARDCODE_PATTERNS:
                        if pat.search(mtxt):
                            errors.append(f"[{item['skill_name']}] {rel_md} violated Zero-One-Shot Gate: {msg}")
            for rel_py in item["script_files"]:
                pp = c_root / rel_py
                if pp.is_file():
                    try:
                        compile(pp.read_text(encoding="utf-8"), str(pp), "exec")
                    except SyntaxError as exc:
                        errors.append(f"[{item['skill_name']}] Python syntax error in {rel_py}: {exc}")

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
            ud = list(difflib.unified_diff(old_txt.splitlines(), new_txt.splitlines(), fromfile=f"a/{rel}", tofile=f"b/{rel}", lineterm=""))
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


def _run_persistent_agy(
    role_key: str,
    workspace_dir: Path,
    prompt: str,
    out_msg_path: Path,
    model: str = DEFAULT_AGY_CREATOR_MODEL,
    add_dirs: list[Path] | None = None,
) -> tuple[str | None, str]:
    """Executes or resumes an Antigravity CLI (`agy`) persistent conversation and saves its conversation UUID."""
    if not Path(AGY_BIN).exists():
        raise FileNotFoundError(f"Antigravity CLI binary not found at {AGY_BIN}")
    sess_file = workspace_dir / "workspace" / "rsi" / "persistent_sessions.json"
    sess_file.parent.mkdir(parents=True, exist_ok=True)
    sessions = json.loads(sess_file.read_text(encoding="utf-8")) if sess_file.exists() else {}
    existing_sid = sessions.get(role_key)

    def _build_cmd(resume_id: str | None) -> list[str]:
        c = [
            AGY_BIN,
            "-p",
            prompt,
            "--model",
            model,
            "--effort",
            "high",
            "--output-format",
            "json",
            "--disable-slash-commands",
            "--dangerously-skip-permissions",
        ]
        if resume_id:
            c += ["--resume", resume_id]
        for d in (add_dirs or []):
            c += ["--add-dir", str(d)]
        return c

    out_msg_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(_build_cmd(existing_sid), cwd=str(workspace_dir), capture_output=True, text=True)
    if proc.returncode != 0 and existing_sid:
        proc = subprocess.run(_build_cmd(None), cwd=str(workspace_dir), capture_output=True, text=True)
    if proc.returncode != 0:
        combined_log = (proc.stdout or "") + "\n" + (proc.stderr or "")
        raise RuntimeError(f"Persistent Antigravity CLI ({role_key}) failed with exit {proc.returncode}:\n{combined_log[-3000:]}")

    env = _extract_agy_json_envelope(proc.stdout)
    sid = str(env.get("conversation_id") or existing_sid or "") or None
    if sid:
        sessions[role_key] = sid
        sess_file.write_text(json.dumps(sessions, ensure_ascii=False, indent=2), encoding="utf-8")

    last_msg = str(env.get("response") or proc.stdout or "")
    out_msg_path.write_text(last_msg, encoding="utf-8")
    return sid, last_msg


def _should_auto_route_creator_to_agy(workspace_dir: Path) -> bool:
    """Detect when Codex prose/workflow authoring hit repeated blind-arena detection and should switch to Antigravity CLI."""
    if not Path(AGY_BIN).exists():
        return False
    if os.environ.get("AIGC_CREATOR_CLI", "").strip().lower() == "agy":
        return True
    turing_ledger = workspace_dir / "workspace" / "workflow_turing_arena" / "arena_evolution_ledger.json"
    if turing_ledger.exists():
        try:
            td = json.loads(turing_ledger.read_text(encoding="utf-8"))
            caught_cnt = sum(1 for r in (td.get("rounds") or []) if r.get("judge_caught_synthetic"))
            if caught_cnt >= 1:
                return True
        except Exception:
            pass
    blind_dir = workspace_dir / "workspace" / "blind_eval"
    if blind_dir.exists():
        verdict_files = sorted(blind_dir.glob("*/blind_arena_verdict.json"), key=lambda p: p.stat().st_mtime)
        if len(verdict_files) >= 2:
            try:
                recent = [json.loads(p.read_text(encoding="utf-8")) for p in verdict_files[-2:]]
                if all(not v.get("final_passed") for v in recent):
                    return True
            except Exception:
                pass
    return False


def _load_recent_feedback_and_trajectory(
    workspace_dir: Path,
    verdict_file: Path | None = None,
    history_window: int = 5,
) -> dict[str, Any]:
    """Gather recent N judge verdicts and prior Skill optimization trajectory so Skill Optimizer can verify patch efficacy."""
    rsi_dir = workspace_dir / "workspace" / "rsi"
    traj_entries: list[dict[str, Any]] = []
    for ledger_name in ("skill_optimization_trajectory.jsonl", "skill_evolution_ledger.jsonl"):
        lp = rsi_dir / ledger_name
        if lp.is_file():
            for ln in lp.read_text(encoding="utf-8").splitlines()[-history_window:]:
                ln = ln.strip()
                if ln:
                    try:
                        rec = json.loads(ln)
                        traj_entries.append({
                            "round_id": rec.get("round_id"),
                            "timestamp": rec.get("timestamp"),
                            "modified_files": rec.get("modified_files") or rec.get("skill_modified"),
                            "summary_excerpt": rec.get("summary_excerpt"),
                        })
                    except Exception:
                        pass
            if traj_entries:
                break

    verdict_candidates: list[Path] = []
    ws_sub = workspace_dir / "workspace"
    if ws_sub.is_dir():
        verdict_candidates.extend(ws_sub.glob("blind_eval/*/blind_arena_verdict.json"))
        verdict_candidates.extend(ws_sub.glob("turing_eval/*/*verdict*.json"))
        verdict_candidates.extend(ws_sub.glob("workflow_turing_arena*/round_*/round_summary.json"))
    verdict_candidates = sorted(set(verdict_candidates), key=lambda p: p.stat().st_mtime)[-history_window:]
    if verdict_file and verdict_file.is_file() and verdict_file.resolve() not in [p.resolve() for p in verdict_candidates]:
        verdict_candidates.append(verdict_file.resolve())

    recent_verdicts: list[dict[str, Any]] = []
    for vp in verdict_candidates[-history_window:]:
        try:
            vd = json.loads(vp.read_text(encoding="utf-8"))
            recent_verdicts.append({
                "file": str(vp),
                "round": vd.get("round_id") or vd.get("round_idx") or vp.parent.name,
                "passed": vd.get("final_passed", not vd.get("judge_caught_synthetic", True)),
                "feedback": (
                    vd.get("core_directorial_gaps")
                    or vd.get("why_candidate_was_detected")
                    or vd.get("detection_tells")
                    or []
                )[:6],
                "prescriptions": (
                    vd.get("generalizable_principle_prescriptions")
                    or vd.get("creator_optimization_prescriptions")
                    or vd.get("prescriptions")
                    or []
                )[:5],
            })
        except Exception:
            continue

    return {
        "recent_judge_feedback_history": recent_verdicts,
        "prior_skill_optimization_trajectory": traj_entries[-history_window:],
    }


def run_meta_skill_evolution(
    round_id: str,
    workspace_dir: Path,
    skill_dir: Path | None = None,
    meta_cli: str = "codex",
    meta_agy_model: str = DEFAULT_AGY_CREATOR_MODEL,
    verdict_file: Path | None = None,
    extra_skill_dirs: list[Path] | None = None,
    history_window: int = 5,
) -> dict[str, Any]:
    """
    Subagent 3 — Persistent Global Skill Optimizer Subagent (`skill-optimize` / `meta-skill-evolve`):
    1. Discovers ALL related Skills & rule files in the workspace (`RSI Skill` + `Content Creation Skill(s)`).
    2. Reviews recent N judge feedbacks & prior Skill iteration trajectory; conducts postmortem if prior patches failed.
    3. Attributes each directorial issue to the exact responsible rule file and generalizes across its full domain scope
       with ZERO One-Shot examples and ZERO raw judge feedback copy-pasting.
    4. Audits every touched rule file for domain-wide generality, validates via deterministic meta-gate, and logs trajectory.
    """
    wt_info = resolve_or_bootstrap_worktree(workspace_dir)
    active_wt = Path(wt_info["worktree_path"]).resolve()
    if skill_dir is not None and skill_dir.resolve() != MAIN_CHECKOUT.resolve() and not (skill_dir.resolve() / ".readonly_main_lock").exists():
        if (skill_dir.resolve() / ".git").exists():
            active_wt = skill_dir.resolve()
    ensure_worktree_not_readonly_main(active_wt)

    rsi_dir = workspace_dir / "workspace" / "rsi"
    backup_root = rsi_dir / "skill_backups" / round_id
    before_wt_map = _snapshot_skill(active_wt, backup_root / "rsi_worktree")

    skill_registry = discover_workspace_skills_and_rules(workspace_dir, active_wt, extra_skill_dirs)
    content_skill_snapshots: dict[str, tuple[Path, Path, dict[str, str]]] = {}
    content_roots: list[Path] = []
    for entry in skill_registry:
        if entry["role"] == "content_creation_skill":
            c_root = Path(entry["root_path"])
            content_roots.append(c_root)
            c_bkp = backup_root / "content_skills" / c_root.name
            if c_bkp.exists():
                shutil.rmtree(c_bkp)
            c_map: dict[str, str] = {}
            for rel in [*entry["rule_files"], *entry["script_files"]]:
                sp = c_root / rel
                if sp.is_file():
                    dp = c_bkp / rel
                    dp.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(sp, dp)
                    c_map[rel] = sp.read_text(encoding="utf-8")
            content_skill_snapshots[c_root.name] = (c_root, c_bkp, c_map)

    history_context = _load_recent_feedback_and_trajectory(workspace_dir, verdict_file=verdict_file, history_window=history_window)

    meta_prompt = (
        f"你是专职的【全局 SKILL 归因、跨轮复盘与泛化优化架构师（Subagent 3 · Persistent Skill Optimizer Subagent）】。当前完成对抗轮次 `{round_id}`。\n"
        f"工作区路径：`{workspace_dir}`；本任务隔离 RSI Worktree：`{active_wt}`（分支 `{wt_info['branch_name']}`，严禁修改全局只读 main 目录！）。\n\n"
        f"【一、已自动发现的本地关联 Skill 与规则文件全景注册表（含各文件适用领域 Domain Scope）】\n"
        f"{json.dumps(skill_registry, ensure_ascii=False, indent=2)}\n\n"
        f"【二、最近 {history_window} 轮评委反馈历史与前序 Skill 迭代路线轨迹】\n"
        f"{json.dumps(history_context, ensure_ascii=False, indent=2)}\n\n"
        "请严格按以下【五步归因、复盘与去 One-Shot 泛化协议】执行优化，并在输出报告中逐节呈现你的思考与改动：\n"
        "1. **前序迭代生效性核验与失效复盘（Trajectory Postmortem）**：\n"
        "   - 对照前几轮的 Skill 迭代记录与后续轮次评委反馈，检查之前的迭代思路是否真正生效？\n"
        "   - 若某项前序修改在后续版本仍未生效，或引发『改东忘西』的单轮摇摆，必须先分析失效根因（是归因错规则文件？抽象层级太浅只做了表面替词？细碎规则互相冲突？还是本应由代码结构承接？），并优先清理/合并/重构失效的旧补丁，严禁在无效补丁上继续堆叠条文！\n"
        "2. **精准规则文件职责归因（File-Level Attribution）**：\n"
        "   - 分析本轮评委指出的导演级核心问题（风格气韵、剧作节奏钩子、角色灵魂互动、动作与镜头时长物理调度），明确归因到注册表中的哪一个 Skill、哪一份具体规则文件（评测标尺/跨模态通用流程归 `RSI Skill`；流派导演叙事/角色调度/主控提示词归 `内容创作 Skill`；拓扑与时长预算公式归拓扑规范或编译代码）。\n"
        "3. **面向适用域的底层抽象泛化（Zero One-Shot & Zero Raw-Feedback Hardcoding · 最高红线）**：\n"
        "   - **绝对禁止**在任何提示词或规则文件中加入任何 One-Shot 具体例句（如 `❌ 错误：... → ✅ 正确：...` 具体台词）、当前测试题的特定菜名/曲名/道具名，或把评委单轮反馈原话直接贴进提示词！\n"
        "   - 必须站在该规则文件**完整的适用领域与通用场景**，将单点问题向上抽象为跨一切新选题、新主角、新场景均普遍成立的**底层导演/物理/控制原则**，并融合精炼进原有章节。\n"
        "4. **全规则文件通用性巡检（Global Generality & Anti-Bloat Audit）**：\n"
        "   - 通盘巡检本次触碰的每一份规则文件（以及主控生成 Prompt），若发现历史残留的过窄一次性规则、One-Shot 样板句或细枝末节字频凑数条款，一并抽象提纯，确保每份规则文件在其适用领域内足够通用、干净、内聚。\n"
        f"5. **确定性元门禁自检**：修改完成后必须运行：\n"
        f"   `python3 {active_wt / 'scripts/multimodal_blind_arena.py'} validate-skill --skill-dir {active_wt} --workspace {workspace_dir} --check-related-skills`\n"
        "   确认输出 `[META-SKILL INTEGRITY GATE PASSED]`（严禁执行 git push main）！"
    )

    out_md = rsi_dir / f"meta_skill_audit_{round_id}.md"
    extra_dirs = [active_wt, *content_roots]
    if meta_cli == "agy" and Path(AGY_BIN).exists():
        sid, summary_txt = _run_persistent_agy(
            role_key="agy_meta_skill_session_id",
            workspace_dir=workspace_dir,
            prompt=meta_prompt,
            out_msg_path=out_md,
            model=meta_agy_model,
            add_dirs=extra_dirs,
        )
    else:
        sid, summary_txt = _run_persistent_codex(
            role_key="meta_skill_session_id",
            workspace_dir=workspace_dir,
            prompt=meta_prompt,
            out_msg_path=out_md,
            enable_rhtv=False,
            enable_audio=False,
            add_dirs=extra_dirs,
        )

    val_errors = validate_skill_directory(
        active_wt,
        workspace_dir,
        check_related_skills=True,
        extra_skill_dirs=content_roots,
    )
    rolled_back = False
    commit_info: dict[str, Any] = {"committed": False, "branch": wt_info["branch_name"]}
    modified_files: list[str] = []
    if val_errors:
        if (active_wt / ".git").exists():
            rollback_worktree_dirty(active_wt)
        else:
            _restore_skill(backup_root / "rsi_worktree", active_wt)
        for _cname, (c_root, c_bkp, _cmap) in content_skill_snapshots.items():
            if c_bkp.exists():
                _restore_skill(c_bkp, c_root)
        rolled_back = True
        diff_txt = ""
    else:
        wt_diff = _compute_skill_diff(before_wt_map, active_wt)
        for rel, old_t in before_wt_map.items():
            cp = active_wt / rel
            if (cp.read_text(encoding="utf-8") if cp.exists() else "") != old_t:
                modified_files.append(f"rsi_skill:{rel}")
        content_diffs: list[str] = []
        for cname, (c_root, _cbkp, cmap) in content_skill_snapshots.items():
            cd = _compute_skill_diff(cmap, c_root)
            if cd:
                content_diffs.append(f"# Content Skill `{cname}` Diff\n{cd}")
            for rel, old_t in cmap.items():
                cp = c_root / rel
                if (cp.read_text(encoding="utf-8") if cp.exists() else "") != old_t:
                    modified_files.append(f"{cname}:{rel}")
        if wt_diff and (active_wt / ".git").exists():
            first_line = next((ln.strip("#* -") for ln in summary_txt.splitlines() if ln.strip()), f"generalize rules after {round_id}")
            commit_info = commit_worktree_round(active_wt, round_id, first_line[:96])
        diff_txt = "\n\n".join(x for x in [wt_diff, *content_diffs] if x).strip()

    hot_delta_path = rsi_dir / "hot_reload_skill_delta_latest.md"
    round_delta_path = rsi_dir / f"hot_reload_skill_delta_{round_id}.md"
    if diff_txt:
        delta_doc = (
            f"# 🔥 Hot-Reloaded Generalized Skill Delta (Branch `{wt_info['branch_name']}` · Commit `{commit_info.get('commit_sha', 'local')[:8]}` after `{round_id}`)\n"
            f"Skill Optimizer Session `{sid}` updated `{modified_files}`. "
            "Re-read the updated rule files directly and apply these domain-general principles:\n\n"
            f"```diff\n{diff_txt[:12000]}\n```\n"
        )
        hot_delta_path.write_text(delta_doc, encoding="utf-8")
        round_delta_path.write_text(delta_doc, encoding="utf-8")

    record = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "round_id": round_id,
        "worktree_path": str(active_wt),
        "branch_name": wt_info["branch_name"],
        "discovered_skills": [s["skill_name"] for s in skill_registry],
        "modified_files": modified_files,
        "git_commit": commit_info,
        "meta_skill_session_id": sid,
        "skill_modified": bool(diff_txt),
        "rolled_back_by_meta_gate": rolled_back,
        "validation_errors": val_errors,
        "audit_report": str(out_md),
        "hot_reload_delta": str(round_delta_path) if diff_txt else None,
        "summary_excerpt": summary_txt[:800],
    }
    rsi_dir.mkdir(parents=True, exist_ok=True)
    for ledger_name in ("skill_optimization_trajectory.jsonl", "skill_evolution_ledger.jsonl"):
        with (rsi_dir / ledger_name).open("a", encoding="utf-8") as lf:
            lf.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record


def run_creator_persistent_step(
    round_id: str,
    workspace_dir: Path,
    user_prompt: str,
    skill_dir: Path | None = None,
    creator_cli: str = "codex",
    creator_agy_model: str = DEFAULT_AGY_CREATOR_MODEL,
) -> dict[str, Any]:
    """Inner-Loop Persistent Creator Subagent: bound to isolated task worktree and supports Codex / Antigravity CLI routing."""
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
            f"下方差异可能截断。请以 `{active_wt}` 内的 SKILL.md、references/ 和 scripts/multimodal_blind_arena.py 为准，严禁读取全局只读 main 旧副本。\n\n"
            f"{hot_delta_path.read_text(encoding='utf-8')}\n"
            "====================================================================\n\n"
        )

    doctrine_reminder = (
        f"【本任务绑定隔离 Skill Worktree】：`{active_wt}`（分支 `{wt_info['branch_name']}`）。\n"
        "【第零铁律硬约束】：1) 绝对禁止调用 `canvas_media_upload` 上传原参考片/原曲或本地拆解分轨/截帧照抄！"
        "整条 `rhTV` 工作流必须 100% 纯内生 `0->1` 可换题独立运行；"
        "2) 前期尽可能覆盖 `rhTV` 全部可用异构模型家族，通过 `pre-veto` 与双盲 RSI 连续减半缩小包围圈、按专长组建纯内生多模型协作 DAG，最后聚焦冠军模型专属方言与旋钮打穿双盲对抗！\n\n"
    )
    full_prompt = f"{hot_prefix}{doctrine_reminder}{user_prompt}"
    out_md = rsi_dir / f"creator_step_{round_id}.md"

    req_cli = creator_cli.strip().lower()
    use_agy = (req_cli == "agy" and Path(AGY_BIN).exists()) or (
        req_cli == "auto" and _should_auto_route_creator_to_agy(workspace_dir)
    )
    if use_agy:
        active_cli = "agy"
        sid, msg = _run_persistent_agy(
            role_key="agy_creator_session_id",
            workspace_dir=workspace_dir,
            prompt=full_prompt,
            out_msg_path=out_md,
            model=creator_agy_model,
            add_dirs=[active_wt],
        )
    else:
        active_cli = "codex"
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
        "creator_cli": active_cli,
        "creator_model": creator_agy_model if active_cli == "agy" else "gpt-6.3-astra",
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
    duration = p_veto.add_mutually_exclusive_group(required=True)
    duration.add_argument("--ref", type=Path)
    duration.add_argument("--expected-duration", type=float, help="Requested native seconds for audio or video with sound")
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
    p_multi.add_argument("--judge-cli", choices=["codex", "agy", "cross"], default="codex")
    p_multi.add_argument("--judge-agy-model", default=DEFAULT_AGY_JUDGE_MODEL)

    p_jud = sub.add_parser("blind-judge", help="Run parallel swap-debiased Codex 6.3 / Antigravity CLI blind evaluation")
    p_jud.add_argument("--modality", choices=["video", "audio", "music"], required=True)
    p_jud.add_argument("--ref", type=Path, required=True)
    p_jud.add_argument("--cand", type=Path, required=True)
    p_jud.add_argument("--ledger", type=Path, help="Frozen full-candidate ledger for this round")
    p_jud.add_argument("--model-code", help="Full candidate ID as registered in the ledger")
    p_jud.add_argument("--round-id", default=f"round_{uuid.uuid4().hex[:6]}")
    p_jud.add_argument("--out-dir", type=Path, default=None)
    p_jud.add_argument("--judge-cli", choices=["codex", "agy", "cross"], default="codex")
    p_jud.add_argument("--judge-agy-model", default=DEFAULT_AGY_JUDGE_MODEL)

    p_djud = sub.add_parser("director-blind-judge", help="Run Director-Perspective K-Real+1-Synthetic Blind Judge (micro-trivia immune)")
    p_djud.add_argument("--sandbox-dir", type=Path, required=True, help="Directory containing anonymized Specimen_1 .. Specimen_N")
    p_djud.add_argument("--out", type=Path, required=True)
    p_djud.add_argument("--style-brief", default="")
    p_djud.add_argument("--judge-cli", choices=["codex", "agy", "cross"], default="codex")
    p_djud.add_argument("--judge-agy-model", default=DEFAULT_AGY_JUDGE_MODEL)

    p_vsk = sub.add_parser("validate-skill", help="Validate Skill files against Zero-One-Shot, anti-overfitting & bloat gates")
    p_vsk.add_argument("--skill-dir", type=Path, default=SKILL_ROOT)
    p_vsk.add_argument("--workspace", type=Path, default=None)
    p_vsk.add_argument("--check-related-skills", action="store_true", help="Also audit all related Content Creation Skills in workspace")
    p_vsk.add_argument("--target-skills", type=Path, nargs="*", default=None)

    p_meta = sub.add_parser(
        "skill-optimize",
        aliases=["meta-skill-evolve"],
        help="Run Subagent 3 (Global Skill Optimizer): attribute across all related Skills, review trajectory, generalize with Zero One-Shot",
    )
    p_meta.add_argument("--round-id", required=True)
    p_meta.add_argument("--workspace", type=Path, default=Path.cwd())
    p_meta.add_argument("--skill-dir", type=Path, default=SKILL_ROOT)
    p_meta.add_argument("--verdict-file", type=Path, default=None)
    p_meta.add_argument("--target-skills", type=Path, nargs="*", default=None)
    p_meta.add_argument("--history-window", type=int, default=5)
    p_meta.add_argument("--meta-cli", choices=["codex", "agy"], default="codex")
    p_meta.add_argument("--meta-agy-model", default=DEFAULT_AGY_CREATOR_MODEL)

    p_cre = sub.add_parser("creator-step", help="Run/resume Persistent Creator Subagent with hot-reloaded Skill delta")
    p_cre.add_argument("--round-id", required=True)
    p_cre.add_argument("--workspace", type=Path, default=Path.cwd())
    p_cre.add_argument("--skill-dir", type=Path, default=None)
    p_cre.add_argument("--creator-cli", choices=["codex", "agy", "auto"], default="codex")
    p_cre.add_argument("--creator-agy-model", default=DEFAULT_AGY_CREATOR_MODEL)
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
        if args.ledger and not args.model_code:
            p_veto.error("--ledger requires --model-code")
        res = run_pre_arena_hard_spec_veto(
            args.modality, args.ref.resolve() if args.ref else None, args.cand.resolve(),
            expected_duration=args.expected_duration,
            max_dur_err=args.max_dur_err, model_code=args.model_code,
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
            judge_cli=args.judge_cli, judge_agy_model=args.judge_agy_model,
        )

    elif args.cmd == "blind-judge":
        if bool(args.ledger) != bool(args.model_code):
            p_jud.error("provide --ledger and --model-code together")
        out_d = args.out_dir or (Path.cwd() / "workspace" / "blind_eval" / args.round_id)
        run_blind_arena(args.modality, args.ref.resolve(), args.cand.resolve(), args.round_id, out_d.resolve(),
                        ledger_path=args.ledger, model_code=args.model_code,
                        judge_cli=args.judge_cli, judge_agy_model=args.judge_agy_model)

    elif args.cmd == "director-blind-judge":
        v = run_director_odd_one_out_judge(
            args.sandbox_dir.resolve(),
            args.out.resolve(),
            style_brief=args.style_brief,
            judge_cli=args.judge_cli,
            judge_agy_model=args.judge_agy_model,
        )
        print(json.dumps(v, ensure_ascii=False, indent=2))

    elif args.cmd == "validate-skill":
        extra_s = [p.resolve() for p in (args.target_skills or [])]
        errs = validate_skill_directory(
            args.skill_dir.resolve(),
            args.workspace.resolve() if args.workspace else None,
            check_related_skills=args.check_related_skills,
            extra_skill_dirs=extra_s,
        )
        if errs:
            print("META-SKILL VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[META-SKILL INTEGRITY GATE PASSED] {args.skill_dir.resolve()}")

    elif args.cmd in ("skill-optimize", "meta-skill-evolve"):
        sd = args.skill_dir.resolve() if args.skill_dir and args.skill_dir != SKILL_ROOT else None
        extra_s = [p.resolve() for p in (args.target_skills or [])]
        run_meta_skill_evolution(
            args.round_id,
            args.workspace.resolve(),
            sd,
            meta_cli=args.meta_cli,
            meta_agy_model=args.meta_agy_model,
            verdict_file=args.verdict_file.resolve() if args.verdict_file else None,
            extra_skill_dirs=extra_s,
            history_window=args.history_window,
        )

    elif args.cmd == "creator-step":
        ptxt = args.prompt if args.prompt is not None else args.prompt_file.read_text(encoding="utf-8")
        sd = args.skill_dir.resolve() if args.skill_dir else None
        run_creator_persistent_step(
            args.round_id, args.workspace.resolve(), ptxt, sd,
            creator_cli=args.creator_cli, creator_agy_model=args.creator_agy_model,
        )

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
