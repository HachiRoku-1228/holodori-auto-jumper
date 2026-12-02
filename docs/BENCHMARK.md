# BENCHMARK.md — Standardized Evaluation Ledger

## Acceptance Targets
- **V0.1:** 5–10 live rounds avg `>= 300`, 0 anomalous extra inputs.
- **V0.2:** 5–10 live rounds avg `>= 500`.
- **V0.3:** 5–10 live rounds avg `>= 750` (Kanade & Roboco).
- **V0.4:** 10 live rounds avg `>= 900`.
- **V1.0:** **20 live rounds**, **999-cap hit rate >= 90%**.

## Live Benchmark Table
| Version | Backend | Character | Rounds (n) | Min / Median / Mean / Max | Std Dev | >=300 | >=500 | >=750 | >=900 | 999 Cap | E2E Latency P50/P95/Max (ms) | Notes |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Baseline (v1.3.3)** | `tensorrt-fp16` | Roboco-san | 2 | 101 / 151.0 / 151.0 / 201 | 70.7 | 0% | 0% | 0% | 0% | 0% | 12.6–13.3 / 18.6–19.0 / 50.6 | `diag_05_roboco_201` (101) + `diag_04_error` (201) |
| **Baseline (v1.3.3)** | `tensorrt-fp16` | Otonose Kanade | 1 (+1 video) | 269 / 278.5 / 278.5 / 288 | 13.4 | 0% | 0% | 0% | 0% | 0% | 12.65 / 19.68 / 28.28 | `diag_05_kanade_288` (288); video ref 269 |
| **Baseline (v1.3.3)** | `tensorrt-fp16` | Usada Pekora | 2 (video) | 139 / 145.5 / 145.5 / 152 | 9.2 | 0% | 0% | 0% | 0% | 0% | — | `06_auto_pekora139_two round.mp4` |
| **V0.1 (`OptimizedJumpPolicy`)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | 145 / 238.5 / 260.2 / **409** | 99.9 | 33.3% (2/6) | 0% | 0% | 0% | 0% | 12.3 / 18.1 / 156.5 (P99=21.1) | Phase B live (`409,345,263,214,185,145`); Best on device `428`; excludes popup `diag_07` S2=65 |
| **V0.1 (`OptimizedJumpPolicy`)** | `tensorrt-fp16` | Roboco-san | 4 (live) | 166 / 187.5 / ~224.3 / ~356 | 91.5 | 25.0% (1/4) | 0% | 0% | 0% | 0% | 12.5 / 18.3 / 239.2 (P99=21.2) | Phase B live (`taps=211,362,175,173`; R1/R2 HUD ~206/~356, R3=166, R4=169) |
| **V0.1.1 (`fsm_policy.py` surgical fixes)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | 151 / 212.5 / 243.2 / **428** (taps) | 96.4 | 16.7% (1/6) | 0% | 0% | 0% | 0% | 12.8 / 16.8 / 91.0 (P99=19.1) | `diag_11` (`428,205,250,151,209(204),216`); R6 HUD misread=2 |
| **V0.1.1 (`fsm_policy.py` surgical fixes)** | `tensorrt-fp16` | Roboco-san | 4 (live) | 187 / 223.0 / 311.0 / **615** | 202.9 | 25.0% (1/4) | 25.0% (1/4) | 0% | 0% | 0% | 12.5 / 17.0 / 128.0 (P99=19.9) | `diag_12` **615** (taps=619) + `diag_13` (`224,187,222`); new project record! |
| **V0.2 (`V02KalmanPolicy` adaptive hold)** | `tensorrt-fp16` | Otonose Kanade | 4 (live) | 213 / 323.0 / 330.0 / **465** | 103.5 | **75.0% (3/4)** | 0% | 0% | 0% | 0% | 12.5 / 16.7 / 34.0 (P99=19.2) | `diag_14` (`320,470,213,326` HUD; taps=`320,470,217,334`), `0` wipes, `0` early_res |
| **V0.2.1 (`floor` anti-teleport + Kalman rescue, default)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | 154 / 307.0 / 336.2 / **610** | 162.8 | **50.0% (3/6)** | **16.7% (1/6)** | 0% | 0% | 0% | 12.5 / 16.8 / 19.3 (P99) | `diag_15` (`154,610,409,350,230,264`); **new Kanade PB 610** |
| **V0.2.1 (`floor` anti-teleport + Kalman rescue, default)** | `tensorrt-fp16` | Roboco-san | 4 (live) | 183 / 279.0 / 276.8 / 366 | 75.1 | 25.0% (1/4) | 0% | 0% | 0% | 0% | 12.6 / 17.2 / 19.7 (P99) | `diag_16` (`270,288,366,183`); `0` `early_res` on 9/10 rounds |
| **V0.2.2 (`HALF_B` calibration + `arc` braking hold + `ktte` guard)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | **281 / 367.0 / 396.5 / 551** | 119.0 | **66.7% (4/6)** | **33.3% (2/6)** | 0% | 0% | 0% | 12.4 / 16.7 / 19.0 (P99) | `diag_17` (`551,292,419,315,281,521` HUD; taps=`556,298,421,320,288,528`); `0` sub-280! |
| **V0.2.2 (`HALF_B` calibration + `arc` braking hold + `ktte` guard)** | `tensorrt-fp16` | Roboco-san | 4 (live) | **225 / 301.0 / 285.2 / 314** | 40.6 | **75.0% (3/4)** | 0% | 0% | 0% | 0% | 12.4 / 17.0 / 19.3 (P99) | `diag_18` (`314,300,225,302` HUD; taps=`319,303,229,309`); `0` sub-200! |
| **V0.2.3 (`7a8ded0`, `arc_phase_gate` REVERTED)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | 221 / 300.0 / 315.7 / 457 | 90.4 | 50.0% (3/6) | 0% | 0% | 0% | 0% | 12.48 / 17.17 / 19.63 (P99) | `diag_19` (`373,457,262,221,338,243` HUD); `arc_phase_gate_cycles` regression caused `13/33` `arc->floor` traps |
| **V0.2.3 (`7a8ded0`, `arc_phase_gate` REVERTED)** | `tensorrt-fp16` | Roboco-san | 5 (live) | 144 / 209.0 / 226.8 / 312 | 63.4 | 20.0% (1/5) | 0% | 0% | 0% | 0% | 12.58 / 17.21 / 19.79 (P99) | `diag_20` (`144,207,312,209,262` HUD); `floor` improvements held (`ftp=0`), regressed only by `arc_phase_gate` |
| **V0.2.4 (`7f07272`, revert `arc_phase_gate` + unified braking, default)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | **277 / 342.5 / 357.5 / 482** | 78.9 | **66.7% (4/6)** | 0% | 0% | 0% | 0% | 12.40 / — / — | `diag_21` (`345,482,283,340,277,418` HUD); eliminated `arc->floor` traps (`0` sub-277!) |
| **V0.2.4 (`7f07272`, revert `arc_phase_gate` + unified braking, default)** | `tensorrt-fp16` | Roboco-san | 4 (live) | **266 / 309.5 / 342.8 / 486** | 102.5 | 50.0% (2/4) | 0% | 0% | 0% | 0% | 12.46 / — / — | `diag_22` (`271,266,348,486` HUD); **new Roboco mean PB (`+57.6`)** |
| **V0.3 (`ba004df`, VFX high-jump + `adaptive_freq` REVERTED)** | `tensorrt-fp16` | Otonose Kanade | 6 (live) | 154 / 226.0 / 235.0 / 374 | 84.1 | 16.7% (1/6) | 0% | 0% | 0% | 0% | 13.22 / — / — | `diag_23` (`156,274,374,263,189,154` HUD); `red_fire` persistent Slow-Mode `55ms` + `adaptive_freq` ratchet regressed |
| **V0.3 (`ba004df`, VFX high-jump + `adaptive_freq` REVERTED)** | `tensorrt-fp16` | Roboco-san | 4 (live) | 217 / 255.5 / 272.3 / 361 | 68.1 | 25.0% (1/4) | 0% | 0% | 0% | 0% | 13.35 / — / — | `diag_24` (`290,217,361,221` HUD); `adaptive_guard` `0` locks, `mode_flip` `7/8` OK, regressed by `55ms` hold & freq ratchet |
| **V0.3.1 (revert VFX hold/`adaptive_freq` + tightened `mode_flip`, default)** | `tensorrt-fp16` | Kanade / Roboco | *Pending Phase B.8* | — | — | — | — | — | — | — | Offline 72-round A/B (`v02`) | `early_floor=0`, `early_arc=0`, `wipes: 64->16 (-75.0%)`, `floor_tp: 1221->21 (-98.3%)`, `min_match=92.4%`, `max_cpu95=2.06ms` |
