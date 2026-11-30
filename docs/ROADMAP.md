# ROADMAP.md — Milestones Toward 999-Jump Cap

| Version | Target Score | Core Scope | Acceptance Gate | Status |
| :--- | :---: | :--- | :--- | :--- |
| **V0.0** | Unblock Launch | Fix `DXGI_ERROR_UNSUPPORTED (-2005270524)` via multi-adapter `(device_idx, output_idx)` probe + `MssCapture` fallback | 0 capture init errors on any dual-GPU display config | **Implemented & Unit-Tested** |
| **Baseline** | 201–288 | Catalog `tensorrt-fp16` live metrics & classify all 9 failure events | Forensic tables & video physics complete | **Complete** |
| **V0.1** | **>= 300** | Ring-buffer diagnostics, strict anti-duplicate FSM (`OptimizedJumpPolicy`), stale `floor_reservation_due` guard, `<=80ms` marker carry, `<=180ms` rope occlusion carry, late-window rescue | Offline `0` anomalies + 5–10 live rounds avg `>= 300` | **Offline Verified — Ready for Phase B** |
| **V0.2** | **>= 500** | Alpha-Beta / Kalman phase tracker (`kalman_phase.py`) + speed-adaptive `hold_ms` (`14–25ms`) | 5–10 live rounds avg `>= 500`, shorter high-speed landing cycle | **Experimental Module Built & Unit-Tested** |
| **V0.3** | **>= 750** | Dynamic end-to-end latency compensation + GOD-tier occlusion/model tuning | 5–10 live rounds avg `>= 750` (Kanade & Roboco) | Planned |
| **V0.4** | **>= 900** | 10+ min GC/GPU jitter suppression (`P95/P99` stabilization), thermal/frame-pacing tuning | 10 live rounds avg `>= 900`, no long stalls | Planned |
| **V1.0** | **999 (Cap)** | Full integration + portable `build_release.py` verification | **20 live rounds**, **>= 90% 999-cap rate** | Planned |
