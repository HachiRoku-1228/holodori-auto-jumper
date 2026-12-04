"""Unit tests for V0.2 Alpha-Beta phase tracker, variable hold_ms, and V02KalmanPolicy."""
import time
import numpy as np
import pytest

from controller.kalman_phase import AlphaBetaPhaseTracker, V02KalmanPolicy, compute_hold_ms
from input_pulse import Pulse
from timing_control import control_config
from detector import Observation


def test_compute_hold_ms_adapts_to_high_rope_speed():
    cfg = control_config(0.5)
    # Slow / standard speed -> 25.0 ms
    assert compute_hold_ms(0.75, "arc", cfg) == 25.0
    assert compute_hold_ms(0.42, "floor", cfg) == 25.0
    # Floor keeps full 25.0 ms hang-time up to 0.833 Hz (600ms interval), then adapts above 0.833 Hz
    assert compute_hold_ms(0.80, "floor", cfg) == 25.0
    assert compute_hold_ms(1.0, "floor", cfg) == pytest.approx(21.0, abs=0.1)
    assert compute_hold_ms(1.4, "floor", cfg) == pytest.approx(15.29, abs=0.05)
    assert compute_hold_ms(1.6, "floor", cfg) == 14.0
    # High speed arc (~1.67 Hz -> 600ms interval -> 200ms faster -> 25 - 8 = 17.0 ms)
    assert compute_hold_ms(1.6667, "arc", cfg) == pytest.approx(17.0, abs=0.1)


def test_alpha_beta_tracker_converges_and_bridges_occlusion():
    tracker = AlphaBetaPhaseTracker()
    true_freq = 1.25  # Hz
    stamp = 1_000_000_000
    for i in range(25):
        phase = (0.1 + true_freq * (i * 0.016)) % 1.0
        p, f = tracker.step(stamp + i * 16_000_000, "arc", phase, 1.15, True)
    assert abs(f - true_freq) < 0.06

    # Simulate 3-frame outlier spike (rejected by innovation gate)
    p_before = tracker.phase
    p_spike, f_spike = tracker.step(stamp + 25 * 16_000_000, "arc", (p_before + 0.45) % 1.0, 1.15, True)
    assert abs(((p_spike - (p_before + f * 0.016) + 0.5) % 1.0) - 0.5) < 0.02

    # Simulate 6 frames of unobserved occlusion -> phase advances smoothly
    for k in range(26, 32):
        p_occ, _ = tracker.step(stamp + k * 16_000_000, "arc", None, None, False)
    expected = (0.1 + true_freq * (31 * 0.016)) % 1.0
    err = abs(((p_occ - expected + 0.5) % 1.0) - 0.5)
    assert err < 0.03


def test_pulse_supports_variable_hold_ms_and_clamps_bounds():
    events = []

    def down(ctx):
        t = time.perf_counter_ns()
        events.append(("down", t, ctx.get("requested_ms")))
        return t

    def up(ctx, reason):
        events.append(("up", time.perf_counter_ns(), reason))

    pulse = Pulse(down, up)
    try:
        # Clamps below 8ms -> 8.0ms, above 120ms -> 120.0ms
        assert pulse.press({"id": 1}, valid_until_ns=None, hold_ms=12.0)
        time.sleep(0.03)
        assert pulse.press({"id": 2}, valid_until_ns=None, hold_ms=2.0)
        time.sleep(0.03)
        assert pulse.press({"id": 3}, valid_until_ns=None, hold_ms=150.0)
        time.sleep(0.14)
        down_reqs = [e[2] for e in events if e[0] == "down"]
        assert down_reqs == [12.0, 8.0, 120.0]
    finally:
        pulse.close()


def test_v02_policy_emits_adaptive_hold_ms_when_jumping():
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    tpl = pol.templates[0]
    stamp = 1_000_000_000
    for i in range(12):
        obs = Observation(
            features=np.array(tpl[i % len(tpl)], float),
            valid=np.ones(4, bool),
            rope_xyxy=(200.0, 200.0, 760.0, 320.0),
            marker_xyxy=(490.0, 200.0, 510.0, 220.0),
            detections=np.empty((0, 6), np.float32),
            timings_ms={},
        )
        d = pol.observe(obs, stamp + i * 17_000_000, (540, 960), now_ns=stamp + i * 17_000_000 + 5_000_000)
    assert "kalman_freq_hz" in pol.last_diagnostic
    assert 14.0 <= pol.last_diagnostic["recommended_hold_ms"] <= 28.0


def test_v02_kalman_window_rescue_triggers_on_partial_occlusion_awm_collapse(monkeypatch):
    from controller.decision import BoxDecision
    from controller.fsm_policy import OptimizedJumpPolicy

    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc_alternate")
    tpl = pol.templates[arc_idx]
    stamp = 1_000_000_000
    for i in range(12):
        obs = Observation(
            features=np.array(tpl[(10 + i) % len(tpl)], float),
            valid=np.ones(4, bool),
            rope_xyxy=(200.0, 200.0, 760.0, 320.0),
            marker_xyxy=(490.0, 200.0, 510.0, 220.0),
            detections=np.empty((0, 6), np.float32),
            timings_ms={},
        )
        pol.observe(obs, stamp, (540, 960), now_ns=stamp + 5_000_000)
        stamp += 17_000_000

    # Warm Kalman tracker with 8 reliable updates around 0.90 Hz heading toward event 0.336
    pol.kalman.reset()
    t_k = stamp
    for k in range(8):
        pol.kalman.step(t_k, "arc_alternate", (0.12 + k * 0.015) % 1.0, 0.90, True)
        t_k += 17_000_000
    assert pol.kalman.good_updates >= 6

    def fake_super_observe(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.73,
            "mode_mass": 0.73,
            "event_center_ms": 103.8,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc_alternate",
            phase=0.22,
            frequency_hz=0.81,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_super_observe)
    pol.armed = True
    pol.kalman.phase = 0.22
    pol.kalman.freq_hz = 0.90
    pol.kalman.last_ns = t_k - 17_000_000
    obs = Observation(
        features=np.array(tpl[30], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    d = pol.observe(obs, t_k, (540, 960), now_ns=t_k + 5_000_000)
    assert d.jump is True
    assert d.reason == "v02_kalman_window_rescue"
    assert pol.last_diagnostic.get("v02_kalman_window_rescue") is True
    assert 14.0 <= d.hold_ms <= 28.0


def test_v02_arc_braking_hold_and_floor_res_ktte_guard(monkeypatch):
    from controller.decision import BoxDecision
    from controller.fsm_policy import OptimizedJumpPolicy

    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    tpl = pol.templates[arc_idx]
    stamp = 1_000_000_000

    # Seed Kalman tracker with 6 updates
    pol.kalman.reset()
    for k in range(6):
        pol.kalman.step(stamp + k * 17_000_000, "arc", 0.05 + k * 0.015, 1.41, True)

    step_phases = iter([0.08, 0.097, 0.114, 0.131, 0.148, 0.250])

    def fake_arc_braking(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        ph = next(step_phases)
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 150.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            ph > 0.14,
            "repair_window_supported" if ph > 0.14 else "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=ph,
            frequency_hz=1.41,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_arc_braking)
    pol.armed = True
    obs = Observation(
        features=np.array(tpl[18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    t = stamp + 6 * 17_000_000
    for _ in range(5):
        d_hold = pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000)
        t += 17_000_000
    # Over 4 intervals of 17ms (0.068s), dph=0.068 -> f_inst=1.00Hz < 0.82*1.41=1.156Hz
    assert d_hold.jump is False
    assert d_hold.reason == "v02_arc_braking_hold"

    # Next frame has large forward step (0.148 -> 0.250), pushing f_inst > 0.82*1.41 -> jumps normally
    d_go = pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000)
    assert d_go.jump is True and d_go.reason == "repair_window_supported"

    # Part 2: floor_reservation_due rejected when Kalman detects deceleration (k_tte_ms > max_ktte)
    floor_idx = pol.names.index("floor")
    pol.kalman.reset()
    for k in range(6):
        pol.kalman.step(t + k * 17_000_000, "floor", 0.70 + k * 0.008, 0.50, True)
    # Place Kalman phase at 0.02 (event 0.25 is 0.23 cycles away @ 0.50Hz = 460ms > 268.95+50)
    pol.kalman.phase = 0.02
    pol.kalman.freq_hz = 0.50
    pol.kalman.last_ns = t + 6 * 17_000_000
    pol.floor_pending = {"id": 10, "event_ns": t + 400_000_000, "deadline_ns": t}

    def fake_floor_res(self, frame, s, shape, *, now_ns=None):
        self.mode = floor_idx
        self.last_diagnostic = {
            "family": "floor",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 250.0,
            "motion_range": 0.05,
            "motion_minimum": 0.0035,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            True,
            "floor_reservation_due",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="floor",
            phase=0.05,
            frequency_hz=0.80,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_floor_res)
    t_f = t + 7 * 17_000_000
    d_rej = pol.observe(obs, t_f, (540, 960), now_ns=t_f + 5_000_000)
    assert d_rej.jump is False
    assert d_rej.reason == "stale_reservation_rejected"
    assert pol.floor_pending is None


def test_v02_arc_teleport_hold_and_unified_braking_and_floor_hold_ms(monkeypatch):
    from controller.decision import BoxDecision
    from controller.fsm_policy import OptimizedJumpPolicy

    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    tpl = pol.templates[arc_idx]
    stamp = 1_000_000_000

    obs = Observation(
        features=np.array(tpl[18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )

    # Part 1: Strict 1-frame arc_teleport_hold blocks 390ms -> 160ms jump, then permits genuine 160ms -> 142ms next frame
    seq = iter(
        [
            (False, "repair_window_not_supported", 390.0, 0.90),
            (True, "repair_window_supported", 160.0, 0.90),
            (True, "repair_window_supported", 142.0, 0.90),
        ]
    )

    def fake_arc_seq(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        jmp, rsn, ec, fq = next(seq)
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": ec,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            jmp,
            rsn,
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.18 if ec < 200 else 0.95,
            frequency_hz=fq,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_arc_seq)
    pol.armed = True
    d0 = pol.observe(obs, stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d0.jump is False
    d1 = pol.observe(obs, stamp + 17_000_000, (540, 960), now_ns=stamp + 22_000_000)
    assert d1.jump is False and d1.reason == "v02_arc_teleport_hold"
    d2 = pol.observe(obs, stamp + 34_000_000, (540, 960), now_ns=stamp + 39_000_000)
    assert d2.jump is True and d2.reason == "repair_window_supported"

    # Part 2: Unified arc_braking_hold also catches arc_reservation_due during braking (f_inst < 0.82 * fq)
    pol.reset()
    pol.armed = True
    pol.kalman.reset()
    for k in range(6):
        pol.kalman.step(stamp + k * 17_000_000, "arc", 0.02 + k * 0.014, 1.30, True)

    step_phases = iter([0.066, 0.08, 0.094, 0.108, 0.122, 0.145])

    def fake_arc_res_brake(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        ph = next(step_phases)
        is_res = ph >= 0.14
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 150.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": not is_res,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            is_res,
            "arc_reservation_due" if is_res else "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=ph,
            frequency_hz=1.30,
            observation_quality="visible" if not is_res else "unobserved",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_arc_res_brake)
    t = stamp + 6 * 17_000_000
    for _ in range(6):
        db = pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000)
        t += 17_000_000
    assert db.jump is False
    assert db.reason == "v02_arc_braking_hold"

    # Part 3: Elevated k_freq (~1.05 Hz) must not collapse floor hold_ms below full 25ms when d.frequency_hz=0.70 Hz
    pol.kalman.freq_hz = 1.05
    pol.last_diagnostic["family"] = "floor"

    def fake_floor_jump(self, frame, s, shape, *, now_ns=None):
        self.mode = self.names.index("floor")
        self.last_diagnostic = {
            "family": "floor",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 250.0,
            "motion_range": 0.05,
            "motion_minimum": 0.0035,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
        }
        return BoxDecision(
            True,
            "repair_window_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="floor",
            phase=0.56,
            frequency_hz=0.70,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_floor_jump)
    d_floor = pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000)
    assert d_floor.jump is True
    assert d_floor.hold_ms == 25.0
