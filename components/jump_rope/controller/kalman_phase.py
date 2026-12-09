"""V0.2 Experimental: Alpha-Beta / Kalman phase tracker and speed-adaptive pulse duration."""
from __future__ import annotations

from collections import deque
from dataclasses import replace
import math

from .fsm_policy import OptimizedJumpPolicy
from .speed import speed_lead_ms


def compute_hold_ms(
    frequency_hz: float | None,
    family: str | None,
    config: dict | None = None,
    *,
    red_fire: bool = False,
    blue_wind: bool = False,
) -> float:
    """Adapt jump press duration (8-65 ms) to rope speed and turner skill VFX.

    Manual video physics (02_manual_111_var_jump & 03_manual_2rounds_144_118) show:
      - Short tap (~25ms): ~60-64px height, ~383-400ms airtime
      - Long hold (~55ms): ~100px height, ~517-567ms airtime
    Red-fire aura precedes braking -> switch to a high jump (default 55 ms) on
    non-hyper-fast passages so the player stays airborne across the braked rope.
    At high passage rates or blue-wind acceleration, trim hold_ms down for fast
    landing recovery.
    """
    cfg = config or {}
    base_hold = float(cfg.get("hold_ms", 25.0))
    if red_fire and (
        (family == "floor" and (not frequency_hz or frequency_hz < 0.90))
        or (family == "arc" and (not frequency_hz or frequency_hz < 1.15))
    ):
        return round(float(cfg.get("red_fire_hold_ms", 55.0)), 2)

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
    hold = base_hold - reduction
    if blue_wind and not red_fire and passage_interval_ms < 950.0:
        hold -= float(cfg.get("blue_wind_hold_trim_ms", 3.0))
    return round(max(min_hold, min(max_hold, hold)), 2)


class AlphaBetaPhaseTracker:
    """Lightweight wrapped-phase & frequency Alpha-Beta tracker with innovation gating."""

    def __init__(self, alpha: float = 0.45, beta: float = 0.08, gate_cycles: float = 0.18) -> None:
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.gate_cycles = float(gate_cycles)
        self.reset()

    def reset(self) -> None:
        self.mode: str | None = None
        self.family: str | None = None
        self._event_phase: float | None = None
        self.phase: float | None = None
        self.freq_hz: float | None = None
        self.last_ns: int | None = None
        self.good_updates = 0
        self.rejected_streak = 0
        self._signed_res_streak = 0

    def step(
        self,
        stamp_ns: int,
        mode: str,
        obs_phase: float | None,
        obs_freq_hz: float | None,
        reliable: bool,
        *,
        family: str | None = None,
        event_phase: float | None = None,
        accel_hint: bool = False,
    ) -> tuple[float | None, float | None]:
        same_family_switch = (
            self.mode != mode
            and self.phase is not None
            and self.last_ns is not None
            and self.family is not None
            and family is not None
            and self.family == family
            and self._event_phase is not None
            and event_phase is not None
        )
        if same_family_switch:
            # Seamlessly map tracked phase into the sibling mode's phase frame (e.g. arc <-> arc_alternate)
            self.phase = (self.phase - self._event_phase + float(event_phase)) % 1.0
            self.mode = mode
            self._event_phase = float(event_phase)
        elif self.mode != mode or self.phase is None or self.last_ns is None:
            if reliable and obs_phase is not None and obs_freq_hz is not None and obs_freq_hz > 0:
                self.mode = mode
                self.family = family
                self._event_phase = float(event_phase) if event_phase is not None else None
                self.phase = float(obs_phase) % 1.0
                self.freq_hz = float(obs_freq_hz)
                self.last_ns = int(stamp_ns)
                self.good_updates = 1
                self.rejected_streak = 0
                self._signed_res_streak = 0
            return self.phase, self.freq_hz

        if family is not None:
            self.family = family
        if event_phase is not None:
            self._event_phase = float(event_phase)

        dt = (stamp_ns - self.last_ns) / 1e9
        if dt <= 0 or dt > 0.5:
            self.reset()
            return None, None

        self.last_ns = int(stamp_ns)
        pred_phase = (self.phase + self.freq_hz * dt) % 1.0

        if not reliable or obs_phase is None:
            self.phase = pred_phase
            self._signed_res_streak = 0
            return self.phase, self.freq_hz

        residual = ((float(obs_phase) - pred_phase + 0.5) % 1.0) - 0.5
        gate = min(self.gate_cycles, 0.12) if same_family_switch else self.gate_cycles
        backward_arc_glitch = self.family == "arc" and residual < -0.11
        if abs(residual) > gate or backward_arc_glitch:
            self.rejected_streak += 1
            self._signed_res_streak = 0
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
        self._signed_res_streak = 0
        self.phase = (pred_phase + self.alpha * residual) % 1.0
        if dt >= 0.004:
            omega_corr = max(-0.25, min(0.25, (self.beta / dt) * residual))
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
        self._arc_y_ring: deque[tuple[int, float]] = deque(maxlen=6)
        self._last_arc_ec: tuple[int, float] | None = None
        self._last_overhead_hold: tuple[int, float] | None = None
        self._turner_vfx = None
        self._prev_arc_unobserved = False
        super().__init__(name, config, max_occlusion_carry_ms=220.0, **kwargs)
        self.adaptive_freq = False
        self.adaptive_guard = True

    def set_turner_vfx(self, vfx) -> None:
        self._turner_vfx = vfx
        self._vfx_accel_hint = bool(vfx and getattr(vfx, "blue_wind", False))
        self._vfx_brake_hint = bool(vfx and getattr(vfx, "red_fire", False))

    def _clear_vfx_state(self) -> None:
        self._turner_vfx = None
        self._vfx_accel_hint = False
        self._vfx_brake_hint = False
        self._prev_arc_unobserved = False

    def reset(self):
        super().reset()
        self.kalman.reset()
        self._phase_ring.clear()
        self._arc_y_ring.clear()
        self._last_arc_ec = None
        self._last_overhead_hold = None
        self._clear_vfx_state()

    def invalidate_observation(self):
        super().invalidate_observation()
        self.kalman.reset()
        self._phase_ring.clear()
        self._arc_y_ring.clear()
        self._last_arc_ec = None
        self._last_overhead_hold = None
        self._clear_vfx_state()

    def mark_loss(self, stamp):
        super().mark_loss(stamp)
        self.kalman.reset()
        self._phase_ring.clear()
        self._arc_y_ring.clear()
        self._last_arc_ec = None
        self._last_overhead_hold = None
        self._clear_vfx_state()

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
        ev_phase = float(self.events[self.mode][0]) if (self.mode is not None and len(self.events[self.mode])) else None
        k_phase, k_freq = self.kalman.step(
            int(stamp),
            d.mode,
            d.phase,
            d.frequency_hz,
            reliable,
            family=family,
            event_phase=ev_phase,
            accel_hint=False,
        )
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

        red_fire = bool(getattr(self, "_vfx_brake_hint", False))
        blue_wind = bool(getattr(self, "_vfx_accel_hint", False))
        red_score = float(getattr(self._turner_vfx, "red_score", 0.0) or 0.0) if self._turner_vfx is not None else 0.0

        # Continuity and Kalman coherence guard against overhead arc mirror teleports.
        # Do not block deep drops or transitions out of unobserved gaps.
        feats = diag.get("features") or []
        y_top = feats[0] if len(feats) >= 1 and feats[0] is not None else None
        deep_drop = y_top is not None and (
            float(y_top) > 0.35
            or (float(y_top) >= 0.30 and (k_tte_ms is None or k_tte_ms <= 350.0))
        )
        unobs_exit = bool(self._prev_arc_unobserved and ec_now is not None and ec_now <= 115.0)
        held_overhead = False
        if (
            d.jump
            and family == "arc"
            and d.reason == "repair_window_supported"
            and ec_now is not None
            and not deep_drop
            and not unobs_exit
        ):
            one_frame_teleport = False
            if self._last_arc_ec is not None:
                prev_ts, prev_ec = self._last_arc_ec
                one_frame_teleport = (
                    0 < (int(stamp) - prev_ts) <= 40_000_000 and prev_ec >= 280.0 and (prev_ec - ec_now) > 120.0
                )
            overhead_kalman_conflict = (
                y_top is not None
                and self.kalman.good_updates >= 6
                and self.kalman.rejected_streak >= 1
                and k_tte_ms is not None
                and (
                    (float(y_top) < 0.20 and k_tte_ms > 320.0 and (k_tte_ms - ec_now) > 200.0)
                    or (
                        float(y_top) < 0.26
                        and not blue_wind
                        and k_tte_ms >= 400.0
                        and (k_tte_ms - ec_now) >= 240.0
                    )
                )
            )
            rising_after_overhead_hold = (
                y_top is not None
                and float(y_top) < 0.15
                and self._last_overhead_hold is not None
                and 0 < (int(stamp) - self._last_overhead_hold[0]) <= 35_000_000
                and float(y_top) < self._last_overhead_hold[1] - 0.02
            )
            if one_frame_teleport or overhead_kalman_conflict or rising_after_overhead_hold:
                diag["v02_arc_teleport_hold"] = True
                d = replace(d, jump=False, reason="v02_arc_teleport_hold")
                if (overhead_kalman_conflict or rising_after_overhead_hold) and y_top is not None:
                    self._last_overhead_hold = (int(stamp), float(y_top))
                    held_overhead = True
        if not held_overhead and (family != "arc" or y_top is None or float(y_top) >= 0.20):
            self._last_overhead_hold = None
        self._prev_arc_unobserved = (family == "arc" and not diag.get("used_current_observation"))
        if family == "arc" and ec_now is not None and diag.get("family_mass", 0.0) >= 0.80:
            self._last_arc_ec = (int(stamp), float(ec_now))
        elif family != "arc":
            self._last_arc_ec = None

        # Fix #1b: Kalman acceleration trigger on slow HALF_B floor (expanded under active accel/blue-wind)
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

        # V0.4.5: Symmetric Kalman acceleration trigger on slow HALF_A floor (ec - kt >= 80ms)
        if (
            not d.jump
            and d.reason == "repair_window_not_supported"
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and family == "floor"
            and d.phase is not None
            and (float(d.phase) < 0.20 or float(d.phase) >= 0.95)
            and 0.30 <= (d.frequency_hz or 0.0) < 0.55
            and self.kalman.good_updates >= 6
            and k_tte_ms is not None
            and diag.get("used_current_observation")
            and diag.get("family_mass", 0.0) >= 0.90
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
        ):
            ec_val = diag.get("event_center_ms")
            if (
                ec_val is not None
                and 268.95 < ec_val <= 335.0
                and 110.0 <= k_tte_ms <= 225.0
                and (ec_val - k_tte_ms) >= 80.0
            ):
                diag["v02_kalman_half_a_accel"] = True
                d = replace(d, jump=True, reason="v02_kalman_half_a_accel")

        # Kalman occlusion bridge when template pure prediction timed out (up to 300ms on fast arc, 220ms else)
        carry_limit_ns = (
            300_000_000
            if (family == "arc" and self.kalman.good_updates >= 8 and k_freq is not None and k_freq >= 1.25)
            else 220_000_000
        )
        fast_arc_unobs_carry = bool(
            d.reason == "repair_window_not_supported"
            and d.observation_quality == "unobserved"
            and family == "arc"
            and self.kalman.good_updates >= 8
            and k_freq is not None
            and k_freq >= 1.25
        )
        if (
            not d.jump
            and (d.reason == "no_supported_observation" or fast_arc_unobs_carry)
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and self.kalman.good_updates >= 6
            and k_tte_ms is not None
            and k_freq is not None
            and self.last_reliable_ns is not None
            and 0 <= (now - self.last_reliable_ns) <= carry_limit_ns
            and family in ("floor", "arc")
        ):
            base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
            lead_ms = speed_lead_ms(base_lead, k_freq, family, self.config)
            if 40.0 <= k_tte_ms <= lead_ms:
                d = replace(d, jump=True, reason="v02_kalman_occlusion_carry")

        # V0.3.1 tightened mode-flip rescue: guard against top-of-arc braking stalls (ec < 240 or f_inst < 0.82*k_freq)
        if (
            not d.jump
            and d.reason in ("repair_window_not_supported", "no_supported_observation")
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and family == "arc"
            and self.kalman.good_updates >= 8
            and self.kalman.rejected_streak >= 1
            and k_tte_ms is not None
            and k_freq is not None
            and k_freq >= 1.20
            and diag.get("family_mass", 0.0) >= 0.80
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
        ):
            lead_ms = speed_lead_ms(self.config["arc_lead_ms"], float(k_freq), "arc", self.config)
            arc_braking = f_inst is not None and f_inst < 0.82 * float(k_freq)
            if (
                not arc_braking
                and ec_now is not None
                and ec_now >= 240.0
                and ec_now > lead_ms + 40.0
                and 40.0 <= k_tte_ms <= lead_ms
            ):
                diag["v02_kalman_mode_flip_rescue"] = True
                d = replace(d, jump=True, reason="v02_kalman_mode_flip_rescue")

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
            ec_min = 28.0 if k_tte_ms >= 50.0 else 35.0
            if ec_val is not None and ec_min <= ec_val <= lead_ms and 40.0 <= k_tte_ms <= lead_ms:
                low_conf = d.observation_quality != "visible" or diag.get("family_mass", 0.0) < 0.85
                if low_conf or (ec_val <= lead_ms - 15.0 and k_tte_ms <= lead_ms - 10.0):
                    diag["v02_kalman_window_rescue"] = True
                    d = replace(d, jump=True, reason="v02_kalman_window_rescue")

        # V0.4.5: Occlusion-bridged rapid arc whip deep-drop rescue (visible / confirmed-descent pvb / high-lag kt<=405)
        prev_min_y_90ms = min(
            (yv for ts, yv in self._arc_y_ring if 0 < (int(stamp) - ts) <= 90_000_000),
            default=None,
        )
        recent_60ms = [yv for ts, yv in self._arc_y_ring if 0 < (int(stamp) - ts) <= 60_000_000]
        prev_last_y_60ms = recent_60ms[-1] if recent_60ms else None
        fmass_now = diag.get("family_mass", 0.0)
        dy_90ms = (float(y_top) - prev_min_y_90ms) if (y_top is not None and prev_min_y_90ms is not None) else None
        whip_depth_ok = y_top is not None and dy_90ms is not None and (
            (float(y_top) >= 0.36 and fmass_now >= 0.85 and dy_90ms >= 0.18)
            or (float(y_top) >= 0.39 and fmass_now >= 0.78 and dy_90ms >= 0.12)
            or (float(y_top) >= 0.44 and fmass_now >= 0.70 and dy_90ms >= 0.12)
        )
        pvb_confirmed_descent = (
            d.observation_quality == "partial_visible_bounds"
            and prev_last_y_60ms is not None
            and prev_last_y_60ms >= 0.18
        )
        whip_pvb_ok = bool(
            pvb_confirmed_descent
            and y_top is not None
            and dy_90ms is not None
            and float(y_top) >= 0.40
            and dy_90ms >= 0.22
            and fmass_now >= 0.85
            and (k_tte_ms is None or k_tte_ms <= 345.0)
        )
        whip_high_kt_ok = bool(
            (d.observation_quality == "visible" or pvb_confirmed_descent)
            and y_top is not None
            and dy_90ms is not None
            and float(y_top) >= 0.42
            and dy_90ms >= 0.25
            and fmass_now >= 0.90
            and ec_now is not None
            and 35.0 <= ec_now <= 260.0
            and k_tte_ms is not None
            and 345.0 < k_tte_ms <= 405.0
        )
        if (
            not d.jump
            and d.reason == "repair_window_not_supported"
            and diag.get("fsm_state") == "READY_GROUNDED"
            and self.armed
            and family == "arc"
            and diag.get("used_current_observation")
            and (
                (d.observation_quality == "visible" and whip_depth_ok and (k_tte_ms is None or k_tte_ms <= 345.0))
                or whip_pvb_ok
                or whip_high_kt_ok
            )
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
            and ec_now is not None
            and 35.0 <= ec_now <= 295.0
        ):
            diag["v02_arc_whip_rescue"] = True
            d = replace(d, jump=True, reason="v02_arc_whip_rescue")

        if family == "arc" and diag.get("used_current_observation") and y_top is not None:
            self._arc_y_ring.append((int(stamp), float(y_top)))
        elif family != "arc":
            self._arc_y_ring.clear()

        # V0.5: Closed-loop top-of-arc stall hold-back when blue_wind has just ended
        # (blue_age_ms >= 450ms, blue_score <= 0.32, y_top <= 0.15, ec > 95ms, 1.20 <= f < 1.65).
        # Verified across 43 rounds (diag_31..38): rescues 8/10 blue_wind->brake early-land
        # failures cleanly (126-147ms margin) while keeping min OK margin = 69.0ms (p05 = 86.7ms).
        blue_age_ms = (
            getattr(self._turner_vfx, "blue_age_ms", None)
            if self._turner_vfx is not None
            else None
        )
        blue_score = (
            float(getattr(self._turner_vfx, "blue_score", 0.0) or 0.0)
            if self._turner_vfx is not None
            else 0.0
        )
        eff_freq_arc = float(d.frequency_hz or k_freq or 0.0)
        bw_ending_arc = bool(
            family == "arc"
            and 1.20 <= eff_freq_arc < 1.65
            and blue_wind
            and blue_age_ms is not None
            and float(blue_age_ms) >= 450.0
            and blue_score <= 0.32
        )
        if (
            d.jump
            and bw_ending_arc
            and d.reason in (
                "repair_window_supported",
                "arc_reservation_due",
                "v01_occlusion_carry",
                "v02_kalman_mode_flip_rescue",
            )
            and y_top is not None
            and float(y_top) <= 0.15
            and ec_now is not None
            and float(ec_now) > 95.0
        ):
            diag["v05_arc_bw_brake_hold"] = True
            d = replace(d, jump=False, reason="v05_arc_bw_brake_hold")

        eff_freq_hold = d.frequency_hz or k_freq
        ec_hold = diag.get("event_center_ms")
        ec_safe_for_high = ec_hold is None or float(ec_hold) >= 140.0
        is_half_b_floor = bool(
            family == "floor"
            and d.phase is not None
            and 0.45 <= float(d.phase) < 0.78
            and eff_freq_hold is not None
        )
        is_half_a_floor = bool(
            family == "floor"
            and d.phase is not None
            and (float(d.phase) < 0.25 or float(d.phase) >= 0.90)
            and eff_freq_hold is not None
        )
        has_red_vfx = bool(red_fire or red_score >= 0.05)
        red_fire_floor_extra_brake = bool(
            is_half_b_floor
            and has_red_vfx
            and 0.82 <= float(eff_freq_hold) < 1.15
            and ec_hold is not None
            and float(ec_hold) >= 210.0
        )
        floor_half_b_high_brake = bool(
            is_half_b_floor
            and ec_safe_for_high
            and (
                0.76 <= float(eff_freq_hold) < 1.15
                or (has_red_vfx and 0.73 <= float(eff_freq_hold) < 0.76)
            )
        )
        floor_v045_high_brake = bool(
            (
                # Branch 3a: HALF_B 0.66-0.76 blue_wind surge-to-brake (ec - kt >= 40ms, min next_dt=673ms)
                is_half_b_floor
                and ec_safe_for_high
                and 0.66 <= float(eff_freq_hold) < 0.76
                and blue_wind
                and ec_hold is not None
                and k_tte_ms is not None
                and (float(ec_hold) - float(k_tte_ms)) >= 40.0
            )
            or (
                # Branch 3b: HALF_A 0.78-1.15 red_fire confirmed decel (kt - ec >= 20ms, min next_dt=764ms)
                is_half_a_floor
                and ec_safe_for_high
                and has_red_vfx
                and 0.78 <= float(eff_freq_hold) < 1.15
                and self.kalman.rejected_streak == 0
                and k_freq is not None
                and k_freq >= 0.70
                and ec_hold is not None
                and k_tte_ms is not None
                and (float(k_tte_ms) - float(ec_hold)) >= 20.0
            )
            or (
                # Branch 3c: Slow HALF_B v01_floor_half_b_lead under heavy red_fire decel (min next_dt=1015ms)
                is_half_b_floor
                and d.reason == "v01_floor_half_b_lead"
                and ec_hold is not None
                and k_tte_ms is not None
                and float(ec_hold) >= 400.0
                and (float(k_tte_ms) - float(ec_hold)) >= 10.0
                and red_score >= 0.22
            )
        )
        if red_fire_floor_extra_brake:
            hold_ms = round(float(self.config.get("red_fire_extra_high_hold_ms", 115.0)), 2)
        elif floor_half_b_high_brake or floor_v045_high_brake:
            hold_ms = round(float(self.config.get("red_fire_high_hold_ms", 100.0)), 2)
        else:
            hold_ms = compute_hold_ms(eff_freq_hold, family, self.config)
        if d.jump and bw_ending_arc and hold_ms < 25.0:
            hold_ms = 25.0
        diag["recommended_hold_ms"] = hold_ms
        diag["turner_vfx_red_fire"] = red_fire
        diag["turner_vfx_blue_wind"] = blue_wind
        diag["v041_floor_brake_high_jump"] = bool(
            red_fire_floor_extra_brake or floor_half_b_high_brake or floor_v045_high_brake
        )
        diag["kalman_rejected_streak"] = self.kalman.rejected_streak
        if d.jump:
            return replace(d, hold_ms=hold_ms)
        return d
