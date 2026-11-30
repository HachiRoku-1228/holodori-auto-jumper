"""V0.1 Optimized Jump Policy: Strict Anti-Duplicate FSM + Bounded Dropout Tolerance."""
from __future__ import annotations

from dataclasses import replace
from .actor_landing import LandingPlayer
from .policy import ArcCarryPolicy
from .speed import speed_lead_ms


class DropoutTolerantPlayer(LandingPlayer):
    """Preserve ground tracking across brief (<=80 ms) single/multi-frame marker dropouts."""

    def reset(self):
        super().reset()
        self._last_valid_marker = None
        self._last_valid_marker_ns = None
        self.marker_carried = False

    def commit_jump(self, down_ns):
        super().commit_jump(down_ns)
        self.marker_carried = False

    def _player(self, marker, shape, now):
        self.marker_carried = False
        if marker is not None:
            self._last_valid_marker = marker
            self._last_valid_marker_ns = now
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
    ):
        self.enable_dropout_carry = enable_dropout_carry
        self.enable_late_rescue = enable_late_rescue
        self.max_occlusion_carry_ns = int(max_occlusion_carry_ms * 1_000_000)
        self.late_rescue_min_ms = float(late_rescue_min_ms)
        super().__init__(name, config)
        if enable_dropout_carry:
            self.actor = DropoutTolerantPlayer(config)
        self.fsm_state = "INIT_GROUNDING"
        self.suppressed_duplicates = 0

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
        diag["suppressed_duplicate"] = False

        if d.reason in ("noncausal_frame", "expired_frame"):
            return d

        # 1) Guard against stale floor_reservation_due / arc_reservation_due
        if d.jump and d.reason in ("floor_reservation_due", "arc_reservation_due"):
            if not self.armed or fsm_state != "READY_GROUNDED":
                self.suppressed_duplicates += 1
                diag["suppressed_duplicate"] = True
                return replace(d, jump=False, reason="fsm_guard_suppressed_reservation")

            # Reject reservation if live observation is visible and contradicts deadline by > 100ms
            if (
                diag.get("used_current_observation")
                and d.observation_quality == "visible"
                and diag.get("family_mass", 0.0) >= 0.80
            ):
                base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
                lead_ms = speed_lead_ms(base_lead, d.frequency_hz or 0.0, family, self.config)
                ec = diag.get("event_center_ms")
                if ec is not None and (ec > lead_ms + 95.0 or abs(ec - lead_ms) > 110.0):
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
            and diag.get("family_mass", 0.0) >= 0.85
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
            and family in ("floor", "arc")
        ):
            base_lead = self.config["floor_lead_ms" if family == "floor" else "arc_lead_ms"]
            lead_ms = speed_lead_ms(base_lead, float(self.frequency[self.mode]), family, self.config)
            ec = diag.get("event_center_ms", 9999.0)
            if 40.0 <= ec <= lead_ms:
                diag["v01_occlusion_carry"] = True
                return replace(d, jump=True, reason="v01_occlusion_carry")

        # 4) Emergency late-window rescue when grounded & armed with high confidence
        if (
            self.enable_late_rescue
            and d.reason == "repair_window_not_supported"
            and fsm_state == "READY_GROUNDED"
            and self.armed
            and diag.get("used_current_observation")
            and d.observation_quality == "visible"
            and diag.get("family_mass", 0.0) >= 0.78
            and diag.get("motion_range", 0.0) >= diag.get("motion_minimum", 1.0)
            and family in ("floor", "arc")
        ):
            ec = diag.get("event_center_ms")
            lower_ms = diag.get("trigger_lower_ms", 40.0)
            if ec is not None and self.late_rescue_min_ms <= ec < lower_ms:
                diag["v01_late_rescue"] = True
                return replace(d, jump=True, reason="v01_late_rescue")

        return d
