# BASELINE_ANALYSIS.md — Holodori-Auto v1.3.1 (Jump Rope v1.3.3)

## 1. Core Module Map (`components/jump_rope/`)
| File | Responsibility | Key Line Anchors & Findings |
| :--- | :--- | :--- |
| `vision.py` | Capture (`ScreenCapture`, `PrintWindowCapture`, `DxgiCapture`, `MssCapture`), `RoundGate`, `StartupScreen`, `StartupNavigator` | `DxgiCapture.__init__` lacked multi-adapter `(device_idx, output_idx)` probing & `mss` fallback -> crashed with `COMError(-2005270524)` on RTX 4050 Optimus when dGPU preferred. |
| `detector.py` | `FullFrameDetector`, TensorRT FP16 engine build/cache, DirectML fallback | Loads `models/rope.fp16.onnx` (`tensorrt-fp16`) or `models/rope.directml.onnx` (`onnx-directml`); `confidence=0.15`, classes `(0=rope, 1=marker)`. |
| `model_runtime.py` | `RopeDetector` (CUDA driver + TensorRT 10.13), `DirectMLRopeDetector` | Zero-PyTorch CUDA PTX preprocessing (`cuda_driver.py`), NMS-free `[1,300,6]` decode. |
| `controller/phase.py` | `FullFramePlayer` (ground calibration + airborne/landing state) & `RepairPhasePolicy` (template phase likelihood + frequency tracking) | `FullFramePlayer._player(None)` (`L16-17`) immediately cleared `self.stable` and `self.ground_since_ns=None` on even a 1-2 frame marker dropout. |
| `controller/actor_landing.py` | `LandingPlayer` | Compensates downward landing squash up to `2.5 * ground_tolerance` after `saw_air`. |
| `controller/landing.py` | `LandingTimingPolicy` | Adds `speed_lead_ms`, `landing_grace`, coherent floor mass (`0.60`), and `80 ms` bounded occlusion carry (`L35-38`). |
| `controller/floor.py` | `FloorLatchPolicy` | `floor_reservation_due` (`L64-65`) omitted `self.armed` check and had no live-observation contradiction guard -> fired up to `743 ms` before passage. |
| `controller/unlock.py` | `LandedUnlockPolicy` | Unlocks `self.armed=True` on arc after `saw_air` & `grounded`. |
| `controller/policy.py` | `ArcCarryPolicy` | Top baseline policy; adds `arc_reservation` (`300-600 ms` horizon). |
| `input_pulse.py` / `input_timer.py` | `Pulse` / `TimedPulse` (`HighResolutionWaiter`) | Hardcoded `25 ms` hold (`L34`); single release owner thread with `CreateWaitableTimerExW`. |
| `jump_rope_bot.py` | Main 60Hz loop, `visible_hearts`, `ScoreLimit`, `tap_jump`, `_native` | Checks `RoundGate.gameplay_visible` (`shared_gate.py`), runs detector + controller + `RoundDiagnostics`. |
| `diagnostics.py` / `session_diagnostics.py` | Per-frame JSON + zlib streaming + JPEG screenshot/failure-window saver | Streams every `observation` (`trace=True`) to disk (~15-26 MB JSON per 2-4.5 min run); high I/O overhead for 14-min 999 runs. |

## 2. Baseline Live Diagnostic Metrics (`tensorrt-fp16`, timing slider `0.5 / 0ms`)
| Session | Character | HUD Score | Inputs | Duration | FPS | Rope Det% | Marker Det% | E2E Latency P50/P95/Max (ms) | Model P50/P95 (ms) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `diag_05_roboco_201` | Roboco-san | **101** | 105 | 131.7s | 53.9 | 98.40% | 99.95% | 12.63 / 19.03 / 27.29 | 8.49 / 13.36 |
| `diag_04_error` | Roboco-san | **201** | 208 | 205.2s | 53.4 | 97.47% | 99.90% | 13.32 / 18.57 / 50.57 | 8.92 / 12.93 |
| `diag_05_kanade_288` | Otonose Kanade | **288** | 295 | 271.6s | 53.1 | 96.66% | 99.89% | 12.65 / 19.68 / 28.28 | 8.48 / 13.73 |

> Note: `diag_05_roboco_201` contains a 101-score round (matching `05_auto_roboco201_vs_kanade288.mp4` R1=97+); `diag_04_error` contains a 201-score round; `diag_06_pekora_139` directory is empty (`06_auto_pekora139_two round.mp4` shows R1=152, R2=139).

## 3. Video Inventory Summary (`Holodori-videos/`)
| File | Resolution / FPS | Duration | Rounds & Max HUD Score |
| :--- | :---: | :---: | :--- |
| `01_dxgi_error.mp4` | 1920x1080 @60fps | 35.55s | 0 (reproduces `COMError(-2005270524)`) |
| `02_manual_111_var_jump.mp4` | 1920x1080 @60fps | 151.18s | R1: **111** (manual variable jump) |
| `03_manual_2rounds_144_118.mp4` | 1920x1080 @60fps | 330.92s | R1: **144**, R2: **118** (manual variable jump) |
| `04_auto_window_and_ui.mp4` | 1920x1080 @60fps | 325.77s | R1: 15 (+ UI/window recording) |
| `05_auto_roboco201_vs_kanade288.mp4` | 1920x1080 @60fps | 463.83s | R1: 97 (Roboco), R2: **285–288** (Kanade) |
| `06_auto_pekora139_two round.mp4` | 1920x1080 @60fps | 344.47s | R1: 152, R2: **139** (Pekora) |
