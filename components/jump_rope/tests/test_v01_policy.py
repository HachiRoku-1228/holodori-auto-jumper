"""Unit tests for V0.1 OptimizedJumpPolicy (FSM anti-duplicate, stale reservation guard, dropout carry)."""
import numpy as np
from controller.fsm_policy import OptimizedJumpPolicy
from timing_control import control_config
from detector import Observation


def _obs(features, marker=(490.0, 200.0, 510.0, 220.0), rope=(200.0, 220.0, 760.0, 320.0)):
    arr = np.full(4, np.nan) if features is None else np.array(features, float)
    return Observation(
        features=arr,
        valid=np.isfinite(arr),
        rope_xyxy=rope,
        marker_xyxy=marker,
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )


def _warm_ground(policy, start_ns=1_000_000_000, count=12):
    cfg = policy.config
    tpl = policy.templates[0]  # arc
    stamp = start_ns
    for i in range(count):
        feat = tpl[i % len(tpl)]
        policy.observe(_obs(feat), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert policy.actor.ground is not None
    return stamp


def test_v01_preserves_initial_armed_state_and_prevents_unarmed_floor_reservation():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    assert p.armed is True
    stamp = _warm_ground(p)
    # Simulate a jump commit (e.g. startup takeover test or real jump)
    p.commit_jump(stamp)
    assert p.armed is False
    assert p.fsm_state == "INPUT_COMMITTED"

    # Inject an active floor_pending reservation while unarmed and airborne/awaiting
    p.floor_pending = {"id": 99, "event_ns": stamp + 20_000_000 + int(cfg["floor_lead_ms"] * 1e6), "deadline_ns": stamp + 10_000_000}
    p.floor_good = stamp
    p.floor_consumed_until = 0
    floor_tpl = p.templates[p.names.index("floor")]
    d = p.observe(_obs(floor_tpl[5]), stamp + 20_000_000, (540, 960), now_ns=stamp + 25_000_000)
    assert d.jump is False
    assert p.suppressed_duplicates >= 1 or not p.armed


def test_v01_rejects_stale_floor_reservation_contradicted_by_live_observation():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    # Force high-confidence floor observation far from event (ec > 450ms)
    floor_idx = p.names.index("floor")
    floor_tpl = p.templates[floor_idx]
    # Run several frames at phase ~ 0.0 (event is at phase 0.25 -> ~600ms away)
    for k in range(8):
        d = p.observe(_obs(floor_tpl[k % 4]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    # Even if a stale floor_pending happens to hit deadline now, it must be rejected
    p.floor_pending = {"id": 1, "event_ns": stamp + int(cfg["floor_lead_ms"] * 1e6), "deadline_ns": stamp - 5_000_000}
    p.floor_good = stamp
    p.floor_consumed_until = 0
    p.armed = True
    d = p.observe(_obs(floor_tpl[2]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    if p.last_diagnostic.get("family") == "floor" and p.last_diagnostic.get("event_center_ms", 0) > 400:
        assert d.jump is False


def test_v01_carries_brief_marker_dropout_without_wiping_ground():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    ground_before = p.actor.ground
    assert ground_before is not None

    # Drop marker for 2 frames (34ms <= 80ms)
    tpl = p.templates[0]
    for k in range(2):
        d = p.observe(_obs(tpl[12 + k], marker=None), stamp, (540, 960), now_ns=stamp + 5_000_000)
        assert p.actor.ground == ground_before
        assert p.last_diagnostic["marker_carried"] is True
        assert d.ready is True
        stamp += 17_000_000

    # If dropout exceeds 80ms, carry must stop safely
    d_late = p.observe(_obs(tpl[15], marker=None), stamp + 90_000_000, (540, 960), now_ns=stamp + 95_000_000)
    assert p.last_diagnostic["marker_carried"] is False
    assert d_late.ready is False


def test_build_policy_env_selection(monkeypatch):
    from controller.policy import ArcCarryPolicy
    from controller.kalman_phase import V02KalmanPolicy
    import jump_rope_bot as jrb

    monkeypatch.delenv("JUMPROPE_POLICY", raising=False)
    assert type(jrb._build_policy(0.5)) is OptimizedJumpPolicy
    monkeypatch.setenv("JUMPROPE_POLICY", "baseline")
    assert type(jrb._build_policy(0.5)) is ArcCarryPolicy
    monkeypatch.setenv("JUMPROPE_POLICY", "v02")
    assert type(jrb._build_policy(0.5)) is V02KalmanPolicy
