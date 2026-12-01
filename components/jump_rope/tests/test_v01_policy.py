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
    assert type(jrb._build_policy(0.5)) is V02KalmanPolicy
    monkeypatch.setenv("JUMPROPE_POLICY", "v01")
    assert type(jrb._build_policy(0.5)) is OptimizedJumpPolicy
    monkeypatch.setenv("JUMPROPE_POLICY", "baseline")
    assert type(jrb._build_policy(0.5)) is ArcCarryPolicy
    monkeypatch.setenv("JUMPROPE_POLICY", "v02")
    assert type(jrb._build_policy(0.5)) is V02KalmanPolicy


def test_floor_phase_gate_prevents_half_cycle_teleport():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    floor_idx = p.names.index("floor")
    floor_tpl = p.templates[floor_idx]
    # Lock cleanly onto floor HALF_A->midpoint (~0.45)
    for idx in range(50, 59):
        d = p.observe(_obs(floor_tpl[idx]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert p.families[p.mode] == "floor"
    phase_before = float(d.phase)
    assert 0.38 <= phase_before <= 0.52

    # Inject corrupted observation matching the aliased half-cycle (phase ~ 0.75)
    d_bad = p.observe(_obs(floor_tpl[96]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    dph = abs(((float(d_bad.phase) - phase_before + 0.5) % 1.0) - 0.5)
    assert dph < 0.15


def test_marker_outlier_rejected_without_ground_wipe():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    ground_before = p.actor.ground
    assert ground_before is not None

    tpl = p.templates[0]
    # Single-frame upward teleport (my=58 -> y~0.11 vs ground ~0.39, diff > 0.16)
    d1 = p.observe(_obs(tpl[12], marker=(490.0, 48.0, 510.0, 68.0)), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert p.actor.ground == ground_before
    assert d1.player_state != "locating_ground"
    assert p.last_diagnostic["marker_outlier_rejected"] is True
    stamp += 17_000_000

    # 2nd frame X-jump outside marker_x_jump (490 -> 580, dx=0.094 > 0.02135)
    d2 = p.observe(_obs(tpl[13], marker=(580.0, 200.0, 600.0, 220.0)), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert p.actor.ground == ground_before
    assert d2.player_state != "locating_ground"
    assert p.last_diagnostic["marker_outlier_rejected"] is True
    stamp += 17_000_000

    # Normal frame resets outlier streak
    d_ok = p.observe(_obs(tpl[14], marker=(490.0, 200.0, 510.0, 220.0)), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert p.actor.ground == ground_before
    assert p.last_diagnostic["marker_outlier_rejected"] is False
    stamp += 17_000_000

    # Sustained 4+ frames displaced X (x=0.80 outside main_x_range) must still reset ground
    for k in range(4):
        d_disp = p.observe(_obs(tpl[(15 + k) % len(tpl)], marker=(760.0, 200.0, 780.0, 220.0)), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert p.actor.ground is None
    assert d_disp.player_state == "displaced"


def test_stale_reservation_cleared_and_blocked_even_on_unobserved_frame():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    floor_idx = p.names.index("floor")
    floor_tpl = p.templates[floor_idx]
    for k in range(8):
        p.observe(_obs(floor_tpl[k % 4]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000

    # Floor reservation far from live ec (~600ms vs 269ms) -> proactively cleared AND/OR rejected
    p.floor_pending = {"id": 1, "event_ns": stamp + int(cfg["floor_lead_ms"] * 1e6), "deadline_ns": stamp - 5_000_000}
    p.floor_good = stamp
    p.floor_consumed_until = 0
    p.armed = True
    # Use unobserved frame (features=None) where ec stays ~550ms while rope is occluded
    d_floor = p.observe(_obs(None), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d_floor.jump is False
    assert p.floor_pending is None

    # Arc stale reservation on unobserved frame
    arc_idx = p.names.index("arc")
    arc_tpl = p.templates[arc_idx]
    p.reset()
    stamp = _warm_ground(p, start_ns=stamp + 1_000_000_000)
    for k in range(6):
        p.observe(_obs(arc_tpl[k % 4]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    p.arc_pending = {"id": 2, "event_ns": stamp + int(cfg["arc_lead_ms"] * 1e6), "deadline_ns": stamp - 5_000_000}
    p.arc_good = stamp
    p.arc_consumed_until = 0
    p.armed = True
    d_arc = p.observe(_obs(None), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d_arc.jump is False
    assert p.arc_pending is None


def test_half_b_slow_floor_boost_only_targets_slow_half_b(monkeypatch):
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    assert abs(p._half_b_floor_boost_ms("floor", 0.60, 0.55) - 85.0) < 1e-6
    assert p._half_b_floor_boost_ms("floor", 0.10, 0.55) == 0.0
    assert p._half_b_floor_boost_ms("floor", 0.60, 0.75) == 0.0
    assert p._half_b_floor_boost_ms("arc", 0.60, 0.55) == 0.0

    # Test Step 3b trigger when grounded & armed with ec=330ms (< 268.95+85) and support_width<=280
    stamp = _warm_ground(p)
    floor_idx = p.names.index("floor")
    floor_tpl = p.templates[floor_idx]
    for k in range(4):
        p.observe(_obs(floor_tpl[70 + k]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000

    from controller.decision import BoxDecision
    from controller.policy import ArcCarryPolicy

    def fake_super_observe(self, frame, s, shape, *, now_ns=None):
        self.last_diagnostic = {
            "family": "floor",
            "family_mass": 0.99,
            "event_center_ms": 330.0,
            "motion_range": 0.05,
            "motion_minimum": 0.0035,
            "used_current_observation": True,
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            phase=0.60,
            frequency_hz=0.55,
            support_width_ms=150.0,
            observation_quality="visible",
        )

    monkeypatch.setattr(ArcCarryPolicy, "observe", fake_super_observe)
    p.actor.player_state = "grounded"
    p.armed = True
    p.recovery_until = 0
    d = p.observe(_obs(floor_tpl[76]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d.jump is True
    assert d.reason == "v01_floor_half_b_lead"


def test_floor_late_rescue_blocks_hopeless_sub_110ms_keeps_arc(monkeypatch):
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    p.actor.player_state = "grounded"
    p.armed = True
    p.recovery_until = 0

    from controller.decision import BoxDecision
    from controller.policy import ArcCarryPolicy

    cases = []

    def fake_obs(fam, ec, lower):
        def _fn(self, frame, s, shape, *, now_ns=None):
            self.last_diagnostic = {
                "family": fam,
                "family_mass": 0.99,
                "event_center_ms": ec,
                "trigger_lower_ms": lower,
                "motion_range": 0.05,
                "motion_minimum": 0.0035,
                "used_current_observation": True,
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                phase=0.60,
                frequency_hz=0.65 if fam == "floor" else 1.1,
                observation_quality="visible",
            )
        return _fn

    monkeypatch.setattr(ArcCarryPolicy, "observe", fake_obs("floor", 47.6, 208.9))
    d1 = p.observe(_obs([0.5, 0.5, 0.2, 0.8]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d1.jump is False

    monkeypatch.setattr(ArcCarryPolicy, "observe", fake_obs("floor", 150.0, 208.9))
    d2 = p.observe(_obs([0.5, 0.5, 0.2, 0.8]), stamp + 20_000_000, (540, 960), now_ns=stamp + 25_000_000)
    assert d2.jump is True and d2.reason == "v01_late_rescue"

    monkeypatch.setattr(ArcCarryPolicy, "observe", fake_obs("arc", 45.0, 108.9))
    d3 = p.observe(_obs([0.5, 0.5, 0.2, 0.8]), stamp + 40_000_000, (540, 960), now_ns=stamp + 45_000_000)
    assert d3.jump is True and d3.reason == "v01_late_rescue"


def test_arc_phase_gate_prevents_mirror_and_cross_mode_teleport():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    arc_idx = p.names.index("arc")
    arca_idx = p.names.index("arc_alternate")
    arc_tpl = p.templates[arc_idx]
    arca_tpl = p.templates[arca_idx]
    # Lock cleanly onto arc near phase ~0.94 (away from passage ~0.367)
    for idx in range(113, 121):
        d = p.observe(_obs(arc_tpl[idx]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert p.families[p.mode] == "arc"
    ev_before = float(p.events[p.mode][0])
    dist_before = (ev_before - float(d.phase)) % 1.0

    # Inject same-mode mirror frame (arc bin 22 -> phase ~0.172, ~195ms to event)
    d_same = p.observe(_obs(arc_tpl[22]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    ev_same = float(p.events[p.names.index(d_same.mode)][0])
    dist_same = (ev_same - float(d_same.phase)) % 1.0
    dd_same = abs(((dist_same - dist_before + 0.5) % 1.0) - 0.5)
    assert dd_same < 0.15
    assert d_same.jump is False
    stamp += 17_000_000

    # Inject cross-mode mirror frame (arc_alternate bin 22 -> phase ~0.172)
    d_cross = p.observe(_obs(arca_tpl[22]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    ev_cross = float(p.events[p.names.index(d_cross.mode)][0])
    dist_cross = (ev_cross - float(d_cross.phase)) % 1.0
    dd_cross = abs(((dist_cross - dist_before + 0.5) % 1.0) - 0.5)
    assert dd_cross < 0.15
    assert d_cross.jump is False


def test_floor_phase_gate_survives_brief_arc_flicker():
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    floor_idx = p.names.index("floor")
    arca_idx = p.names.index("arc_alternate")
    floor_tpl = p.templates[floor_idx]
    arca_tpl = p.templates[arca_idx]
    for idx in range(34, 42):
        d = p.observe(_obs(floor_tpl[idx]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert p.families[p.mode] == "floor"
    phase_before = float(d.phase)

    # Brief 2-frame arc_alternate flicker
    for k in range(2):
        p.observe(_obs(arca_tpl[70 + k]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000

    # Inject aliased opposite half-cycle floor frame (bin 104 -> ph ~ 0.8125)
    p.observe(_obs(floor_tpl[104]), stamp, (540, 960), now_ns=stamp + 5_000_000)
    stamp += 17_000_000
    # Feed normal next floor frames -> recovers onto floor near ~0.32, not teleported to ~0.81
    for idx in (45, 46, 47):
        d_rec = p.observe(_obs(floor_tpl[idx]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000
    assert p.families[p.mode] == "floor"
    dph = abs(((float(d_rec.phase) - phase_before + 0.5) % 1.0) - 0.5)
    assert dph < 0.18


def test_half_b_boost_allows_brief_unobserved_frame(monkeypatch):
    cfg = control_config(0.5)
    p = OptimizedJumpPolicy("jump-rope", cfg)
    stamp = _warm_ground(p)
    floor_idx = p.names.index("floor")
    floor_tpl = p.templates[floor_idx]
    for k in range(4):
        p.observe(_obs(floor_tpl[70 + k]), stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000

    from controller.decision import BoxDecision
    from controller.policy import ArcCarryPolicy

    def fake_unobserved(self, frame, s, shape, *, now_ns=None):
        self.last_diagnostic = {
            "family": "floor",
            "family_mass": 0.99,
            "event_center_ms": 320.0,
            "motion_range": 0.05,
            "motion_minimum": 0.0035,
            "used_current_observation": False,
            "pure_prediction_age_ms": 34.0,
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            phase=0.56,
            frequency_hz=0.56,
            support_width_ms=150.0,
            observation_quality="unobserved",
        )

    monkeypatch.setattr(ArcCarryPolicy, "observe", fake_unobserved)
    p.actor.player_state = "grounded"
    p.armed = True
    p.recovery_until = 0
    d = p.observe(_obs(None), stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d.jump is True
    assert d.reason == "v01_floor_half_b_lead"
