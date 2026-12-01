"""V0.2 Experimental: Alpha-Beta / Kalman phase tracker and speed-adaptive pulse duration."""
from __future__ import annotations

from dataclasses import replace
import math

from .fsm_policy import OptimizedJumpPolicy
from .speed import speed_lead_ms


def compute_hold_ms(frequency_hz: float | None, family: str | None, config: dict | None = None) -> float:
    """Adapt jump press duration (8-45 ms, calibrated 14-25 ms) to rope passage rate.

    Manual video physics (02_manual_111_var_jump & 03_manual_2rounds_144_118) show:
      - Short tap (~25ms): ~60-64px height, ~383-400ms airtime
      - Long hold: ~100px height, ~517-567ms airtime
    At high passage rates (interval < 800 ms), trimming hold_ms down to 14 ms
    reduces unnecessary airtime and maximizes grounded landing margin.
    """
    cfg = config or {}
    base_hold = float(cfg.get("hold_ms", 25.0))
    if not frequency_hz or not math.isfinite(frequency_hz) or frequency_hz <= 0:
        return base_hold
    divisor = 2.0 if family == "floor" else 1.0
    passage_interval_ms = 1000.0 / (frequency_hz * divisor)
    ref_ms = float(cfg.get("dynamic_hold_ref_interval_ms", 800.0))
    slope = float(cfg.get("dynamic_hold_slope", 0.04))
    min_hold = float(cfg.get("dynamic_hold_min_ms", 14.0))
    max_hold = float(cfg.get("dynamic_hold_max_ms", 28.0))
    reduction = max(0.0, (ref_ms - passage_interval_ms) * slope)
    return round(max(min_hold, min(max_hold, base_hold - reduction)), 2)


class AlphaBetaPhaseTracker:
    """Lightweight wrapped-phase & frequency Alpha-Beta tracker with innovation gating."""

    def __init__(self, alpha: float = 0.45, beta: float = 0.08, gate_cycles: float = 0.18) -> None:
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.gate_cycles = float(gate_cycles)
        self.reset()

    def reset(self) -> None:
        self.mode: str | None = None
        self.phase: float | None = None
        self.freq_hz: float | None = None
        self.last_ns: int | None = None
        self.good_updates = 0
        self.rejected_streak = 0

    def step(
        self,
        stamp_ns: int,
        mode: str,
        obs_phase: float | None,
        obs_freq_hz: float | None,
        reliable: bool,
    ) -> tuple[float | None, float | None]:
        if self.mode != mode or self.phase is None or self.last_ns is None:
            if reliable and obs_phase is not None and obs_freq_hz is not None and obs_freq_hz > 0:
                self.mode = mode
                self.phase = float(obs_phase) % 1.0
                self.freq_hz = float(obs_freq_hz)
                self.last_ns = int(stamp_ns)
                self.good_updates = 1
                self.rejected_streak = 0
            return self.phase, self.freq_hz

        dt = (stamp_ns - self.last_ns) / 1e9
        if dt <= 0 or dt > 0.5:
            self.reset()
            return None, None

        self.last_ns = int(stamp_ns)
        pred_phase = (self.phase + self.freq_hz * dt) % 1.0

        if not reliable or obs_phase is None:
            self.phase = pred_phase
            return self.phase, self.freq_hz

        residual = ((float(obs_phase) - pred_phase + 0.5) % 1.0) - 0.5
        if abs(residual) > self.gate_cycles:
            self.rejected_streak += 1
            if self.rejected_streak < 4:
                self.phase = pred_phase
                return self.phase, self.freq_hz
            # Re-lock after sustained shift (e.g., mode phase jump)
            self.phase = float(obs_phase) % 1.0
            if obs_freq_hz and obs_freq_hz > 0:
                self.freq_hz = float(obs_freq_hz)
            self.rejected_streak = 0
            self.good_updates = 1
            return self.phase, self.freq_hz

        self.rejected_streak = 0
        self.phase = (pred_phase + self.alpha * residual) % 1.0
        if dt >= 0.004:
            omega_corr = (self.beta / dt) * residual
            new_freq = max(0.25, min(3.5, self.freq_hz + omega_corr))
            # Gently anchor to template-estimated frequency when available
            if obs_freq_hz and obs_freq_hz > 0:
                new_freq = 0.85 * new_freq + 0.15 * float(obs_freq_hz)
            self.freq_hz = new_freq
        self.good_updates += 1
        return self.phase, self.freq_hz

    def time_to_event_ms(self, event_phases) -> float | None:
        if self.phase is None or self.freq_hz is None or self.freq_hz <= 0 or not len(event_phases):
            return None
        dist = min(((float(e) - self.phase) % 1.0) for e in event_phases)
        return (dist / self.freq_hz) * 1000.0


class V02KalmanPolicy(OptimizedJumpPolicy):
    """V0.2 experimental policy: Alpha-Beta phase prediction + speed-adaptive hold_ms."""

    def __init__(self, name, config, **kwargs):
        self.kalman = AlphaBetaPhaseTracker()
        super().__init__(name, config, max_occlusion_carry_ms=220.0, **kwargs)

    def reset(self):
        super().reset()
        self.kalman.reset()

    def invalidate_observation(self):
        super().invalidate_observation()
        self.kalman.reset()

    def mark_loss(self, stamp):
        super().mark_loss(stamp)
        self.kalman.reset()

    def observe(self, frame, stamp, shape, *, now_ns=None):
        d = super().observe(frame, stamp, shape, now_ns=now_ns)
        now = int(stamp if now_ns is None else now_ns)
        diag = self.last_diagnostic
        family = diag.get("family")

        reliable = bool(
            diag.get("used_current_observation")
            and d.observation_quality == "visible"
            and diag.get("family_mass", 0.0) >= 0.85
            and diag.get("mode_mass", 0.0) >= 0.65
        )
        k_phase, k_freq = self.kalman.step(int(stamp), d.mode, d.phase, d.frequency_hz, reliable)
        k_tte_ms = None
        if self.mode is not None and k_phase is not None:
            raw_tte = self.kalman.time_to_event_ms(self.events[self.mode])
            if raw_tte is not None:
                k_tte_ms = max(0.0, raw_tte - (now - int(stamp)) / 1e6)

        diag["kalman_phase"] = round(k_phase, 4) if k_phase is not None else None
        diag["kalman_freq_hz"] = round(k_freq, 4) if k_freq is not None else None
        diag["kalman_tte_ms"] = round(k_tte_ms, 2) if k_tte_ms is not None else None

        # Kalman occlusion bridge when template pure prediction timed out (up to 220ms)
        if (
            not d.jump
            and d.reason == "no_supported_observation"
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and self.kalman.good_updates >= 6
            and k_tte_ms is not None
            and k_freq is not None
            and self.last_reliable_ns is not None
            and 0 <= (now - self.last_reliable_ns) <= 220_000_000
            and family in ("floor", "arc")
        ):
            base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
            lead_ms = speed_lead_ms(base_lead, k_freq, family, self.config)
            if 40.0 <= k_tte_ms <= lead_ms:
                d = replace(d, jump=True, reason="v02_kalman_occlusion_carry")

        # Partial-occlusion awm collapse rescue on arc passages using smooth Kalman tte
        if (
            not d.jump
            and d.reason == "repair_window_not_supported"
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and self.kalman.good_updates >= 6
            and k_tte_ms is not None
            and k_freq is not None
            and family == "arc"
            and diag.get("family_mass", 0.0) >= 0.70
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
        ):
            lead_ms = speed_lead_ms(self.config["arc_lead_ms"], k_freq, "arc", self.config)
            ec = diag.get("event_center_ms")
            if ec is not None and 20.0 <= ec <= lead_ms and 40.0 <= k_tte_ms <= lead_ms:
                diag["v02_kalman_window_rescue"] = True
                d = replace(d, jump=True, reason="v02_kalman_window_rescue")

        hold_ms = compute_hold_ms(k_freq or d.frequency_hz, family, self.config)
        diag["recommended_hold_ms"] = hold_ms
        if d.jump:
            return replace(d, hold_ms=hold_ms)
        return d
