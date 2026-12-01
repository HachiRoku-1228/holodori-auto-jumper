# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B.3: Live Validation of V0.2.1 Default)
1. User runs **6 live rounds** with **Otonose Kanade** and **4 live rounds** with **Roboco-san** on **V0.2.1 (now default `v02` — no env var needed)** using `tensorrt-fp16` and **Developer Mode ON**.
2. Recommend running in **2-round batches** (target rounds = `2`) if full uncompressed frame telemetry is needed for all rounds, or `4`–`6` rounds directly when aiming for score milestones (target: avg `>= 500`, pushing past `615` toward `750+`).
3. Once new `diagnostics.json` folders are placed in `D:\Holodori_JumpingRope\Holodori-videos\`, verify:
   - Live `floor_phase_teleports` (`|dph|>0.18`) suppression and `v02_kalman_window_rescue` survival rate.
   - Mean score & `>=500` hit rate for **V0.2 acceptance**, then plan **V0.3** (`>=750`: multi-cycle coasting during >220 ms GOD-tier bowl/fog streaks + dynamic latency compensation).
