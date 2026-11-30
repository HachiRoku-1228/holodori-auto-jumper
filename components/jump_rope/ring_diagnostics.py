"""Low-overhead bounded ring-buffer diagnostics for long (14+ min / 999-jump) runs.

Zero per-frame JSON serialization or disk I/O during normal gameplay.
Telemetry and normalized frames remain in fixed-capacity ring buffers and
are flushed only on heart_loss, anomaly bursts, or round completion.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
import json
import math
from pathlib import Path
import time

import cv2
import numpy as np


def streaming_percentiles(values) -> dict:
    arr = sorted(float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(v))
    if not arr:
        return {"samples": 0, "p50": None, "p95": None, "p99": None, "max": None}
    n = len(arr)

    def pct(q: float) -> float:
        pos = (n - 1) * q
        lo = int(pos)
        hi = min(lo + 1, n - 1)
        return arr[lo] + (arr[hi] - arr[lo]) * (pos - lo)

    return {
        "samples": n,
        "p50": round(pct(0.50), 3),
        "p95": round(pct(0.95), 3),
        "p99": round(pct(0.99), 3),
        "max": round(arr[-1], 3),
    }


class RingBufferRecorder:
    """In-memory bounded ring buffer for frame telemetry and failure snapshots."""

    def __init__(
        self,
        *,
        telemetry_capacity: int = 600,
        frame_capacity: int = 120,
        latency_window: int = 4096,
        rope_streak_alert: int = 4,
        marker_streak_alert: int = 2,
    ) -> None:
        self.telemetry = deque(maxlen=telemetry_capacity)
        self.frames = deque(maxlen=frame_capacity)
        self.anomalies: list[dict] = []
        self.flushed_windows: list[dict] = []
        self.counts = Counter()
        self.decision_reasons = Counter()
        self._latencies: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=latency_window))
        self._prev_capture_ns: int | None = None
        self._first_capture_ns: int | None = None
        self._last_capture_ns: int | None = None
        self._rope_miss_streak = 0
        self._marker_miss_streak = 0
        self.rope_streak_alert = rope_streak_alert
        self.marker_streak_alert = marker_streak_alert

    def record(self, frame: np.ndarray | None, entry: dict) -> None:
        """Append one observation in O(1) without JSON/disk I/O."""
        self.telemetry.append(entry)
        if frame is not None:
            self.frames.append((entry.get("observation"), entry.get("t"), frame))

        if entry.get("phase") == "round":
            self.counts["game_observations"] += 1
            rope_ok = entry.get("rope_xyxy") is not None
            marker_ok = entry.get("marker_xyxy") is not None
            self.counts["rope_detected"] += int(rope_ok)
            self.counts["marker_detected"] += int(marker_ok)
            self.counts["ready"] += int(bool(entry.get("ready")))
            self.counts["candidates"] += int(bool(entry.get("candidate")))
            self.counts["clicked"] += int(bool(entry.get("clicked")))
            self.decision_reasons[entry.get("decision") or "unknown"] += 1

            self._rope_miss_streak = 0 if rope_ok else self._rope_miss_streak + 1
            self._marker_miss_streak = 0 if marker_ok else self._marker_miss_streak + 1
            if self._rope_miss_streak == self.rope_streak_alert:
                self.note_anomaly("rope_dropout_burst", entry, streak=self._rope_miss_streak)
            if self._marker_miss_streak == self.marker_streak_alert:
                self.note_anomaly("marker_dropout_burst", entry, streak=self._marker_miss_streak)

            diag = entry.get("diagnostic") or {}
            if diag.get("suppressed_duplicate"):
                self.counts["suppressed_duplicates"] += 1
                self.note_anomaly("suppressed_duplicate", entry)

            stamp = entry.get("capture_ns")
            if stamp is not None:
                if self._first_capture_ns is None:
                    self._first_capture_ns = stamp
                self._last_capture_ns = stamp
                if self._prev_capture_ns is not None:
                    gap_ms = (stamp - self._prev_capture_ns) / 1e6
                    self._latencies["observation_gap_ms"].append(gap_ms)
                    for limit in (60, 100, 250):
                        self.counts[f"gaps_over_{limit}ms"] += int(gap_ms > limit)
                self._prev_capture_ns = stamp

            for key in ("capture_ms", "model_ms", "control_ms", "capture_return_to_decision_ms"):
                val = entry.get(key)
                if isinstance(val, (int, float)) and math.isfinite(val):
                    self._latencies[key].append(float(val))
            for key, val in (entry.get("model_timings_ms") or {}).items():
                if isinstance(val, (int, float)) and math.isfinite(val):
                    self._latencies[f"model_{key}"].append(float(val))

        if entry.get("diagnostic_loss"):
            self.capture_window("heart_loss", entry)

    def note_anomaly(self, kind: str, entry: dict, **extra) -> None:
        if len(self.anomalies) < 200:
            self.anomalies.append(
                {
                    "kind": kind,
                    "t": entry.get("t"),
                    "observation": entry.get("observation"),
                    "frame_id": entry.get("frame_id"),
                    "decision": entry.get("decision"),
                    **extra,
                }
            )

    def capture_window(self, trigger: str, entry: dict, *, tail_count: int = 90) -> dict:
        snapshot = {
            "trigger": trigger,
            "t": entry.get("t"),
            "observation": entry.get("observation"),
            "telemetry_tail": list(self.telemetry)[-tail_count:],
            "frame_count": len(self.frames),
        }
        if len(self.flushed_windows) < 16:
            self.flushed_windows.append(snapshot)
        return snapshot

    def summary(self) -> dict:
        duration_s = (
            (self._last_capture_ns - self._first_capture_ns) / 1e9
            if self._first_capture_ns is not None and self._last_capture_ns != self._first_capture_ns
            else 0.0
        )
        return {
            "counts": dict(self.counts),
            "decision_reasons": dict(self.decision_reasons),
            "observed_fps": round((self.counts["game_observations"] - 1) / duration_s, 3) if duration_s > 0 else None,
            "timings": {k: streaming_percentiles(v) for k, v in self._latencies.items() if v},
            "anomalies": self.anomalies,
            "captured_windows": len(self.flushed_windows),
        }

    def flush_to_directory(self, out_dir: Path, *, max_frames: int = 60) -> Path:
        """Persist buffered failure windows and summary only after play or on trigger."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        summary_path = out_dir / "ring_summary.json"
        payload = {
            **self.summary(),
            "flushed_at": time.time(),
            "windows": self.flushed_windows,
        }
        summary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        frames_dir = out_dir / "ring_frames"
        if self.frames:
            frames_dir.mkdir(parents=True, exist_ok=True)
            for obs_id, _t, frame in list(self.frames)[-max_frames:]:
                ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ok:
                    (frames_dir / f"{int(obs_id or 0):06d}.jpg").write_bytes(encoded.tobytes())
        return summary_path
