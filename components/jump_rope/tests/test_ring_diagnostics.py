"""Tests for low-overhead ring-buffer diagnostics."""
import json
import numpy as np
from ring_diagnostics import RingBufferRecorder


def test_ring_buffer_bounds_memory_and_captures_loss_window(tmp_path):
    rec = RingBufferRecorder(telemetry_capacity=50, frame_capacity=10, rope_streak_alert=3)
    frame = np.zeros((32, 32, 3), np.uint8)
    base_ns = 1_000_000_000
    for i in range(100):
        rope_box = None if 40 <= i <= 43 else (10.0, 20.0, 30.0, 40.0)
        entry = {
            "observation": i,
            "frame_id": i + 1,
            "t": i * 0.016,
            "phase": "round",
            "capture_ns": base_ns + i * 16_000_000,
            "capture_ms": 3.0,
            "model_ms": 7.0,
            "control_ms": 1.2,
            "capture_return_to_decision_ms": 11.2,
            "rope_xyxy": rope_box,
            "marker_xyxy": (10.0, 10.0, 20.0, 20.0),
            "ready": True,
            "candidate": i == 90,
            "clicked": i == 90,
            "decision": "repair_window_supported" if i == 90 else "repair_window_not_supported",
            "diagnostic_loss": i == 95,
        }
        rec.record(frame, entry)

    assert len(rec.telemetry) == 50
    assert len(rec.frames) == 10
    summary = rec.summary()
    assert summary["counts"]["game_observations"] == 100
    assert summary["counts"]["rope_detected"] == 96
    assert summary["timings"]["model_ms"]["p50"] == 7.0
    assert summary["timings"]["model_ms"]["p99"] == 7.0
    assert any(a["kind"] == "rope_dropout_burst" for a in summary["anomalies"])
    assert summary["captured_windows"] == 1

    out_json = rec.flush_to_directory(tmp_path / "ring_out", max_frames=5)
    assert out_json.is_file()
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(parsed["windows"]) == 1
    assert len(list((tmp_path / "ring_out" / "ring_frames").glob("*.jpg"))) == 5
