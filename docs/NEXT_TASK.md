# NEXT_TASK.md — Cross-Session Handoff

## Current State & Next Steps (V0.6 Ready — Open-Source Release / Optional Multiplayer)
1. **Current State:** **V0.6** is complete and verified on `feature/jump-rope-optimization` (with controller/perception locked at **V0.5.1**, whose 10-round live benchmark [`diag_39..40`] achieved **`mean = 800.50`**, **`med = 868.0`**, **`50% 999`**, **`90% >= 621`**, **`fps = 55.19–55.58`**, `0/22` GPU stall fails, and **`v05_arc_bw_brake_hold = 81/81`**):
   - **Cross-Machine Universalization & UI Upgrade (`preflight.py`, `main_ui.py`, `app_locale.py`, `fluent_theme.py`, `batch_session.py`, `jump_rope_bot.py`, `window_control.py`, `detector.py`, `tools/replay_ab.py`):**
     - Environment Preflight Dialog (`Env Check`), user-selectable GPU Backend (`Auto` / `TensorRT` / `DirectML`), `Auto Latency` toggle, live FPS/Model/E2E/Offset telemetry strip, clear first-run 4–8 min TensorRT compilation notice, full 6-language UI localization, and portable `--videos-dir` replay CLI.
   - **Full Test Verification:** Non-GUI **`339 passed, 2 skipped, 35 deselected in 16.47s`** + GUI **`35 passed, 341 deselected in 45.14s`** (all 4 DPIs & 6 languages) = **`374 passed, 2 skipped`** total; `--check-jump-model-only` (`gpu` & `directml`) both `passed: true, torch_imported: false`.
   - **Upstream-to-Current Guide:** Created [`docs/IMPROVEMENTS_FROM_UPSTREAM.md`](IMPROVEMENTS_FROM_UPSTREAM.md) summarizing all algorithmic, perception, GPU runtime, and UX improvements from upstream `Holodori-Auto` v1.3.3.
2. **UI Visual Sanity Check (User Launch):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - Verify the new **GPU Backend** selector, **Auto Latency** checkbox, **Env Check** dialog, and live FPS/E2E strip.
3. **Remaining Open-Source / Optional Roadmap:**
   1. **Open-Source GitHub Release Prep:** Clean root `README.md` / `README.zh-TW.md` referencing [`docs/IMPROVEMENTS_FROM_UPSTREAM.md`](IMPROVEMENTS_FROM_UPSTREAM.md), confirm AGPL-3.0 + `LICENSES.md` + `components/jump_rope/NOTICE.md` + `SOURCE-ORIGINS.json` attribution, and package release zips (`Holodori-Auto` / optional `accelerators/tensorrt` add-on).
   2. **Optional Multiplayer Mode Adaptation (Separate Branch/Build for Testing):** Evaluate single-heart death + respawn-wait handling against live multiplayer captures before deciding whether to merge into public releases.
