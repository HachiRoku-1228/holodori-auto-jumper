# PROJECT_GOALS.md

- **North Star:** Reliably reach the official cap of **999 jumps** (~14 minutes continuous zero-error execution) in *hololive Dreams* Hoppin' Rope.
- **Final Acceptance Criterion:** **>= 90% cap rate (999 jumps)** across **20 consecutive live rounds** (target >= 18/20 rounds reaching 999).
- **Architecture Constraints:**
  - Based on `harrykuang-dev/Holodori-Auto` v1.3.1 (Jump Rope internal `1.3.3`), preserving AGPL-3.0-only licensing, YOLO26n whole-rope/marker detector, TensorRT FP16 / DirectML dual GPU backends, and `AGENTS.md` process isolation.
  - Preserves pre-round / opening takeover-test jump behavior while eliminating anomalous duplicate/stale inputs.
  - Hardware target: Windows 11 x64 + NVIDIA GeForce RTX 4050 Laptop GPU (dual-GPU Optimus) + Intel UHD Graphics.
