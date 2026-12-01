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
| **V0.2.1 (`floor` anti-teleport + Kalman rescue, default)** | `tensorrt-fp16` | Kanade / Roboco | *Pending Phase B.3* | — | — | — | — | — | — | — | Offline 21-round A/B (`v02`) | `early_floor: 120->0`, `early_arc: 3->0`, `wipes: 20->6`, `floor_tp: 283->6 (-97.9%)`, `min_match=95.2%` |
