"""Lightweight CPU-only ROI detector for side rope-turner skill VFX cues.

Detects the two official visual tells emitted by the side rope-turners:
- Red/orange fire aura ("red_fire"): precedes sudden floor/arc braking.
- Electric blue cyclone ("blue_wind"): precedes sudden rope acceleration.

Zero model/GPU overhead (< 0.15 ms per frame on two tiny normalized crops).
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

# Visually verified normalized ROIs (x1, y1, x2, y2) over right and left turners.
RIGHT_TURNER_ROI: tuple[float, float, float, float] = (0.77, 0.37, 0.88, 0.52)
LEFT_TURNER_ROI: tuple[float, float, float, float] = (0.15, 0.55, 0.25, 0.71)


@dataclass(frozen=True)
class TurnerVfxState:
    red_fire: bool = False
    blue_wind: bool = False
    red_score: float = 0.0
    blue_score: float = 0.0
    side: str | None = None
    red_age_ms: float | None = None
    blue_age_ms: float | None = None


class TurnerVfxDetector:
    """Temporal streak + bounded latch detector for red-fire and blue-wind turner auras."""

    def __init__(self, *, latch_ms: float = 850.0, confirm_frames: int = 2) -> None:
        self.latch_ns = int(round(float(latch_ms) * 1_000_000))
        self.confirm_frames = max(1, int(confirm_frames))
        self.reset()

    def reset(self) -> None:
        self._red_streak = 0
        self._blue_streak = 0
        self._red_last_ns: int | None = None
        self._blue_last_ns: int | None = None
        self._last_ns: int | None = None
        self._last_side: str | None = None

    @staticmethod
    def _measure_roi(crop: np.ndarray) -> tuple[float, float, float, float]:
        if crop.size == 0:
            return 0.0, 0.0, 0.0, 0.0
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        b_ch = crop[:, :, 0].astype(np.int16)
        r_ch = crop[:, :, 2].astype(np.int16)
        n = float(crop.shape[0] * crop.shape[1])

        red_mask = ((h_ch <= 22) | (h_ch >= 170)) & (s_ch >= 135) & (v_ch >= 175) & ((r_ch - b_ch) >= 85)
        fire_core_mask = (h_ch >= 4) & (h_ch <= 26) & (s_ch >= 150) & (v_ch >= 200) & ((r_ch - b_ch) >= 110)
        blue_mask = (h_ch >= 85) & (h_ch <= 115) & (v_ch >= 230) & (b_ch >= 230) & ((b_ch - r_ch) >= 15)
        # Giant curry/rice bowls passing across the ROI share low-H/moderate-S/low-V brown tones.
        brown_bowl_mask = (h_ch >= 8) & (h_ch <= 25) & (s_ch >= 60) & (v_ch >= 40) & (v_ch <= 170)

        return (
            float(np.count_nonzero(red_mask)) / n,
            float(np.count_nonzero(fire_core_mask)) / n,
            float(np.count_nonzero(blue_mask)) / n,
            float(np.count_nonzero(brown_bowl_mask)) / n,
        )

    @staticmethod
    def _crop_roi(frame: np.ndarray, roi: tuple[float, float, float, float]) -> np.ndarray:
        fh, fw = frame.shape[:2]
        x1 = max(0, min(fw - 1, int(round(fw * roi[0]))))
        y1 = max(0, min(fh - 1, int(round(fh * roi[1]))))
        x2 = max(x1 + 1, min(fw, int(round(fw * roi[2]))))
        y2 = max(y1 + 1, min(fh, int(round(fh * roi[3]))))
        return frame[y1:y2, x1:x2]

    def observe(self, frame: np.ndarray | None, stamp_ns: int) -> TurnerVfxState:
        stamp = int(stamp_ns)
        if self._last_ns is not None and (stamp <= self._last_ns or (stamp - self._last_ns) > 500_000_000):
            self.reset()
        self._last_ns = stamp

        if frame is None or not isinstance(frame, np.ndarray) or frame.ndim != 3 or min(frame.shape[:2]) < 16:
            return TurnerVfxState()

        r_red, r_fire, r_blue, r_bowl = self._measure_roi(self._crop_roi(frame, RIGHT_TURNER_ROI))
        l_red, l_fire, l_blue, l_bowl = self._measure_roi(self._crop_roi(frame, LEFT_TURNER_ROI))

        r_red_hit = r_fire >= 0.015 or r_red >= 0.038
        l_red_hit = l_fire >= 0.015 or l_red >= 0.038
        red_hit = r_red_hit or l_red_hit

        r_blue_hit = r_blue >= 0.35 and r_bowl < 0.12
        l_blue_hit = l_blue >= 0.35 and l_bowl < 0.12
        blue_hit = r_blue_hit or l_blue_hit

        self._red_streak = self._red_streak + 1 if red_hit else 0
        self._blue_streak = self._blue_streak + 1 if blue_hit else 0

        if self._red_streak >= self.confirm_frames:
            self._red_last_ns = stamp
            if r_red_hit and not l_red_hit:
                self._last_side = "right"
            elif l_red_hit and not r_red_hit:
                self._last_side = "left"
            else:
                self._last_side = "right" if max(r_fire, r_red) >= max(l_fire, l_red) else "left"

        if self._blue_streak >= self.confirm_frames:
            self._blue_last_ns = stamp
            if r_blue_hit and not l_blue_hit:
                self._last_side = "right"
            elif l_blue_hit and not r_blue_hit:
                self._last_side = "left"
            else:
                self._last_side = "right" if r_blue >= l_blue else "left"

        red_age_ns = None if self._red_last_ns is None else stamp - self._red_last_ns
        blue_age_ns = None if self._blue_last_ns is None else stamp - self._blue_last_ns
        red_active = red_age_ns is not None and 0 <= red_age_ns <= self.latch_ns
        blue_active = blue_age_ns is not None and 0 <= blue_age_ns <= self.latch_ns

        return TurnerVfxState(
            red_fire=red_active,
            blue_wind=blue_active,
            red_score=round(max(r_fire, l_fire, r_red, l_red), 4),
            blue_score=round(max(r_blue, l_blue), 4),
            side=self._last_side if (red_active or blue_active) else None,
            red_age_ms=round(red_age_ns / 1e6, 2) if red_active and red_age_ns is not None else None,
            blue_age_ms=round(blue_age_ns / 1e6, 2) if blue_active and blue_age_ns is not None else None,
        )
