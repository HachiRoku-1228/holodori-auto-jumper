"""Unit tests for cross-hardware AutoLatencyCompensator."""
import pytest
from timing_control import (
    AUTO_LATENCY_MAX_MS,
    AUTO_LATENCY_MIN_MS,
    AutoLatencyCompensator,
    control_config,
)


def _feed(comp, count, *, ctrl_ms=2.8, dt_ms=18.0, allow_update=True, t0_ns=1_000_000_000):
    t = int(t0_ns)
    step = int(round(dt_ms * 1_000_000))
    out = comp.applied_offset_ms
    for _ in range(count):
        t += step
        out = comp.observe(t, ctrl_ms, allow_update=allow_update)
    return t, out


def test_deadband_keeps_rtx4050_baseline_at_zero():
    comp = AutoLatencyCompensator(enabled=True, capture_backend="dxgi")
    _feed(comp, 120, ctrl_ms=2.8, dt_ms=18.0)
    assert comp.applied_offset_ms == 0.0
    # Tiny jitter within +-1.5ms deadband remains 0.0
    comp_jitter = AutoLatencyCompensator(enabled=True, capture_backend="dxgi")
    _feed(comp_jitter, 120, ctrl_ms=3.5, dt_ms=18.5)
    assert abs(comp_jitter.raw_offset_ms) < 1.5
    assert comp_jitter.applied_offset_ms == 0.0


def test_slow_cpu_and_low_fps_shifts_lead_earlier():
    comp = AutoLatencyCompensator(enabled=True, capture_backend="dxgi")
    # +4.0ms ctrl + 0.5*(30-18) = +10.0ms raw target
    _feed(comp, 300, ctrl_ms=6.8, dt_ms=30.0)
    assert comp.raw_offset_ms == pytest.approx(10.0, abs=0.05)
    assert comp.applied_offset_ms == pytest.approx(10.0, abs=0.6)


def test_mss_and_screen_add_capture_staleness_bias():
    for backend in ("mss", "screen", "printwindow"):
        comp = AutoLatencyCompensator(enabled=True, capture_backend=backend)
        _feed(comp, 300, ctrl_ms=2.8, dt_ms=18.0)
        assert comp.raw_offset_ms == pytest.approx(6.0, abs=0.05)
        assert comp.applied_offset_ms == pytest.approx(6.0, abs=0.4)


def test_ultra_fast_gpu_high_fps_shifts_negative_within_clamp():
    comp = AutoLatencyCompensator(enabled=True, capture_backend="dxgi")
    # -1.8ms ctrl + 0.5*(8.33 - 18.0) = -6.635ms
    _feed(comp, 300, ctrl_ms=1.0, dt_ms=8.33)
    assert comp.applied_offset_ms == pytest.approx(-6.635, abs=0.5)
    assert AUTO_LATENCY_MIN_MS <= comp.applied_offset_ms < 0.0


def test_outliers_ignored_and_clamp_bounds_respected():
    comp = AutoLatencyCompensator(enabled=True, capture_backend="mss")
    # Very slow machine + mss bias -> raw > MAX_MS -> clamped to AUTO_LATENCY_MAX_MS
    t, _ = _feed(comp, 400, ctrl_ms=25.0, dt_ms=45.0)
    assert comp.applied_offset_ms == pytest.approx(AUTO_LATENCY_MAX_MS, abs=0.8)
    # Inject extreme frame stall spikes (>100ms dt, >50ms ctrl) and ensure no blowup
    comp.observe(t + 500_000_000, 120.0)
    assert len(comp._ctrl_ms) == comp.window
    assert max(comp._ctrl_ms) <= 50.0
    assert max(comp._dt_ms) <= 100.0


def test_apply_to_config_preserves_user_slider_offset():
    cfg = control_config(0.25)
    base_leads = {
        k: float(cfg[k])
        for k in ("floor_lead_ms", "arc_lead_ms", "lead_ms")
        if k in cfg
    }
    comp = AutoLatencyCompensator(enabled=True, capture_backend="dxgi")
    _feed(comp, 300, ctrl_ms=6.8, dt_ms=30.0)
    offset = comp.apply_to_config(cfg, base_leads)
    for k, v in base_leads.items():
        assert cfg[k] == pytest.approx(v + offset, abs=1e-6)
    assert cfg["floor_lead_ms"] > base_leads["floor_lead_ms"]


def test_env_var_disables_auto_latency(monkeypatch):
    monkeypatch.setenv("JUMPROPE_AUTO_LATENCY", "0")
    comp = AutoLatencyCompensator(capture_backend="mss")
    assert comp.enabled is False
    _feed(comp, 200, ctrl_ms=10.0, dt_ms=35.0)
    assert comp.applied_offset_ms == 0.0


def test_clear_timestamp_skips_pause_spike_and_allow_update_defers():
    comp = AutoLatencyCompensator(enabled=True, capture_backend="mss")
    t, _ = _feed(comp, 40, ctrl_ms=2.8, dt_ms=18.0)
    before = comp.applied_offset_ms
    # Simulate pause (clear_timestamp), then 3s resume, then allow_update=False on jump frame
    comp.clear_timestamp()
    t += 3_000_000_000
    out_jump = comp.observe(t, 20.0, allow_update=False)
    assert out_jump == before
    assert len(comp._dt_ms) < 40  # the 3s gap was not recorded as a dt sample
