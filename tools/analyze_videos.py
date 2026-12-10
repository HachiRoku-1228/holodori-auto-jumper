"""Analyze Holodori-videos/*.mp4 metadata, round scores, and manual variable-jump physics."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
JUMP_ROPE_DIR = ROOT / "components" / "jump_rope"
if str(JUMP_ROPE_DIR) not in sys.path:
    sys.path.insert(0, str(JUMP_ROPE_DIR))

from score_limit import HudScoreReader  # noqa: E402
from vision import RoundGate  # noqa: E402

VIDEOS_DIR = Path(os.environ.get("HOLODORI_VIDEOS_DIR") or str(ROOT / "videos"))
OUT_PATH = ROOT / "analysis_out" / "video_physics_summary.json"


def marker_centroid_norm(frame_960x540: np.ndarray) -> tuple[float, float] | None:
    """Same HSV yellow triangle extraction as RoundGate.player_ready."""
    roi = frame_960x540[95:250, 500:600]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    region = cv2.inRange(hsv, (18, 110, 170), (42, 255, 255))
    contours, _ = cv2.findContours(region, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    best_area = 0.0
    for c in contours:
        area = cv2.contourArea(c)
        x, y, w, h = cv2.boundingRect(c)
        if 18 <= area <= 140 and 5 <= w <= 26 and 4 <= h <= 20:
            cx = (500 + x + w / 2.0) / 960.0
            cy = (95 + y + h / 2.0) / 540.0
            if 0.50 <= cx <= 0.62 and 0.18 <= cy <= 0.48 and area > best_area:
                best = (cx, cy)
                best_area = area
    return best


def read_hearts_norm(frame_960x540: np.ndarray) -> int:
    hsv = cv2.cvtColor(frame_960x540[200:222, :], cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, (35, 100, 130), (85, 255, 255))
    return int(sum(np.count_nonzero(green[:, x : x + 22]) >= 60 for x in (71, 96, 120)))


def extract_jump_cycles(ys: list[float | None], fps: float, scores: list[int | None]) -> dict:
    """Identify jump takeoff->apex->landing cycles from y(t) trace."""
    valid_ys = [y for y in ys if y is not None]
    if len(valid_ys) < 30:
        return {"cycles": 0}
    # Ground baseline is typically the 75th-85th percentile of y (lower in image = larger y)
    # Use rolling window median/percentile to handle any camera/UI drift
    arr = np.array([np.nan if y is None else y for y in ys], dtype=np.float64)
    # Interpolate tiny 1-2 frame gaps
    n = len(arr)
    for i in range(1, n - 1):
        if np.isnan(arr[i]) and np.isfinite(arr[i - 1]) and np.isfinite(arr[i + 1]):
            arr[i] = 0.5 * (arr[i - 1] + arr[i + 1])

    win = max(15, int(fps * 2.0))
    ground = np.nanpercentile(arr, 80)
    # Thresholds matching control.json: ground_tolerance=0.011775, air_displacement=0.019625
    takeoff_thresh = ground - 0.015
    land_thresh = ground - 0.010

    cycles = []
    in_air = False
    start_idx = 0
    for i in range(n):
        y = arr[i]
        if np.isnan(y):
            continue
        if not in_air and y < takeoff_thresh:
            in_air = True
            start_idx = i
        elif in_air and y >= land_thresh:
            end_idx = i
            seg = arr[start_idx : end_idx + 1]
            dur_frames = end_idx - start_idx + 1
            dur_ms = dur_frames * 1000.0 / fps
            if 3 <= dur_frames <= int(fps * 1.2):
                y_min = float(np.nanmin(seg))
                height_norm = float(ground - y_min)
                # Score around this jump
                sc_seg = [s for s in scores[max(0, start_idx - 2) : min(n, end_idx + 3)] if s is not None]
                sc = max(sc_seg) if sc_seg else None
                cycles.append(
                    {
                        "start_f": start_idx,
                        "end_f": end_idx,
                        "air_frames": dur_frames,
                        "air_ms": round(dur_ms, 1),
                        "height_norm": round(height_norm, 5),
                        "height_px_540": round(height_norm * 540.0, 2),
                        "score": sc,
                    }
                )
            in_air = False

    if not cycles:
        return {"ground_y_norm": round(float(ground), 5), "cycles": 0}

    airs = np.array([c["air_ms"] for c in cycles])
    hts = np.array([c["height_px_540"] for c in cycles])
    # Split into low vs high jumps using median or bimodal split
    low_mask = hts < np.percentile(hts, 50)
    high_mask = ~low_mask

    # Also check correlation with score phase (early <50 vs late >=50)
    early = [c for c in cycles if c["score"] is not None and c["score"] < 50]
    late = [c for c in cycles if c["score"] is not None and c["score"] >= 80]

    def grp_stats(sub):
        if not sub:
            return None
        a = np.array([c["air_ms"] for c in sub])
        h = np.array([c["height_px_540"] for c in sub])
        return {
            "count": len(sub),
            "air_ms_p10": round(float(np.percentile(a, 10)), 1),
            "air_ms_p50": round(float(np.percentile(a, 50)), 1),
            "air_ms_p90": round(float(np.percentile(a, 90)), 1),
            "air_ms_min_max": [round(float(a.min()), 1), round(float(a.max()), 1)],
            "height_px_p10": round(float(np.percentile(h, 10)), 2),
            "height_px_p50": round(float(np.percentile(h, 50)), 2),
            "height_px_p90": round(float(np.percentile(h, 90)), 2),
            "height_px_min_max": [round(float(h.min()), 2), round(float(h.max()), 2)],
        }

    # Explicit threshold buckets: short-tap low jump vs long-hold high jump
    # Compute 25th vs 75th percentile clusters
    q25_h = float(np.percentile(hts, 25))
    q75_h = float(np.percentile(hts, 75))
    return {
        "ground_y_norm": round(float(ground), 5),
        "cycles": len(cycles),
        "all_air_ms_pcts": {
            "p10": round(float(np.percentile(airs, 10)), 1),
            "p25": round(float(np.percentile(airs, 25)), 1),
            "p50": round(float(np.percentile(airs, 50)), 1),
            "p75": round(float(np.percentile(airs, 75)), 1),
            "p90": round(float(np.percentile(airs, 90)), 1),
            "min": round(float(airs.min()), 1),
            "max": round(float(airs.max()), 1),
        },
        "all_height_px540_pcts": {
            "p10": round(float(np.percentile(hts, 10)), 2),
            "p25": round(float(np.percentile(hts, 25)), 2),
            "p50": round(float(np.percentile(hts, 50)), 2),
            "p75": round(float(np.percentile(hts, 75)), 2),
            "p90": round(float(np.percentile(hts, 90)), 2),
            "min": round(float(hts.min()), 2),
            "max": round(float(hts.max()), 2),
        },
        "bottom_25pct_low_jumps": grp_stats([c for c in cycles if c["height_px_540"] <= q25_h]),
        "top_25pct_high_jumps": grp_stats([c for c in cycles if c["height_px_540"] >= q75_h]),
        "early_score_lt50": grp_stats(early),
        "late_score_ge80": grp_stats(late),
        "sample_low": sorted(cycles, key=lambda c: c["height_px_540"])[:5],
        "sample_high": sorted(cycles, key=lambda c: -c["height_px_540"])[:5],
    }


def scan_video_physics(path: Path, reader: HudScoreReader) -> dict:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"error": f"Cannot open {path}"}
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    rounds = []
    in_round = False
    ys: list[float | None] = []
    scores: list[int | None] = []
    round_start_s = 0.0
    miss_hud_streak = 0
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        norm = cv2.resize(frame, (960, 540)) if (w, h) != (960, 540) else frame
        vis = RoundGate.gameplay_visible(norm)
        if vis:
            if not in_round:
                in_round = True
                round_start_s = idx / fps
                ys = []
                scores = []
            miss_hud_streak = 0
            m = marker_centroid_norm(norm)
            ys.append(None if m is None else m[1])
            # Read score every 5 frames to save time
            sc = reader.read(norm) if (idx % 5 == 0) else None
            scores.append(sc)
        else:
            if in_round:
                miss_hud_streak += 1
                if miss_hud_streak >= int(fps * 0.5):
                    valid_sc = [s for s in scores if s is not None]
                    rounds.append(
                        {
                            "round_idx": len(rounds) + 1,
                            "start_s": round(round_start_s, 2),
                            "end_s": round(idx / fps, 2),
                            "max_score": max(valid_sc) if valid_sc else None,
                            "physics": extract_jump_cycles(ys, fps, scores),
                        }
                    )
                    in_round = False
                    miss_hud_streak = 0
        idx += 1
    if in_round:
        valid_sc = [s for s in scores if s is not None]
        rounds.append(
            {
                "round_idx": len(rounds) + 1,
                "start_s": round(round_start_s, 2),
                "end_s": round(idx / fps, 2),
                "max_score": max(valid_sc) if valid_sc else None,
                "physics": extract_jump_cycles(ys, fps, scores),
            }
        )
    cap.release()
    return {
        "file": path.name,
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "frames": total,
        "duration_s": round(total / fps, 2),
        "rounds": rounds,
    }


def scan_video_rounds_coarse(path: Path, reader: HudScoreReader, step_s: float = 1.0) -> dict:
    """Coarse scan every step_s seconds to catalog rounds & max HUD scores."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"error": f"Cannot open {path}"}
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, int(round(fps * step_s)))

    rounds = []
    in_round = False
    cur_scores = []
    r_start = 0.0
    for fidx in range(0, total, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
        ok, frame = cap.read()
        if not ok:
            break
        norm = cv2.resize(frame, (960, 540)) if (w, h) != (960, 540) else frame
        vis = RoundGate.gameplay_visible(norm)
        if vis:
            if not in_round:
                in_round = True
                r_start = fidx / fps
                cur_scores = []
            sc = reader.read(norm)
            if sc is not None:
                cur_scores.append((round(fidx / fps, 1), sc))
        elif in_round:
            rounds.append(
                {
                    "round_idx": len(rounds) + 1,
                    "start_s": round(r_start, 1),
                    "end_s": round(fidx / fps, 1),
                    "max_score": max((s for _, s in cur_scores), default=None),
                    "last_scores": cur_scores[-5:],
                }
            )
            in_round = False
    if in_round:
        rounds.append(
            {
                "round_idx": len(rounds) + 1,
                "start_s": round(r_start, 1),
                "end_s": round(total / fps, 1),
                "max_score": max((s for _, s in cur_scores), default=None),
                "last_scores": cur_scores[-5:],
            }
        )
    cap.release()
    return {
        "file": path.name,
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "frames": total,
        "duration_s": round(total / fps, 2),
        "rounds": rounds,
    }


def main() -> None:
    reader = HudScoreReader()
    mp4s = sorted(VIDEOS_DIR.glob("*.mp4"))
    out = {}
    for p in mp4s:
        if p.name.startswith(("02_", "03_")):
            out[p.name] = scan_video_physics(p, reader)
        else:
            out[p.name] = scan_video_rounds_coarse(p, reader, step_s=1.0)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Video Analysis Summary ===")
    for name, r in out.items():
        print(f"[{name}] {r['width']}x{r['height']} @{r['fps']}fps dur={r['duration_s']}s rounds={len(r['rounds'])}")
        for rd in r["rounds"]:
            if "physics" in rd:
                ph = rd["physics"]
                print(
                    f"  R{rd['round_idx']} ({rd['start_s']}-{rd['end_s']}s) max_hud={rd['max_score']} "
                    f"cycles={ph.get('cycles')} air_ms={ph.get('all_air_ms_pcts')} h_px={ph.get('all_height_px540_pcts')}"
                )
                if ph.get("bottom_25pct_low_jumps") and ph.get("top_25pct_high_jumps"):
                    lo = ph["bottom_25pct_low_jumps"]
                    hi = ph["top_25pct_high_jumps"]
                    print(
                        f"    low25%: air_p50={lo['air_ms_p50']}ms h_p50={lo['height_px_p50']}px | "
                        f"high25%: air_p50={hi['air_ms_p50']}ms h_p50={hi['height_px_p50']}px"
                    )
            else:
                print(f"  R{rd['round_idx']} ({rd['start_s']}-{rd['end_s']}s) max_hud={rd['max_score']}")
    print(f"Saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
