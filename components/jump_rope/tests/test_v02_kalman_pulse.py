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
    # High speed arc (~1.67 Hz -> 600ms interval -> 200ms faster -> 25 - 8 = 17.0 ms)
    assert compute_hold_ms(1.6667, "arc", cfg) == pytest.approx(17.0, abs=0.1)
    # Very high speed floor (~1.0 Hz -> 500ms passage interval -> 25 - 12 = 13 -> clamped 14.0 ms)
    assert compute_hold_ms(1.0, "floor", cfg) == 14.0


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
        # Clamps below 8ms -> 8.0ms, above 45ms -> 45.0ms
        assert pulse.press({"id": 1}, valid_until_ns=None, hold_ms=12.0)
        time.sleep(0.03)
        assert pulse.press({"id": 2}, valid_until_ns=None, hold_ms=2.0)
        time.sleep(0.03)
        assert events[0][2] == 12.0
        assert events[2][2] == 8.0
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
