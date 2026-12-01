# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.4: Live Validation of V0.2.2 Default)
1. User runs **6 live rounds** (2-round batches) with **Otonose Kanade** and **4 live rounds** (2-round batches) with **Roboco-san** on **V0.2.2 (default — no env var needed)** using `tensorrt-fp16` and **Developer Mode ON**.
2. Once new `diagnostics.json` folders are placed in `D:\Holodori_JumpingRope\Holodori-videos\`, verify:
   - Reduction of `100–250` mid-game dropouts (`HALF_B` `floor:TOO_LATE`, `arc`/`floor` deceleration early-lands) and higher `>=300` / `>=500` consistency.
   - Mean score advancing past `336` toward **`>= 500` (V0.2 target)** and `750+`.
   - If high-tier (`350+`) failures become predominantly `>220ms` GOD-tier occlusion or multi-frame phase drift, proceed to **V0.3** (dynamic system latency compensation + multi-cycle phase-locked coasting).
