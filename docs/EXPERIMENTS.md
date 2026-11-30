# EXPERIMENTS.md — Single-Variable Hypotheses & Offline A/B Results

## 1. Hypotheses Tested
| ID | Variable Changed | Code Target | Hypothesis | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **H0 (V0.0)** | Multi-adapter DXGI probe + `MssCapture` fallback | `vision.py`, `window_control.py`, `jump_rope_bot.py` | Probing `(device_idx, output_idx)` + seamless `mss` fallback eliminates `COMError(-2005270524)` crash. | **ACCEPTED** (20/20 capture tests pass) |
| **H1 (V0.1-FSM)** | Explicit FSM + `self.armed` & live-contradiction guard on reservations | `controller/fsm_policy.py` (`enable_dropout_carry=False, enable_late_rescue=False`) | Eliminates stale `floor_reservation_due` (`410–768ms` early) and unarmed duplicate triggers without altering valid jump timing. | **ACCEPTED** (`0` anomalies across all 4 traces, `d_p50=0.0ms`) |
| **H2 (V0.1-Full)** | H1 + `<=80ms` marker carry + `<=180ms` rope occlusion carry + late-window rescue (`>=35ms`) | `controller/fsm_policy.py` (`OptimizedJumpPolicy`, default) | Recovers marker-flicker wipeouts (`roboco@71.5s`), mode-switch ambiguity (`kanade@173.7s`), and late-window refusals (`diag_04@205.2s`). | **ACCEPTED — Default** (6/9 failures rescued/fixed, `0` anomalies) |
| **H3 (V0.2-Exp)** | H2 + `AlphaBetaPhaseTracker` (up to `220ms` bridge) + speed-adaptive `hold_ms` (`14–25ms`) | `controller/kalman_phase.py`, `input_pulse.py`, `controller/decision.py` | Smooths frequency tracking across GOD-tier occlusion and trims high-speed airtime. | **OFFLINE PASS (Experimental)** (`JUMPROPE_POLICY=v02`) |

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
