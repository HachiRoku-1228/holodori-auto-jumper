"""V0.2 Experimental: Alpha-Beta / Kalman phase tracker and speed-adaptive pulse duration."""
from __future__ import annotations

from collections import deque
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
    if family == "floor":
        ref_ms = float(cfg.get("dynamic_hold_floor_ref_interval_ms", 600.0))
    else:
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
        self._phase_ring = deque(maxlen=6)
        self._last_arc_ec: tuple[int, float] | None = None
        super().__init__(name, config, max_occlusion_carry_ms=220.0, **kwargs)

    def reset(self):
        super().reset()
        self.kalman.reset()
        self._phase_ring.clear()
        self._last_arc_ec = None

    def invalidate_observation(self):
        super().invalidate_observation()
        self.kalman.reset()
        self._phase_ring.clear()
        self._last_arc_ec = None

    def mark_loss(self, stamp):
        super().mark_loss(stamp)
        self.kalman.reset()
        self._phase_ring.clear()
        self._last_arc_ec = None

    def _instantaneous_freq_hz(self, mode: str | None) -> float | None:
        if mode is None or len(self._phase_ring) < 5:
            return None
        if any(m != mode for _, m, _ in self._phase_ring):
            return None
        dt = (self._phase_ring[-1][0] - self._phase_ring[0][0]) / 1e9
        dph = (self._phase_ring[-1][2] - self._phase_ring[0][2]) % 1.0
        if 0.04 < dt < 0.16 and 0.01 < dph < 0.35:
            return dph / dt
        return None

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

        if reliable and d.mode is not None and d.phase is not None:
            if self._phase_ring and self._phase_ring[-1][1] != d.mode:
                self._phase_ring.clear()
            self._phase_ring.append((int(stamp), d.mode, float(d.phase)))
        f_inst = self._instantaneous_freq_hz(d.mode)

        diag["kalman_phase"] = round(k_phase, 4) if k_phase is not None else None
        diag["kalman_freq_hz"] = round(k_freq, 4) if k_freq is not None else None
        diag["kalman_tte_ms"] = round(k_tte_ms, 2) if k_tte_ms is not None else None
        diag["instantaneous_freq_hz"] = round(f_inst, 3) if f_inst is not None else None

        # Fix #3: Kalman deceleration guard on floor_reservation_due
        if d.jump and d.reason == "floor_reservation_due" and self.kalman.good_updates >= 6 and k_tte_ms is not None:
            base_lead = float(self.config["floor_lead_ms"])
            hb = self._half_b_floor_boost_ms("floor", d.phase, d.frequency_hz)
            if k_tte_ms > base_lead + hb + 50.0:
                self.floor_pending = None
                self.floor_evidence.clear()
                self.suppressed_duplicates += 1
                diag["suppressed_duplicate"] = True
                d = replace(d, jump=False, reason="stale_reservation_rejected")

        # Fix #2b: Unified arc braking hold across normal/carry/reservation jumps during deceleration
        ec_now = diag.get("event_center_ms")
        if (
            d.jump
            and family == "arc"
            and d.reason in ("repair_window_supported", "arc_reservation_due", "v01_occlusion_carry")
        ):
            fq = d.frequency_hz or 0.0
            if fq >= 1.20 and ec_now is not None and ec_now > 125.0 and f_inst is not None and f_inst < 0.82 * fq:
                diag["v02_arc_braking_hold"] = True
                d = replace(d, jump=False, reason="v02_arc_braking_hold")

        # Pure 1-frame continuity confirmation against mirror teleports without altering belief weights
        if (
            d.jump
            and family == "arc"
            and d.reason == "repair_window_supported"
            and ec_now is not None
            and self._last_arc_ec is not None
        ):
            prev_ts, prev_ec = self._last_arc_ec
            if 0 < (int(stamp) - prev_ts) <= 40_000_000 and prev_ec >= 280.0 and (prev_ec - ec_now) > 120.0:
                diag["v02_arc_teleport_hold"] = True
                d = replace(d, jump=False, reason="v02_arc_teleport_hold")
        if family == "arc" and ec_now is not None and diag.get("family_mass", 0.0) >= 0.80:
            self._last_arc_ec = (int(stamp), float(ec_now))
        elif family != "arc":
            self._last_arc_ec = None

        # Fix #1b: Kalman acceleration trigger on slow HALF_B floor
        if (
            not d.jump
            and d.reason == "repair_window_not_supported"
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and family == "floor"
            and d.phase is not None
            and 0.45 <= float(d.phase) < 0.78
            and (d.frequency_hz or 0.0) < 0.65
            and self.kalman.good_updates >= 6
            and k_tte_ms is not None
            and diag.get("used_current_observation")
            and diag.get("family_mass", 0.0) >= 0.90
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
        ):
            ec_val = diag.get("event_center_ms")
            if ec_val is not None and 268.95 < ec_val <= 385.0 and 110.0 <= k_tte_ms <= 290.0:
                diag["v02_kalman_half_b_accel"] = True
                d = replace(d, jump=True, reason="v02_kalman_half_b_accel")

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

        # Fix #2a: Tightened partial-occlusion awm collapse rescue on arc passages using smooth Kalman tte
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
            eff_freq = max(float(k_freq), float(d.frequency_hz or 0.0))
            lead_ms = speed_lead_ms(self.config["arc_lead_ms"], eff_freq, "arc", self.config)
            ec_val = diag.get("event_center_ms")
            if ec_val is not None and 35.0 <= ec_val <= lead_ms and 40.0 <= k_tte_ms <= lead_ms:
                low_conf = d.observation_quality != "visible" or diag.get("family_mass", 0.0) < 0.85
                if low_conf or (ec_val <= lead_ms - 15.0 and k_tte_ms <= lead_ms - 10.0):
                    diag["v02_kalman_window_rescue"] = True
                    d = replace(d, jump=True, reason="v02_kalman_window_rescue")

        hold_ms = compute_hold_ms(d.frequency_hz or k_freq, family, self.config)
        diag["recommended_hold_ms"] = hold_ms
        if d.jump:
            return replace(d, hold_ms=hold_ms)
        return d
