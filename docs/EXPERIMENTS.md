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
| **H3.4 (V0.2.4)** | H3.3 minus `arc_phase_gate_cycles` & `0.88` tier + 1-frame `v02_arc_teleport_hold` + unified `v02_arc_braking_hold` (`0.82`) | `controller/phase.py`, `controller/fsm_policy.py`, `controller/kalman_phase.py` | Removes `13/33` `arc->floor` regression cleanly without overfitting, preserves `floor` stability, & adds zero-belief-corruption 1-frame `arc` continuity guard. | **ACCEPTED — New Default** (52-round A/B: `early_floor=0`, `early_arc=0`, `floor_tp: 833->12 (-98.6%)`, `min_match=92.4%`, `14/14` `diag_19/20` `arc->floor` traps restored!) |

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
