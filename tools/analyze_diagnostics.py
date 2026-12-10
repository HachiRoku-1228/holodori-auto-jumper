"""Forensic analyzer for Holodori-Auto jump_rope diagnostics.json & screenshots."""
from __future__ import annotations

from collections import Counter, defaultdict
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

VIDEOS_DIR = Path(os.environ.get("HOLODORI_VIDEOS_DIR") or str(ROOT / "videos"))
OUT_PATH = ROOT / "analysis_out" / "diagnostics_summary.json"


def imread_unicode(path: Path) -> np.ndarray | None:
    if not path.is_file():
        return None
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def pct_stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "p50": None, "p95": None, "p99": None, "max": None, "min": None}
    arr = np.asarray(values, dtype=np.float64)
    return {
        "n": int(arr.size),
        "p50": round(float(np.percentile(arr, 50)), 3),
        "p95": round(float(np.percentile(arr, 95)), 3),
        "p99": round(float(np.percentile(arr, 99)), 3),
        "max": round(float(arr.max()), 3),
        "min": round(float(arr.min()), 3),
    }


def streak_histogram(flags: list[bool], timestamps_ns: list[int]) -> dict:
    """Compute consecutive False (missing) streaks in frames and ms."""
    buckets = Counter()
    streaks = []
    cur = 0
    start_idx = 0
    for i, ok in enumerate(flags):
        if not ok:
            if cur == 0:
                start_idx = i
            cur += 1
        else:
            if cur > 0:
                dur_ms = (timestamps_ns[i] - timestamps_ns[max(0, start_idx - 1)]) / 1e6
                streaks.append((cur, dur_ms, start_idx, i - 1))
                cur = 0
    if cur > 0:
        dur_ms = (timestamps_ns[-1] - timestamps_ns[max(0, start_idx - 1)]) / 1e6
        streaks.append((cur, dur_ms, start_idx, len(flags) - 1))

    for length, _, _, _ in streaks:
        if length == 1:
            buckets["1"] += 1
        elif length == 2:
            buckets["2"] += 1
        elif length == 3:
            buckets["3"] += 1
        elif 4 <= length <= 5:
            buckets["4-5"] += 1
        elif 6 <= length <= 10:
            buckets["6-10"] += 1
        else:
            buckets["11+"] += 1

    max_frames = max((s[0] for s in streaks), default=0)
    max_ms = max((s[1] for s in streaks), default=0.0)
    return {
        "total_missing_frames": sum(not f for f in flags),
        "streak_count": len(streaks),
        "buckets": dict(buckets),
        "max_streak_frames": int(max_frames),
        "max_streak_ms": round(float(max_ms), 2),
        "top_streaks": [
            {"frames": s[0], "ms": round(s[1], 1), "start_idx": s[2], "end_idx": s[3]}
            for s in sorted(streaks, key=lambda x: (-x[0], -x[1]))[:5]
        ],
    }


def analyze_session(diag_dir: Path, reader: HudScoreReader) -> dict:
    diag_path = diag_dir / "diagnostics.json"
    data = json.loads(diag_path.read_text(encoding="utf-8"))
    events = data["events"]

    obs_round = [e for e in events if e.get("type") == "observation" and e.get("phase") == "round"]
    obs_all = [e for e in events if e.get("type") == "observation"]
    native_inputs = [e for e in events if e.get("type") == "native_input"]
    round_diag = next((e for e in events if e.get("type") == "round_diagnostics"), {})
    round_fin = next((e for e in events if e.get("type") == "round_finished"), {})
    model_ready = next((e for e in events if e.get("type") == "model_initialization_ready"), {})

    # Read HUD scores from retained screenshots
    hud_samples = []
    for shot_info in round_diag.get("screenshots", []):
        raw_rel = shot_info["files"][0]
        img = imread_unicode(diag_dir / raw_rel)
        if img is not None:
            norm = cv2.resize(img, (960, 540)) if img.shape[:2] != (540, 960) else img
            score = reader.read(norm)
            hud_samples.append({"obs": shot_info["observation"], "t": shot_info["t"], "score": score, "file": raw_rel})

    failure_hud_samples = []
    for fw in round_diag.get("failure_window", []):
        img = imread_unicode(diag_dir / fw["path"])
        if img is not None:
            norm = cv2.resize(img, (960, 540)) if img.shape[:2] != (540, 960) else img
            score = reader.read(norm)
            if score is not None:
                failure_hud_samples.append({"obs": fw["observation"], "t": fw["t"], "score": score})

    # Map frame_id -> observation
    by_fid = {e["frame_id"]: e for e in obs_round if "frame_id" in e}

    # Timings
    obs_gaps = []
    for i in range(1, len(obs_round)):
        obs_gaps.append((obs_round[i]["capture_ns"] - obs_round[i - 1]["capture_ns"]) / 1e6)

    timing_summary = {
        "capture_ms": pct_stats([e["capture_ms"] for e in obs_round if isinstance(e.get("capture_ms"), (int, float))]),
        "model_ms": pct_stats([e["model_ms"] for e in obs_round if isinstance(e.get("model_ms"), (int, float))]),
        "control_ms": pct_stats([e["control_ms"] for e in obs_round if isinstance(e.get("control_ms"), (int, float))]),
        "capture_return_to_decision_ms": pct_stats(
            [e["capture_return_to_decision_ms"] for e in obs_round if isinstance(e.get("capture_return_to_decision_ms"), (int, float))]
        ),
        "observation_gap_ms": pct_stats(obs_gaps),
        "native_down_call_ms": pct_stats(
            [
                (e["native_return_ns"] - e["native_call_ns"]) / 1e6
                for e in native_inputs
                if e.get("command") == "down" and e.get("native_call_ns") is not None
            ]
        ),
    }

    # Detection rates overall & by time phase
    t0 = obs_round[0]["t"] if obs_round else 0.0
    phase_buckets = defaultdict(list)
    for e in obs_round:
        dt_s = e["t"] - t0
        if dt_s < 60:
            b = "000-060s"
        elif dt_s < 120:
            b = "060-120s"
        elif dt_s < 180:
            b = "120-180s"
        else:
            b = "180s+"
        phase_buckets[b].append(e)

    phase_detection = {}
    for b, items in sorted(phase_buckets.items()):
        n = len(items)
        rope_ok = sum(e.get("rope_xyxy") is not None for e in items)
        marker_ok = sum(e.get("marker_xyxy") is not None for e in items)
        unobs = sum(e.get("decision") == "no_supported_observation" for e in items)
        ambig = sum(e.get("decision") == "mode_ambiguous" for e in items)
        phase_detection[b] = {
            "frames": n,
            "rope_det_pct": round(100.0 * rope_ok / n, 2),
            "marker_det_pct": round(100.0 * marker_ok / n, 2),
            "no_supported_obs": unobs,
            "mode_ambiguous": ambig,
        }

    # Dropout streaks
    rope_flags = [e.get("rope_xyxy") is not None for e in obs_round]
    marker_flags = [e.get("marker_xyxy") is not None for e in obs_round]
    cap_ns = [e["capture_ns"] for e in obs_round]
    rope_streaks = streak_histogram(rope_flags, cap_ns)
    marker_streaks = streak_histogram(marker_flags, cap_ns)

    # Extra input localization
    downs = [e for e in native_inputs if e.get("command") == "down"]
    ups = [e for e in native_inputs if e.get("command") == "up"]
    ups_by_fid = {e["frame_id"]: e for e in ups}

    tap_records = []
    prev_down_ns = None
    for idx, d in enumerate(downs):
        fid = d["frame_id"]
        obs = by_fid.get(fid, {})
        diag = obs.get("diagnostic", {})
        pol = obs.get("policy", {})
        u = ups_by_fid.get(fid)
        dt_prev_ms = None if prev_down_ns is None else (d["native_return_ns"] - prev_down_ns) / 1e6
        prev_down_ns = d["native_return_ns"]
        hold_ms = None if u is None else (u["native_return_ns"] - d["native_return_ns"]) / 1e6
        freq = pol.get("frequency_hz")
        family = diag.get("family")
        expected_passage_ms = None
        if freq and freq > 0:
            expected_passage_ms = (1000.0 / freq) * (0.5 if family == "floor" else 1.0)
        tap_records.append(
            {
                "tap_idx": idx + 1,
                "frame_id": fid,
                "t": obs.get("t"),
                "hearts": obs.get("hearts"),
                "decision": obs.get("decision"),
                "player_state": pol.get("player_state"),
                "ready": obs.get("ready"),
                "mode": pol.get("mode"),
                "family": family,
                "freq_hz": round(freq, 4) if freq else None,
                "armed": diag.get("armed"),
                "passage_seen": diag.get("passage_seen_since_down"),
                "event_center_ms": round(diag["event_center_ms"], 2) if diag.get("event_center_ms") is not None else None,
                "dt_prev_ms": round(dt_prev_ms, 2) if dt_prev_ms is not None else None,
                "expected_passage_ms": round(expected_passage_ms, 1) if expected_passage_ms else None,
                "hold_ms": round(hold_ms, 2) if hold_ms is not None else None,
                "floor_res": diag.get("floor_reservation"),
                "arc_res": diag.get("arc_reservation"),
            }
        )

    # Identify failure events & windows
    failure_events = round_diag.get("failure_events", [])
    failure_analyses = []
    for fe in failure_events:
        fe_t = fe["t"]
        win = [e for e in obs_round if fe_t - 1.5 <= e["t"] <= fe_t + 0.3]
        if not win:
            win = [e for e in obs_all if fe_t - 1.5 <= e["t"] <= fe_t + 0.3]
        taps_in_win = [tr for tr in tap_records if tr["t"] is not None and fe_t - 1.5 <= tr["t"] <= fe_t + 0.3]
        prior_taps = [tr for tr in tap_records if tr["t"] is not None and tr["t"] <= fe_t]
        last_tap = prior_taps[-1] if prior_taps else None
        reasons_in_win = Counter(e.get("decision") for e in win)
        rope_miss_win = sum(e.get("rope_xyxy") is None for e in win if e.get("phase") == "round")
        marker_miss_win = sum(e.get("marker_xyxy") is None for e in win if e.get("phase") == "round")
        states_win = Counter((e.get("policy") or {}).get("player_state") for e in win if e.get("phase") == "round")
        # Nearest HUD score
        hud_near = [h for h in failure_hud_samples if abs(h["t"] - fe_t) <= 1.0]
        # Last 10 round frames before fe_t
        pre_frames = [e for e in obs_round if fe_t - 0.6 <= e["t"] <= fe_t][-12:]
        compact_tail = [
            {
                "fid": e["frame_id"],
                "t": round(e["t"], 3),
                "h": e.get("hearts"),
                "r": e.get("rope_xyxy") is not None,
                "m": e.get("marker_xyxy") is not None,
                "rdy": e.get("ready"),
                "st": (e.get("policy") or {}).get("player_state"),
                "fam": (e.get("diagnostic") or {}).get("family"),
                "armed": (e.get("diagnostic") or {}).get("armed"),
                "ec_ms": round((e.get("diagnostic") or {}).get("event_center_ms", 0.0), 1),
                "dec": e.get("decision"),
                "clk": e.get("clicked"),
            }
            for e in pre_frames
        ]
        failure_analyses.append(
            {
                "reason": fe["reason"],
                "t": fe_t,
                "observation": fe["observation"],
                "hud_scores_near": hud_near[-3:],
                "last_tap_before_loss": last_tap,
                "taps_in_window": taps_in_win,
                "window_frames": len(win),
                "rope_missing_in_win": rope_miss_win,
                "marker_missing_in_win": marker_miss_win,
                "decision_counts": dict(reasons_in_win),
                "player_states": dict(states_win),
                "pre_loss_frames": compact_tail,
            }
        )

    # Anomaly detection on taps
    anomalies = []
    for tr in tap_records:
        flags = []
        if tr["tap_idx"] == 1:
            flags.append("opening_takeover_test")
        if tr["dt_prev_ms"] is not None:
            if tr["dt_prev_ms"] < 420:
                flags.append(f"short_dt({tr['dt_prev_ms']}ms)")
            if tr["expected_passage_ms"] and tr["dt_prev_ms"] < 0.65 * tr["expected_passage_ms"]:
                flags.append(f"sub_passage_dt({tr['dt_prev_ms']}/{tr['expected_passage_ms']}ms)")
        if tr["decision"] in ("floor_reservation_due", "arc_reservation_due"):
            flags.append(tr["decision"])
        if tr["armed"] is False:
            flags.append("unarmed_fire")
        if not tr["ready"] or tr["player_state"] != "grounded":
            flags.append(f"not_grounded({tr['player_state']})")
        # Check proximity to any failure event
        for fe in failure_events:
            if tr["t"] is not None and -0.5 <= (tr["t"] - fe["t"]) <= 1.2:
                flags.append(f"near_{fe['reason']}@{fe['t']:.2f}s(dt={tr['t']-fe['t']:+.3f}s)")
        if flags:
            anomalies.append({**tr, "flags": flags})

    valid_hud = [h["score"] for h in hud_samples if h["score"] is not None]
    valid_fw_hud = [h["score"] for h in failure_hud_samples if h["score"] is not None]
    final_hud = max(valid_hud + valid_fw_hud) if (valid_hud or valid_fw_hud) else None

    return {
        "name": diag_dir.name,
        "backend": (model_ready.get("runtime") or {}).get("backend"),
        "stop_reason": (round_fin.get("stop_reason")),
        "tap_count": round_fin.get("inputs"),
        "final_hud_score": final_hud,
        "hud_samples_tail": hud_samples[-5:],
        "duration_s": round_diag.get("recording", {}).get("capture_duration"),
        "observed_fps": round(round_diag.get("recording", {}).get("observed_fps", 0), 2),
        "decision_reasons": round_diag.get("recording", {}).get("decision_reasons", {}),
        "counts": round_diag.get("recording", {}).get("counts", {}),
        "timings": timing_summary,
        "phase_detection": phase_detection,
        "rope_streaks": rope_streaks,
        "marker_streaks": marker_streaks,
        "tap_dt_stats_ms": pct_stats([tr["dt_prev_ms"] for tr in tap_records if tr["dt_prev_ms"] is not None]),
        "tap_hold_stats_ms": pct_stats([tr["hold_ms"] for tr in tap_records if tr["hold_ms"] is not None]),
        "first_3_taps": tap_records[:3],
        "last_5_taps": tap_records[-5:],
        "flagged_taps": anomalies,
        "failure_analyses": failure_analyses,
    }


def main() -> None:
    reader = HudScoreReader()
    dirs = sorted(p for p in VIDEOS_DIR.iterdir() if p.is_dir() and (p / "diagnostics.json").is_file())
    results = {}
    for d in dirs:
        results[d.name] = analyze_session(d, reader)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    # Print compact terminal summary
    print("=== Diagnostics Summary ===")
    for name, r in results.items():
        c = r["counts"]
        n_obs = max(1, c.get("game_observations", 1))
        rope_pct = 100.0 * c.get("rope_detected", 0) / n_obs
        mark_pct = 100.0 * c.get("marker_detected", 0) / n_obs
        print(
            f"[{name}] taps={r['tap_count']} hud={r['final_hud_score']} dur={r['duration_s']:.1f}s "
            f"fps={r['observed_fps']} rope={rope_pct:.2f}% marker={mark_pct:.2f}% "
            f"max_rope_miss={r['rope_streaks']['max_streak_frames']}f({r['rope_streaks']['max_streak_ms']}ms)"
        )
        t = r["timings"]
        print(
            f"  lat(p50/p95/max ms): cap={t['capture_ms']['p50']}/{t['capture_ms']['p95']}/{t['capture_ms']['max']} "
            f"mod={t['model_ms']['p50']}/{t['model_ms']['p95']}/{t['model_ms']['max']} "
            f"ctrl={t['control_ms']['p50']}/{t['control_ms']['p95']}/{t['control_ms']['max']} "
            f"e2e={t['capture_return_to_decision_ms']['p50']}/{t['capture_return_to_decision_ms']['p95']}/{t['capture_return_to_decision_ms']['max']}"
        )
        print(f"  rope_streaks={r['rope_streaks']['buckets']} marker_streaks={r['marker_streaks']['buckets']}")
        print(f"  flagged_taps={len(r['flagged_taps'])}: " + ", ".join(f"#{x['tap_idx']}@{x['t']:.2f}s({x['flags']})" for x in r["flagged_taps"]))
        for fa in r["failure_analyses"]:
            print(
                f"  FAIL {fa['reason']} @t={fa['t']:.3f}s hud={fa['hud_scores_near'][-1]['score'] if fa['hud_scores_near'] else '?'} "
                f"rope_miss={fa['rope_missing_in_win']} marker_miss={fa['marker_missing_in_win']} "
                f"last_tap={fa['last_tap_before_loss']['t'] if fa['last_tap_before_loss'] else None}"
            )
    print(f"Saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
