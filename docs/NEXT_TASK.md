# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.5: Live Validation of V0.2.3 Default)
1. User runs **6 live rounds** with **Otonose Kanade** and **4 live rounds** with **Roboco-san** on **V0.2.3 (default — no env var needed)** using `tensorrt-fp16` and **Developer Mode ON**.
   - **Batching Note:** Because Kanade runs now regularly reach `400–550+` jumps (approaching the `30,000`-frame archive limit per session), **1-round batches** (or 2-round batches for Roboco) are recommended so every high-score run retains 100% untrimmed observations.
2. Once new `diagnostics.json` folders are placed in `D:\Holodori_JumpingRope\Holodori-videos\`, verify:
   - Reduction/elimination of `arc` mirror teleports (`8/18` in V0.2.2) and fast-`floor` braking landing hits (`4/18` in V0.2.2).
   - Mean score advancing past **`396.5` -> `>= 500` (V0.2 target)** and `750+` (`V0.3`).
   - Next V0.3 candidates based on surviving `450+` failure modes: adaptive frequency tracking (`phase.py` EMA lag on speed whips/brakes), faster `arc <-> arc_alternate` mode-switch tracking, and dynamic end-to-end latency compensation.
