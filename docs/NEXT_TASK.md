# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (V0.3.2 Ready + V0.4 YOLO26n Hard-Occlusion Fine-Tuning)
1. **Current State:** **V0.3.2 (default)** is committed and verified across `311` unit tests and **82** offline replay rounds (`early_floor=0`, `early_arc=0`, `wipes: 69->18`, `floor_tp: 1522->24`, `diag_25/26 match=99.5%–100.0%`, full 50,000-frame `999`-jump diagnostic trace budget). V0.3.1 live validation smashed all records (`Kanade 831 PB / mean 448.7`, `Roboco mean 424.25 / 100% >= 389`).
2. **Option A — Quick Phase B.9 Live Verification on V0.3.2 (Default, No Env Var):**
   ```powershell
   Set-Location D:\Holodori_JumpingRope\hoppin-rope-opt
   .\.venv\Scripts\python.exe .\components\jump_rope\main_ui.py
   ```
   - Same settings (`tensorrt-fp16`, timing `0`, Developer Mode ON; 1-round exports). Full-length `800–999` traces will now save completely without `541s` truncation.
3. **Option B — V0.4 Core Structural Upgrade (YOLO26n Giant-Bowl & Smoke Hard-Occlusion Fine-Tuning, toward `750–999`):**
   - **Why:** Remaining irreducibles (`diag_26` `402850 / 076578 / 635292` `HALF_B` phase lag & heavy smoke `rope_miss`) stem from YOLO26n losing `visible_rope` / `player_marker` under GOD-tier falling bowls + rising stage smoke (verified identical `17/120` blind rate on both `tensorrt-fp16` and `onnx-directml` FP32).
   - **Concrete Execution Plan (`components/jump_rope/training/README.md`):**
     1. Create an **isolated** `.training-venv` (PyTorch CUDA + Ultralytics; keep runtime `.venv` pure without `torch` or `onnxruntime-gpu`).
     2. Build an occlusion-hardening dataset from `Holodori-videos` screenshots (`models/rope.pt` teacher pseudo-labels on clean frames + curated/human-verified labels on heavy-smoke/bowl failure frames + synthetic bowl/smoke crop-paste augmentation onto clean frames), split strictly by session (`train`/`val`, zero leakage).
     3. Fine-tune from `components/jump_rope/models/rope.pt` (`640x640`, AdamW, conservative LR) and evaluate recall on the 120-frame heavy-occlusion benchmark while asserting zero clean-frame regression across `82`-round control invariants.
     4. Export via `training/export_model.py` (`opset=17`, `imgsz=640`, `nms=False`), produce updated `rope.onnx`, `rope.fp16.onnx`, and `rope.directml.onnx`, and verify TensorRT FP16 inference latency stays `< 9 ms` P50.
4. **Post-Milestone (V1.0 Soak & UI Polish):**
   - After `>= 90%` 999-cap achievement across 20 live rounds (with optional `ring_diagnostics.py`), redesign the UI launcher & status indicators per user request.
