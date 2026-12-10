"""Offline A/B replay harness over recorded Holodori-Auto diagnostics.json traces."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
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
from turner_vfx import TurnerVfxState  # noqa: E402

VIDEOS_DIR = Path(os.environ.get("HOLODORI_VIDEOS_DIR") or str(ROOT.parent / "Holodori-videos"))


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


def _round_events(diag_path: Path) -> list[dict]:
    """Split a diagnostics.json into valid rounds with >=20 recorded clicks and >=500 observations."""
    data = json.loads(diag_path.read_text(encoding="utf-8"))
    events = data["events"]
    has_round_field = any(e.get("round") is not None for e in events if e.get("type") == "observation")
    if not has_round_field:
        obs_round = [e for e in events if e.get("type") == "observation" and e.get("phase") == "round"]
        round_diag = next((e for e in events if e.get("type") == "round_diagnostics"), {})
        return [{"round_id": 1, "obs": obs_round, "failures": round_diag.get("failure_events", [])}]

    by_r: dict[int, dict] = {}
    for e in events:
        r = e.get("round")
        if r is None:
            continue
        rec = by_r.setdefault(int(r), {"obs": [], "failures": []})
        if e.get("type") == "observation" and e.get("phase") == "round":
            rec["obs"].append(e)
        elif e.get("type") == "round_diagnostics":
            rec["failures"] = e.get("failure_events", [])

    valid = []
    for r in sorted(by_r):
        obs = by_r[r]["obs"]
        clicks = sum(1 for o in obs if o.get("clicked"))
        if len(obs) >= 500 and clicks >= 20:
            valid.append({"round_id": r, "obs": obs, "failures": by_r[r]["failures"]})
    return valid


def replay_round(trace_name: str, obs_round: list[dict], failure_events: list[dict], policy_name: str) -> dict:
    # Recorded baseline/live clicked timestamps
    rec_clicks = [e for e in obs_round if e.get("clicked")]
    rec_click_ns = [e["capture_ns"] for e in rec_clicks]

    policy = make_policy(policy_name)
    shape = (540, 960)
    prev_stamp = None
    last_hearts = None
    prev_player_state = None
    prev_floor_phase = None
    policy_clicks = []
    ctrl_ms = []
    anomalies = []
    reason_counts: dict[str, int] = {}
    ground_wipe_outliers = 0
    floor_phase_teleports = 0
    prev_arc_ev_dist = None
    arc_phase_teleports = 0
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
        vfx_raw = e.get("turner_vfx")
        if isinstance(vfx_raw, dict) and hasattr(policy, "set_turner_vfx"):
            policy.set_turner_vfx(TurnerVfxState(**vfx_raw))

        t0 = time.perf_counter_ns()
        dec = policy.observe(obs, stamp, shape, now_ns=now_ns)
        t1 = time.perf_counter_ns()
        ctrl_ms.append((t1 - t0) / 1e6)

        if prev_player_state == "grounded" and dec.player_state == "locating_ground":
            ground_wipe_outliers += 1
        prev_player_state = dec.player_state

        fam = (policy.last_diagnostic or {}).get("family")
        if fam == "floor" and dec.phase is not None:
            if prev_floor_phase is not None:
                dph = abs(((float(dec.phase) - prev_floor_phase + 0.5) % 1.0) - 0.5)
                if dph > 0.18:
                    floor_phase_teleports += 1
            prev_floor_phase = float(dec.phase)
        else:
            prev_floor_phase = None

        if fam == "arc" and dec.phase is not None and dec.mode in policy.names:
            ev_p = float(policy.events[policy.names.index(dec.mode)][0])
            cur_d = (ev_p - float(dec.phase)) % 1.0
            if prev_arc_ev_dist is not None:
                dd = abs(((cur_d - prev_arc_ev_dist + 0.5) % 1.0) - 0.5)
                if dd > 0.14:
                    arc_phase_teleports += 1
            prev_arc_ev_dist = cur_d
        else:
            prev_arc_ev_dist = None

        if dec.jump:
            down_ns = now_ns + 1_500_000
            dt_prev_ms = None if prev_jump_ns is None else (down_ns - prev_jump_ns) / 1e6
            ec_ms = (policy.last_diagnostic or {}).get("event_center_ms")
            if dt_prev_ms is not None and dt_prev_ms < 350.0:
                anomalies.append({"t": e["t"], "kind": "dt_under_350ms", "dt_ms": round(dt_prev_ms, 1), "reason": dec.reason})
            if not dec.ready:
                anomalies.append({"t": e["t"], "kind": "not_ready", "reason": dec.reason})
            if dec.reason == "floor_reservation_due" and ec_ms is not None and ec_ms > 330.0:
                anomalies.append({"t": e["t"], "kind": "early_floor_res", "ec_ms": round(ec_ms, 1)})
            if dec.reason == "arc_reservation_due" and ec_ms is not None and ec_ms > 230.0:
                anomalies.append({"t": e["t"], "kind": "early_arc_res", "ec_ms": round(ec_ms, 1)})
            policy.commit_jump(down_ns)
            prev_jump_ns = down_ns
            reason_counts[dec.reason] = reason_counts.get(dec.reason, 0) + 1
            policy_clicks.append(
                {
                    "fid": e["frame_id"],
                    "obs": e.get("observation"),
                    "t": e["t"],
                    "capture_ns": stamp,
                    "reason": dec.reason,
                    "family": (policy.last_diagnostic or {}).get("family"),
                    "ec_ms": ec_ms,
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
        "trace": trace_name,
        "policy": policy_name,
        "recorded_taps": len(rec_clicks),
        "policy_taps": len(policy_clicks),
        "matched_taps": len(matched_deltas_ms),
        "match_pct": round(100.0 * len(matched_deltas_ms) / max(1, len(rec_clicks)), 2),
        "delta_ms": pct(matched_deltas_ms),
        "anomalies": len(anomalies),
        "anomaly_counts": {
            "early_floor_res": sum(1 for a in anomalies if a["kind"] == "early_floor_res"),
            "early_arc_res": sum(1 for a in anomalies if a["kind"] == "early_arc_res"),
            "dt_under_350ms": sum(1 for a in anomalies if a["kind"] == "dt_under_350ms"),
            "not_ready": sum(1 for a in anomalies if a["kind"] == "not_ready"),
        },
        "ground_wipe_outliers": ground_wipe_outliers,
        "floor_phase_teleports": floor_phase_teleports,
        "arc_phase_teleports": arc_phase_teleports,
        "reason_counts": reason_counts,
        "anomaly_details": anomalies[:10],
        "ctrl_cpu_ms": pct(ctrl_ms),
        "hold_ms_stats": pct([c["hold_ms"] for c in policy_clicks]),
        "failure_windows": fail_window_results,
    }


def _worker_replay(task: tuple[Path, int, str, str]) -> dict:
    df, round_id, trace_name, pol = task
    rounds = _round_events(df)
    rinfo = next(r for r in rounds if r["round_id"] == round_id)
    return replay_round(trace_name, rinfo["obs"], rinfo["failures"], pol)


def _worker_file(task: tuple[Path, list[str]]) -> list[dict]:
    df, policies = task
    rel_dir = df.parent.relative_to(VIDEOS_DIR)
    trace_prefix = str(rel_dir).replace("\\", "/")
    rounds = _round_events(df)
    multi = len(rounds) > 1 or "/" in trace_prefix
    out: list[dict] = []
    for rinfo in rounds:
        trace_name = f"{trace_prefix}#R{rinfo['round_id']}" if multi else trace_prefix
        for pol in policies:
            out.append(replay_round(trace_name, rinfo["obs"], rinfo["failures"], pol))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--policies", nargs="+", default=["baseline"])
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    parser.add_argument("--videos-dir", type=Path, default=VIDEOS_DIR)
    parser.add_argument("--out", type=Path, default=ROOT / "analysis_out" / "replay_ab.json")
    args = parser.parse_args()

    diag_files = sorted(
        p for p in args.videos_dir.rglob("diagnostics.json")
        if "20261130-222306" not in str(p)
    )
    tasks: list[tuple[Path, list[str]]] = [(df, list(args.policies)) for df in diag_files]

    if args.workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            nested = list(pool.map(_worker_file, tasks))
    else:
        nested = [_worker_file(t) for t in tasks]
    all_res = [r for sub in nested for r in sub]

    agg: dict[str, dict] = {}
    for res in all_res:
        trace_name = res["trace"]
        pol = res["policy"]
        ac = res["anomaly_counts"]
        st = agg.setdefault(pol, {"rounds": 0, "early_floor": 0, "early_arc": 0, "dt_lt350": 0, "wipes": 0, "floor_tp": 0, "arc_tp": 0, "matches": [], "cpu95": []})
        st["rounds"] += 1
        st["early_floor"] += ac["early_floor_res"]
        st["early_arc"] += ac["early_arc_res"]
        st["dt_lt350"] += ac["dt_under_350ms"]
        st["wipes"] += res["ground_wipe_outliers"]
        st["floor_tp"] += res["floor_phase_teleports"]
        st["arc_tp"] += res["arc_phase_teleports"]
        st["matches"].append(res["match_pct"])
        if res["ctrl_cpu_ms"]["p95"] is not None:
            st["cpu95"].append(res["ctrl_cpu_ms"]["p95"])
        print(
            f"[{trace_name:42s} | {pol:8s}] rec={res['recorded_taps']:3d} pol={res['policy_taps']:3d} "
            f"match={res['match_pct']:5.1f}% anom={res['anomalies']} wipe={res['ground_wipe_outliers']} ftp={res['floor_phase_teleports']:2d} atp={res['arc_phase_teleports']:2d} "
            f"d_p50={res['delta_ms']['p50']}ms cpu95={res['ctrl_cpu_ms']['p95']}ms"
        )
        for fw in res["failure_windows"]:
            if fw["rec_jumps"] != [(t, d) for t, d, _ in fw["pol_jumps"]]:
                print(f"    FW {fw['reason']}@{fw['t']}s: rec={fw['rec_jumps']} -> pol={fw['pol_jumps']}")
        if res["anomaly_details"]:
            print(f"    anomalies: {res['anomaly_details'][:4]}")

    print("\n=== AGGREGATE SUMMARY ===")
    for pol, st in agg.items():
        min_m = min(st["matches"]) if st["matches"] else 0.0
        max_cpu = max(st["cpu95"]) if st["cpu95"] else 0.0
        print(
            f"  {pol:10s} | rounds={st['rounds']:2d} | early_floor={st['early_floor']:2d} | early_arc={st['early_arc']:2d} "
            f"| dt<350={st['dt_lt350']:2d} | wipes={st['wipes']:2d} | floor_tp={st['floor_tp']:3d} | arc_tp={st['arc_tp']:3d} | min_match={min_m:.1f}% | max_cpu95={max_cpu:.2f}ms"
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(all_res, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
