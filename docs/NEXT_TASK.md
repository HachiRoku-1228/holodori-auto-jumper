# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.6: Live Validation of V0.2.4 Default)
1. User runs **6 live rounds (1-round batches)** with **Otonose Kanade** and **4 live rounds (1-round batches)** with **Roboco-san** on **V0.2.4 (default — no env var needed)** using `tensorrt-fp16` and **Developer Mode ON**.
2. Once new `diagnostics.json` folders are placed in `D:\Holodori_JumpingRope\Holodori-videos\`, verify:
   - Full elimination of `arc -> floor` false-switch regression (`13/33` in V0.2.3), restoring/improving past V0.2.2 baseline (Kanade mean `396.5`, Roboco `75% >= 300`).
3. **V0.3+ Next-Iteration Roadmap (toward `750–999`, non-overfitting architectural upgrades):**
   - **P0:** Side-turner VFX ROI cue detection (red fire aura = post-takeoff speed brake -> long hold `45–60ms` or adaptive delay; blue wind aura = speedup) to eliminate `FAST_FLOOR_BRAKE` (`9/33`).
   - **P1:** Dual-time-constant adaptive frequency estimation in `phase.py` (replacing fixed low-gain `min(0.12, dt*4)` EMA during sustained whips/brakes).
   - **P1:** Heavy GOD-tier giant-bowl/smoke occlusion resilience (confidence-gated coasting extension `220 -> 300–350ms` + YOLO26n hard-occlusion fine-tuning while preserving `<9ms` TensorRT FP16 latency).
   - **P2:** Enable `ring_buffer` (`ring_diagnostics.py`) for 14-min `750–999` runs without hitting the 30k archive limit.
