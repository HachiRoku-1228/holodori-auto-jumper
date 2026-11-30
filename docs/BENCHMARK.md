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
| **V0.1.1 (`fsm_policy.py` surgical fixes)** | `tensorrt-fp16` | Kanade / Roboco | *Pending Phase B.2* | — | — | — | — | — | — | — | Offline 13-round A/B (`v01`) | `early_floor: 71 -> 0`, `early_arc: 3 -> 0`, `ground_wipes: 12 -> 4`, `min_match: 96.3%` |
