"""V0.1 Optimized Jump Policy: Strict Anti-Duplicate FSM + Bounded Dropout Tolerance."""
from __future__ import annotations

import numpy as np
from dataclasses import replace
from .actor_landing import LandingPlayer
from .policy import ArcCarryPolicy
from .speed import speed_lead_ms


class DropoutTolerantPlayer(LandingPlayer):
    """Preserve ground tracking across brief (<=80 ms) single/multi-frame marker dropouts and reject 1-3 frame outliers."""

    def reset(self):
        super().reset()
        self._last_valid_marker = None
        self._last_valid_marker_ns = None
        self.marker_carried = False
        self._outlier_streak = 0
        self.marker_outlier_rejected = False

    def commit_jump(self, down_ns):
        super().commit_jump(down_ns)
        self.marker_carried = False
        self._outlier_streak = 0
        self.marker_outlier_rejected = False

    def _player(self, marker, shape, now):
        self.marker_carried = False
        self.marker_outlier_rejected = False
        if (
            marker is not None
            and self.ground is not None
            and self._last_valid_marker is not None
            and self._last_valid_marker_ns is not None
            and 0 < (now - self._last_valid_marker_ns) <= 80_000_000
        ):
            h, w = shape
            x0, y0, x1, y1 = marker
            if np.isfinite(marker).all() and 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h:
                x, y = (x0 + x1) / 2 / w, (y0 + y1) / 2 / h
                lx0, ly0, lx1, ly1 = self._last_valid_marker
                lx, _ = (lx0 + lx1) / 2 / w, (ly0 + ly1) / 2 / h
                is_outlier = (
                    not (self.config["main_x_range"][0] <= x <= self.config["main_x_range"][1])
                    or abs(x - lx) > self.config["marker_x_jump"]
                    or (
                        self.player_state in ("grounded", "confirming_ground")
                        and (self.last_down_ns is None or (now - self.last_down_ns) > 500_000_000)
                        and (self.ground - y) > 0.16
                    )
                )
                if is_outlier and self._outlier_streak < 3:
                    self._outlier_streak += 1
                    self.marker_outlier_rejected = True
                    marker = None
                else:
                    self._outlier_streak = 0

        if marker is not None:
            self._last_valid_marker = marker
            self._last_valid_marker_ns = now
            self._outlier_streak = 0
            return super()._player(marker, shape, now)

        # Carry marker only if already grounded/confirming and gap is tiny (<=80ms)
        if (
            self.ground is not None
            and self._last_valid_marker is not None
            and self._last_valid_marker_ns is not None
            and 0 < (now - self._last_valid_marker_ns) <= 80_000_000
            and self.player_state in ("grounded", "confirming_ground", "recovering")
        ):
            self.marker_carried = True
            return super()._player(self._last_valid_marker, shape, now)

        self._last_valid_marker = None
        self._last_valid_marker_ns = None
        return super()._player(None, shape, now)


class OptimizedJumpPolicy(ArcCarryPolicy):
    """V0.1 policy: explicit FSM anti-duplicate guard, stale reservation guard, and dropout carry."""

    FSM_STATES = (
        "INIT_GROUNDING",
        "READY_GROUNDED",
        "INPUT_COMMITTED",
        "AIRBORNE",
        "LANDING_CONFIRM",
        "LOSS_RECOVERY",
    )

    def __init__(
        self,
        name,
        config,
        *,
        enable_dropout_carry: bool = True,
        enable_late_rescue: bool = True,
        max_occlusion_carry_ms: float = 180.0,
        late_rescue_min_ms: float = 35.0,
        floor_late_rescue_min_ms: float = 110.0,
        floor_phase_gate_cycles: float | None = 0.12,
    ):
        self.enable_dropout_carry = enable_dropout_carry
        self.enable_late_rescue = enable_late_rescue
        self.max_occlusion_carry_ns = int(max_occlusion_carry_ms * 1_000_000)
        self.late_rescue_min_ms = float(late_rescue_min_ms)
        self.floor_late_rescue_min_ms = float(floor_late_rescue_min_ms)
        super().__init__(name, config)
        self.floor_phase_gate_cycles = floor_phase_gate_cycles
        if enable_dropout_carry:
            self.actor = DropoutTolerantPlayer(config)
        self.fsm_state = "INIT_GROUNDING"
        self.suppressed_duplicates = 0

    @staticmethod
    def _half_b_floor_boost_ms(
        family: str | None,
        phase: float | None,
        frequency_hz: float | None,
    ) -> float:
        """Return phase-consistent lead boost (0-165ms) for asymmetric slow floor HALF_B (phase 0.45-0.78, f < 0.74)."""
        if (
            family != "floor"
            or phase is None
            or not (0.45 <= float(phase) < 0.78)
            or frequency_hz is None
            or not (0.25 <= float(frequency_hz) < 0.74)
        ):
            return 0.0
        boost = 280.0 * (1.0 / float(frequency_hz) - 1.0 / 0.74)
        return max(0.0, min(165.0, boost))

    def reset(self):
        super().reset()
        self.fsm_state = "INIT_GROUNDING"
        self.suppressed_duplicates = 0

    def mark_loss(self, stamp):
        super().mark_loss(stamp)
        self.fsm_state = "LOSS_RECOVERY"

    def commit_jump(self, stamp):
        super().commit_jump(stamp)
        self.fsm_state = "INPUT_COMMITTED"

    def _update_fsm_state(self, stamp: int, ready: bool) -> str:
        if stamp < self.recovery_until:
            self.fsm_state = "LOSS_RECOVERY"
        elif self.actor.ground is None:
            self.fsm_state = "INIT_GROUNDING"
        elif self.actor.player_state == "airborne":
            self.fsm_state = "AIRBORNE"
        elif self.actor.player_state == "awaiting_action":
            self.fsm_state = "INPUT_COMMITTED"
        elif self.actor.player_state in ("confirming_ground", "recovering", "unconfirmed_action"):
            self.fsm_state = "LANDING_CONFIRM"
        elif ready and self.armed:
            self.fsm_state = "READY_GROUNDED"
        else:
            self.fsm_state = "LANDING_CONFIRM"
        return self.fsm_state

    def observe(self, frame, stamp, shape, *, now_ns=None):
        d = super().observe(frame, stamp, shape, now_ns=now_ns)
        now = int(stamp if now_ns is None else now_ns)
        diag = self.last_diagnostic
        family = diag.get("family")
        fsm_state = self._update_fsm_state(int(stamp), d.ready)
        diag["fsm_state"] = fsm_state
        diag["marker_carried"] = bool(getattr(self.actor, "marker_carried", False))
        diag["marker_outlier_rejected"] = bool(getattr(self.actor, "marker_outlier_rejected", False))
        diag["suppressed_duplicate"] = False

        half_b_boost = self._half_b_floor_boost_ms(family, d.phase, d.frequency_hz)
        diag["half_b_boost_ms"] = round(half_b_boost, 1)

        if d.reason in ("noncausal_frame", "expired_frame"):
            return d

        ec = diag.get("event_center_ms")
        fmass = diag.get("family_mass", 0.0)

        # Proactive stale reservation clearing on every frame (even airborne / unobserved)
        if self.floor_pending is not None and family == "floor" and ec is not None and fmass >= 0.70:
            res_ev_ms = (self.floor_pending["event_ns"] - now) / 1e6
            if abs(ec - res_ev_ms) > 65.0:
                self.floor_pending = None
                self.floor_evidence.clear()
        if self.arc_pending is not None and family == "arc" and ec is not None and fmass >= 0.70:
            res_ev_ms = (self.arc_pending["event_ns"] - now) / 1e6
            if abs(ec - res_ev_ms) > 60.0:
                self.arc_pending = None
                self.arc_evidence.clear()

        # 1) Guard against stale floor_reservation_due / arc_reservation_due
        if d.jump and d.reason in ("floor_reservation_due", "arc_reservation_due"):
            if not self.armed or fsm_state != "READY_GROUNDED":
                self.suppressed_duplicates += 1
                diag["suppressed_duplicate"] = True
                return replace(d, jump=False, reason="fsm_guard_suppressed_reservation")

            # Reject reservation if observation contradicts deadline regardless of used_current_observation
            if ec is not None and fmass >= 0.70:
                base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
                lead_ms = speed_lead_ms(base_lead, d.frequency_hz or 0.0, family, self.config) + (
                    half_b_boost if family == "floor" else 0.0
                )
                min_ok = self.floor_late_rescue_min_ms if family == "floor" else self.late_rescue_min_ms
                max_ec = min(lead_ms + 50.0, 330.0) if family == "floor" else (lead_ms + 50.0)
                if ec > max_ec or ec < min_ok:
                    if family == "floor":
                        self.floor_pending = None
                        self.floor_evidence.clear()
                    else:
                        self.arc_pending = None
                        self.arc_evidence.clear()
                    self.suppressed_duplicates += 1
                    diag["suppressed_duplicate"] = True
                    return replace(d, jump=False, reason="stale_reservation_rejected")

        # 2) Strict anti-duplicate FSM gate on any jump decision
        if d.jump:
            min_gap_ns = self.config["minimum_rejump_ms"] * 1_000_000
            too_soon = self.last_down is not None and (now - self.last_down) < min_gap_ns
            if not self.armed or fsm_state != "READY_GROUNDED" or too_soon:
                self.suppressed_duplicates += 1
                diag["suppressed_duplicate"] = True
                return replace(d, jump=False, reason="fsm_guard_suppressed_duplicate")
            return d

        # 3) Bounded rope occlusion carry (Hypothesis B) when grounded & armed
        if (
            self.enable_dropout_carry
            and d.reason == "no_supported_observation"
            and d.observation_quality == "unobserved"
            and fsm_state == "READY_GROUNDED"
            and self.armed
            and self.last_reliable_ns is not None
            and 0 <= (now - self.last_reliable_ns) <= self.max_occlusion_carry_ns
            and fmass >= 0.85
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
            and family in ("floor", "arc")
        ):
            base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
            lead_ms = speed_lead_ms(base_lead, float(self.frequency[self.mode]), family, self.config)
            ec_val = 9999.0 if ec is None else ec
            if 40.0 <= ec_val <= lead_ms:
                diag["v01_occlusion_carry"] = True
                return replace(d, jump=True, reason="v01_occlusion_carry")

        # 3b) HALF_B slow-floor lead boost for asymmetric rope sweep
        if (
            not d.jump
            and d.reason == "repair_window_not_supported"
            and fsm_state == "READY_GROUNDED"
            and self.armed
            and family == "floor"
            and half_b_boost > 0.0
            and (diag.get("pure_prediction_age_ms") or 0.0) <= 45.0
            and d.observation_quality in ("visible", "partial_visible_bounds", "unobserved")
            and fmass >= 0.90
            and d.support_width_ms is not None
            and d.support_width_ms <= 280.0
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
        ):
            base_lead = float(self.config["floor_lead_ms"])
            if ec is not None and base_lead < ec <= base_lead + half_b_boost:
                diag["v01_floor_half_b_lead"] = True
                return replace(d, jump=True, reason="v01_floor_half_b_lead")

        # 4) Emergency late-window rescue when grounded & armed with high confidence
        if (
            self.enable_late_rescue
            and d.reason == "repair_window_not_supported"
            and fsm_state == "READY_GROUNDED"
            and self.armed
            and diag.get("used_current_observation")
            and d.observation_quality == "visible"
            and fmass >= 0.78
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
            and family in ("floor", "arc")
        ):
            lower_ms = diag.get("trigger_lower_ms", 40.0)
            feats = diag.get("features") or []
            y_top = feats[0] if len(feats) >= 1 and feats[0] is not None else None
            is_floor_half_a = (
                family == "floor"
                and d.phase is not None
                and (float(d.phase) < 0.35 or float(d.phase) >= 0.85)
                and fmass >= 0.85
            )
            arc_deep_drop = (
                family == "arc"
                and y_top is not None
                and (
                    (float(y_top) > 0.35 and fmass >= 0.92 and diag.get("mode_mass", 0.0) >= 0.88)
                    or (float(y_top) > 0.40 and fmass >= 0.78)
                )
            )
            if family == "floor":
                min_rescue_ms = (
                    min(self.floor_late_rescue_min_ms, 80.0)
                    if is_floor_half_a
                    else self.floor_late_rescue_min_ms
                )
            else:
                min_rescue_ms = self.late_rescue_min_ms
            if ec is not None and min_rescue_ms <= ec and (ec < lower_ms or (arc_deep_drop and ec <= 85.0)):
                diag["v01_late_rescue"] = True
                return replace(d, jump=True, reason="v01_late_rescue")

        return d
