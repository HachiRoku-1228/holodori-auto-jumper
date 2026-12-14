# Holodori Auto Jumper

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper (`v1.0.0`)** is a high-precision, low-latency Windows auto-jumper for the *hololive Dreams* Jump Rope minigame (**Hoppin' Rope**), forked and deeply optimized from [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto) (`v1.3.3`).

Across perception, GPU inference, physics modeling, and control strategy, this release raises average live scores on **NVIDIA GPUs (with TensorRT FP16 + CUDA Graph)** from upstream `~151–278` to **`800.50` mean / `868.0` median**, with a **`50%` hit rate on the official `999` score cap** (retaining 1–2 hearts).

> **Hardware & Performance Notice:**
> - **Reaching `999` (`800.50` mean) requires an NVIDIA GPU + the TensorRT add-on (`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`).**
> - **DirectML** (AMD / Intel GPUs, or NVIDIA without the TensorRT pack) runs out-of-the-box as a **basic compatibility mode**, but due to higher inference latency and frame jitter at high rope speeds, live scores currently plateau around **`~100+`** (`999` is verified only on NVIDIA + TensorRT).

---

## Live Benchmark Summary

Measured live on RTX 4050 Laptop (**TensorRT FP16 + CUDA Graph**, 1080p windowed game, default `Timing = 0`):

| Version | Kanade Mean / Max | Roboco Mean / Max | Combined Mean / Median | `999` Cap Rate | Key Highlights |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Upstream Baseline (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | Frequent double-taps & deceleration drops |
| **V1.0.0 (`V0.5.1` core + `V0.6` UI)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` rounds >= `621`**, **`55.2–55.6 FPS`**, **`0`** GPU-stall drops |

For the full version-by-version engineering journey (from `v1.3.3` baseline through `V0.1`–`V0.6`), see:
- [Improvements from Upstream](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [Benchmark Ledger](docs/BENCHMARK.md)
- [Experiments Log](docs/EXPERIMENTS.md)
- [Failure Forensics](docs/FAILURE_ANALYSIS.md)
- [Changelog](CHANGELOG.md)

---

## Key Enhancements Over Upstream

1. **Anti-Occlusion & Lossless `384×640` Vision Model**
   - Fine-tuned YOLO26n against giant-bowl & dense stage-smoke occlusions (`miss_or_shrunk -66.7%`, Roboco failure-window misses **`-96.9%`**).
   - Replaced `640×640` square letterbox (43.75% wasted gray bars) with a lossless **`384×640` rectangular model** (`5.3 -> 3.2 GFLOPs`, DirectML inference **`-37.7%`** faster).
2. **CUDA Graph Single-Submission Runtime**
   - Captures `HtoD -> normalize -> TensorRT execute_async_v3 -> DtoH` into a single CUDA Graph (`cuGraphLaunch`) via `ctypes` with automatic eager fallback, reducing Windows WDDM context-switch stalls (`inf P50 3.51 -> 1.38 ms` standalone; `6.4 -> 4.3 ms` live; `>33 ms` frame drops **`-88.9%`**).
3. **Physics-Driven Controller & VFX Awareness**
   - Verified **Key-Up jump physics** (`100–115 ms` high-jump holds clear red-fire deceleration traps), asymmetric `1/f` slow `HALF_B` compensation, Kalman `arc`/`arc_alternate` continuity + overhead mirror-glitch rejection, and `v05_arc_bw_brake_hold` (`81/81` live survival on blue-wind-ending top brakes).
4. **Cross-Hardware Generalization & UI**
   - **Auto Latency Compensation** (`AutoLatencyCompensator`) adapts jump leads to each PC's runtime latency and capture backend (`DXGI` vs `MSS`).
   - **Env Check (`環境健檢`)** verifies GPU backend, 16:9 game window / primary display, Admin/UIPI privilege match, and HDR/color-filter warnings.
   - Selectable GPU Backend (`Auto` / `TensorRT (NVIDIA)` / `DirectML`) and live 1-line FPS/Model/E2E/Offset telemetry across 6 UI languages.

---

## Quick Start (Portable `.exe` — Recommended for Players)

1. Download `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip` from [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest).
2. Extract the **entire folder** (keep `Holodori-Auto-Jumper.exe` and `_internal/` together).
3. **NVIDIA GPUs — Download & install TensorRT (Required for `999`, Strongly Recommended):**
   - Download `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip` from the same [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) page and extract it into the folder containing `Holodori-Auto-Jumper.exe` (so `accelerators/tensorrt/` sits beside the `.exe`), then keep backend on `Auto` or `TensorRT (NVIDIA)`.
   - First TensorRT launch takes **4–8 minutes** to compile and cache an engine for your GPU (instant afterwards).
4. **AMD / Intel GPUs or NVIDIA without TensorRT (Basic DirectML Compatibility Mode):**
   - Double-click `Holodori-Auto-Jumper.exe` directly — **DirectML** runs out-of-the-box without Python or CUDA, though live high-speed scores typically cap around **`~100+`** due to DirectML latency/jitter. Keep **Auto Latency** ON and optionally try an earlier **Jump Timing** (`-10` to `-30 ms`).
5. Click **Env Check** in the UI to verify green checks, open the Jump Rope screen in *hololive Dreams*, and press **Start** (`F8`).

> **Character Tip:** Avoid tall headwear that could cover the yellow triangle marker above your character's head (verified well with e.g. Otonose Kanade, Roboco-san). Keep Windows HDR, Night Light, and GPU color filters OFF.

---

## Run from Source (`.py`) & Build

Requires **Windows 10/11 x64** and **Python 3.13**:

```powershell
git clone https://github.com/HachiRoku-1228/holodori-auto-jumper.git
cd holodori-auto-jumper
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-build.txt
python -m pip install --force-reinstall --no-deps onnxruntime-directml==1.24.4
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/main_ui.py
```

*(Note: Because `ddddocr` pulls CPU `onnxruntime`, always run the `--force-reinstall --no-deps onnxruntime-directml==1.24.4` line afterwards.)*

### Build Standalone `.exe`
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

### Run Tests
```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location components/jump_rope
python -m pytest -q -m "not gui"
python -m pytest -q -m gui
```

---

## UI Controls Guide

- **Env Check (`環境健檢`)**: Verifies GPU backend / TensorRT cache, 16:9 game window & primary display, UAC/UIPI elevation match, and HDR/color settings before playing.
- **Auto Latency (`自動延遲補償`)**: Keep **ON** by default. Automatically measures per-PC runtime delay and capture mode (`DXGI` / `MSS`) to help adapt timing across GPUs (note: DirectML high-speed runs may still need manual timing adjustment and typically plateau around `~100+`). Turn OFF only if you want strictly fixed manual timing.
- **Developer Mode (`開發者模式`)**: Keep **OFF** during normal play (adds CPU & disk overhead). Enable only when troubleshooting misses or filing an Issue; writes `diagnostics.json`, screenshots, and `diagnostics.zip` strictly to `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions` (never uploaded automatically).

---

## Acknowledgements & License

Special thanks to **harrykuang-dev** for creating and open-sourcing the original Jump Rope automation project:
- **Original Project:** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **Base Detection Architecture:** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics) (AGPL-3.0)
- **Game Assets / Rights:** *hololive Dreams* © COVER / © QualiArts, Inc. (not relicensed by this repository).

The Jump Rope program, controller, training/export tools, and distributed YOLO-derived weights in this repository are licensed under **AGPL-3.0-only**. See [`LICENSES.md`](LICENSES.md), [`components/jump_rope/LICENSE`](components/jump_rope/LICENSE), and [`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md).
