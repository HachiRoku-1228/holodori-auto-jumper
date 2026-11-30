# FAILURE_ANALYSIS.md — Root Causes, Character Comparison & Jump Physics

## 1. Forensics of All 9 Recorded Failure Events (`diagnostics_summary.json`)
| Session | Event | `t` (s) | HUD | Observed Root Cause (Exact Telemetry) |
| :--- | :--- | :---: | :---: | :--- |
| `diag_04_error` | `heart_loss` #1 | 183.270 | ~180 | 10 frames `rope_miss` in window; `floor_reservation_due` fired late (`ec=168.6ms`) at `183.006s` (265ms before loss). |
| `diag_04_error` | `heart_loss` #2 | 195.902 | 194 | **Stale `floor_reservation_due` bug:** fired at `195.286s` when live `ec=491.3ms` (~222ms too early!); landed onto rope. |
| `diag_04_error` | `round_end` | 205.221 | 201 | **Late-window refusal:** at `205.089s`, `grounded=True, armed=True, family=floor, ec=49.7ms` -> refused (`repair_window_not_supported`, `lower=208.95ms`). |
| `diag_05_kanade_288` | `heart_loss` #1 | 121.951 | ~110 | 10 frames `rope_miss` (GOD-tier occlusion); delayed jump at `121.801s` (`ec=268.9ms`, 149ms before loss). |
| `diag_05_kanade_288` | `heart_loss` #2 | 173.651 | 167 | **Mode switch ambiguity + late window:** `mode_ambiguous` (`floor<->arc`) right before passage; missed jump (`dt_last=1097ms`). |
| `diag_05_kanade_288` | `round_end` | 271.586 | 288 | **Severe occlusion (18f / 344.9ms `rope_miss`):** 23 missing frames in window; jump fired late at `271.420s` (165ms before round end). |
| `diag_05_roboco_201` | `heart_loss` #1 | 71.507 | ~50 | **Marker dropout wiped ground:** `marker_miss=2` right before passage -> `FullFramePlayer` reset to `locating_ground` while `ec=7.5ms`; missed jump completely. |
| `diag_05_roboco_201` | `heart_loss` #2 | 124.370 | 97 | 9 frames `rope_miss` (GOD-tier falling bowls/smoke); jump fired at `124.168s` (`ec=253.7ms`, 202ms before loss). |
| `diag_05_roboco_201` | `round_end` | 131.662 | 101 | Falling bowl directly over character/rope (`006728-rope.jpg`); `recovering`/`locating_ground` after prior stagger; missed passage. |

## 2. Character Comparison: Roboco-san vs Otonose Kanade vs Usada Pekora
- **Why Roboco underperformed Kanade (101/201 vs 269/288):**
  - Overall `rope_detected` was actually high for Roboco (`98.40%` in 101-score / `97.47%` in 201-score vs Kanade `96.66%` in 288-score, because Kanade lasted longer into GOD-tier).
  - Inspection of `006728-rope.jpg` & `010696-rope.jpg` shows the real culprit at score 100+ (GOD-tier): **giant falling bowls, rising green/white stage smoke, and floor spotlights** directly occlude the dark-clothed Roboco and lower-contrast rope center, causing 4–18 frame `rope_xyxy=None` streaks and `marker_xyxy=None` flickers, plus `floor_reservation_due` misfires (`410–743ms` early).
  - Kanade (light hair/silhouette) retains cleaner separation against the dark stage floor; Pekora (tall rabbit ears near the yellow head triangle) scored only `152 / 139` in `06_auto_pekora139_two round.mp4`.
- **Decision:** Focus live optimization on **Kanade** (primary 999-cap) and **Roboco** (dark-appearance/occlusion stress control).

## 3. Extra Input Localization (`total_taps - actual_score - 1`)
- **Formula:** `extra = total_taps - hud_score - 1` (reserving 1 tap for opening takeover verification):
  - `diag_04_error`: `208 - 201 - 1 = 6` extra taps.
  - `diag_05_kanade_288`: `295 - 288 - 1 = 6` extra taps (`#002@14.482s` had `dt=513.5ms` right after `#001@13.964s`; `#133@142.441s` `dt=578ms`; `#141@148.684s` `dt=562ms`; plus 2 failed jumps at heart losses and `floor_reservation_due` anomalies).
  - `diag_05_roboco_201`: `105 - 101 - 1 = 3` extra taps (2 failed jumps at heart losses + 1 unconfirmed/stagger tap).
- **Root bug found by `replay_ab.py`:** `FloorLatchPolicy` (`controller/floor.py:64-65`) bypassed `self.armed` and ignored live-observation contradiction, firing **2 anomalous early triggers** (`410ms`, `491ms`) in `diag_04_error` and **6 anomalous early triggers** (`447–743ms`) in `diag_05_kanade_288`.

## 4. Manual Variable Jump Physics (`02_manual_111_var_jump.mp4`, `03_manual_2rounds_144_118.mp4`)
| Jump Type | Height (540p norm px) | Normalized `dy` | Airtime (ms) | Airtime (@60fps frames) |
| :--- | :---: | :---: | :---: | :---: |
| **Short-tap Low Jump** | `59.0 – 64.0 px` | `0.109 – 0.119` | `383.3 – 400.0 ms` | `23 – 24 frames` |
| **Long-hold High Jump** | `100.5 – 101.0 px` | `0.186 – 0.187` | `516.7 – 566.7 ms` | `31 – 34 frames` |
| **Delta (High - Low)** | `+37 to +41 px (+60%)` | `+0.070` | `+133 to +167 ms` | `+8 to +10 frames` |

## 5. Phase B V0.1 24-Failure Pareto Analysis (Variance 145–409 Root Causes)
Across 10 uninterrupted Phase B V0.1 live rounds (Kanade n=6: `145–409`, Best HUD `428`; Roboco n=4: `166–~356`), 24 failure events (`heart_loss` / `round_end`) decompose 100% into 4 deterministic root causes:

| ID | Share | Root Cause | Exact Telemetry Evidence | Resolution |
| :--- | :---: | :--- | :--- | :--- |
| **RC-1** | **6/24 (25.0%)** | **`HALF_B` (`phase >= 0.5`) front-to-back floor asymmetry + hopeless `<110ms` floor `late_rescue`** | **All 14/14** floor failures occurred in `HALF_B` (`0/270` in `HALF_A`): actual `wrap_ms=271.3ms` (`55ms` tighter than `HALF_A` `326.5ms`), `dec_rate=1.23–1.94` vs `1.06`. Also `3/34` floor `v01_late_rescue` (`ec=47.6–83.5ms`) failed (`31/34` OK). | **V0.1.1:** `_half_b_floor_boost_ms` (`0–42ms` when `phase in [0.45,0.78)` & `f < 0.72Hz`, `v01_floor_half_b_lead`) + `floor_late_rescue_min_ms=110.0` (keeps `arc=35ms`). |
| **RC-2** | **6/24 (25.0%)** | **Stale reservation leak (`floor_reservation_due` / `arc_reservation_due`)** | `diag_08` (`ec=360.1ms`, `306.9ms`), `diag_09` (`ec=359.2ms`), `diag_10` (`ec=522.5ms`): `+95ms` tolerance too loose, `floor_pending`/`arc_pending` not cleared on rejection, and `.M.` (`unobserved`) frames bypassed guard. | **V0.1.1:** Proactive per-frame clearing when `abs(ec - res_ev_ms) > 65ms/60ms` + hard gate (`ec > lead_ms+50` or `ec < min_ok`) regardless of `used_current_observation`. |
| **RC-3** | **3/24 (12.5%)** | **Single-frame false marker outlier ground wipe** | 9 `grounded -> locating_ground` transitions (`diag_10#R2@-413ms`: `my=197.3 -> 58.2 -> 196.4`), locking player unready for `~190ms` across rope passage. | **V0.1.1:** `DropoutTolerantPlayer` rejects 1–3 frame X/Y teleports (`(ground - y) > 0.16` or X jump) via `<=80ms` carry without wiping `self.ground`. |
| **RC-4** | **9/24 (37.5%)** | **High-speed `arc`/`arc_alternate` (`1.4–1.67 Hz`) + `~500ms` jump+landing cycle & GOD-tier occlusion** | Fixed `25ms` hold (`~400ms` airtime + `~100ms` settle) still `awaiting_action`/`airborne` when next `1.4–1.67Hz` passage enters `ec=82–175ms`; 9–15f GOD-tier `rope_miss`. | **Next (V0.2 / V0.3):** Speed-adaptive `hold_ms` (`14–25ms` via `JUMPROPE_POLICY=v02`) + Kalman phase bridge. |
