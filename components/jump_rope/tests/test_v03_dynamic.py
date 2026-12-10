"""Unit tests for V0.3 dynamic turner VFX detection, adaptive frequency, and mode-flip continuity."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import cv2
import numpy as np
import pytest

JUMP_ROPE_DIR = Path(__file__).resolve().parents[1]
if str(JUMP_ROPE_DIR) not in sys.path:
    sys.path.insert(0, str(JUMP_ROPE_DIR))

from controller.decision import BoxDecision
from controller.fsm_policy import OptimizedJumpPolicy
from controller.kalman_phase import AlphaBetaPhaseTracker, V02KalmanPolicy, compute_hold_ms
from controller.phase import RepairPhasePolicy
from controller.policy import ArcCarryPolicy
from detector import Observation
import session_diagnostics as sd
from timing_control import control_config
from turner_vfx import LEFT_TURNER_ROI, RIGHT_TURNER_ROI, TurnerVfxDetector, TurnerVfxState


def _paint_roi(frame: np.ndarray, roi: tuple[float, float, float, float], bgr: tuple[int, int, int]) -> None:
    h, w = frame.shape[:2]
    x1, y1 = int(round(w * roi[0])), int(round(h * roi[1]))
    x2, y2 = int(round(w * roi[2])), int(round(h * roi[3]))
    frame[y1:y2, x1:x2] = bgr


def test_turner_vfx_detector_synthetic_confirm_latch_and_bowl_rejection():
    det = TurnerVfxDetector(latch_ms=850.0, confirm_frames=2)
    neutral = np.full((540, 960, 3), 60, dtype=np.uint8)
    red_frame = neutral.copy()
    _paint_roi(red_frame, RIGHT_TURNER_ROI, (10, 120, 250))  # bright orange-red fire

    blue_frame = neutral.copy()
    _paint_roi(blue_frame, LEFT_TURNER_ROI, (250, 235, 190))  # electric cyan-blue glow

    bowl_frame = neutral.copy()
    _paint_roi(bowl_frame, RIGHT_TURNER_ROI, (30, 80, 130))  # brown curry bowl

    t0 = 1_000_000_000
    s1 = det.observe(red_frame, t0)
    assert s1.red_fire is False  # needs 2 consecutive frames
    s2 = det.observe(red_frame, t0 + 17_000_000)
    assert s2.red_fire is True
    assert s2.blue_wind is False
    assert s2.side == "right"

    # Remains latched within 850 ms on neutral frames
    s3 = det.observe(neutral, t0 + 300_000_000)
    assert s3.red_fire is True
    s4 = det.observe(neutral, t0 + 700_000_000)
    assert s4.red_fire is True

    # Decays after 850 ms (keep gap <= 500ms from previous frame so no gap-reset needed)
    det.observe(neutral, t0 + 800_000_000)
    s5 = det.observe(neutral, t0 + 950_000_000)
    assert s5.red_fire is False

    # Brown bowl does not trigger red_fire or blue_wind
    det.reset()
    det.observe(bowl_frame, t0)
    sb = det.observe(bowl_frame, t0 + 17_000_000)
    assert sb.red_fire is False and sb.blue_wind is False

    # Blue wind requires 2 frames and latches left side
    det.reset()
    assert det.observe(blue_frame, t0).blue_wind is False
    sb2 = det.observe(blue_frame, t0 + 17_000_000)
    assert sb2.blue_wind is True and sb2.red_fire is False and sb2.side == "left"


def test_turner_vfx_real_failure_frames_smoke():
    videos_env = os.environ.get("HOLODORI_VIDEOS_DIR", "")
    if not videos_env:
        pytest.skip("Recorded failure screenshots unavailable (set HOLODORI_VIDEOS_DIR to enable)")
    base = Path(videos_env)
    p_red = base / "diag_21_kanade_Ver2.4_six round/20261201-224017-990066/round-01/failure-window/023254.jpg"
    p_blue = base / "diag_22_roboco_Ver2.4_four round/20261201-232837-121558/round-01/failure-window/015911.jpg"
    p_bowl = base / "diag_21_kanade_Ver2.4_six round/20261201-224749-222320/round-01/failure-window/006291.jpg"
    if not (p_red.exists() and p_blue.exists() and p_bowl.exists()):
        pytest.skip("Recorded failure screenshots unavailable")

    det = TurnerVfxDetector(confirm_frames=2)
    for path, expect_red, expect_blue in (
        (p_red, True, False),
        (p_blue, False, True),
        (p_bowl, False, None),
    ):
        det.reset()
        im = cv2.imread(str(path))
        assert im is not None
        det.observe(im, 1_000_000_000)
        st = det.observe(im, 1_016_000_000)
        assert st.red_fire is expect_red
        if expect_blue is not None:
            assert st.blue_wind is expect_blue


def test_compute_hold_ms_vfx_awareness():
    cfg = control_config(0.5)
    # Default behavior unchanged
    assert compute_hold_ms(0.75, "floor", cfg) == 25.0
    # Red fire activates 55 ms high jump for slow/mid floor and arc
    assert compute_hold_ms(0.70, "floor", cfg, red_fire=True) == 55.0
    assert compute_hold_ms(0.95, "arc", cfg, red_fire=True) == 55.0
    # Excluded on hyper-fast passages where 55 ms would hurt next-cycle recovery
    assert compute_hold_ms(1.10, "floor", cfg, red_fire=True) < 25.0
    assert compute_hold_ms(1.40, "arc", cfg, red_fire=True) < 25.0
    # Blue wind trims hold slightly when passage interval < 950 ms
    base_fast = compute_hold_ms(1.30, "arc", cfg)
    blue_fast = compute_hold_ms(1.30, "arc", cfg, blue_wind=True)
    assert blue_fast == pytest.approx(base_fast - 3.0, abs=0.05)


def test_kalman_tracker_survives_same_family_mode_flip_without_reset():
    tracker = AlphaBetaPhaseTracker()
    ev_alt = 0.33571918629588415
    ev_arc = 0.3671875
    freq = 1.65
    stamp = 1_000_000_000
    for k in range(8):
        ph = (0.85 + k * freq * 0.017) % 1.0
        tracker.step(
            stamp + k * 17_000_000,
            "arc_alternate",
            ph,
            freq,
            True,
            family="arc",
            event_phase=ev_alt,
        )
    assert tracker.good_updates == 8
    # Simulate mode flip arc_alternate -> arc accompanied by a -0.22 backward phase glitch
    t_flip = stamp + 8 * 17_000_000
    expected_new = ((tracker.phase + freq * 0.017) - ev_alt + ev_arc) % 1.0
    bad_obs = (expected_new - 0.22) % 1.0
    p_after, f_after = tracker.step(
        t_flip,
        "arc",
        bad_obs,
        freq,
        True,
        family="arc",
        event_phase=ev_arc,
    )
    assert tracker.good_updates == 8  # did NOT reset!
    assert tracker.rejected_streak == 1
    assert abs(((p_after - expected_new + 0.5) % 1.0) - 0.5) < 0.01
    assert f_after == pytest.approx(freq, abs=0.02)


def test_v03_mode_flip_rescue_and_extended_carry_and_deep_drop_unblocked(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    arc_alt_idx = pol.names.index("arc_alternate")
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

    # 1) Seed 8 updates on arc_alternate then flip to arc with stale ec=320ms while Kalman tte ~110ms
    pol.kalman.reset()
    ev_alt = float(pol.events[arc_alt_idx][0])
    for k in range(8):
        pol.kalman.step(
            stamp + k * 17_000_000,
            "arc_alternate",
            (ev_alt - 0.35 + k * 1.65 * 0.017) % 1.0,
            1.65,
            True,
            family="arc",
            event_phase=ev_alt,
        )

    def fake_flip_obs(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 320.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
            "features": [0.22, 0.40, 0.20, 0.80],
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.84,
            frequency_hz=1.65,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_flip_obs)
    pol.armed = True
    t_flip = stamp + 8 * 17_000_000
    d_flip = pol.observe(obs, t_flip, (540, 960), now_ns=t_flip + 5_000_000)
    assert d_flip.jump is True
    assert d_flip.reason == "v02_kalman_mode_flip_rescue"

    # 2) Extended 300ms occlusion carry for fast arc (250ms since last_reliable_ns)
    pol.last_reliable_ns = t_flip - 245_000_000

    def fake_occ_obs(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 110.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": False,
            "fsm_state": "READY_GROUNDED",
            "features": [None, None, None, None],
        }
        return BoxDecision(
            False,
            "no_supported_observation",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.22,
            frequency_hz=1.65,
            observation_quality="unobserved",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_occ_obs)
    d_occ = pol.observe(obs, t_flip + 17_000_000, (540, 960), now_ns=t_flip + 17_000_000)
    assert d_occ.jump is True
    assert d_occ.reason == "v02_kalman_occlusion_carry"

    # 3) Deep drop (features[0] > 0.35) must NOT be suppressed by v02_arc_teleport_hold
    pol._last_arc_ec = (t_flip + 17_000_000, 350.0)
    pol._prev_arc_unobserved = False

    def fake_deep_drop(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.93,
            "mode_mass": 0.93,
            "event_center_ms": 102.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
            "features": [0.42, 0.56, 0.25, 0.78],
        }
        return BoxDecision(
            True,
            "repair_window_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.22,
            frequency_hz=1.06,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_deep_drop)
    d_drop = pol.observe(obs, t_flip + 34_000_000, (540, 960), now_ns=t_flip + 39_000_000)
    assert d_drop.jump is True and d_drop.reason == "repair_window_supported"


def test_adaptive_guard_rearms_after_fallback_even_before_minimum_rejump():
    cfg = control_config(0.5)
    base_pol = RepairPhasePolicy("jump-rope", cfg)
    v03_pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = base_pol.names.index("arc")
    t0 = 1_000_000_000
    for pol in (base_pol, v03_pol):
        pol.armed = False
        pol.passage_seen = False
        pol.last_down = t0
        pol.frequency[arc_idx] = 1.0
        # 100ms after down: fallback is True (center=600ms > 500ms) while still < 350ms minimum_rejump_ms
        pol._update_guard(t0 + 100_000_000, arc_idx, 0.65, "arc", 0.99, True, True, center=0.60)
        # 360ms after down: rope sped up so center=420ms (< 500ms), fallback is now False!
        pol._update_guard(t0 + 360_000_000, arc_idx, 0.92, "arc", 0.99, True, True, center=0.42)

    assert base_pol.armed is False  # baseline deadlocks
    assert v03_pol.armed is True  # adaptive_guard unlocked cleanly!


def test_adaptive_freq_converges_faster_on_sustained_speedup():
    cfg = control_config(0.5)
    slow_pol = RepairPhasePolicy("jump-rope", cfg)
    fast_pol = RepairPhasePolicy("jump-rope", cfg)
    fast_pol.adaptive_freq = True

    arc_idx = fast_pol.names.index("arc")
    tpl = fast_pol.templates[arc_idx]
    n_tpl = len(tpl)
    t = 1_000_000_000
    # Warm up 20 frames at reference freq (~0.72 Hz), then jump to 1.45 Hz for 12 frames
    true_ph = 0.0
    for k in range(32):
        freq = 0.72 if k < 20 else 1.45
        true_ph = (true_ph + freq * 0.017) % 1.0
        idx = int(true_ph * n_tpl) % n_tpl
        obs = Observation(
            features=np.array(tpl[idx], float),
            valid=np.ones(4, bool),
            rope_xyxy=(200.0, 200.0, 760.0, 320.0),
            marker_xyxy=(490.0, 200.0, 510.0, 220.0),
            detections=np.empty((0, 6), np.float32),
            timings_ms={},
        )
        slow_pol.observe(obs, t, (540, 960), now_ns=t)
        fast_pol.observe(obs, t, (540, 960), now_ns=t)
        t += 17_000_000

    assert fast_pol.frequency[arc_idx] >= slow_pol.frequency[arc_idx]


def test_kalman_flip_gate_rejects_minus_017_and_clamps_omega_corr():
    tracker = AlphaBetaPhaseTracker()
    ev_alt = 0.33571918629588415
    ev_arc = 0.3671875
    freq = 1.69
    stamp = 1_000_000_000
    for k in range(8):
        ph = (0.80 + k * freq * 0.017) % 1.0
        tracker.step(
            stamp + k * 17_000_000,
            "arc_alternate",
            ph,
            freq,
            True,
            family="arc",
            event_phase=ev_alt,
        )
    t_flip = stamp + 8 * 17_000_000
    expected_new = ((tracker.phase + freq * 0.017) - ev_alt + ev_arc) % 1.0
    # -0.17 residual would slip past default 0.18 gate, but 0.12 mode-flip gate rejects it!
    glitch_obs = (expected_new - 0.17) % 1.0
    p_after, f_after = tracker.step(
        t_flip,
        "arc",
        glitch_obs,
        1.61,
        True,
        family="arc",
        event_phase=ev_arc,
    )
    assert tracker.rejected_streak == 1
    assert f_after == pytest.approx(freq, abs=0.01)

    # Also verify omega_corr per-step clamp <= 0.25 Hz even on large accepted residual (-0.17)
    t_next = t_flip + 17_000_000
    f_before = tracker.freq_hz
    tracker.step(
        t_next,
        "arc",
        (p_after + f_before * 0.017 - 0.17) % 1.0,
        f_before,
        True,
        family="arc",
        event_phase=ev_arc,
        accel_hint=True,
    )
    assert abs(tracker.freq_hz - f_before) <= 0.30


def test_adaptive_freq_ignores_deceleration_pause():
    cfg = control_config(0.5)
    base_pol = RepairPhasePolicy("jump-rope", cfg)
    v03_pol = RepairPhasePolicy("jump-rope", cfg)
    v03_pol.adaptive_freq = True

    floor_idx = base_pol.names.index("floor")
    tpl = base_pol.templates[floor_idx]
    n_tpl = len(tpl)
    t = 1_000_000_000
    true_ph = 0.25
    for k in range(30):
        # Normal 0.50 Hz then intra-cycle slow pause at 0.20 Hz for 10 frames
        freq = 0.50 if k < 20 else 0.20
        true_ph = (true_ph + freq * 0.017) % 1.0
        idx = int(true_ph * n_tpl) % n_tpl
        obs = Observation(
            features=np.array(tpl[idx], float),
            valid=np.ones(4, bool),
            rope_xyxy=(200.0, 295.0, 760.0, 340.0),
            marker_xyxy=(490.0, 200.0, 510.0, 220.0),
            detections=np.empty((0, 6), np.float32),
            timings_ms={},
        )
        base_pol.observe(obs, t, (540, 960), now_ns=t)
        v03_pol.observe(obs, t, (540, 960), now_ns=t)
        t += 17_000_000

    # Asymmetric adaptive_freq must behave identically on slowdowns (not lag behind baseline)
    assert v03_pol.frequency[floor_idx] == pytest.approx(base_pol.frequency[floor_idx], abs=1e-6)


def test_v031_mode_flip_rescue_guards_stall_and_braking_and_vfx_is_passive(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    assert pol.adaptive_freq is False
    assert pol.adaptive_guard is True

    arc_idx = pol.names.index("arc")
    arc_alt_idx = pol.names.index("arc_alternate")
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

    ev_alt = float(pol.events[arc_alt_idx][0])
    for k in range(8):
        pol.kalman.step(
            stamp + k * 17_000_000,
            "arc_alternate",
            (ev_alt - 0.35 + k * 1.60 * 0.017) % 1.0,
            1.60,
            True,
            family="arc",
            event_phase=ev_alt,
        )

    # 1) Top-of-arc stall (ec_now=189 < 240ms) must NOT trigger mode_flip_rescue
    def fake_stall_flip(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 189.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
            "features": [0.22, 0.40, 0.20, 0.80],
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.05,
            frequency_hz=1.51,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_stall_flip)
    pol.armed = True
    t1 = stamp + 8 * 17_000_000
    d_stall = pol.observe(obs, t1, (540, 960), now_ns=t1 + 5_000_000)
    assert d_stall.jump is False

    # 2) Active braking (f_inst < 0.82 * k_freq) must NOT trigger mode_flip_rescue even if ec >= 240ms
    pol._phase_ring.clear()
    for i, ph in enumerate((0.02, 0.032, 0.044, 0.056, 0.068)):
        pol._phase_ring.append((t1 + i * 17_000_000, "arc", ph))  # ~0.71 Hz << 0.82 * 1.59

    def fake_braking_flip(self, frame, s, shape, *, now_ns=None):
        self.mode = arc_idx
        self.last_diagnostic = {
            "family": "arc",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 280.0,
            "motion_range": 0.05,
            "motion_minimum": 0.008,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
            "features": [0.22, 0.40, 0.20, 0.80],
        }
        return BoxDecision(
            False,
            "repair_window_not_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="arc",
            phase=0.08,  # slow step -> f_inst stays < 0.82 * k_freq
            frequency_hz=1.59,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_braking_flip)
    t2 = t1 + 5 * 17_000_000
    pol.kalman.rejected_streak = 1
    pol.kalman.freq_hz = 1.60
    pol.kalman.phase = float(pol.events[arc_idx][0]) - 0.16
    pol.kalman.last_ns = t2 - 17_000_000
    d_brk = pol.observe(obs, t2, (540, 960), now_ns=t2 + 5_000_000)
    assert d_brk.jump is False

    # 3) Passive VFX telemetry: red_fire=True logged in diag, does NOT emit 55ms hold on floor jump
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.06, side="right"))
    floor_idx = pol.names.index("floor")

    def fake_floor_go(self, frame, s, shape, *, now_ns=None):
        self.mode = floor_idx
        self.last_diagnostic = {
            "family": "floor",
            "family_mass": 0.99,
            "mode_mass": 0.99,
            "event_center_ms": 240.0,
            "motion_range": 0.05,
            "motion_minimum": 0.0035,
            "used_current_observation": True,
            "fsm_state": "READY_GROUNDED",
            "features": [0.55, 0.70, 0.20, 0.80],
        }
        return BoxDecision(
            True,
            "repair_window_supported",
            capture_ns=s,
            valid_until_ns=None,
            ready=True,
            mode="floor",
            phase=0.58,
            frequency_hz=0.72,
            observation_quality="visible",
        )

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", fake_floor_go)
    d_fl = pol.observe(obs, t2 + 17_000_000, (540, 960), now_ns=t2 + 22_000_000)
    assert d_fl.jump is True
    assert d_fl.hold_ms == 25.0
    assert pol.last_diagnostic["turner_vfx_red_fire"] is True


def test_v032_session_diagnostics_budgets_cover_full_999_run(tmp_path):
    assert sd.ISSUE_LIMIT == 60 * 1024**2
    diag = sd.SessionDiagnostics(tmp_path / "diag_budget")
    try:
        assert diag.trace_limit == 24 * 1024**2
        assert diag.raw_trace_limit == 384 * 1024**2
        assert diag.critical_limit == 2 * 1024**2
        assert diag.image_limit == 8 * 1024**2
    finally:
        diag.close(stop_reason="test")


def test_v032_kalman_rejects_same_mode_arc_backward_glitch_and_keeps_forward_accel():
    tracker = AlphaBetaPhaseTracker()
    ev_alt = 0.33571918629588415
    freq = 1.66
    stamp = 1_000_000_000
    for k in range(8):
        ph = (0.75 + k * freq * 0.017) % 1.0
        tracker.step(
            stamp + k * 17_000_000,
            "arc_alternate",
            ph,
            freq,
            True,
            family="arc",
            event_phase=ev_alt,
        )
    assert tracker.good_updates == 8
    f_before = tracker.freq_hz

    # Same-mode backward glitch (-0.175 cycles) < -0.11 must be rejected even though abs(residual) < 0.18
    t_glitch = stamp + 8 * 17_000_000
    pred_glitch = (tracker.phase + tracker.freq_hz * 0.017) % 1.0
    p_after, f_after = tracker.step(
        t_glitch,
        "arc_alternate",
        (pred_glitch - 0.175) % 1.0,
        freq,
        True,
        family="arc",
        event_phase=ev_alt,
    )
    assert tracker.rejected_streak == 1
    assert f_after == pytest.approx(f_before, abs=1e-6)
    assert abs(((p_after - pred_glitch + 0.5) % 1.0) - 0.5) < 1e-6

    # Forward acceleration residual (+0.14 cycles <= 0.18 gate) must still be accepted
    t_fwd = t_glitch + 17_000_000
    pred_fwd = (p_after + f_after * 0.017) % 1.0
    p_fwd, f_fwd = tracker.step(
        t_fwd,
        "arc_alternate",
        (pred_fwd + 0.14) % 1.0,
        1.75,
        True,
        family="arc",
        event_phase=ev_alt,
    )
    assert tracker.rejected_streak == 0
    assert f_fwd > f_after


def test_v032_floor_half_a_allows_80ms_late_rescue_while_half_b_stays_110ms(monkeypatch):
    cfg = control_config(0.5)
    pol = OptimizedJumpPolicy("jump-rope", cfg)
    floor_idx = pol.names.index("floor")
    obs = Observation(
        features=np.array(pol.templates[floor_idx][10], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 295.0, 760.0, 340.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True
    pol.actor.ground = 0.42
    pol.actor.player_state = "grounded"

    def make_fake_observe(phase_val: float, ec_ms: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = floor_idx
            self.last_diagnostic = {
                "family": "floor",
                "family_mass": 0.90,
                "mode_mass": 0.90,
                "event_center_ms": ec_ms,
                "trigger_lower_ms": 140.0,
                "motion_range": 0.05,
                "motion_minimum": 0.0035,
                "used_current_observation": True,
                "features": [0.55, 0.70, 0.20, 0.80],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="floor",
                phase=phase_val,
                frequency_hz=0.60,
                observation_quality="visible",
            )
        return _fake

    stamp = 1_000_000_000
    # HALF_B (phase=0.65) at ec=95ms < 110ms stays blocked
    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake_observe(0.65, 95.0))
    d_b = pol.observe(obs, stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d_b.jump is False

    # HALF_A (phase=0.20) at ec=95ms >= 80ms rescues cleanly
    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake_observe(0.20, 95.0))
    d_a = pol.observe(obs, stamp + 17_000_000, (540, 960), now_ns=stamp + 22_000_000)
    assert d_a.jump is True
    assert d_a.reason == "v01_late_rescue"


def test_v041_floor_half_b_red_fire_high_jump_only_in_fast_transition_band(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    floor_idx = pol.names.index("floor")
    obs = Observation(
        features=np.array(pol.templates[floor_idx][10], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 295.0, 760.0, 340.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake_floor(phase_val: float, freq_val: float, ec_val: float = 240.0):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = floor_idx
            self.last_diagnostic = {
                "family": "floor",
                "family_mass": 0.99,
                "mode_mass": 0.99,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.0035,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [0.55, 0.70, 0.20, 0.80],
            }
            return BoxDecision(
                True,
                "repair_window_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="floor",
                phase=phase_val,
                frequency_hz=freq_val,
                observation_quality="visible",
            )
        return _fake

    t = 1_000_000_000
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.06, side="right"))

    # Fast HALF_B: [0.73, 0.76) with red VFX -> 100ms; [0.82, 1.15) with red VFX & ec>=210 -> 115ms (else 100ms)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.75))
    d_fast = pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000)
    assert d_fast.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.95))
    d_mid = pol.observe(obs, t + 17_000_000, (540, 960), now_ns=t + 22_000_000)
    assert d_mid.hold_ms == 115.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.95, ec_val=180.0))
    d_mid_ec180 = pol.observe(obs, t + 25_000_000, (540, 960), now_ns=t + 30_000_000)
    assert d_mid_ec180.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    # Slow Mode HALF_B (f=0.60, phase=0.55, red_fire=True) -> stays 25 ms
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.60))
    d_slow = pol.observe(obs, t + 34_000_000, (540, 960), now_ns=t + 39_000_000)
    assert d_slow.hold_ms == 25.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is False

    # Hyper-fast HALF_B (f=1.20, phase=0.55, red_fire=True) -> excluded (< 25 ms)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 1.20))
    d_hyper = pol.observe(obs, t + 51_000_000, (540, 960), now_ns=t + 56_000_000)
    assert d_hyper.hold_ms < 25.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is False

    # First-frame red_score >= 0.05 (before 2-frame latch) triggers 115 ms in [0.82, 1.15) when ec>=210
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=False, red_score=0.07, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.82))
    d_first = pol.observe(obs, t + 68_000_000, (540, 960), now_ns=t + 73_000_000)
    assert d_first.hold_ms == 115.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    # Late rescue (ec=120 < 140) never delayed by high hold
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.06, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.74, ec_val=120.0))
    d_late = pol.observe(obs, t + 76_000_000, (540, 960), now_ns=t + 81_000_000)
    assert d_late.hold_ms == 25.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is False

    # HALF_A (phase=0.15, f=0.83, red_fire=True) -> excluded
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.15, 0.83))
    d_half_a = pol.observe(obs, t + 85_000_000, (540, 960), now_ns=t + 90_000_000)
    assert d_half_a.hold_ms < 55.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is False

    # No red_fire and red_score=0: [0.76, 1.15) unconditionally upgrades to 100 ms; <0.76 stays baseline
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=False, red_score=0.0, side="none"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.83))
    d_no_vfx_hi = pol.observe(obs, t + 102_000_000, (540, 960), now_ns=t + 107_000_000)
    assert d_no_vfx_hi.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_floor(0.55, 0.74))
    d_no_vfx_lo = pol.observe(obs, t + 119_000_000, (540, 960), now_ns=t + 124_000_000)
    assert d_no_vfx_lo.hold_ms == 25.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is False


def test_v041_arc_overhead_kalman_coherence_and_rising_hold_blocks_mirror_teleport(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    stamp = 1_000_000_000
    freq = 1.0
    # Seed 8 Kalman updates so kt ~ 450 ms before mirror teleport
    for k in range(8):
        pol.kalman.step(
            stamp + k * 17_000_000,
            "arc",
            (ev_arc - 0.56 + k * freq * 0.017) % 1.0,
            freq,
            True,
            family="arc",
            event_phase=ev_arc,
        )
    assert pol.kalman.good_updates >= 6

    def make_fake_arc(y_top_val: float, obs_phase: float, ec_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.96,
                "mode_mass": 0.96,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.40, 0.20, 0.80],
            }
            return BoxDecision(
                True,
                "repair_window_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=obs_phase,
                frequency_hz=freq,
                observation_quality="visible",
            )
        return _fake

    pol.armed = True
    t_tp = stamp + 8 * 17_000_000
    # Multi-frame mirror teleport where _last_arc_ec was already overwritten to 195 ms
    pol._last_arc_ec = (t_tp - 17_000_000, 195.0)
    mirror_phase = (ev_arc - 0.165) % 1.0  # residual << -0.11 vs kt ~ 450ms -> rejected_streak >= 1
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.14, mirror_phase, 165.0))
    d_tp = pol.observe(obs, t_tp, (540, 960), now_ns=t_tp + 5_000_000)
    assert d_tp.jump is False
    assert d_tp.reason == "v02_arc_teleport_hold"

    # Next frame (+19ms): even if 4th Kalman rejection resets rejected_streak=0, rising overhead y_top stays blocked
    t_rise = t_tp + 19_000_000
    pol.kalman.rejected_streak = 3
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.02, (ev_arc - 0.145) % 1.0, 145.0))
    d_rise = pol.observe(obs, t_rise, (540, 960), now_ns=t_rise + 5_000_000)
    assert d_rise.jump is False
    assert d_rise.reason == "v02_arc_teleport_hold"

    # Real descending passage (y_top >= 0.20) must NOT be blocked
    t_desc = t_rise + 17_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.24, (ev_arc - 0.12) % 1.0, 120.0))
    d_desc = pol.observe(obs, t_desc, (540, 960), now_ns=t_desc + 5_000_000)
    assert d_desc.jump is True
    assert d_desc.reason == "repair_window_supported"


def test_v041_arc_deep_drop_late_rescue_bridges_above_trigger_lower_ms(monkeypatch):
    cfg = control_config(0.5)
    pol = OptimizedJumpPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True
    pol.actor.ground = 0.42
    pol.actor.player_state = "grounded"

    def make_fake_arc_not_sup(y_top_val: float, ec_ms: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.95,
                "mode_mass": 0.92,
                "event_center_ms": ec_ms,
                "trigger_lower_ms": 48.9,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=0.29,
                frequency_hz=1.40,
                observation_quality="visible",
            )
        return _fake

    stamp = 1_000_000_000
    # Shallow frame at ec=55ms >= lower_ms stays blocked
    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake_arc_not_sup(0.20, 55.0))
    d_shallow = pol.observe(obs, stamp, (540, 960), now_ns=stamp + 5_000_000)
    assert d_shallow.jump is False

    # Deep drop (y_top=0.45 > 0.35) at ec=55ms <= 85ms rescues cleanly
    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake_arc_not_sup(0.45, 55.0))
    d_deep = pol.observe(obs, stamp + 17_000_000, (540, 960), now_ns=stamp + 22_000_000)
    assert d_deep.jump is True
    assert d_deep.reason == "v01_late_rescue"


def test_v042_arc_whip_rescue_triggers_on_rapid_deep_drop_and_ignores_stale_bottom(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake_arc_step(y_top_val: float, ec_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.95,
                "mode_mass": 0.95,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=0.12,
                frequency_hz=1.10,
                observation_quality="visible",
            )
        return _fake

    t = 1_000_000_000
    # Two overhead/mid visible arc frames
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.18, 260.0))
    assert pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.25, 240.0))
    assert pol.observe(obs, t + 17_000_000, (540, 960), now_ns=t + 22_000_000).jump is False

    # Stale bottom frame (ec=520 > 290) -> ignored
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.42, 520.0))
    assert pol.observe(obs, t + 34_000_000, (540, 960), now_ns=t + 39_000_000).jump is False

    # Clear and test valid whip drop: 0.18 -> 0.42 within 34ms at ec=208
    pol._arc_y_ring.clear()
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.18, 250.0))
    assert pol.observe(obs, t + 100_000_000, (540, 960), now_ns=t + 105_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.42, 208.0))
    d_whip = pol.observe(obs, t + 134_000_000, (540, 960), now_ns=t + 139_000_000)
    assert d_whip.jump is True
    assert d_whip.reason == "v02_arc_whip_rescue"

    # Too late (ec=10 < 35) or too small dy (0.39 -> 0.43) stays False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc_step(0.42, 10.0))
    assert pol.observe(obs, t + 151_000_000, (540, 960), now_ns=t + 156_000_000).jump is False


def test_v042_arc_deep_drop_late_rescue_handles_moderate_fmass_above_040(monkeypatch):
    cfg = control_config(0.5)
    pol = OptimizedJumpPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True
    pol.actor.ground = 0.42
    pol.actor.player_state = "grounded"

    def make_fake(y_top_val: float, fmass_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": fmass_val,
                "mode_mass": 0.70,
                "event_center_ms": 44.1,
                "trigger_lower_ms": 42.0,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=0.29,
                frequency_hz=0.95,
                observation_quality="visible",
            )
        return _fake

    stamp = 1_000_000_000
    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake(0.36, 0.78))
    assert pol.observe(obs, stamp, (540, 960), now_ns=stamp + 5_000_000).jump is False

    monkeypatch.setattr(ArcCarryPolicy, "observe", make_fake(0.496, 0.78))
    d_ok = pol.observe(obs, stamp + 17_000_000, (540, 960), now_ns=stamp + 22_000_000)
    assert d_ok.jump is True
    assert d_ok.reason == "v01_late_rescue"


def test_v043_kalman_window_rescue_accepts_28_to_35ms_when_ktte_confirmed_and_fast_arc_unobs_carry(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def seed_kalman(t_end: int, ktte_target_ms: float, freq: float = 1.69):
        pol.kalman.reset()
        ph_target = (ev_arc - (ktte_target_ms / 1000.0) * freq) % 1.0
        for k in range(8):
            dt_steps = k - 7
            pol.kalman.step(
                t_end + dt_steps * 17_000_000,
                "arc",
                (ph_target + dt_steps * freq * 0.017) % 1.0,
                freq,
                True,
                family="arc",
                event_phase=ev_arc,
            )

    def make_fake_arc(reason: str, oq: str, used_obs: bool, ec_val: float, obs_ph: float, fm: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": fm,
                "mode_mass": fm,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": used_obs,
                "fsm_state": "READY_GROUNDED",
                "features": [0.46, 0.56, 0.25, 0.78] if used_obs else [None, None, None, None],
            }
            return BoxDecision(
                False,
                reason,
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=obs_ph,
                frequency_hz=1.69,
                observation_quality=oq,
            )
        return _fake

    t0 = 2_000_000_000
    # 1) ec=34.5ms with post-step kt >= 50ms rescues cleanly (270258 F3 case)
    seed_kalman(t0, 105.0)
    pol.last_reliable_ns = t0
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc("repair_window_not_supported", "visible", True, 34.5, (ev_arc - 0.058) % 1.0, 0.98))
    d_win = pol.observe(obs, t0 + 17_000_000, (540, 960), now_ns=t0 + 22_000_000)
    assert d_win.jump is True
    assert d_win.reason == "v02_kalman_window_rescue"

    # 2) ec=34.5ms when kt=42.0ms (<50ms) stays blocked (must not chase noisy <35ms spikes)
    seed_kalman(t0 + 100_000_000, 62.0)
    pol.last_reliable_ns = t0 + 100_000_000
    d_low_kt = pol.observe(obs, t0 + 117_000_000, (540, 960), now_ns=t0 + 122_000_000)
    assert d_low_kt.jump is False

    # 3) Fast arc unobserved repair_window_not_supported (887310 F2 case) triggers v02_kalman_occlusion_carry
    seed_kalman(t0 + 200_000_000, 105.0)
    pol.last_reliable_ns = t0 + 170_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc("repair_window_not_supported", "unobserved", False, 170.0, (ev_arc - 0.14) % 1.0, 0.99))
    d_carry = pol.observe(obs, t0 + 217_000_000, (540, 960), now_ns=t0 + 222_000_000)
    assert d_carry.jump is True
    assert d_carry.reason == "v02_kalman_occlusion_carry"


def test_v043_arc_whip_rescue_bridges_2_frame_occlusion_and_moderate_fmass_at_044(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(y_top_val, ec_val: float, oq: str, used_obs: bool, fm: float, ph_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": fm,
                "mode_mass": fm,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": used_obs,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78] if y_top_val is not None else [None, None, None, None],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=ph_val,
                frequency_hz=0.95,
                observation_quality=oq,
            )
        return _fake

    t = 1_000_000_000
    # Frame at y_top=0.04 (kt ~ 344ms -> ~257ms after 82ms), then 2 unobserved frames, then y_top=0.464 at ec=38.4ms, fm=0.73 (368284 F1 case)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.04, 381.5, "visible", True, 1.00, 0.04))
    assert pol.observe(obs, t, (540, 960), now_ns=t + 5_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(None, 360.0, "unobserved", False, 1.00, 0.99))
    assert pol.observe(obs, t + 37_000_000, (540, 960), now_ns=t + 42_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(None, 332.0, "unobserved", False, 0.69, 0.02))
    assert pol.observe(obs, t + 64_000_000, (540, 960), now_ns=t + 69_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.464, 38.4, "visible", True, 0.73, 0.32))
    d_rescue = pol.observe(obs, t + 82_000_000, (540, 960), now_ns=t + 87_000_000)
    assert d_rescue.jump is True
    assert d_rescue.reason == "v02_arc_whip_rescue"


def test_v044_overhead_kalman_conflict_tier2_blocks_y021_to_025_and_deep_drop_030_unblocks_whip(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake_arc(y_top_val: float, obs_phase: float, ec_val: float, freq_val: float = 0.95):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.99,
                "mode_mass": 0.99,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.40, 0.20, 0.80],
            }
            return BoxDecision(
                True,
                "repair_window_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=obs_phase,
                frequency_hz=freq_val,
                observation_quality="visible",
            )
        return _fake

    def seed_arc(t_start: int, lead_ph: float, freq_val: float = 0.95):
        pol.kalman.reset()
        for k in range(8):
            pol.kalman.step(
                t_start + k * 17_000_000,
                "arc",
                (ev_arc - lead_ph + k * freq_val * 0.017) % 1.0,
                freq_val,
                True,
                family="arc",
                event_phase=ev_arc,
            )

    # 1) Tier-2 blocks B2_alt_early: y_top=0.22, blue_wind=False, rejected_streak>=1, kt>=400, kt-ec>=240
    t1 = 1_000_000_000
    seed_arc(t1, 0.56, 0.95)  # kt ~ 440 ms after 8 steps
    t_test1 = t1 + 8 * 17_000_000
    pol._last_arc_ec = (t_test1 - 17_000_000, 175.0)
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=False, red_score=0.0, blue_score=0.04, side="none"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.22, (ev_arc - 0.16) % 1.0, 161.0, 0.95))
    d_b2 = pol.observe(obs, t_test1, (540, 960), now_ns=t_test1 + 5_000_000)
    assert d_b2.jump is False
    assert d_b2.reason == "v02_arc_teleport_hold"

    # 2) Same state with blue_wind=True must NOT be blocked by tier-2
    t2 = 3_000_000_000
    seed_arc(t2, 0.56, 0.95)
    t_test2 = t2 + 8 * 17_000_000
    pol._last_arc_ec = (t_test2 - 17_000_000, 175.0)
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=True, red_score=0.0, blue_score=0.65, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.22, (ev_arc - 0.16) % 1.0, 161.0, 0.95))
    d_bw = pol.observe(obs, t_test2, (540, 960), now_ns=t_test2 + 5_000_000)
    assert d_bw.jump is True
    assert d_bw.reason == "repair_window_supported"

    # 3) Fast whip deep_drop >= 0.30 & kt <= 350 unblocks one-frame ec drop (593709 F3 case)
    t3 = 5_000_000_000
    seed_arc(t3, 0.44, 0.96)  # kt ~ 320 ms
    t_test3 = t3 + 8 * 17_000_000
    pol._last_arc_ec = (t_test3 - 17_000_000, 333.8)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake_arc(0.31, (ev_arc - 0.13) % 1.0, 135.0, 0.96))
    d_unblock = pol.observe(obs, t_test3, (540, 960), now_ns=t_test3 + 5_000_000)
    assert d_unblock.jump is True
    assert d_unblock.reason == "repair_window_supported"


def test_v044_arc_whip_rescue_handles_lagging_kalman_up_to_345ms_and_y036_fast_plunge(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(y_top_val: float, ec_val: float, ph_val: float, fm: float = 0.99):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": fm,
                "mode_mass": fm,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=ph_val,
                frequency_hz=1.02,
                observation_quality="visible",
            )
        return _fake

    t = 1_000_000_000
    # Seed kt ~ 315ms, prev_min_y = 0.13, then fast plunge to y_top=0.38 (dy=0.25>=0.18), ec=248.6, kt~294ms -> rescued
    for k in range(7):
        pol.kalman.step(
            t + k * 17_000_000,
            "arc",
            (ev_arc - 0.44 + k * 1.02 * 0.017) % 1.0,
            1.02,
            True,
            family="arc",
            event_phase=ev_arc,
        )
    t_prev = t + 7 * 17_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.13, 337.2, (ev_arc - 0.34) % 1.0))
    assert pol.observe(obs, t_prev, (540, 960), now_ns=t_prev + 5_000_000).jump is False

    t_plunge = t_prev + 54_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.38, 248.6, (ev_arc - 0.26) % 1.0, fm=0.95))
    d_whip = pol.observe(obs, t_plunge, (540, 960), now_ns=t_plunge + 5_000_000)
    assert d_whip.jump is True
    assert d_whip.reason == "v02_arc_whip_rescue"

    # Shallow dy (< 0.18) at y_top=0.37 must NOT fire whip rescue
    t2 = 4_000_000_000
    pol.kalman.reset()
    pol._arc_y_ring.clear()
    for k in range(7):
        pol.kalman.step(
            t2 + k * 17_000_000,
            "arc",
            (ev_arc - 0.44 + k * 1.02 * 0.017) % 1.0,
            1.02,
            True,
            family="arc",
            event_phase=ev_arc,
        )
    t2_prev = t2 + 7 * 17_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.27, 290.0, (ev_arc - 0.30) % 1.0))
    assert pol.observe(obs, t2_prev, (540, 960), now_ns=t2_prev + 5_000_000).jump is False
    t2_next = t2_prev + 17_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.37, 248.6, (ev_arc - 0.25) % 1.0, fm=0.95))
    assert pol.observe(obs, t2_next, (540, 960), now_ns=t2_next + 5_000_000).jump is False


def test_v045_arc_whip_rescue_pvb_confirmed_descent_and_blocks_single_frame_glitch(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(y_top_val: float, ec_val: float, ph_val: float, oq: str, fm: float = 0.99):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": fm,
                "mode_mass": fm,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=ph_val,
                frequency_hz=1.00,
                observation_quality=oq,
            )
        return _fake

    t = 1_000_000_000
    for k in range(7):
        pol.kalman.step(
            t + k * 17_000_000,
            "arc",
            (ev_arc - 0.34 + k * 1.00 * 0.017) % 1.0,
            1.00,
            True,
            family="arc",
            event_phase=ev_arc,
        )
    t_seed = t + 7 * 17_000_000
    # Min frame y=0.07 (40ms ago), confirmed descent y=0.20 (>=0.18, 20ms ago), then partial_visible_bounds y=0.45 -> rescued
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.07, 290.0, (ev_arc - 0.29) % 1.0, "visible", 1.00))
    assert pol.observe(obs, t_seed, (540, 960), now_ns=t_seed + 5_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.20, 268.0, (ev_arc - 0.27) % 1.0, "visible", 1.00))
    assert pol.observe(obs, t_seed + 20_000_000, (540, 960), now_ns=t_seed + 25_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.45, 250.0, (ev_arc - 0.25) % 1.0, "partial_visible_bounds", 0.99))
    d_pvb = pol.observe(obs, t_seed + 40_000_000, (540, 960), now_ns=t_seed + 45_000_000)
    assert d_pvb.jump is True
    assert d_pvb.reason == "v02_arc_whip_rescue"

    # Single-frame partial_visible_bounds glitch from y=0.08 (<0.18) must be blocked
    t2 = 4_000_000_000
    pol.kalman.reset()
    pol._arc_y_ring.clear()
    for k in range(7):
        pol.kalman.step(
            t2 + k * 17_000_000,
            "arc",
            (ev_arc - 0.34 + k * 1.00 * 0.017) % 1.0,
            1.00,
            True,
            family="arc",
            event_phase=ev_arc,
        )
    t2_seed = t2 + 7 * 17_000_000
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.08, 270.0, (ev_arc - 0.27) % 1.0, "visible", 1.00))
    assert pol.observe(obs, t2_seed, (540, 960), now_ns=t2_seed + 5_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.51, 250.0, (ev_arc - 0.25) % 1.0, "partial_visible_bounds", 0.99))
    d_glitch = pol.observe(obs, t2_seed + 18_000_000, (540, 960), now_ns=t2_seed + 23_000_000)
    assert d_glitch.jump is False


def test_v045_arc_whip_rescue_high_kalman_lag_and_blocks_excessive_lag(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(y_top_val: float, ec_val: float, ph_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.99,
                "mode_mass": 0.99,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=ph_val,
                frequency_hz=1.00,
                observation_quality="visible",
            )
        return _fake

    def seed_kt(t_end: int, kt_ms: float):
        pol.kalman.reset()
        pol._arc_y_ring.clear()
        ph_t = (ev_arc - (kt_ms / 1000.0) * 1.00) % 1.0
        for k in range(8):
            dt_s = k - 7
            pol.kalman.step(
                t_end + dt_s * 17_000_000,
                "arc",
                (ph_t + dt_s * 1.00 * 0.017) % 1.0,
                1.00,
                True,
                family="arc",
                event_phase=ev_arc,
            )

    # 1) kt ~ 388ms (<=405), ec=158ms (<=260), y_top=0.45, dy=0.31 -> rescued
    t1 = 1_000_000_000
    seed_kt(t1, 415.0)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.14, 340.0, (ev_arc - 0.34) % 1.0))
    assert pol.observe(obs, t1 + 17_000_000, (540, 960), now_ns=t1 + 22_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.45, 158.0, (ev_arc - 0.16) % 1.0))
    d_ok = pol.observe(obs, t1 + 34_000_000, (540, 960), now_ns=t1 + 39_000_000)
    assert d_ok.jump is True
    assert d_ok.reason == "v02_arc_whip_rescue"

    # 2) kt ~ 420ms (>405) stays blocked
    t2 = 3_000_000_000
    seed_kt(t2, 450.0)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.14, 440.0, (ev_arc - 0.44) % 1.0))
    assert pol.observe(obs, t2 + 17_000_000, (540, 960), now_ns=t2 + 22_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.45, 158.0, (ev_arc - 0.16) % 1.0))
    assert pol.observe(obs, t2 + 34_000_000, (540, 960), now_ns=t2 + 39_000_000).jump is False

    # 3) kt ~ 396ms (345 < kt <= 405) but ec=280ms (>260) stays blocked
    t3 = 5_000_000_000
    seed_kt(t3, 415.0)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.14, 340.0, (ev_arc - 0.40) % 1.0))
    assert pol.observe(obs, t3 + 17_000_000, (540, 960), now_ns=t3 + 22_000_000).jump is False
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.45, 280.0, (ev_arc - 0.39) % 1.0))
    assert pol.observe(obs, t3 + 34_000_000, (540, 960), now_ns=t3 + 39_000_000).jump is False


def test_v045_kalman_half_a_accel_triggers_and_guards(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    flr_idx = pol.names.index("floor")
    ev_flr = float(pol.events[flr_idx][0])
    obs = Observation(
        features=np.array(pol.templates[flr_idx][5], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(ec_val: float, freq_val: float, obs_ph: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = flr_idx
            self.last_diagnostic = {
                "family": "floor",
                "family_mass": 1.00,
                "mode_mass": 1.00,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [0.45, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                False,
                "repair_window_not_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="floor",
                phase=obs_ph,
                frequency_hz=freq_val,
                observation_quality="visible",
            )
        return _fake

    def seed_floor(t_end: int, kt_ms: float, k_freq: float):
        pol.kalman.reset()
        ph_t = (ev_flr - (kt_ms / 1000.0) * k_freq) % 1.0
        for k in range(8):
            dt_s = k - 7
            pol.kalman.step(
                t_end + dt_s * 17_000_000,
                "floor",
                (ph_t + dt_s * k_freq * 0.017) % 1.0,
                k_freq,
                True,
                family="floor",
                event_phase=ev_flr,
            )

    # 1) Slow HALF_A (f=0.45, phase=0.10, ec=314, kt~220 -> ec-kt=94 >= 80) -> rescued
    t1 = 1_000_000_000
    seed_floor(t1, 240.0, 0.85)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(314.0, 0.45, 0.10))
    d_ok = pol.observe(obs, t1 + 17_000_000, (540, 960), now_ns=t1 + 22_000_000)
    assert d_ok.jump is True
    assert d_ok.reason == "v02_kalman_half_a_accel"

    # 2) ec - kt < 80 (ec=314, kt~264 -> diff=50) stays blocked
    t2 = 3_000_000_000
    seed_floor(t2, 285.0, 0.48)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(314.0, 0.45, 0.10))
    assert pol.observe(obs, t2 + 17_000_000, (540, 960), now_ns=t2 + 22_000_000).jump is False

    # 3) f=0.62 (>= 0.55) stays blocked
    t3 = 5_000_000_000
    seed_floor(t3, 240.0, 0.85)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(314.0, 0.62, 0.10))
    assert pol.observe(obs, t3 + 17_000_000, (540, 960), now_ns=t3 + 22_000_000).jump is False


def test_v045_floor_brake_high_hold_branches_and_guards(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    flr_idx = pol.names.index("floor")
    ev_flr = float(pol.events[flr_idx][0])
    obs = Observation(
        features=np.array(pol.templates[flr_idx][5], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(ec_val: float, freq_val: float, obs_ph: float, reason: str):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = flr_idx
            self.last_diagnostic = {
                "family": "floor",
                "family_mass": 1.00,
                "mode_mass": 1.00,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [0.55, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                True,
                reason,
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="floor",
                phase=obs_ph,
                frequency_hz=freq_val,
                observation_quality="visible",
            )
        return _fake

    def seed_kt(t_end: int, kt_ms: float, freq_val: float):
        pol.kalman.reset()
        ph_t = (ev_flr - (kt_ms / 1000.0) * freq_val) % 1.0
        for k in range(8):
            dt_s = k - 7
            pol.kalman.step(
                t_end + dt_s * 17_000_000,
                "floor",
                (ph_t + dt_s * freq_val * 0.017) % 1.0,
                freq_val,
                True,
                family="floor",
                event_phase=ev_flr,
            )

    # Branch 3a: HALF_B f=0.71, blue_wind=True, ec=275, kt~195 (ec - kt = 80 >= 40) -> hold 100ms
    t1 = 1_000_000_000
    seed_kt(t1, 217.0, 0.71)
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=True, red_score=0.0, blue_score=0.45, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(275.0, 0.71, 0.55, "v01_floor_half_b_lead"))
    d_3a = pol.observe(obs, t1 + 17_000_000, (540, 960), now_ns=t1 + 22_000_000)
    assert d_3a.jump is True
    assert d_3a.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    # Branch 3a negative: ec=275, kt~278 (ec - kt < 40) -> standard 25ms
    t1b = 2_000_000_000
    seed_kt(t1b, 300.0, 0.71)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(275.0, 0.71, 0.55, "v01_floor_half_b_lead"))
    d_3a_neg = pol.observe(obs, t1b + 17_000_000, (540, 960), now_ns=t1b + 22_000_000)
    assert d_3a_neg.hold_ms == 25.0

    # Branch 3b: HALF_A f=0.86, phase=0.005, red_fire=True, ec=267, kt~290.5 (kt - ec = 23.5 >= 20, rs=0) -> hold 100ms
    t2 = 3_000_000_000
    seed_kt(t2, 335.0, 0.80)
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.30, blue_score=0.0, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(267.0, 0.86, 0.005, "repair_window_supported"))
    d_3b = pol.observe(obs, t2 + 17_000_000, (540, 960), now_ns=t2 + 22_000_000)
    assert d_3b.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    # Branch 3b negative: kt~260 (kt - ec < 20) -> standard short hold
    t2b = 4_000_000_000
    seed_kt(t2b, 282.0, 0.86)
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(267.0, 0.86, 0.01, "repair_window_supported"))
    d_3b_neg = pol.observe(obs, t2b + 17_000_000, (540, 960), now_ns=t2b + 22_000_000)
    assert d_3b_neg.hold_ms < 30.0

    # Branch 3c: HALF_B v01_floor_half_b_lead f=0.52, ec=425, kt~445 (kt - ec = 20 >= 10), red_score=0.34 -> hold 100ms
    t3 = 5_000_000_000
    seed_kt(t3, 467.0, 0.52)
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.34, blue_score=0.0, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(425.0, 0.52, 0.52, "v01_floor_half_b_lead"))
    d_3c = pol.observe(obs, t3 + 17_000_000, (540, 960), now_ns=t3 + 22_000_000)
    assert d_3c.hold_ms == 100.0
    assert pol.last_diagnostic["v041_floor_brake_high_jump"] is True

    # Branch 3c negative: red_score=0.10 (< 0.22) -> standard 25ms
    t3b = 6_000_000_000
    seed_kt(t3b, 467.0, 0.52)
    pol.set_turner_vfx(TurnerVfxState(red_fire=True, blue_wind=False, red_score=0.10, blue_score=0.0, side="right"))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(425.0, 0.52, 0.52, "v01_floor_half_b_lead"))
    d_3c_neg = pol.observe(obs, t3b + 17_000_000, (540, 960), now_ns=t3b + 22_000_000)
    assert d_3c_neg.hold_ms == 25.0


def test_v05_arc_blue_wind_ending_top_stall_hold_and_25ms_floor(monkeypatch):
    cfg = control_config(0.5)
    pol = V02KalmanPolicy("jump-rope", cfg)
    arc_idx = pol.names.index("arc")
    ev_arc = float(pol.events[arc_idx][0])
    obs = Observation(
        features=np.array(pol.templates[arc_idx][18], float),
        valid=np.ones(4, bool),
        rope_xyxy=(200.0, 200.0, 760.0, 320.0),
        marker_xyxy=(490.0, 200.0, 510.0, 220.0),
        detections=np.empty((0, 6), np.float32),
        timings_ms={},
    )
    pol.armed = True

    def make_fake(y_top_val: float, ec_val: float, freq_val: float):
        def _fake(self, frame, s, shape, *, now_ns=None):
            self.mode = arc_idx
            self.last_diagnostic = {
                "family": "arc",
                "family_mass": 0.99,
                "mode_mass": 0.99,
                "event_center_ms": ec_val,
                "motion_range": 0.05,
                "motion_minimum": 0.008,
                "used_current_observation": True,
                "fsm_state": "READY_GROUNDED",
                "features": [y_top_val, 0.56, 0.25, 0.78],
            }
            return BoxDecision(
                True,
                "repair_window_supported",
                capture_ns=s,
                valid_until_ns=None,
                ready=True,
                mode="arc",
                phase=(ev_arc - (ec_val / 1000.0) * freq_val) % 1.0,
                frequency_hz=freq_val,
                observation_quality="visible",
            )
        return _fake

    # Seed coherent Kalman tracking so braking hold doesn't trigger independently
    t = 1_000_000_000
    for k in range(8):
        pol.kalman.step(t + k * 17_000_000, "arc", (ev_arc - 0.14 * 1.44 + (k - 7) * 1.44 * 0.017) % 1.0, 1.44, True, family="arc", event_phase=ev_arc)

    # 1) blue_wind ending (blue_age_ms=500 >= 450, blue_score=0.25 <= 0.32), y_top=0.10 <= 0.15, ec=135 > 95, f=1.44 -> held
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=True, red_score=0.0, blue_score=0.25, side="right", blue_age_ms=500.0))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.10, 135.0, 1.44))
    d_held = pol.observe(obs, t + 17_000_000, (540, 960), now_ns=t + 22_000_000)
    assert d_held.jump is False
    assert d_held.reason == "v05_arc_bw_brake_hold"

    # 2) Descent confirmed (y_top=0.18 > 0.15) -> released with >= 25.0ms hold floor
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.18, 108.0, 1.44))
    d_rel_y = pol.observe(obs, t + 34_000_000, (540, 960), now_ns=t + 39_000_000)
    assert d_rel_y.jump is True
    assert d_rel_y.reason == "repair_window_supported"
    assert d_rel_y.hold_ms == 25.0

    # 3) Emergency ec<=95 release even at y_top=0.14 -> released with >= 25.0ms hold floor
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.14, 90.0, 1.44))
    d_rel_ec = pol.observe(obs, t + 51_000_000, (540, 960), now_ns=t + 56_000_000)
    assert d_rel_ec.jump is True
    assert d_rel_ec.hold_ms == 25.0

    # 4) Active blue_wind (blue_age_ms=0) or hyper-speed f=1.70 -> NOT held
    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=True, red_score=0.0, blue_score=0.25, side="right", blue_age_ms=0.0))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.10, 135.0, 1.44))
    assert pol.observe(obs, t + 68_000_000, (540, 960), now_ns=t + 73_000_000).jump is True

    pol.set_turner_vfx(TurnerVfxState(red_fire=False, blue_wind=True, red_score=0.0, blue_score=0.25, side="right", blue_age_ms=550.0))
    monkeypatch.setattr(OptimizedJumpPolicy, "observe", make_fake(0.10, 135.0, 1.70))
    d_hyper = pol.observe(obs, t + 85_000_000, (540, 960), now_ns=t + 90_000_000)
    assert d_hyper.jump is True
    assert d_hyper.hold_ms < 25.0
