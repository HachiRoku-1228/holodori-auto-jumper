# CHANGELOG.md

## [Unreleased - feature/jump-rope-optimization]

### V0.6 (Cross-Machine Universalization + UI Upgrade + Official V0.5.1 Benchmark & Evolution Showcase)
- **Phase C.7 Official 10-Round V0.5.1 Live Benchmark (`diag_39` Kanade + `diag_40` Roboco, core locked):**
  - **Kanade (`n=6`):** `712, 276, 999, 999 (endH=2), 999, 737` (`mean=787.00, med=868.0, 50% 999`); **Roboco (`n=4`):** `621, 999 (endH=2), 664, 999 (endH=2)` (**New Roboco Mean PB `820.75`**, `100%>=621, 50% 999`); **Combined 10 rounds:** **`mean=800.50, med=868.0, 50% 999, 90%>=621`**, `fps=55.19–55.58`, `inf P50=4.20–4.41 ms`, `e2e P50=11.41–11.85 ms`, `dt>33=17` (`-88.9%`), **`0/22` GPU stall fails**, **`v05_arc_bw_brake_hold = 81/81 (100%)`**.
- **Environment Preflight Diagnostics (`components/jump_rope/preflight.py`):**
  - Added read-only preflight checks for GPU adapters + TensorRT cache status, 16:9 game window geometry + primary-monitor containment, UAC/UIPI elevation mismatch detection, and HDR/Night Light/filter advisory.
- **UI Upgrade & Runtime Controls (`fluent_theme.py`, `app_locale.py`, `main_ui.py`, `batch_session.py`, `jump_rope_bot.py`, `window_control.py`, `detector.py`):**
  - Added 1-line live FPS / Model ms / E2E ms / Auto Latency telemetry strip (`telemetry_label`), GPU Backend selector (`Auto` / `TensorRT (NVIDIA)` / `DirectML (Universal)`), `Auto Latency` toggle, color-coded `Env Check` modal (`show_preflight()` with `Re-check`), reassuring 4–8 min first-run TensorRT build status, and full 6-language translations (`en`, `zh-TW`, `zh-CN`, `ja`, `ko`, `id`).
  - Removed hardcoded personal video directory requirement from `tools/replay_ab.py` via `--videos-dir` CLI arg and `HOLODORI_VIDEOS_DIR` env fallback.
- **Upstream-to-Current Guide & Verification:** Added `docs/IMPROVEMENTS_FROM_UPSTREAM.md`; passed **all 339 non-GUI tests + all 35 GUI tests (374 passed, 2 skipped)** and `--check-jump-model-only` (`gpu` & `directml`).

### V0.5.1 (`eba3783` — TensorRT CUDA Graph Single-Submission Pipeline + Auto E2E Latency Compensation)
- **Phase C.7 Initial 2-Round Check (`diag_39_kanade_V0.5_PC7_six round` R1–R2, `384×640` eager TRT):**
  - Hit **`999 (endH=2)`** (`20261210-094257-200329`, `fps=52.75`, `rdet=99.36%`) and `286` (`20261210-100328-596851`, `fps=53.90`, `rdet=99.57%`), with `v05_arc_bw_brake_hold` surviving **`21/21 (100%)`** (`16 + 5` events, `near_fail=0`). Live telemetry revealed Windows WDDM DirectX ↔ CUDA context-switching kept live `inf P50 = 6.27–6.48 ms` and Task Manager `3D` busy at `~90%` despite `-39.6%` FLOPs.
- **TensorRT CUDA Graph Single-Submission Pipeline (`components/jump_rope/cuda_driver.py`, `model_runtime.py`, `detector.py`):**
  - Bound optional driver symbols (`cuStreamBeginCapture_v2`, `cuStreamEndCapture`, `cuGraphInstantiateWithFlags`, `cuGraphLaunch`, `cuGraphExecDestroy`, `cuGraphDestroy`) in `CudaDriver` (`has_graph_api`).
  - Added `RopeDetector._capture_graph()` (`JUMPROPE_CUDA_GRAPH`, default ON) capturing `HtoD -> rgb_to_chw -> execute_async_v3 -> DtoH` into a single `cuGraphLaunch` per frame after 1 eager warmup pass (`CU_STREAM_CAPTURE_MODE_RELAXED = 2`), with automatic eager fallback on error and clean `cuGraphExecDestroy` in `close()`. Zero ONNX/TensorRT engine changes (instant cache reuse).
  - Real RTX 4050 `RopeDetector` A/B benchmark (`384×640`, 200 iters): `inf P50/P95/P99` dropped **`3.508 / 5.800 / 6.514 ms -> 1.378 / 2.221 / 2.493 ms` (`-60.7%` P50, `-61.7%` P95/P99)**, `total P50/P95/P99` **`4.463 / 6.786 / 7.669 ms -> 2.398 / 3.315 / 3.677 ms` (`-46.3%` P50, `-51.1%` P95)**, with bit-exact parity (`max_diff = 0.0` across distinct frames).
- **Auto E2E Latency Compensation (`components/jump_rope/timing_control.py`, `jump_rope_bot.py`):**
  - Added `AutoLatencyCompensator` (`JUMPROPE_AUTO_LATENCY`, default ON) adapting `floor_lead_ms` / `arc_lead_ms` / `lead_ms` strictly for components not already subtracted by `now_ns - stamp` (`(med_ctrl - 2.8) + 0.5 * (med_dt - 18.0) + capture_bias_ms` where `dxgi=0.0`, `mss/screen/printwindow=+6.0 ms`; `±1.5 ms` deadband, `alpha=0.15`, clamped to `[-8.0, +20.0] ms`), logging `auto_latency_offset_ms` in session telemetry while preserving user timing slider offsets and ignoring pause gaps (`clear_timestamp()`).
- **Verification:** Added 2 CUDA Graph lifecycle/fallback tests in `tests/test_cuda_driver.py` and 8 tests in `tests/test_auto_latency.py` (**`336 passed, 2 skipped, 32 deselected in 18.65s`**); verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`) and `--backend directml` (`passed: true, onnx-directml, torch_imported: false`).

### V0.5 (`caebbc7` — Lossless Rectangular `384×640` Perception [-40% FLOPs] + `v05_arc_bw_brake_hold` — Following Phase C.6 First Roboco `999`)
- **Phase C.6 V0.4.5 Live Benchmark (`diag_37..38`, 10 valid rounds):**
  - Kanade (`diag_37`, `n=6`): `634, 999, 366, 999 (endH=2), 303, 982` (`mean=713.83, med=808.0, 50%>=982, 33.3% 999`); Roboco (`diag_38`, `n=4`): `412, 999, 281, 947` (**First ever Roboco `999`-cap hit**, `mean=659.75, med=679.5, 50%>=947`). Decomposed the `29` heart losses into `8/29` `arc` `blue_wind`-ending top-of-arc brakes and `5/29` `>50 ms` host/GPU frame stalls under `~90%` combined GPU load (`640×640` square letterbox wasting `43.75%` gray padding on 16:9 frames).
- **Lossless Rectangular `384×640` Runtime & `CandB_384_rect` Model (`components/jump_rope/model_runtime.py`, `models/rope.*`, `tools/prepare_directml_model.py`):**
  - Generalized `_normalize_hw`, `letterbox`, `packed_letterbox_into`, `DirectMLRopeDetector`, and `RopeDetector` (`size=None` auto-detects `(in_h, in_w)` stride-32 shapes and launches `PackedPreprocessor` with `H*W` pixels).
  - Promoted 10-epoch `rect=True` fine-tuned `384×640` YOLO26n (`3.2` vs `5.3 GFLOPs` [-39.6%], `val mAP50=0.995, mAP50-95=0.954, visible_rope mAP50-95=0.963`, `end2end=True` `[1,3,384,640]->[1,300,6]`, `204` initializers, `/model.23/Mod` `integer_input_bound=[0, 10079]`):
    - `HARD_17`: **`17/17` (`miss_or_shrunk 4 -> 1`, `IoU 0.6595 -> 0.7725`, `wr 0.8760 -> 0.9369`, `conf 0.6381 -> 0.7549`)**
    - `990` JPGs: **`rope 956 -> 976`, `marker 988 -> 989`, DirectML `P50 12.07 -> 7.52 ms (-37.7%)`, `P95 12.71 -> 7.99 ms`**
    - `CLEAN_260`: **`260/260 (100%)` rope & marker (`IoU_vs_V04=0.9552`, `cy_diff=1.355 px`)**
    - Parity & TRT FP16: DirectML top-2 diff `1.5259e-5`; TRT 10.13 FP16 total `P50/P95/P99 = 4.000/9.264/21.103 ms` (`-14.8%` vs V0.4 `4.694/9.680/23.338 ms`); `diag_26` failure-window misses `6 -> 1 (-83.3%)`.
- **Closed-Loop `v05_arc_bw_brake_hold` + `25 ms` Floor (`components/jump_rope/controller/kalman_phase.py`):**
  - Added top-of-arc hold-back (`family == "arc"`, `1.20 <= eff_freq_arc < 1.65`, `blue_wind`, `blue_age_ms >= 450.0`, `blue_score <= 0.32`, `y_top <= 0.15`, `ec_now > 95.0`) across `repair_window_supported`, `arc_reservation_due`, `v01_occlusion_carry`, and `v02_kalman_mode_flip_rescue`, plus `hold_ms >= 25.0` release floor when `bw_ending_arc` is active (`8/8` targeted `diag_37..38` fails rescued in 12s-warmed replay, `0` late jumps across 248 held OK jumps in 43 rounds with `min_margin = 69.0 ms`).
- **Verification:** Added tests in `tests/test_v03_dynamic.py` and `tests/test_directml_contract.py` (**`326 passed, 2 skipped, 32 deselected in 14.37s`**), verified `--check-jump-model-only --backend directml` (`passed: true, onnx-directml, torch_imported: false`), `--backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), and full **144-round** `tools/replay_ab.py` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 108->40 (-63.0%)`, `floor_tp: 4397->69 (-98.4%)`, `min_match=87.6%`, `diag_37..38 match=99.46%–100.0%`).

### V0.4.5 (`ce7f6a1` — `v02_arc_whip_rescue` `pvb`/`kt<=405` + Slow `HALF_A` Kalman Accel + Surgical `3a/3b/3c` Braking `100ms` Hold)
- **Confirmed-descent `partial_visible_bounds` & high-lag `kt <= 405 ms` `whip` rescue (`components/jump_rope/controller/kalman_phase.py`):**
  - Enabled `v02_arc_whip_rescue` on `partial_visible_bounds` strictly when preceded by confirmed descent (`prev_last_y_60ms >= 0.18`, `y_top >= 0.40`, `dy_90ms >= 0.22`, `family_mass >= 0.85`, `kt <= 345 ms`) so single-frame `pvb` overhead glitches stay blocked, and extended lag ceiling to `345 < k_tte_ms <= 405` when `ec <= 260, y_top >= 0.42, dy_90ms >= 0.25, family_mass >= 0.90` (rescues `4/4` V0.4.4 `whip` failures: `222225 F1`, `503339 F2`, `415137 F2`, `738456 F1` with `0` FP across 32 rounds `diag_31..36`).
- **Symmetric slow `floor HALF_A` Kalman acceleration rescue (`components/jump_rope/controller/kalman_phase.py`):**
  - Added `v02_kalman_half_a_accel` (`phase < 0.20 or >= 0.95`, `0.30 <= f < 0.55`, `268.95 < ec <= 335.0`, `110.0 <= k_tte_ms <= 225.0`, `ec - k_tte_ms >= 80.0`, `family_mass >= 0.90`), rescuing `162253 F2` & `702506 F3` cleanly in both 12s-warmed and full-round replay (`min dt = 51.6 ms`, `0` early lands).
- **Surgical `floor` braking `100.0 ms` hold expansion (`components/jump_rope/controller/kalman_phase.py`):**
  - Added `floor_v045_high_brake` (preserving `diag["v041_floor_brake_high_jump"]` compatibility) for three zero-collision braking subsets verified across `diag_31..36`: Branch 3a (`HALF_B 0.66–0.76 blue_wind ec - kt >= 40 ms`, `min next_dt = 673 ms`), Branch 3b (`HALF_A 0.78–1.15 red_fire rs == 0 & k_freq >= 0.70 & kt - ec >= 20 ms`, `min next_dt = 764 ms`), and Branch 3c (`v01_floor_half_b_lead ec >= 400 & kt - ec >= 10 & red_score >= 0.22`, `min next_dt = 1015 ms`).
- **Verification:** Added 4 unit tests in `components/jump_rope/tests/test_v03_dynamic.py` (**`324 passed, 2 skipped, 32 deselected`**), verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), 12s-warmed targeted replay, and full **134-round** `tools/replay_ab.py` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 101->33 (-67.3%)`, `floor_tp: 3867->63 (-98.4%)`, `min_match=87.6%`, `diag_35..36 match=99.6%–100.0%`).

### V0.4.4 (`b327df5` — Phase C.5 Live: Dual `999` Kanade [Mean `852.17`], Roboco PB `934` [Mean `713.00`, `100%>=620`])
- **Unconditional fast `floor HALF_B` `100/115 ms` high jump (`components/jump_rope/controller/kalman_phase.py`):**
  - After `diag_33..34` confirmed `land_ms ≈ hold_ms + 480–500 ms` (`h100` `p50=599.6 ms`, `min next_dt >= 610 ms` across all 230 OK `floor HALF_B [0.73, 1.15)` jumps in `diag_31..34`) while `6/8` braking losses ignited `red_fire` `80–230 ms` *after* takeoff, promoted `floor HALF_B` (`0.45 <= phase < 0.78`, `ec >= 140 ms` or `None`) unconditionally to `100.0 ms` in `[0.76, 1.15)` (+ `has_red_vfx` in `[0.73, 0.76)`), and `115.0 ms` (`red_fire_extra_high_hold_ms`) when `has_red_vfx & 0.82 <= f < 1.15 & ec >= 210 ms` (upgrades `8/8` `D_floor` + `2/2` `D_h100` targeted losses in replay).
- **Wider `165.0 ms` slow `HALF_B` inverse-frequency slope (`components/jump_rope/controller/fsm_policy.py`):**
  - Updated `_half_b_floor_boost_ms` to `280.0 * (1.0 / freq - 1.0 / 0.74)` capped at `165.0 ms` (`max lead = 433.95 ms < 443.1 ms`), shifting all `6` `diag_33..34` `f >= 0.47 Hz` late `HALF_B` targets `+16..+51 ms` earlier while keeping `f=0.43 Hz` early-lands (`270258 F2`, `335600 F1`) delayed (`ec = 428 ms`).
- **Lagging-Kalman `whip` rescue, `deep_drop >= 0.30` unblock, and `y_top < 0.26` tier-2 teleport hold (`components/jump_rope/controller/kalman_phase.py`):**
  - Extended `v02_arc_whip_rescue` to `k_tte_ms <= 345.0 ms` (`ec <= 295 ms`) and added `(y_top >= 0.36, fmass >= 0.85, dy_90ms >= 0.18)`; unblocked `deep_drop` in `v02_arc_teleport_hold` at `y_top >= 0.30 & k_tte_ms <= 350.0` (rescues/advances `6/6` `B1_alt` whips including `254627 F3 [924]` & `593709 F3 [775]`).
  - Added tier-2 `overhead_kalman_conflict` (`y_top < 0.26 & !blue_wind & rej >= 1 & kt >= 400 & kt - ec >= 240`), blocking/delaying `4/4` `B2_early` overhead glitches with `0` OK blocks across `diag_31..34`.
- **Verification:** Updated existing unit tests & added 2 new tests in `tests/test_v03_dynamic.py` (**`320 passed, 2 skipped, 32 deselected`**), verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), and passed **124-round** `tools/replay_ab.py` across `diag_04..diag_34` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 93->31 (-66.7%)`, `floor_tp: 3164->45 (-98.6%)`, `min_match=87.6%`, `diag_33..34 match=98.9%–100.0%`).

### V0.4.3 (`34c403b` — Phase C.4 Live: All-Time PB `924` & Kanade Mean PB `581.83`, Roboco Mean `485.33` / `775`)
- **True high-jump pulse support & `[0.82, 1.15)` upgrade (`components/jump_rope/input_pulse.py`, `controller/kalman_phase.py`):**
  - Raised `Pulse.press` upper hold clamp from `65.0` to `120.0 ms` after live `diag_31..32` jump-height measurement proved `55.0 ms` still only reached `58.7 px` short-jump apex (`+34.6 ms` extended `click->land`), and upgraded `floor HALF_B & (red_fire or red_score >= 0.05) & 0.82 <= freq < 1.15` to `100.0 ms` (`red_fire_high_hold_ms`, keeping `55.0 ms` in `[0.74, 0.82)`; upgrades `7/7` targeted `hold55` braking losses in replay at `0–4` triggers/round).
- **Safe `150.0 ms` slow `HALF_B` boost cap (`components/jump_rope/controller/fsm_policy.py`):**
  - Capped `_half_b_floor_boost_ms` at `150.0 ms` (`max lead = 418.95 ms`), delaying `f=0.43 Hz` early-land failures (`diag_31/270258 F2@56.91s`, `335600 F1@58.67s`) by `+38..+39 ms` (`ec = 410–411 ms`) while preserving full boost for `f >= 0.47 Hz`.
- **Kalman-confirmed `28 ms` rescue floor, unobserved fast-`arc` carry, and `90 ms` whip bridge (`components/jump_rope/controller/kalman_phase.py`):**
  - Lowered `v02_kalman_window_rescue` `ec` floor to `28.0 ms` when `k_tte_ms >= 50.0 ms` (`0` FP across 20 rounds `diag_29..32`; rescues `270258 F3@764.62s`), permitted `v02_kalman_occlusion_carry` on unobserved fast-`arc` `repair_window_not_supported` (`887310 F2@360.86s`), and widened `v02_arc_whip_rescue` to `90 ms` / `(y_top >= 0.44, fmass >= 0.70)` (`368284 F1@435.65s`).
- **Verification:** Updated & added 2 unit tests (**`318 passed, 2 skipped, 32 deselected`**), verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), and passed **112-round** `tools/replay_ab.py` across `diag_04..diag_32` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 86->28 (-67.4%)`, `floor_tp: 2665->38 (-98.6%)`, `min_match=90.5%`, `diag_31..32 match=99.5%–100.0%`).

### V0.4.2 (`44de4bc` — Phase C.3 Live: Kanade PB `906` [`707.7s` Streak], Roboco PB `804` [Mean `516.3`], `whip 6/6`)
- **Phase-consistent inverse-frequency slow `HALF_B` boost (`components/jump_rope/controller/fsm_policy.py`):**
  - Replaced the flat `85.0 ms` `_half_b_floor_boost_ms` ceiling with `215.0 * (1.0 / freq - 1.0 / 0.72)` clamped to `[0.0, 185.0] ms` (preserving `~85.3 ms` at `0.56 Hz` while extending Slow Mode `0.42–0.55 Hz` to `131–185 ms`), shifting V0.4.1's `13` slow `HALF_B` failure windows `+17 .. +72 ms` earlier in offline replay.
- **Expanded transition-band fast-`floor` `red_fire` `55 ms` high jump (`components/jump_rope/controller/kalman_phase.py`):**
  - Widened the `floor HALF_B` high-jump window from `[0.78, 0.90)` to `[0.74, 1.15)` with `(red_fire or red_score >= 0.05)`, covering frame-1 fire ignition and boundary-speed brakes (`6/6` targeted `RF_BRAKE` losses upgraded to `55.0 ms` in replay; `5.87` clicks/round across 30 live rounds `diag_25..30` with `OK_next_dt p05 = 689 ms, p10 = 731 ms, p50 = 862 ms`).
- **Rapid `arc` whip & moderate-`fmass` deep-drop rescues (`components/jump_rope/controller/kalman_phase.py`, `fsm_policy.py`):**
  - Added `_arc_y_ring` / `v02_arc_whip_rescue` (`y_top >= 0.39`, `dy_55ms >= 0.12`, `35 <= ec <= 290`, `ktte <= 280`, `fmass >= 0.78`) and relaxed `arc_deep_drop` in `v01_late_rescue` for `(y_top > 0.40 and fmass >= 0.78)`, rescuing `4/5` rapid `arc` deep-drop failures (`diag_29/329642 F2`, `diag_30/662595 F3`, `883357 F2`, `343182 F1`) in offline replay.
- **Verification:** Updated unit tests & added 2 tests (`pytest -q`: **`316 passed, 2 skipped, 32 deselected`**), verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), and passed **102-round** `tools/replay_ab.py` across `diag_04..diag_30` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 79->23 (-70.9%)`, `floor_tp: 2241->34 (-98.5%)`, `min_match=90.5%`, `diag_29..30 match=98.9%–100.0%`).

### V0.4.1 (`a3ba0bd` — Phase C.2 Live: Combined Mean PB `530.1`, `100% >= 356`, `70% >= 500`, Kanade Mean `523.0`, Roboco Mean `540.75`)
- **Transition-only fast-`floor` `HALF_B` `red_fire` high jump (`components/jump_rope/controller/kalman_phase.py`):**
  - Enabled `compute_hold_ms(..., red_fire=True)` (`55.0 ms` high jump) **only** inside the narrow zero-collision braking window (`family == "floor"`, `0.45 <= phase < 0.78`, `0.78 <= freq < 0.90`, `red_fire=True`), leaving Slow Mode (`f ~ 0.58 Hz`), `HALF_A`, and `arc` at baseline `14–25 ms` (prevents `9–10/30` V0.4 fast-`floor` braking losses; verified `2.20` clicks/round across `diag_27..28` with `min OK next_click_dt = 742 ms` across `diag_25..28`).
- **Multi-frame overhead `arc` mirror-teleport coherence & rising guard (`components/jump_rope/controller/kalman_phase.py`):**
  - Expanded `v02_arc_teleport_hold` with `overhead_kalman_conflict` (`y_top < 0.20`, `good_updates >= 6`, `rejected_streak >= 1`, `k_tte_ms > 320.0`, `k_tte_ms - ec > 200.0`) and `_last_overhead_hold` / `rising_after_overhead_hold` (`y_top < 0.15` decreasing vs held frame within `<= 35 ms`), closing all `3/3` multi-frame overhead mirror teleports (`diag_27/033242`, `diag_27/102903`, `diag_28/740200`) without delaying normal descending passages (`y_top >= 0.20`).
- **Deep-drop `arc` late-rescue gap bridge (`components/jump_rope/controller/fsm_policy.py`):**
  - Allowed `v01_late_rescue` for confirmed deep-drop `arc` frames (`y_top > 0.35`, `family_mass >= 0.92`, `mode_mass >= 0.88`, `ec <= 85.0 ms`) even when `ec >= trigger_lower_ms`, rescuing rapid direction-reversal drops (`diag_27/864870 F1@153.92s`, `ec = 58.8 ms`).
- **Verification:** Added 3 unit tests in `components/jump_rope/tests/test_v03_dynamic.py` (**`314 passed, 2 skipped, 32 deselected`**), verified `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), and passed **92-round** `tools/replay_ab.py` across `diag_04..diag_28` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 73->19 (-74.0%)`, `floor_tp: 1852->30 (-98.4%)`, `min_match=92.4%`, `diag_25..28 match=99.1%–100.0%`).

### V0.4 (`ea2111e` — Phase C Live: Roboco PB `672` / Mean PB `464.5`, Kanade `365.0` / `643`, `rope_det 99.1%–99.6%`)
- **Perception hard-occlusion fine-tuning (`components/jump_rope/models/rope.{pt,onnx,fp16.onnx,directml.onnx}`, `directml-graph.json`, `tools/prepare_directml_model.py`):**
  - Fine-tuned YOLO26n (`lr0=0.00015`, Epoch 12 early-stop, `val mAP50=0.994 / mAP50-95=0.921`) from baseline `rope.pt` inside isolated `.training-venv` (`torch-2.14.1+cu126`, `ultralytics==8.4.183`; runtime `.venv` unchanged) using a zero-session-leak dataset (`2,379` train from `diag_04..22`: `1,050` clean anchors + `1,140` synthetic smoke/giant-bowl overlays with unshrunk GT + `189` temporal-interpolated real hard frames; `val=398` from `diag_23..24`).
  - Re-exported NMS-free `[1, 300, 6]` FP32 ONNX (`opset=17`), converted mixed-precision `rope.fp16.onnx` (`4,983,881 B`), updated `SOURCE_SHA256` (`6969ab20...`), and regenerated `rope.directml.onnx` & `directml-graph.json` (`204` unchanged initializers, `/model.23/Mod` rewritten, `retrained=true`).
- **4-Gate Held-Out Verification (`diag_25..26`, 10 unseen sessions / 990 JPGs):**
  - **Hard-Occlusion & Anti-Shrinkage:** `miss_or_shrunk 12 -> 4 (-66.7%)`, `mean_iou 0.3396 -> 0.6595`, `mean_width_ratio 0.4549 -> 0.8760`; across all `990` JPGs, `rope` detections increased `849 -> 956` (`+107` net rescues); `diag_26` Roboco failure-window `rope_misses` dropped `32 -> 6 (-81.3%)`.
  - **Zero Clean-Frame Regression (`n=260`):** `rope_det_pct = 99.62%`, `marker_det_pct = 100.0%`, `mean_cy_diff_px = 1.4113 px`, `mean_iou_vs_base = 0.9487`.
  - **Dual-Backend & Tests:** DirectML-vs-FP32 top-detection `max_diff = 1.53e-5`, TensorRT 10.13 FP16 **`P50 = 4.012 ms` (`P95 = 5.204 ms`)**; `pytest -q` **`311 passed, 2 skipped, 32 deselected`**; `--directml --check-only` & `--check-only` verified.

### V0.3.2 (`799fea8` — 999-Jump Diagnostic Capacity & Surgical Arc/Half-A Fixes)
- **Full 999-jump diagnostic retention (`components/jump_rope/session_diagnostics.py`):**
  - Raised default `SessionDiagnostics` budgets from `8 MB / 128 MB` (`ISSUE_LIMIT = 20 MB`) to **`24 MB` compressed / `384 MB` raw (`ISSUE_LIMIT = 60 MB`)**, accommodating full ~50,000-frame / ~14-minute `999`-jump runs without truncating late-game failure traces (V0.3.1's `831`-score run `351172` truncated at frame `26,058` / `541.4 s`).
- **Same-mode `arc` backward-glitch gate (`components/jump_rope/controller/kalman_phase.py`):**
  - Updated `AlphaBetaPhaseTracker.step` to reject single-frame backward phase glitches (`self.family == "arc" and residual < -0.11`) even without a mode switch, preventing spurious `0.97 -> 0.82` phase drops from dragging `kalman_freq_hz` downward (`1.65 -> 1.26 Hz`, rescuing `diag_25/112392 F3` at `dt = -256 ms` via `v02_kalman_occlusion_carry`).
- **`HALF_A` floor late-rescue relaxation (`components/jump_rope/controller/fsm_policy.py`):**
  - Allowed `HALF_A` (`family == "floor"`, `phase < 0.35 or >= 0.85`, `family_mass >= 0.85`) `v01_late_rescue` down to `80.0 ms`, while keeping `HALF_B` (`[0.35, 0.85)`) strictly at `110.0 ms` (recovering post-`mode_ambiguous` `HALF_A` drops like `diag_26/698574`, firing `v01_late_rescue` at `ec = 104.9 ms`).
- **Verification:** Added 3 unit tests in `components/jump_rope/tests/test_v03_dynamic.py` (**`311 passed, 2 skipped, 32 deselected`**) and verified across **all 82 rounds (`diag_04..diag_26`)** via `tools/replay_ab.py` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 69->18 (-73.9%)`, `floor_tp: 1522->24 (-98.4%)`, `min_match=92.4%`, `diag_25/26 match=99.5%–100.0%`).

### V0.3.1 (`3cc2db9` — Phase B.8 Live Breakthrough: Kanade `831` PB / Mean `448.7`, Roboco Mean `424.25` / `100% >= 389`)
- **Clean anti-overfit rollback & guard hardening (`components/jump_rope/controller/kalman_phase.py`):**
  - Set `V02KalmanPolicy.adaptive_freq = False`, reverted the `2.5x` Kalman `beta` boost & `410/315 ms` `v02_kalman_half_b_accel` expansion, and reverted active `hold_ms` VFX overrides (keeping `compute_hold_ms` at proven `14–25 ms` baseline and `TurnerVfxDetector` in passive telemetry mode) after Phase B.7 (`diag_23/24`) proved `red_fire`/`blue_wind` are persistent multi-second Slow/Turbo mode auras (`<= 7.5s`).
  - Tightened `v02_kalman_mode_flip_rescue` to require `ec_now >= 240.0 ms` and non-braking (`not (f_inst < 0.82 * k_freq)`), preventing top-of-arc stall misfires (`515102 F2`).
  - Retained all proven V0.3 gains: `adaptive_guard=True` (`0` `same_passage_already_pressed` locks), seamless same-family `arc <-> arc_alternate` Kalman continuity + `0.12` flip gate + `±0.25 Hz` step clamp, `300 ms` fast-`arc` occlusion carry, and deep-drop `v02_arc_teleport_hold` exemption.
- **Verification:** Added regression unit tests in `components/jump_rope/tests/test_v03_dynamic.py` (**`308 passed, 2 skipped, 32 deselected`**) and verified across **72 rounds (`diag_04..diag_24`)** via `tools/replay_ab.py` (`early_floor=0`, `early_arc=0`, `dt<350=0`, `wipes: 64->16`, `floor_tp: 1221->21`, `min_match=92.4%`, `max_cpu95=2.06ms`).

### V0.3 (`ba004df` — Phase B.7 Live: Kanade Mean `235.0`, Roboco Mean `272.3`; Partial Rollback in V0.3.1)
- **Turner VFX dynamic perception (`components/jump_rope/turner_vfx.py`, wired in `jump_rope_bot.py` & `tools/replay_ab.py`):**
  - Added lightweight (`~0.50 ms/frame` CPU) dual-ROI HSV/BGR detector (`TurnerVfxDetector`, 2-frame confirm + `850 ms` latch, curry-bowl rejection) logging `turner_vfx` per-frame telemetry (`red_fire` brake cue, `blue_wind` accel cue).
  - Raised `Pulse.press` upper clamp in `components/jump_rope/input_pulse.py` from `45.0` to `65.0 ms` and updated `compute_hold_ms` (`kalman_phase.py`) to emit `55.0 ms` high jumps on `red_fire` (`floor < 0.90 Hz` or `arc < 1.15 Hz`) and `-3.0 ms` trim on fast `blue_wind` (`< 950 ms` interval).
- **Asymmetric dual-time-constant adaptive frequency & guard fix (`components/jump_rope/controller/phase.py`):**
  - Added opt-in `adaptive_freq` (fast-tracks sustained `>1.22x` acceleration in 2–3 frames without pulling slow intra-cycle floor plateaus backwards) and `adaptive_guard` (fixes `same_passage_already_pressed` cycle lockouts when `fallback` appears `>80 ms` after `last_down` then vanishes on speedup).
- **Same-family `arc` continuity & mode-flip rescue (`components/jump_rope/controller/kalman_phase.py`):**
  - `AlphaBetaPhaseTracker` preserves tracked `phase`, `freq_hz`, and `good_updates` seamlessly across `arc <-> arc_alternate` flips, tightens flip innovation gate to `0.12` cycles, clamps per-step `omega_corr` to `±0.25 Hz`, and adapts `beta` during sustained multi-frame drift.
  - Enabled `adaptive_freq` & `adaptive_guard` in `V02KalmanPolicy`, added `v02_kalman_mode_flip_rescue`, extended fast `arc` (`k_freq >= 1.25 Hz`) occlusion carry from `220` to `300 ms`, expanded `v02_kalman_half_b_accel` under active accel, and exempted deep drops (`y_top > 0.35`) / unobserved-gap exits from `v02_arc_teleport_hold`.
- **Offline tool & verification:** Updated `tools/replay_ab.py` per-file worker dispatch (`_worker_file`), added `components/jump_rope/tests/test_v03_dynamic.py` (`307 passed, 2 skipped, 32 deselected`), and verified 62-round A/B replay (`early_floor=0`, `early_arc=0`, `wipes: 54->16`, `floor_tp: 1062->18`, `diag_21/22 match=96.0%–98.8%`).

### V0.2.4 (`7f07272` — Phase B.6 Live: Kanade Mean `357.5`, Roboco Mean PB `342.8`)
- **Anti-overfit & regression fix:** Reverted `arc_phase_gate_cycles` / `_last_arc_lock` in `components/jump_rope/controller/phase.py` and `components/jump_rope/controller/fsm_policy.py` after Phase B.5 live data showed `13/33` `arc -> floor` false switches during real overhead fast-drops. Retained `floor_phase_gate_cycles=0.12` + `<=250ms` `_last_floor_lock` cross-flicker memory, `v01_floor_half_b_lead` `<=45ms` brief occlusion tolerance, and `floor` `600ms` hang-time ref (`d.frequency_hz or k_freq`).
- Updated `V02KalmanPolicy` in `components/jump_rope/controller/kalman_phase.py`:
  - Added strict 1-frame continuity confirmation (`v02_arc_teleport_hold`) blocking `arc` mirror teleports (`prev_ec >= 280 -> ec_now` drop `> 120 ms` within `<= 40 ms`) without altering Bayesian belief weights.
  - Simplified & unified `v02_arc_braking_hold` (`f_inst < 0.82 * fq` when `fq >= 1.20` and `ec > 125 ms`) across `repair_window_supported`, `arc_reservation_due`, and `v01_occlusion_carry` (removing the V0.2.3 secondary `0.88` tier).
- Updated unit tests (`298 passed, 2 skipped, 32 deselected`) and verified across all **52 valid rounds (`diag_04..diag_20`)**: `early_floor=0`, `early_arc=0`, `wipes: 44->13 (-70.5%)`, `floor_tp: 833->12 (-98.6%)`, `min_match=92.4%`, `max_cpu95=2.08ms`.

### V0.2.3 (`7a8ded0` — Phase B.5 Live: Kanade Mean `315.7`, Roboco Mean `226.8`; `arc_phase_gate` REVERTED)
- Updated `RepairPhasePolicy` in `components/jump_rope/controller/phase.py` with causal `arc_phase_gate_cycles` (gating both `arc` and `arc_alternate` by aligned `passage_distance`) and `<= 250 ms` `_last_floor_lock` / `_last_arc_lock` cross-flicker memory (cleared on `mark_loss` / `_clear_belief`).
- Updated `OptimizedJumpPolicy` in `components/jump_rope/controller/fsm_policy.py`: enabled `arc_phase_gate_cycles=0.12` and relaxed `v01_floor_half_b_lead` to tolerate brief (`<= 45 ms`) partial/unobserved frames when `family_mass >= 0.90` and `support_width_ms <= 280.0`.
- Updated `components/jump_rope/controller/kalman_phase.py`: added `floor` family `dynamic_hold_floor_ref_interval_ms=600.0` in `compute_hold_ms` (preserving full `25.0 ms` hang-time up to `0.833 Hz`), anchored `compute_hold_ms` to stable `d.frequency_hz or k_freq`, and widened `v02_arc_braking_hold` to `f_inst < 0.88 * fq` when `fq >= 1.25` and `ec > 140 ms`.
- Extended `tools/replay_ab.py` with `arc_phase_teleports` tracking across all 41 valid rounds (`early_floor=0`, `early_arc=0`, `floor_tp: 631->8 (-98.7%)`, `arc_tp: 915->178 (-80.5%)`, `wipes: 36->10`, `max_cpu95=2.30ms`).
- Added 4 unit tests across `test_v01_policy.py` and `test_v02_kalman_pulse.py` (`299 passed, 2 skipped, 32 deselected`).

### V0.2.2 (`eb7969d` — Phase B.4 Live: Kanade Mean `396.5` / Max `551`, Roboco `75% >= 300`)
- Calibrated `_half_b_floor_boost_ms` in `components/jump_rope/controller/fsm_policy.py` to `0–85 ms` (`f <= 0.56 -> 85 ms`) matching actual `HALF_B` collision phase (`~0.66` vs template `0.75`), replaced misaligned `awm>=0.60` with `support_width_ms<=280.0` + `family_mass>=0.90`, and capped `floor_reservation_due` contradiction upper bound at `min(lead_ms + 50, 330 ms)`.
- Updated `V02KalmanPolicy` in `components/jump_rope/controller/kalman_phase.py`:
  - Added 5-frame causal `_instantaneous_freq_hz` (`_phase_ring`) and `v02_arc_braking_hold` to delay `repair_window_supported` 1–2 frames during high-speed `arc` deceleration (`f >= 1.20 Hz`, `f_inst < 0.82 * f`, `ec > 125 ms`).
  - Added `v02_kalman_half_b_accel` trigger when `268.95 < ec <= 385 ms` and `110 <= ktte <= 290 ms`.
  - Tightened `v02_kalman_window_rescue` (`eff_freq = max(k_freq, d.frequency_hz)`, `ec >= 35 ms`, stricter margin on confident visible frames).
  - Added Kalman deceleration guard rejecting `floor_reservation_due` when `k_tte_ms > floor_lead + boost + 50 ms`.
- Added unit tests in `test_v01_policy.py` and `test_v02_kalman_pulse.py` (`295 passed, 2 skipped`; 31-round A/B replay `early_floor=0`, `early_arc=0`, `floor_tp: 446->11`, `min_match=92.4%`).

### V0.2.1 (`b192b5e`)
- Promoted `V02KalmanPolicy` (`v02`) to default policy in `components/jump_rope/jump_rope_bot.py` (`JUMPROPE_POLICY` defaults to `'v02'`; `'v01'` and `'baseline'` remain selectable).
- Added causal `floor` anti-teleport gate (`floor_phase_gate_cycles=0.12`) in `components/jump_rope/controller/phase.py` and enabled in `OptimizedJumpPolicy` (`fsm_policy.py`), cutting `floor` half-cycle teleports by `-97.9%` (`283 -> 6` across 21 rounds).
- Added `v02_kalman_window_rescue` in `components/jump_rope/controller/kalman_phase.py` to rescue partial-occlusion `arc` `awm`-collapse passages using smooth Kalman `ktte`.
- Added unit tests (`test_floor_phase_gate_prevents_half_cycle_teleport`, `test_v02_kalman_window_rescue_triggers_on_partial_occlusion_awm_collapse`) and `floor_phase_teleports` tracking in `tools/replay_ab.py` (`294 passed, 2 skipped`).

### V0.1.1 (Superseded by V0.2.1)
- Updated `components/jump_rope/controller/fsm_policy.py`:
  - `DropoutTolerantPlayer`: rejects 1–3 frame marker teleports (`(ground - y) > 0.16`, X jump `> marker_x_jump`, or outside `main_x_range`) via `<=80ms` carry instead of wiping `self.ground` (`RC-3`).
  - `OptimizedJumpPolicy`: adds `_half_b_floor_boost_ms` (`0–42ms` boost for slow `HALF_B` `phase in [0.45, 0.78)`, `v01_floor_half_b_lead`) and raises floor `v01_late_rescue` minimum to `floor_late_rescue_min_ms=110.0` (`arc` remains `35.0ms`, `RC-1`).
  - `OptimizedJumpPolicy`: proactively clears `floor_pending`/`arc_pending` whenever live `event_center_ms` diverges by `>65ms/60ms` and enforces contradiction guard regardless of `used_current_observation` (`RC-2`).
- Added 4 unit tests in `components/jump_rope/tests/test_v01_policy.py` (`292 passed, 2 skipped`).
- Upgraded `tools/replay_ab.py` to multi-round recursive replay (`rglob("diagnostics.json")`, `--workers`) covering 13 valid rounds across Baseline and Phase B V0.1.

### V0.2 (Experimental — Offline Tested)
- Added `components/jump_rope/controller/kalman_phase.py` (`AlphaBetaPhaseTracker`, `compute_hold_ms`, `V02KalmanPolicy`), selectable via `JUMPROPE_POLICY=v02`.
- Extended `BoxDecision` (`controller/decision.py`) and `Pulse.press()` (`input_pulse.py`) with bounded variable `hold_ms` (`8.0–45.0 ms`, default `25.0 ms`), wired through `JumpRopeBot.tap_jump` & `_native` (`jump_rope_bot.py`).
- Added unit tests in `components/jump_rope/tests/test_v02_kalman_pulse.py`.

### V0.1 (Default Policy — Offline Verified)
- Added `components/jump_rope/controller/fsm_policy.py` (`DropoutTolerantPlayer`, `OptimizedJumpPolicy`) enforcing explicit FSM states, `self.armed` + live-contradiction guard on `floor_reservation_due`/`arc_reservation_due`, `<=80 ms` marker dropout carry, `<=180 ms` rope occlusion carry, and bounded late-window rescue.
- Added `components/jump_rope/ring_diagnostics.py` (`RingBufferRecorder`) and opt-in `ring_buffer=False` in `diagnostics.py` for zero-I/O normal gameplay telemetry.
- Added offline analysis & A/B replay tools: `tools/analyze_diagnostics.py`, `tools/analyze_videos.py`, `tools/replay_ab.py`.
- Added unit tests in `components/jump_rope/tests/test_ring_diagnostics.py` and `components/jump_rope/tests/test_v01_policy.py`.

### V0.0 (`c5ee743`)
- Fixed `DXGI_ERROR_UNSUPPORTED (-2005270524)` in `components/jump_rope/vision.py` via multi-adapter `(device_idx, output_idx)` probing in `DxgiCapture` and seamless `MssCapture` fallback in `GameCapture`.
- Updated `BotConfig.validate()` (`window_control.py`) and `capture_initialization_ready` telemetry (`jump_rope_bot.py`).
- Added unit tests in `components/jump_rope/tests/test_capture.py`.
