# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.7: Live Validation of V0.3 Default)
1. User runs **6 live rounds (1-round batches)** with **Otonose Kanade** and **4 live rounds (1-round batches)** with **Roboco-san** on **V0.3 (default — no env var needed)** using `tensorrt-fp16`, timing `0`, and **Developer Mode ON**.
2. Launch via PowerShell (not Windows IDLE):
   ```powershell
   Set-Location D:\Holodori_JumpingRope\hoppin-rope-opt
   .\.venv\Scripts\python.exe .\components\jump_rope\main_ui.py
   ```
3. Once new `diagnostics.json` folders are placed in `D:\Holodori_JumpingRope\Holodori-videos\`, verify:
   - Live `turner_vfx` firing accuracy (`red_fire` `55 ms` high jumps clearing braked `floor` sweeps, `blue_wind` accel response cutting late hits).
   - Elimination of `1.67–1.72 Hz` `arc` mode-flip drops and `same_passage_already_pressed` locks.
4. **V0.4+ Next-Iteration Roadmap (toward `750–999`, non-overfitting upgrades):**
   - **P0 (Perception under GOD-tier Giant Bowl + Dense Smoke):** Fine-tune YOLO26n on collected hard-occlusion failure frames and re-export `rope.fp16.onnx` (`< 9 ms` TensorRT FP16) to eliminate the remaining `17/120` blind smoke/bowl dropouts.
   - **P1 (Long-Run Diagnostics):** Once live mean crosses `550–600`, raise `SessionDiagnostics` budget (`trace_limit` / `ISSUE_LIMIT` in `session_diagnostics.py`) to retain complete 50,000-frame `999`-jump traces (or switch to `ring_diagnostics.py` for 20-round V1.0 soak tests).
   - **P2 (UI Polish):** Redesign/simplify UI launcher & status indicators per user request *after* algorithm performance hits target milestone.
