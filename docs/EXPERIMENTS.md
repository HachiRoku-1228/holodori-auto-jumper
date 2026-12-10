# EXPERIMENTS.md — Single-Variable Hypotheses & Offline A/B Results

## 1. Hypotheses Tested
| ID | Variable Changed | Code Target | Hypothesis | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **H0 (V0.0)** | Multi-adapter DXGI probe + `MssCapture` fallback | `vision.py`, `window_control.py`, `jump_rope_bot.py` | Probing `(device_idx, output_idx)` + seamless `mss` fallback eliminates `COMError(-2005270524)` crash. | **ACCEPTED** (20/20 capture tests pass) |
| **H1 (V0.1-FSM)** | Explicit FSM + `self.armed` & live-contradiction guard on reservations | `controller/fsm_policy.py` (`enable_dropout_carry=False, enable_late_rescue=False`) | Eliminates stale `floor_reservation_due` (`410–768ms` early) and unarmed duplicate triggers without altering valid jump timing. | **ACCEPTED** (`0` anomalies across all 4 traces, `d_p50=0.0ms`) |
| **H2 (V0.1-Full)** | H1 + `<=80ms` marker carry + `<=180ms` rope occlusion carry + late-window rescue (`>=35ms`) | `controller/fsm_policy.py` (`OptimizedJumpPolicy`, default) | Recovers marker-flicker wipeouts (`roboco@71.5s`), mode-switch ambiguity (`kanade@173.7s`), and late-window refusals (`diag_04@205.2s`). | **ACCEPTED — Superseded by V0.1.1** (Phase B live: Kanade `145–409`, Best `428`; Roboco `166–~356`) |
| **H2.1 (V0.1.1)** | H2 + 1–3f marker outlier rejection (`RC-3`), `HALF_B` slow-floor boost (`0–42ms`) & `110ms` floor rescue min (`RC-1`), proactive stale-res clear (`RC-2`) | `controller/fsm_policy.py` | Eliminates stale reservations (`71+3 -> 0`), false ground wipes (`12 -> 4`), and shifts asymmetric slow `HALF_B` floor jumps `33–55ms` earlier without early anomalies. | **ACCEPTED — Superseded by V0.2.1** (Phase B.2: Roboco **615**, `0` early_res) |
| **H3 (V0.2-Exp)** | H2.1 + `AlphaBetaPhaseTracker` (up to `220ms` bridge) + speed-adaptive `hold_ms` (`14–25ms`) | `controller/kalman_phase.py`, `input_pulse.py`, `controller/decision.py` | Smooths frequency tracking across GOD-tier occlusion and trims high-speed airtime (`RC-4`). | **VALIDATED IN LIVE** (Kanade `75% >= 300`: `320/470/213/326`, `0` wipes) |
| **H3.1 (V0.2.1)** | H3 + causal `floor_phase_gate_cycles=0.12` + `v02_kalman_window_rescue` + promote `v02` default | `controller/phase.py`, `controller/fsm_policy.py`, `controller/kalman_phase.py`, `jump_rope_bot.py` | Eliminates `floor` half-cycle teleports (`283->6`) and rescues `arc` partial-occlusion `awm` collapses (`diag_14@297.1s`). | **VALIDATED IN LIVE — Superseded by V0.2.2** (Phase B.3: Kanade **610** / mean `336.2`, `50%>=300`; Roboco mean `276.8`) |
| **H3.2 (V0.2.2)** | H3.1 + `HALF_B` `0–85ms` boost (`support_width<=280`) & `ktte<=290` + `v02_arc_braking_hold` + `floor_res` `ktte` guard | `controller/fsm_policy.py`, `controller/kalman_phase.py` | Fixes `HALF_B` `0.66` physical collision offset (9/27), `arc` deceleration early-lands (7/27), and `floor_res` deceleration leaks (6/27). | **VALIDATED IN LIVE — Superseded by V0.2.3** (Phase B.4: Kanade mean `396.5`, max `551`, `min=281`; Roboco `75%>=300`) |
| **H3.3 (V0.2.3)** | H3.2 + `arc_phase_gate_cycles=0.12` + `<=250ms` cross-flicker memory + `floor` `600ms` hold ref + `45ms` `HALF_B` occ + `0.88` high-`ec` arc braking | `controller/phase.py`, `controller/fsm_policy.py`, `controller/kalman_phase.py` | Eliminates `arc`/`arc_alt` mirror teleports (`8/18`), `floor->arc->floor` flickers (`2/18`), and fast-`floor` short-hold early-lands (`4/18`). | **REVERTED (`arc_phase_gate`) / PARTIALLY RETAINED** (Phase B.5: `arc_phase_gate` regressed `13/33` real fast-drops; `floor` lock & `600ms` hold ref kept!) |
| **H3.4 (V0.2.4)** | H3.3 minus `arc_phase_gate_cycles` & `0.88` tier + 1-frame `v02_arc_teleport_hold` + unified `v02_arc_braking_hold` (`0.82`) | `controller/phase.py`, `controller/fsm_policy.py`, `controller/kalman_phase.py` | Removes `13/33` `arc->floor` regression cleanly without overfitting, preserves `floor` stability, & adds zero-belief-corruption 1-frame `arc` continuity guard. | **ACCEPTED — Live Validated** (`diag_21` Kanade mean `357.5`, `diag_22` Roboco mean PB `342.8`, `10/10 >= 266`) |
| **H4 (V0.3)** | H3.4 + CPU turner VFX ROI detector (`red_fire` `55 ms` high jump, `blue_wind` `-3 ms` trim & fast confirm) + asymmetric accel `adaptive_freq` + `adaptive_guard` + same-family `arc` mode-flip continuity (`0.12` gate, `±0.25 Hz` clamp, `v02_kalman_mode_flip_rescue`, `300 ms` carry) | `turner_vfx.py`, `input_pulse.py`, `controller/phase.py`, `controller/kalman_phase.py`, `jump_rope_bot.py` | React dynamically to official VFX cues, accelerate frequency convergence, & fix hyper-speed `arc` mode-flip misses. | **PARTIALLY REVERTED** (`diag_23/24` live: Kanade `235.0`, Roboco `272.3`; `red_fire` persistent Slow-Mode `55ms` jumps + `adaptive_freq` ratchet regressed; `adaptive_guard` & `arc` continuity retained!) |
| **H4.1 (V0.3.1)** | H4 minus active VFX `hold_ms` override & `adaptive_freq` / `2.5x beta` boost + tightened `v02_kalman_mode_flip_rescue` (`ec >= 240ms`, non-braking) | `controller/kalman_phase.py` (passive `turner_vfx` kept in `jump_rope_bot.py`) | Eliminates `55 ms` airtime traps & upward frequency inflation while keeping `adaptive_guard`, same-family `arc` continuity, `0.12` flip gate, & `300 ms` fast-`arc` carry. | **ACCEPTED — Live Validated** (`diag_25` Kanade mean `448.7`, **PB `831`**; `diag_26` Roboco mean `424.25`, **`100% >= 389`**; 10-round combined `438.9`) |
| **H4.2 (V0.3.2)** | `SessionDiagnostics` budget `3x` (`24MB / 384MB / 60MB`) + universal `arc` backward-glitch gate (`residual < -0.11`) + `HALF_A` floor late rescue `80.0 ms` (`HALF_B` stays `110.0 ms`) | `session_diagnostics.py`, `controller/kalman_phase.py`, `controller/fsm_policy.py` | Prevents `999`-jump trace truncation (`351172` stopped `@26,058f`), rejects same-mode `arc` backward glitches (`112392 F3`), & covers post-`mode_ambiguous` `HALF_A` floor recovery (`698574 F2`). | **ACCEPTED — Superseded by V0.4** (`311 passed`, 82-round A/B: `early_floor=0`, `early_arc=0`, `wipes: 69->18`, `floor_tp: 1522->24`, `min_match=92.4%`, rescues `112392 F3` & `698574`) |
| **H5 (V0.4)** | YOLO26n conservative fine-tune (`lr0=0.00015`, Epoch 12 early-stop) from `models/rope.pt` on anti-forgetting dataset (`2,379` train: `1,050` clean anchors + `1,140` physical smoke/bowl + `189` temporal-interpolated hard frames; zero session leak) | `models/rope.pt`, `rope.onnx`, `rope.fp16.onnx`, `rope.directml.onnx`, `directml-graph.json`, `tools/prepare_directml_model.py` | Cures GOD-tier falling-bowl/smoke `rope_miss` & box shrinkage driving Roboco `HALF_B` HMM lag without forgetting clean frames or breaking TRT/DML contracts. | **VALIDATED IN LIVE — Superseded by V0.4.1** (`diag_27` Kanade mean `365.0`/max `643`, `diag_28` Roboco **new PB `672` & mean PB `464.5`**, `40%>=500`, `rope_det 99.08%–99.61%`, zero truncation) |
| **H5.1 (V0.4.1)** | H5 + transition-only fast `floor HALF_B` (`0.78 <= f < 0.90`, `red_fire`) `55 ms` high jump + `v02_arc_teleport_hold` Kalman coherence/rising guard + deep-drop `arc` (`y_top > 0.35`, `ec <= 85 ms`) late rescue | `controller/kalman_phase.py`, `controller/fsm_policy.py` | Fixes `13/30 (43.3%)` of V0.4 live losses (`9–10` fast-`floor` red-fire brakes, `3` multi-frame overhead mirror teleports, `1` deep-drop `arc` gap) with zero Slow-Mode collision or normal-drop delay. | **VALIDATED IN LIVE — Superseded by V0.4.2** (`diag_29` Kanade **mean PB `523.0`/min `356`/max `659`**, `diag_30` Roboco **mean PB `540.75`/min `435`/max `641`**, combined **`530.1`**, `70%>=500`, `hold55 93.3%`, `teleport_hold 31/31`) |
| **H5.2 (V0.4.2)** | H5.1 + phase-consistent `1/f` slow `HALF_B` boost (`215*(1/f - 1/0.72)` up to `185 ms`) + expanded `floor HALF_B` `55 ms` band (`[0.74, 1.15)`, `red_fire or red_score >= 0.05`) + `v02_arc_whip_rescue` (`y_top >= 0.39`, `dy_55ms >= 0.12`) & `y_top > 0.40, fm >= 0.78` deep-drop rescue | `controller/fsm_policy.py`, `controller/kalman_phase.py` | Targets **22–24/30 (73–80%)** of remaining V0.4.1 failures: Slow-Mode `HALF_B` `85ms` cap (`13`), `[0.74, 1.15)`/`red_score` fast brakes (`6`), and `arc` rapid deep-drop phase lag (`4–5`). | **VALIDATED IN LIVE — Superseded by V0.4.3** (`diag_31` Kanade **PB `906`** [`707.7 s` streak, mean `477.8`], `diag_32` Roboco **PB `804`** [mean `516.3`, `100%>=358`], `whip 6/6`, `teleport_hold 21/21`) |
| **H5.3 (V0.4.3)** | H5.2 + `Pulse.press` cap `120 ms` & true `100 ms` high jump (`[0.82, 1.15)` `floor HALF_B` VFX) + safe `150 ms` `HALF_B` boost cap + `ec>=28 ms` Kalman rescue floor + unobserved fast-`arc` carry + `90 ms` `whip` occlusion bridge (`y_top>=0.44, fm>=0.70`) | `input_pulse.py`, `controller/fsm_policy.py`, `controller/kalman_phase.py` | Fixes V0.4.2's `58.7 px` `hold55` short-jump height deficit (`7/8` braking losses), `f=0.43` `443–446 ms` over-boost (`270258 F2`), and `3` near-miss `arc` drops (`270258 F3`, `368284 F1`, `887310 F2`). | **VALIDATED IN LIVE — Superseded by V0.4.4** (`diag_33` Kanade **All-Time PB `924` / Mean PB `581.83`**, `100%>=351`; `diag_34` Roboco mean `485.33`, max `775`) |
| **H5.4 (V0.4.4)** | H5.3 + unconditional `[0.76, 1.15)` (`100 ms`) & `has_red_vfx & ec>=210` (`115 ms`) `floor HALF_B` hold (`ec>=140`) + `280*(1/f - 1/0.74)` `165 ms` `HALF_B` slope + `deep_drop>=0.30` & `y_top<0.26` tier-2 `teleport_hold` + `kt<=345` / `y>=0.36` `whip` rescue | `controller/fsm_policy.py`, `controller/kalman_phase.py` | Targets **25/36 (69.4%)** of V0.4.3 live losses: delayed midair `red_fire` (`6/8`) & `100ms` edge brakes (`2`), `B1` lagging-Kalman whips (`6`, `254627/593709 F3`), `B2` overhead glitches (`3+1`), and `f>=0.47` slow `HALF_B` late losses (`6`). | **ACCEPTED — New Default** (`320 passed`, 124-round A/B: `early_floor=0`, `early_arc=0`, `wipes: 93->31`, `floor_tp: 3164->45`, `min_match=87.6%`, `diag_33..34 match=98.9%–100.0%`) |

## 15. Full 124-Round Offline A/B Replay (V0.4.4 across `diag_04..diag_34`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_33..34` / Overall) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 124 | 1105 | 23 | 0 | 93 | 3164 | 3798 | — / 88.2% | 2.06ms |
| **`v02` (V0.4.4 default)** | 124 | **0** | **0** | **0** | **31 (-66.7%)** | **45 (-98.6%)** | **3788** | **98.9%–100.0% / 87.6%** | **2.23ms** |

- **Targeted `diag_31..34` Failure-Window Replay Verification:**
  - Rescues / advances all `6` `B1_alt` whip losses (`254627 F3@785.40s` `-18 ms v02_arc_whip_rescue`, `756369 F3@585.51s` rescued `@585.317s`, `736803 F3@321.24s` `-38 ms`, `162000 F2@142.71s` `-18 ms`, `418469 F2@475.74s` unblocked `@475.502s`, `593709 F3@670.45s` `-21 ms`).
  - Blocks/delays all `4` `B2_early` overhead glitches (`757601`, `736803 F1`, `328136 F1` held cleanly by `v02_arc_teleport_hold`; `275109 F1` held `3x` & delayed `+36 ms` to `ec=115.1 ms`).
  - Shifts all `6` `diag_33..34` late `A_half_b` targets `+16..+51 ms` earlier while keeping `diag_31` `f=0.43 Hz` early-lands (`270258 F2`, `335600 F1`) delayed (`ec = 428.0 / 428.2 ms`).
  - Upgrades `8/8` targeted `D_floor_no_h100` failures (`593709 F1`, `418469 F3`, `756369 F1`, `162000 F1`, `328136 F2`, `690974 F1/F2`, `149793 F3`) to **`100.0 ms`** and both `D_h100_fail` edge cases (`149793 F2`, `162000 F3`) to **`115.0 ms`**.

## 14. Full 112-Round Offline A/B Replay (V0.4.3 across `diag_04..diag_32`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_31..32` / Overall) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 112 | 922 | 22 | 0 | 86 | 2665 | 3226 | — / 88.2% |
| **`v02` (V0.4.3 default)** | 112 | **0** | **0** | **0** | **28 (-67.4%)** | **38 (-98.6%)** | **3219** | **99.5%–100.0% / 90.5%** |

- **Targeted `diag_31..32` Failure-Window Replay Verification:**
  - Delays `f=0.43 Hz` early-land failures (`270258 F2@56.91s`, `335600 F1@58.67s`) cleanly by `+38 .. +39 ms` (`ec = 410–411 ms`).
  - Rescues `270258 F3@764.62s` (`v01_late_rescue`, `ec = 37.4 ms`), `368284 F1@435.65s` (`v02_arc_whip_rescue`, `ec = 42.2 ms`), and `887310 F2@360.86s` (`v02_kalman_occlusion_carry`, `ec = 186.3 ms`).
  - Upgrades `7/7` targeted `hold55` braking losses (`887310 F1/F3`, `971602 F1`, `967995 F2/F3`, `577335 F3`, `368284 F2`) to **`100.0 ms`** (`0–4` per round, `15` total across 10 rounds).

## 13. Full 102-Round Offline A/B Replay (V0.4.2 across `diag_04..diag_30`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_29..30` / Overall) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 102 | 792 | 22 | 0 | 79 | 2241 | 2862 | — / 89.7% |
| **`v02` (V0.4.2 default)** | 102 | **0** | **0** | **0** | **23 (-70.9%)** | **34 (-98.5%)** | **2856** | **98.9%–100.0% / 90.5%** |

- **Targeted `diag_29..30` Failure-Window Replay Verification:**
  - Shifts slow `floor HALF_B` failure windows (`160347 F1/F2/F3`, `779096 F1/F3`, `981845 F2`, `182114 F1/F3`, `329642 F1`, `210700 F3`) **`+17 .. +72 ms` earlier**.
  - Upgrades `6/6` targeted `RF_BRAKE` losses (`592437 F3`, `182114 F2`, `210700 F2`, `662595 F2`, `343182 F2/F3`) to `55.0 ms` (`4–11` high jumps/round across 10 rounds).
  - Rescues `4/5` rapid `arc` deep-drop failures (`329642 F2` `-242ms`, `662595 F3` `-193ms`, `883357 F2` `-254ms`, `343182 F1` `-276ms`).

## 12. Full 92-Round Offline A/B Replay (V0.4.1 across `diag_04..diag_28`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_25..28` / Overall) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 92 | 670 | 22 | 0 | 73 | 1852 | 2481 | — / 89.7% | 2.03ms |
| **`v02` (V0.4.1 default)** | 92 | **0** | **0** | **0** | **19 (-74.0%)** | **30 (-98.4%)** | **2474** | **99.1%–100.0% / 92.4%** | **2.20ms** |

- **Targeted `diag_27..28` Failure-Window Replay Verification:**
  - Blocks all `3/3` multi-frame overhead `arc` mirror teleports (`033242 F1@135.431s`, `102903 F2@441.808s`, `740200 F1@134.611s`) via `v02_arc_teleport_hold` with zero post-hold re-fires.
  - Rescues `864870 F1@153.919s` (`ec = 58.8 ms`, `v01_late_rescue`).
  - Fires `55.0 ms` high jump **`22` times total (`2.20/round`, `0.55%` of clicks)** across all 10 V0.4 rounds, precisely covering the fast `floor HALF_B` + `red_fire` braking failures.

## 2. Offline A/B Replay Summary (`tools/replay_ab.py` across 4 `diagnostics.json` traces)
| Trace | Policy | Rec Taps | Pol Taps | Match (%) | Anomalies | `delta_p50` | `ctrl_cpu_p95` | Key Failure-Window Effect |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `diag_04_error` (201) | `baseline` | 208 | 208 | 100.0% | **2** | 0.0ms | 1.304ms | Fires early `floor_res` (`491.3ms`) @195.29s -> heart loss |
| `diag_04_error` (201) | `v01_fsm_only` | 208 | 206 | 99.0% | **0** | 0.0ms | 7.000ms | Blocks lethal early trigger @195.29s |
| `diag_04_error` (201) | `v01` (default) | 208 | 207 | 98.6% | **0** | 0.0ms | 1.654ms | Blocks @195.29s; rescues @182.88s & @204.52s (`ec=44.0ms`) |
| `diag_04_error` (201) | `v02` (exp) | 208 | 207 | 98.6% | **0** | 0.0ms | 2.191ms | Same rescues + Kalman tracking |
| `diag_05_kanade_288` | `baseline` | 295 | 285 | 96.6% | **6** | 0.0ms | 1.652ms | 6 early `floor_res` triggers (`447–743ms`) |
| `diag_05_kanade_288` | `v01` (default) | 295 | 287 | 95.9% | **0** | 0.0ms | 1.301ms | 0 anomalies; rescues `heart_loss@173.65s` (`ec=44.5ms`) |
| `diag_05_kanade_288` | `v02` (exp) | 295 | 287 | 95.9% | **0** | 0.0ms | 1.645ms | 0 anomalies; rescues `heart_loss@173.65s` |
| `diag_05_roboco_201` (101) | `baseline` | 105 | 105 | 100.0% | **0** | 0.0ms | 1.559ms | Missed jump @71.51s (marker dropout) & @131.66s |
| `diag_05_roboco_201` (101) | `v01` (default) | 105 | 106 | 98.1% | **0** | 0.0ms | 2.173ms | **Rescues** @71.16s (`ec=239.9ms`) & @131.44s (`ec=107.8ms`) |
| `diag_05_roboco_201` (101) | `v02` (exp) | 105 | 106 | 98.1% | **0** | 0.0ms | 2.230ms | **Rescues** @71.16s & @131.44s |
| `diag_06_pekora_139` | `baseline` | 299 | 300 | 100.0% | **2** | 0.0ms | 1.458ms | 2 early `floor_res` (`720.6ms`, `768.6ms`) |
| `diag_06_pekora_139` | `v01` (default) | 299 | 303 | 99.0% | **0** | 0.0ms | 1.107ms | 0 anomalies across 299-tap stress trace |
| `diag_06_pekora_139` | `v02` (exp) | 299 | 303 | 99.0% | **0** | 0.0ms | 3.088ms | 0 anomalies across 299-tap stress trace |

## 3. Multi-Round Offline A/B Replay (`baseline` vs `v01` V0.1.1 vs `v02`, 13 Valid Rounds across Baseline + Phase B)
Run via `tools/replay_ab.py --policies baseline v01 v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` (>330ms) | `early_arc_res` (>230ms) | `dt < 350ms` | `ground_wipes` | Min Match (%) | Key Failure-Window Shifts (V0.1.1 vs Live V0.1 / Baseline) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `baseline` | 13 | 71 | 3 | 0 | 12 | 94.3% | Stale reservations (`330–769ms`) + misses `@71.5s`, `@320.7s`, `@374.0s` |
| **`v01` (V0.1.1 default)** | 13 | **0** | **0** | **0** | **4** | **96.3%** | Shifts 5 slow `HALF_B` floor fails `18–36ms` earlier (`ec=284–310ms`), blocks all 6 stale/hopeless `<110ms` taps, **rescues** `diag_10#R2@320.75s` (`my=58.2` outlier rejected!) |
| `v02` (experimental) | 13 | **0** | **0** | **0** | **4** | **96.3%** | Same rescues + adaptive `hold_ms` (`14–25ms`) for live `RC-4` airtime reduction |

## 4. Full 21-Round Offline A/B Replay (V0.2.1 across `diag_04..diag_14`)
Run via `tools/replay_ab.py --policies baseline v01 v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | Min Match (%) | Key Failure-Window Rescues |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `baseline` | 21 | 120 | 3 | 0 | 20 | 283 | 94.3% | Misses `@342.2s`, `@524.9s`, `@297.1s` |
| `v01` (with `floor` gate) | 21 | **0** | **0** | **0** | **6** | **6 (-97.9%)** | **95.2%** | Rescues `diag_12` `@341.81s` & `@524.41s`, `diag_13#R2` `-202ms` |
| **`v02` (V0.2.1 default)** | 21 | **0** | **0** | **0** | **6** | **6 (-97.9%)** | **95.2%** | All `v01` rescues **plus** `v02_kalman_window_rescue` `@296.82s` (`diag_14#R1@297.08s`) & `@191.18s` (`diag_10#R1`) |

## 5. Full 31-Round Offline A/B Replay (V0.2.2 across `diag_04..diag_16`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | Min Match (%) | Key Failure-Window Gains |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `baseline` | 31 | 176 | 6 | 0 | 29 | 446 | 91.9% | Misses/early-triggers across slow `HALF_B`, deceleration, & teleports |
| **`v02` (V0.2.2 default)** | 31 | **0** | **0** | **0** | **9** | **11 (-97.5%)** | **92.4%** | Shifts `HALF_B` slow-floor fails `+34..+107ms` earlier (`diag_15/16`), holds back decelerating `arc` by `+34..+77ms`, blocks premature `v02_kalman_window_rescue` (`@142.3s`, `@262.6s`) & deceleration `floor_reservation_due` (`@174.1s`) |

## 6. Full 41-Round Offline A/B Replay (V0.2.3 across `diag_04..diag_18`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (%) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 41 | 257 | 12 | 0 | 36 | 631 | 915 | 91.9% | 2.04ms |
| **`v02` (V0.2.3 default)** | 41 | **0** | **0** | **0** | **10 (-72.2%)** | **8 (-98.7%)** | **178 (-80.5%)** | **88.0%** | **2.30ms** |

## 7. Full 52-Round Offline A/B Replay (V0.2.4 across `diag_04..diag_20`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (%) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 52 | 334 | 17 | 0 | 44 | 833 | 1166 | 91.8% | 1.95ms |
| **`v02` (V0.2.4 default)** | 52 | **0** | **0** | **0** | **13 (-70.5%)** | **12 (-98.6%)** | 1166 | **92.4%** | **2.08ms** |

- Restores clean on-time `arc` jumps (`-204..-358 ms`) across all 13 `diag_19/20` `ARC_GATE_REGRESSION` windows plus `823436@248.46s`, while keeping `diag_19/20` match at **`96.68%–100.0%`**.

## 8. Full 62-Round Offline A/B Replay (V0.3 across `diag_04..diag_22`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_21/22` / Overall) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 62 | 405 | 19 | 0 | 54 | 1062 | 1529 | — / 91.8% | 2.01ms |
| **`v02` (V0.3 default)** | 62 | **0** | **0** | **0** | **16 (-70.4%)** | **18 (-98.3%)** | **1469** | **96.0%–98.8% / 88.6%** | **2.23ms** |

- Note on `88.6%` overall min match (`diag_05_roboco_201` legacy `baseline` recording): 100% caused by benign `82–89 ms` earlier `v01_floor_half_b_lead` / `adaptive_freq` timing shifts crossing `±80 ms` against `baseline` plus opening takeover (`17.54s`), while modern `diag_21/22` traces matched at **`96.0%–98.8%`**.
- **Verified `diag_21/22` Failure-Window Rescues (without live `turner_vfx` telemetry in archived JSONs):**
  - Mode-flip & occlusion rescues where live V0.2.4 missed (`rec=[]`): `301534 F1` (`132.416s`, `v02_kalman_mode_flip_rescue`), `990066 F1` (`156.490s`, `repair_window_supported`), `976255 F1` (`207.963s`, `v02_kalman_occlusion_carry`), `899428 F3` (`270.731s`, `v02_kalman_mode_flip_rescue`), `650029 F3` (`260.750s`, `v02_kalman_mode_flip_rescue`), `305282 F3` (`263.335s`, `v02_kalman_mode_flip_rescue`).
  - Earlier floor acceleration shifts: `305282 F1` (`-85 ms`), `156784 F1` (`-34 ms`, `v02_kalman_half_b_accel`), `121558 F1` (`-35 ms`), `988289 F1` (`-68 ms`).
  - Live-only VFX response verified on real failure frames (`023254.jpg` `red_fire=True`, `015911.jpg` `blue_wind=True`, `006291.jpg` bowl `red_fire=False`) and 122 late-round screenshots (`0` false `red_fire` hits across 8 genuine ring sightings, `~0.50 ms/frame` CPU).

## 9. Full 72-Round Offline A/B Replay (V0.3.1 across `diag_04..diag_24`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (%) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 72 | 458 | 19 | 0 | 64 | 1221 | 1756 | 89.7% | 1.93ms |
| **`v02` (V0.3.1 default)** | 72 | **0** | **0** | **0** | **16 (-75.0%)** | **21 (-98.3%)** | **1753** | **92.4%** | **2.06ms** |

- **Key Failure-Window Verification:**
  - Blocks V0.3 premature stall rescue in `diag_23` `515102 F2@346.602s` (`rec=[345.944, 'v02_kalman_mode_flip_rescue'] -> pol=[]`).
  - Restores `min_match = 92.4%` (`diag_21..24` match `95.3%–99.7%`) and preserves **all 7/7** missed `diag_21/22` rescues: `301534 F1` (`132.416s`), `990066 F1` (`156.490s`), `976255 F1` (`207.963s`), `899428 F3` (`270.731s`), `988289 F3` (`376.728s`), `650029 F3` (`260.750s`), `305282 F3` (`263.335s`).

## 10. Full 82-Round Offline A/B Replay (V0.3.2 across `diag_04..diag_26`)
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_25/26` / Overall) | `max_cpu95` (parallel load) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 82 | 568 | 22 | 0 | 69 | 1522 | 2136 | — / 89.7% | 2.73ms |
| **`v02` (V0.3.2 default)** | 82 | **0** | **0** | **0** | **18 (-73.9%)** | **24 (-98.4%)** | **2129** | **99.5%–100.0% / 92.4%** | **2.99ms** (`+0.026ms` P50 isolated) |

- **Key Failure-Window Verification (`diag_25/26`):**
  - Rescues `diag_25/112392 F3@489.330s` (same-mode `arc_alternate` `-0.175` backward glitch rejected, shifting jump `-117 ms` earlier to `489.074s` via `v02_kalman_occlusion_carry`).
  - Rescues `diag_26/698574@212.496s` (`HALF_A` `80 ms` floor rescue at `212.224s`, `ec=104.9 ms`).
  - Isolated single-worker CPU check (`076578`, `24,398` frames): `baseline p50=1.607 ms` vs `v02 p50=1.633 ms` (`+0.026 ms`), `p95=3.477 vs 3.538 ms` (parallel `max_cpu95` reflects 8-worker host load across 2.47 GB).

## 11. V0.4 Perception Upgrade (`models/rope.*` Fine-Tuning & Rollback Ledger)
- **Original Baseline Model SHA256 (Pre-V0.4, recoverable via git `799fea8`):**
  - `rope.pt`: `f074f3d3fecd1c2bdb1319e4186536acfde927fde9c67a62098b5279eb8206e1`
  - `rope.onnx`: `c8328f3a16153d5c98540f2df7cd635a3b4dabbce8d2b2b9133cf14f26d732ec`
  - `rope.fp16.onnx`: `78128321ee845d47bb35d6e405df488b91c140445911330ceda7984e425cdcd2`
  - `rope.directml.onnx`: `e9391428c15bd68f8e69704e0f525a73e84e3b2533bc26f16e226e0273ea2411`
- **Promoted V0.4 Model SHA256 (`directml-graph.json`: `204` initializers unchanged, `retrained=true`):**
  - `rope.onnx`: `6969ab20947c073d0f0a75ce6477b75ad16f954f23b8f1954d2af5bc6cda6275`
  - `rope.directml.onnx`: `447e409dcb27ec70297a6c52804cb560c282a1597ea5048bc2c1bbdddb104869`
- **4-Gate Held-Out Evaluation (`diag_25..26`, 10 unseen sessions / 990 JPGs):**
  - **Gate 1 (Hard-Occlusion, `n=17` temporal-interpolated + `990` JPG scan):** `miss_or_shrunk` **`12 -> 4 (-66.7%)`**, detected `11 -> 16`, full-width OK `5 -> 13`, `mean_iou` **`0.3396 -> 0.6595`**, `mean_width_ratio` **`0.4549 -> 0.8760`**, `mean_conf` `0.3151 -> 0.6381`; across all `990` JPGs, `rope` detections rose `849 -> 956` (`v04_only=116`, `base_only=9`) & `marker` `984 -> 988` with visual zero-hallucination audit (`qa_new_detections_990.jpg`).
  - **Gate 2 (Clean Anchors, `n=260`):** `rope_det_pct = 99.62%`, `marker_det_pct = 100.0%`, `mean_cy_diff_px = 1.4113 px`, `mean_iou_vs_base = 0.9487`.
  - **Gate 3 (Dual-Backend & TRT FP16 Latency):** `DirectMLRopeDetector` vs FP32 ONNX top-detection `max_diff = 1.53e-5`; TensorRT 10.13 FP16 `total_ms` **`P50 = 4.012 ms / P95 = 5.204 ms / P99 = 8.062 ms`** (`inference_ms P50 = 3.176 ms`).
  - **Gate 4 (`diag_26` Roboco Failure Sequences):** `402850` (`75f`) `rope_misses: 9 -> 1 (-88.9%)`, `076578` (`76f`) `8 -> 2 (-75.0%)`, `635292` (`74f`) `15 -> 3 (-80.0%)` (combined `32 -> 6`, **`-81.3%`**).

## 12. Full 134-Round Offline A/B Replay (V0.4.5 across `diag_04..diag_36`) & V0.4.4 Live Validation
Run via `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_35/36` / Overall) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 134 | 1335 | 27 | 0 | 101 | 3867 | 4388 | — / 88.2% | 2.04ms |
| **`v02` (V0.4.5 default)** | 134 | **0** | **0** | **0** | **33 (-67.3%)** | **63 (-98.4%)** | **4379** | **99.6%–100.0% / 87.6%** | **2.19ms** |

- **V0.4.4 Live Outcome (`diag_35..36`, 10 rounds):**
  - Kanade (`diag_35`, `n=6`): `827, 973, 757, 999, 558, 999` (`mean=852.17, med=900.0, std=175.47, 100%>=558, 83.3%>=750, 33.3% 999`).
  - Roboco (`diag_36`, `n=4`): `934, 624, 620, 674` (`mean=713.00, med=649.0, std=149.37, 100%>=620`, new PB `934`).
  - Live mechanic survival across all 10 rounds: `h100 = 120/120 (100.0%)`, `h115 = 15/15 (100.0%)`, `v02_arc_teleport_hold = 33/33 (100.0%)`.
- **V0.4.5 32-Round Ablation (`diag_31..36`) & Failure-Window Verification:**
  - `Fix 1` (`v02_arc_whip_rescue` `pvb` w/ `prev_last_y_60ms >= 0.18` + `kt <= 405`): `5` events (`418469`, `415137 F2`, `222225 F1`, `738456 F1`, `503339 F2`), `0` false positives; all 4 V0.4.4 targets rescued in both 12s-warmed and full-round replay.
  - `Fix 2` (`v02_kalman_half_a_accel`): `22` events across 32 rounds (`2` fail rescues `162253 F2`, `702506 F3`, `18` `<=40 ms` pre-click, `min dt = 51.6 ms`, `0` early lands); both targets rescued cleanly in both 12s-warmed and full-round replay.
  - `Fix 3` (`floor` braking `100.0 ms`): Branch 3a (`n=14, min OK next_dt=673 ms`), Branch 3b (`n=5, min OK next_dt=764 ms`, coherent `rs==0 & kf>=0.70`), Branch 3c (`n=15, min OK next_dt=1015 ms`). Upgrades `463270 F2`, `222225 F2`, `702506 F1`, `151281 F1` to `100.0 ms` in full replay (`415137 F1/F3` shift 1 frame earlier in live timing vs offline `model_ms` clock).

## 13. V0.5 Lossless Rectangular `384×640` Model + `v05_arc_bw_brake_hold` (144-Round A/B Across `diag_04..diag_38`)
- **Phase C.6 V0.4.5 Live Outcome (`diag_37..38`, `10` valid rounds + `1` excluded menu-stop `125879(error)`):**
  - **Kanade (`diag_37`, `n=6`):** `634, 999, 366, 999 (endH=2), 303, 982` (`min=303, med=808.0, mean=713.83, max=999, std=325.79`, `50% >= 982`, `33.3% 999`; `fps=53.8–54.2`, `mod95=11.0 ms`, `e2e95=18.0 ms`, `maxdt=180.7 ms`).
  - **Roboco (`diag_38`, `n=4`):** `412, 999, 281, 947` (**first Roboco `999`**; `min=281, med=679.5, mean=659.75, max=999, std=366.26`, `50% >= 947`, `25% 999`; `fps=50.2–53.1`, `mod95=12.9 ms`, `e2e95=20.5 ms`, `maxdt=212.8 ms`).
  - **Combined (`n=10`):** `min=281, med=790.5, mean=692.20, max=999, std=323.21`; live mechanics `v02_kalman_half_a_accel = 10/10`, `h100 = 118/118`, `h115 = 15/15`, `v02_arc_whip_rescue = 14/15`, `v02_kalman_mode_flip_rescue = 15/16`.
- **`CandB_384_rect` (`384×640`, `3.2` vs `5.3 GFLOPs` [-39.6%]) Training & Promoted SHA256:**
  - 10-epoch `rect=True` fine-tune from V0.4 `rope.pt` (`training-work/v05_rect/run_rect`, `val mAP50=0.995, mAP50-95=0.954, visible_rope mAP50-95=0.963`), exported with explicit `end2end=True` (`[1,3,384,640] -> [1,300,6]`, `204` initializers, `/model.23/Mod` rewritten with `integer_input_bound=[0, 10079]`).
  - `rope.pt` (`5,424,709 B`): `9e07d243469a5fa5b156ce3cb4ada9f4684e15fc1c87c6230c39045074bc8c57`
  - `rope.onnx` (`9,749,804 B`): `3746cfbc545c979837d914278136f965cfe01a8dbf74e30603a14df649121889`
  - `rope.fp16.onnx` (`4,950,258 B`): `14d62616a72027166d58e0f1971929e2aae493ee160211ddc82b1d8bdd246b44`
  - `rope.directml.onnx` (`9,750,465 B`): `5c091addf20319fac07f9b605681164519959b36a5a734d3cc5960d1e0280acd`
- **4-Gate Held-Out Comparison (`CandB_384_rect` vs V0.4 `640×640` vs direct `CandA_384`, `diag_25..26`):**
  - **Gate 1a (`HARD_17`):** V0.4 `640` (`16/17, miss_or_shrunk=4, IoU=0.6595, wr=0.8760, conf=0.6381`) vs CandA (`15/17, miss=5, IoU=0.6638`) vs **`CandB_384_rect` (`17/17, miss_or_shrunk=1, IoU=0.7725, wr=0.9369, conf=0.7549`)**.
  - **Gate 1b (`990` JPGs):** V0.4 (`rope=956, marker=988, DML P50/P95=12.07/12.71 ms`) vs **`CandB_384_rect` (`rope=976, marker=989, DML P50/P95=7.52/7.99 ms [-37.7%]`)**.
  - **Gate 2 (`CLEAN_260`):** V0.4 (`259/260=99.62%, marker=260/260`) vs **`CandB_384_rect` (`260/260=100.00%, marker=260/260=100.00%, IoU_vs_V04=0.9552, cy_diff=1.355 px`)**.
  - **Gate 3 (DML Parity & TRT FP16 Speed):** DirectML top-2 abs diff `1.5259e-5`; TRT 10.13 FP16 `V0.4_640` (`inf P50=3.664 ms, total P50/P95/P99=4.694/9.680/23.338 ms`) vs **`CandB_384_rect` (`inf P50=3.149 ms [-14.1%], total P50/P95/P99=4.000/9.264/21.103 ms [-14.8%]`)**.
  - **Gate 4 (`diag_26` Roboco Failure Windows):** V0.4 (`402850: 1/75, 076578: 2/76, 635292: 3/74`, total `6`) vs **`CandB_384_rect` (`402850: 0/75, 076578: 0/76, 635292: 1/74`, total `1 [-83.3%]`)**.
- **`v05_arc_bw_brake_hold` (`diag_31..38`, 43-Round Threshold Calibration & 144-Round Offline A/B):**
  - Calibration across `8,254` OK vs `11` early-land fails (`blue_age_ms >= 450, blue_score <= 0.32, y_top <= 0.15, ec > 95 ms, 1.20 <= freq < 1.65` + `hold_ms >= 25.0`): rescues `8/10` fails (`126.5–147.3 ms` crossing margin), `0` late jumps (`min OK margin = 69.0 ms, p05 = 86.7 ms` over 248 held OK jumps; tightening `y_top` past `0.15` (`0.17–0.20`) degraded OK `min_margin` to `48.8 ms`). In 12s-warmed targeted replay, `8/8` `diag_37..38` `arc blue_wind -> brake` fails triggered `v05_arc_bw_brake_hold` (`warmup_dt<350=0`).
  - Full `tools/replay_ab.py --policies baseline v02 --workers 8`:

| Policy | Valid Rounds | `early_floor_res` | `early_arc_res` | `dt < 350ms` | `wipes` | `floor_tp` (`\|dph\|>0.18`) | `arc_tp` (`\|ddist\|>0.14`) | Min Match (`diag_37/38` / Overall) | `max_cpu95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` | 144 | 1523 | 28 | 0 | 108 | 4397 | 4962 | — / 88.2% | 2.13ms |
| **`v02` (V0.5 default)** | 144 | **0** | **0** | **0** | **40 (-63.0%)** | **69 (-98.4%)** | **4944** | **99.46%–100.0% / 87.6%** | **2.27ms** |

  - `diag_37..38` summary: `wipes: 7 -> 6`, `floor_tp: 530 -> 6 (-98.9%)`; full-round replay held `6/8` `arc bw` early fails (`291109 F1/F3`, `253306 F3`, `495048 F1/F2`, `440190 F1`) and delayed `361627 F1` / `291109 F2` by `+34–35 ms`. Verification suite: `pytest -q -m "not gui"` (`326 passed, 2 skipped, 32 deselected in 14.37s`), `--check-jump-model-only --backend directml` (`passed: true, onnx-directml, torch_imported: false`), and `--backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`).

## 14. V0.5.1 CUDA Graph Single-Submission + Auto E2E Latency Compensation
- **Phase C.7 Initial `diag_39` Diagnostic Findings (2 Kanade rounds, eager `384×640` TRT):**
  - Round 1 (`20261210-094257-200329`): **`999 (end_h=2)`**, `43,338` obs, `fps=52.75`, `rdet=99.36%`, `mdet=99.99%`, `inf50/95=6.48/10.85 ms`, `mod50/95=7.95/12.66 ms`, `ctrl50=3.37 ms`, `e2e50/95=13.57/19.98 ms`, `>50 ms = 4`.
  - Round 2 (`20261210-100328-596851`): **`286` (`end_h=1`)**, `13,938` obs, `fps=53.90`, `rdet=99.57%`, `mdet=99.95%`, `inf50/95=6.27/9.49 ms`, `mod50/95=7.70/11.28 ms`, `ctrl50=3.16 ms`, `e2e50/95=13.07/18.77 ms`, `>50 ms = 1`.
  - **`v05_arc_bw_brake_hold`:** `21/21 (100%)` survival (`16 + 5` triggers, `0` failures within `1.5 s`). Live WDDM contention between Unity DirectX and eager TensorRT CUDA submissions motivated CUDA Graph single-launch packaging.
- **Real RTX 4050 `RopeDetector` CUDA Graph A/B (`384×640` cached engine, 200 iters, 2 distinct frames):**
  - `Eager (use_cuda_graph=False, active=False)`: `inf P50/P95/P99 = 3.508 / 5.800 / 6.514 ms`, `total P50/P95/P99 = 4.463 / 6.786 / 7.669 ms`
  - `Graph (use_cuda_graph=True, active=True)`: **`inf P50/P95/P99 = 1.378 / 2.221 / 2.493 ms` (`-60.7%` P50, `-61.7%` P95/P99)**, **`total P50/P95/P99 = 2.398 / 3.315 / 3.677 ms` (`-46.3%` P50, `-51.1%` P95)**, **`max_diff = 0.0`**.
- **Auto E2E Latency Compensation Verification (`AutoLatencyCompensator`):**
  - Compensates `(med_ctrl - 2.8) + 0.5 * (med_dt - 18.0) + capture_bias_ms` (`dxgi=0.0`, `mss/screen/printwindow=+6.0 ms`; `±1.5 ms` deadband, `[-8.0, +20.0] ms` clamp, `alpha=0.15`), avoiding double-counting `model_ms` already handled by `now_ns - stamp`.
  - Unit tests (`tests/test_cuda_driver.py` + `tests/test_auto_latency.py`): **`336 passed, 2 skipped, 32 deselected in 18.65s`**; `--check-jump-model-only --backend gpu` and `--backend directml` both **`passed: true, torch_imported: false`**.
- **Phase C.7 Official 10-Round Live Verification (`diag_39` Kanade + `diag_40` Roboco, V0.5.1 CUDA Graph):**
  - Kanade (`n=6`): `712, 276, 999, 999 (endH=2), 999, 737` (`mean=787.00, med=868.0, std=284.28, 50% 999`); Roboco (`n=4`): `621, 999 (endH=2), 664, 999 (endH=2)` (`mean=820.75, med=831.5, std=206.57, 100%>=621, 50% 999`).
  - Combined 10 rounds: **`mean=800.50, med=868.0, std=243.77, 90%>=621, 50% 999`**, `fps=55.19–55.58`, `inf P50=4.20–4.41 ms`, `mod P50=5.43–5.66 ms`, `e2e P50=11.41–11.85 ms`, `dt>33=17`, `0/22` GPU stall fails, `v05_arc_bw_brake_hold=81/81 (100%)`, `auto_off P50=0.000 ms`.

## 15. V0.6 Cross-Machine Universalization & UI Redesign
- Added `preflight.py`, `backend` selector (`auto` / `gpu` / `directml`), `auto_latency` toggle, live `telemetry_label`, reassuring first-run TRT build message, 6-language localization in `app_locale.py`, Fluent status styles in `fluent_theme.py`, and portable `--videos-dir` CLI in `tools/replay_ab.py`.
- Full test verification (inside `components/jump_rope`): non-GUI **`339 passed, 2 skipped, 35 deselected in 16.47s`** + GUI **`35 passed, 341 deselected in 45.14s`** (all DPIs `96/120/144/192` x 6 languages verified) = **`374 passed, 2 skipped`** total; `--check-jump-model-only` (`--backend gpu` & `--backend directml`) both `passed: true, torch_imported: false`.
