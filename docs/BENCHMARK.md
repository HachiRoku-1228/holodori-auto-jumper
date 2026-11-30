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
| **V0.1 (`OptimizedJumpPolicy`)** | `tensorrt-fp16` | Kanade / Roboco | *Pending Phase B* | — | — | — | — | — | — | — | Offline `ctrl_cpu_p95`: 1.11–2.17ms | Offline: 0 anomalies (down from 10 in Baseline) |
