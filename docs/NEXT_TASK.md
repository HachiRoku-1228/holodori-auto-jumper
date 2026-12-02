# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.8: Live Validation of V0.3.1 Default)
1. User runs **6 live rounds (1-round batches)** with **Otonose Kanade** and **4 live rounds (1-round batches)** with **Roboco-san** on **V0.3.1 (default — no env var needed)** using `tensorrt-fp16`, timing `0`, and **Developer Mode ON**.
2. Launch via PowerShell (not Windows IDLE):
   ```powershell
   Set-Location D:\Holodori_JumpingRope\hoppin-rope-opt
   .\.venv\Scripts\python.exe .\components\jump_rope\main_ui.py
   ```
3. Verify V0.3.1 rebounds above V0.2.4 (`357.5` Kanade / `342.8` Roboco) cleanly with `0` `55 ms` airtime traps, `0` frequency ratchet spikes, `0` `same_passage_already_pressed` locks (`adaptive_guard`), and intact hyper-speed `arc` mode-flip tracking.
4. **V0.4+ Next-Iteration Roadmap (toward `750–999`, non-overfitting upgrades):**
   - **P0 (Perception under GOD-tier Giant Bowl + Dense Smoke):** Collect & pseudo-label hard-occlusion frames from `Holodori-videos`, fine-tune YOLO26n with synthetic bowl/smoke occlusion augmentation, and re-export `rope.fp16.onnx` (`< 9 ms` TensorRT FP16) to eliminate the remaining `17/120` blind dropouts (`977770 F2`, `590842 F2`).
   - **P1 (Transition-Edge-Only VFX):** If additional speed-transition edge gains are needed, only react to positive **onset edges** of Slow-Mode (`red_fire` `OFF -> ON`), never holding `55 ms` continuously during steady slow play.
   - **P1 (Long-Run Diagnostics):** Once live mean crosses `550–600`, raise `SessionDiagnostics` budget (`trace_limit` / `ISSUE_LIMIT`) for complete `999`-jump traces, then switch to `ring_diagnostics.py` for V1.0 soak tests.
   - **P2 (UI Polish):** Redesign UI launcher & status indicators per user request *after* algorithm performance reaches target milestone.
