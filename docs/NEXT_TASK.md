# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.2: Live Validation of V0.1.1 + Optional V0.2 A/B)
1. User runs **5 live rounds** in *hololive Dreams* with **Otonose Kanade** and **3 live rounds** with **Roboco-san** on **V0.1.1 (default `v01`)** using `tensorrt-fp16` and **Developer Mode ON** (`diagnostics.json` folders only; no MP4 recording needed).
2. *(Optional follow-up after V0.1.1)* Run **3–5 rounds** with Kanade using `$env:JUMPROPE_POLICY='v02'` to evaluate speed-adaptive `hold_ms` (`14–25 ms`) + Kalman phase bridge against `RC-4` (`1.4–1.67 Hz` high-speed arc cycle bottlenecks).
3. Collect new `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions\<timestamp>\` folders into `D:\Holodori_JumpingRope\Holodori-videos\` and run recursive forensics to verify:
   - Elimination of `RC-1` (`HALF_B` slow-floor hits), `RC-2` (`floor_reservation_due`/`arc_reservation_due` stale misfires), and `RC-3` (`my` outlier `locating_ground` resets).
   - Variance compression and live mean `>= 300` (V0.1 acceptance) / `>= 500` with `v02` (V0.2 acceptance).
