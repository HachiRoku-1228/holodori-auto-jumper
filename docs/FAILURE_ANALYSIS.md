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

## 6. Phase B.2 Live Forensics (`diag_11..14`: V0.1.1 Roboco `615` + V0.2 Kanade `75% >= 300`)
- **`floor` Half-Cycle Phase Teleports (`|dph| > 0.18` in 1 frame):** Observed **`133` times** across `diag_11..14` (**`20` linked within `0.85s` of failures**), notably causing **both `F1@342.24s` and `F3@524.94s`** of Roboco's 615-score run (`ph: 0.46/0.48 -> 0.75`, resetting `ec` by `+320ms..+400ms` until the rope sweeps through and a landing-frame `my=208` glitch hits). Resolved in **V0.2.1** via causal `floor_phase_gate_cycles = 0.12` (`controller/phase.py` + `controller/fsm_policy.py`), cutting offline `floor_tp` across 21 rounds from `283` to `6` (**`-97.9%`**) and jumping cleanly at `@341.812s` and `@524.414s`.
- **`V0.2` Live Adaptive `hold_ms` Physics (`diag_14` R1):** Short-hold taps (`14–18 ms`, n=50) averaged **`519.2 ms`** full jump-to-grounded cycle (`p90=543.5 ms`) with full **`59.9 px`** vertical takeoff vs **`527.5 ms`** (`p90=548.1 ms`, `58.9 px`) at `25 ms` — confirming safe `-8.3 ms` cycle reduction with zero missed jumps (`0` ground wipes, `0` early_res, **75% `>=300`**).
- **`arc` Partial-Occlusion `awm` Collapse (`diag_14#R1@297.08s`):** At `-282..-244ms`, partial rope obstruction (`rw=329 -> 322`) dropped `fm=1.00 -> 0.73` and collapsed template `awm=0.97 -> 0.28 -> 0.01` while `ec=103.8ms` and smooth Kalman `ktte=155.0ms` remained right in-window. Resolved in **V0.2.1** via `v02_kalman_window_rescue` (`controller/kalman_phase.py`), rescuing `@296.818s` (`ec=106.8ms`) in offline replay.

## 7. Phase B.3 Live Forensics (`diag_15..16`: 10 Untrimmed V0.2.1 Rounds, Kanade `610` / Mean `336.2`)
- **Where failures happen:** Only `3/30` (10.0%) heart losses occurred `<100`; **`17/30` (56.7%) occurred in `100–250` (early GOD-tier)** and `10/30` (33.3%) at `250+` (confirming mid-stage speed transitions + GOD-tier occlusion dominate, NOT unaddressed early-stage bugs).
- **True Physical Timing of All 27 Observed Failures:**
  - **9/27 (33.3%) `floor:TOO_LATE_HIT_ON_TAKEOFF`:** Upstream `control.json` defines `floor` `event_phases=[0.25, 0.75]`, whereas actual `HALF_B` (`bin 64–96`) visual sweep stays near `ry=300–306` and hits at **`ph ~ 0.66`** (`~85 ms` before `0.75`!). Meanwhile `awm` peaks around `ec=250ms` rather than `310ms`, blocking V0.1.1's `awm>=0.60` rule and letting `+42ms` cover only half the gap. **V0.2.2 Fix #1:** `0–85ms` boost (`support_width_ms<=280, fm>=0.90`) + Kalman accel trigger (`ktte<=290`), shifting `HALF_B` OK `wrap_med` to `325.3ms` (matching `HALF_A` `326.5ms`) and giving all 9 failures `+34..+108ms` margin.
  - **7/27 (25.9%) `arc:TOO_EARLY_LAND_ON_ROPE` + 3/27 `arc:TOO_LATE`:** At GOD-tier `arc` speed-down (`f=1.25–1.41Hz` decelerating to `f_inst=0.92–1.05Hz`), the bot jumped `345–400ms` before passage and landed back onto the swinging rope; also `3/3` `v02_kalman_window_rescue` failures fired early (`ec=154–157`) or too late (`27.7`). **V0.2.2 Fix #2:** causal 5-frame `_instantaneous_freq_hz` braking hold-back (`v02_arc_braking_hold`) + tightened `v02_kalman_window_rescue`.
  - **6/27 (22.2%) `floor:TOO_EARLY_LAND_ON_ROPE`:** Floor deceleration caused `floor_reservation_due` to fire while smooth Kalman `ktte` already lagged (`ktte=323.7–476.2ms > lead+50ms`). **V0.2.2 Fix #3:** reject `floor_reservation_due` when `ktte > base_lead + half_b_boost + 50ms` + hard cap `ec <= 330ms`.

## 8. Phase B.4 Live Forensics (`diag_17..18`: 10 V0.2.2 Rounds — 18 Untrimmed Failures)
- **Progress Verified:** Kanade mean rose `+60.3` (`336.2 -> 396.5`, `min=281`, `33.3% >= 500`, zero sub-280 rounds); Roboco `>=300` tripled (`25% -> 75%`, `min=225`, zero sub-200 rounds). `floor_tp=1`, `early_res=0`, `wipes=1`. Note: `4` rounds trimmed early frames (retaining only tail/partial round); exact impact kinematics (`dy < -5 px`) were measured across all **18 untrimmed failure events**:
  1. **8/18 (44.4%) `arc`/`arc_alternate` Phase Teleports & Cross-Mode Mirror Flickers (`174966 R1 F2`, `024102 R1 F2/F3`, `237918 R1 F2/F3`, `656065 R1 F3`, `739754 R1 F2`, `739754 R2 F2`):** `phase.py` only gated `floor`, leaving `arc` un-gated → `114` same-mode `arc` teleports + `82` cross-mode `ec`-drop flickers (`9` triggered immediate false-early jumps straight from `ph=0.93..0.01 -> 0.16..0.19`, `j->hit = 475–568 ms` landing hit). **V0.2.3 Fix:** `arc_phase_gate_cycles=0.12` gating both `arc` and `arc_alternate` by aligned `passage_distance` in `phase.py`.
  2. **4/18 (22.2%) Fast `floor` (`f=0.70–0.84 Hz`) Braking Hit-on-Landing (`024102 R1 F1`, `237918 R1 F1`, `656065 R1 F1`, `739754 R2 F1`, `j->hit = 458–489 ms`):** Shortened `hold_ms=14.0–18.88 ms` (amplified when spiky `k_freq=1.03 Hz` overrode `d.frequency_hz=0.70 Hz`) trimmed airtime right as the `floor` sweep braked. Meanwhile `f_floor <= 0.833 Hz` (`>= 600 ms` passage interval) safely fits full `25.0 ms` hold. **V0.2.3 Fix:** `floor` uses `dynamic_hold_floor_ref_interval_ms=600.0` + `compute_hold_ms(d.frequency_hz or k_freq, ...)`.
  3. **3/18 (16.7%) Slow `HALF_B` (`f=0.52–0.57 Hz`) Hit-on-Takeoff (`174966 R1 F1`, `656065 R1 F2`, `739754 R1 F1`, `j->hit = 54–99 ms`):** Includes `739754 R1 F1` where a 1-frame `unobserved` drop (`ec=318.6 ms`) blocked `v01_floor_half_b_lead`. **V0.2.3 Fix:** allow `pure_prediction_age_ms <= 45.0 ms` across `visible`/`partial_visible_bounds`/`unobserved` when `fmass >= 0.90` & `support_width <= 280 ms`.
  4. **2/18 (11.1%) False 2–3 Frame `floor -> arc -> floor` Flickers (`656065 R2 F1`, `739754 R1 F3`):** Momentary `arc` mode switch deactivated `floor_phase_gate_cycles`, letting `floor` snap from `ph=0.28` to `0.812`. **V0.2.3 Fix:** `<= 250 ms` `_last_floor_lock` / `_last_arc_lock` cross-flicker memory in `phase.py`.
  5. **1/18 (5.6%) Fast `arc` Braking (`174966 R1 F3`, `f=1.30 Hz`, `fi=1.141`, `ec=160.5 ms`):** `fi / f = 0.877` exceeded `0.82`. **V0.2.3 Fix:** widen `v02_arc_braking_hold` to `f_inst < 0.88 * fq` when `fq >= 1.25` and `ec > 140 ms`.
