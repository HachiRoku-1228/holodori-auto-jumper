"""Offline A/B replay harness over recorded Holodori-Auto diagnostics.json traces."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
JUMP_ROPE_DIR = ROOT / "components" / "jump_rope"
if str(JUMP_ROPE_DIR) not in sys.path:
    sys.path.insert(0, str(JUMP_ROPE_DIR))

from controller.policy import ArcCarryPolicy  # noqa: E402
from detector import Observation  # noqa: E402
from timing_control import control_config  # noqa: E402

VIDEOS_DIR = Path(r"D:\Holodori_JumpingRope\Holodori-videos")


def make_policy(name: str):
    cfg = control_config(0.5)
    if name == "baseline":
        return ArcCarryPolicy("jump-rope", cfg)
    if name == "v01":
        from controller.fsm_policy import OptimizedJumpPolicy
        return OptimizedJumpPolicy("jump-rope", cfg)
    if name == "v01_fsm_only":
        from controller.fsm_policy import OptimizedJumpPolicy
        return OptimizedJumpPolicy("jump-rope", cfg, enable_dropout_carry=False, enable_late_rescue=False)
    if name == "v02":
        from controller.kalman_phase import V02KalmanPolicy
        return V02KalmanPolicy("jump-rope", cfg)
    raise ValueError(f"Unknown policy: {name}")


def pct(vals: list[float]) -> dict:
    if not vals:
        return {"n": 0, "p50": None, "p95": None, "p99": None, "max": None}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "n": int(arr.size),
        "p50": round(float(np.percentile(arr, 50)), 3),
        "p95": round(float(np.percentile(arr, 95)), 3),
        "p99": round(float(np.percentile(arr, 99)), 3),
        "max": round(float(arr.max()), 3),
    }


def _to_obs(entry: dict) -> Observation:
    feats_raw = (entry.get("diagnostic") or {}).get("features")
    if feats_raw is None:
        feats = np.full(4, np.nan, dtype=float)
    else:
        feats = np.array([np.nan if v is None else float(v) for v in feats_raw], dtype=float)
    rope = tuple(entry["rope_xyxy"]) if entry.get("rope_xyxy") is not None else None
    marker = tuple(entry["marker_xyxy"]) if entry.get("marker_xyxy") is not None else None
    # Clamp marker inside (960, 540) to avoid floating-point rounding out of bounds
    if marker is not None:
        x0, y0, x1, y1 = marker
        x0 = max(0.0, min(959.0, float(x0)))
        y0 = max(0.0, min(539.0, float(y0)))
        x1 = max(x0 + 1e-3, min(960.0, float(x1)))
        y1 = max(y0 + 1e-3, min(540.0, float(y1)))
        marker = (x0, y0, x1, y1)
    return Observation(
        features=feats,
        valid=np.isfinite(feats),
        rope_xyxy=rope,
        marker_xyxy=marker,
        detections=np.empty((0, 6), np.float32),
        timings_ms=entry.get("model_timings_ms") or {},
    )


def replay_trace(diag_path: Path, policy_name: str) -> dict:
    data = json.loads(diag_path.read_text(encoding="utf-8"))
    events = data["events"]
    obs_round = [e for e in events if e.get("type") == "observation" and e.get("phase") == "round"]
    round_diag = next((e for e in events if e.get("type") == "round_diagnostics"), {})
    failure_events = round_diag.get("failure_events", [])
    loss_obs_ids = {f["observation"] for f in failure_events if f["reason"] == "heart_loss"}

    # Recorded baseline clicked timestamps
    rec_clicks = [e for e in obs_round if e.get("clicked")]
    rec_click_ns = [e["capture_ns"] for e in rec_clicks]

    policy = make_policy(policy_name)
    shape = (540, 960)
    prev_stamp = None
    last_hearts = None
    policy_clicks = []
    ctrl_ms = []
    anomalies = []
    prev_jump_ns = None

    for e in obs_round:
        stamp = int(e["capture_ns"])
        if prev_stamp is not None and stamp - prev_stamp > 500_000_000:
            policy.invalidate_observation()
        prev_stamp = stamp

        hearts = e.get("hearts")
        if hearts is not None:
            if last_hearts is not None and hearts < last_hearts:
                policy.mark_loss(stamp)
            last_hearts = hearts

        model_ns = int((e.get("model_ms") or 8.5) * 1e6)
        now_ns = stamp + model_ns
        obs = _to_obs(e)

        t0 = time.perf_counter_ns()
        dec = policy.observe(obs, stamp, shape, now_ns=now_ns)
        t1 = time.perf_counter_ns()
        ctrl_ms.append((t1 - t0) / 1e6)

        if dec.jump:
            down_ns = now_ns + 1_500_000
            dt_prev_ms = None if prev_jump_ns is None else (down_ns - prev_jump_ns) / 1e6
            if dt_prev_ms is not None and dt_prev_ms < 350.0:
                anomalies.append({"t": e["t"], "kind": "dt_under_350ms", "dt_ms": round(dt_prev_ms, 1), "reason": dec.reason})
            if not dec.ready:
                anomalies.append({"t": e["t"], "kind": "not_ready", "reason": dec.reason})
            if dec.reason == "floor_reservation_due" and (policy.last_diagnostic or {}).get("event_center_ms", 0) > 400:
                anomalies.append({"t": e["t"], "kind": "early_floor_res", "ec_ms": policy.last_diagnostic.get("event_center_ms")})
            policy.commit_jump(down_ns)
            prev_jump_ns = down_ns
            policy_clicks.append(
                {
                    "fid": e["frame_id"],
                    "obs": e.get("observation"),
                    "t": e["t"],
                    "capture_ns": stamp,
                    "reason": dec.reason,
                    "family": (policy.last_diagnostic or {}).get("family"),
                    "ec_ms": (policy.last_diagnostic or {}).get("event_center_ms"),
                    "hold_ms": getattr(dec, "hold_ms", 25.0),
                }
            )

    # Match policy clicks to recorded clicks within +-80ms
    matched_deltas_ms = []
    used_rec = set()
    for pc in policy_clicks:
        best_i = None
        best_abs = 1e18
        for i, r_ns in enumerate(rec_click_ns):
            if i in used_rec:
                continue
            d_ms = (pc["capture_ns"] - r_ns) / 1e6
            if abs(d_ms) <= 80.0 and abs(d_ms) < best_abs:
                best_abs = abs(d_ms)
                best_i = i
        if best_i is not None:
            used_rec.add(best_i)
            matched_deltas_ms.append((pc["capture_ns"] - rec_click_ns[best_i]) / 1e6)

    # Evaluate failure windows: check policy clicks in [fe_t - 0.8s, fe_t]
    fail_window_results = []
    for fe in failure_events:
        fe_t = fe["t"]
        rec_in_win = [c for c in rec_clicks if fe_t - 0.8 <= c["t"] <= fe_t]
        pol_in_win = [c for c in policy_clicks if fe_t - 0.8 <= c["t"] <= fe_t]
        fail_window_results.append(
            {
                "reason": fe["reason"],
                "t": round(fe_t, 3),
                "rec_jumps": [(round(c["t"], 3), c.get("decision")) for c in rec_in_win],
                "pol_jumps": [(round(c["t"], 3), c["reason"], round(c["ec_ms"] or 0, 1)) for c in pol_in_win],
            }
        )

    return {
        "trace": diag_path.parent.name,
        "policy": policy_name,
        "recorded_taps": len(rec_clicks),
        "policy_taps": len(policy_clicks),
        "matched_taps": len(matched_deltas_ms),
        "match_pct": round(100.0 * len(matched_deltas_ms) / max(1, len(rec_clicks)), 2),
        "delta_ms": pct(matched_deltas_ms),
        "anomalies": len(anomalies),
        "anomaly_details": anomalies[:10],
        "ctrl_cpu_ms": pct(ctrl_ms),
        "hold_ms_stats": pct([c["hold_ms"] for c in policy_clicks]),
        "failure_windows": fail_window_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--policies", nargs="+", default=["baseline"])
    parser.add_argument("--out", type=Path, default=ROOT / "analysis_out" / "replay_ab.json")
    args = parser.parse_args()

    diag_files = sorted(p / "diagnostics.json" for p in VIDEOS_DIR.iterdir() if p.is_dir() and (p / "diagnostics.json").is_file())
    all_res = []
    for df in diag_files:
        for pol in args.policies:
            res = replay_trace(df, pol)
            all_res.append(res)
            print(
                f"[{res['trace']:18s} | {pol:12s}] rec={res['recorded_taps']:3d} pol={res['policy_taps']:3d} "
                f"match={res['matched_taps']:3d}({res['match_pct']:5.1f}%) anom={res['anomalies']} "
                f"d_p50={res['delta_ms']['p50']}ms cpu_p95={res['ctrl_cpu_ms']['p95']}ms"
            )
            for fw in res["failure_windows"]:
                if fw["rec_jumps"] != [(t, d) for t, d, _ in fw["pol_jumps"]]:
                    print(f"    FW {fw['reason']}@{fw['t']}s: rec={fw['rec_jumps']} -> pol={fw['pol_jumps']}")
            if res["anomaly_details"]:
                print(f"    anomalies: {res['anomaly_details'][:5]}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(all_res, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
