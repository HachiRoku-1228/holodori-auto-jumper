# Holodori Auto Jumper（蹦蹦大跳繩最佳化版）

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper（`v1.0.0`）** 是專為《hololive Dreams》小遊戲「蹦蹦大跳繩（Hoppin' Rope）」打造的高精度、低延遲 Windows 自動跳繩工具。本專案分叉並深度最佳化自原作者開源的 [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)（`v1.3.3`）。

透過模型抗遮擋微調、無損 `384×640` 矩形推論、CUDA Graph 單次提交與物理狀態機升級，在 **NVIDIA 顯卡搭配 TensorRT FP16 + CUDA Graph** 下，實機平均分數從上游的 `~151–278` 分大幅推進至 **總平均 `800.50` 分／中位數 `868.0` 分**，並達成 **官方 `999` 分封頂達成率 `50.0%`（保留 1–2 顆愛心）**。

> **重要硬體與分數提醒：**
> - **達到 `999` 封頂（均分 `800.50`）目前僅於「NVIDIA 顯卡 + TensorRT 加速包（`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`）」驗證達成。**
> - **DirectML**（AMD／Intel 顯卡，或未安裝 TensorRT 加速包的 N 卡）屬於**基礎相容模式**（開箱即跑），但受限於高分段繩速下的推論延遲與幀率抖動，實測分數多落在 **`100` 多分左右**。

---

## 實機成績對比

測試環境：RTX 4050 Laptop（**TensorRT FP16 + CUDA Graph**、1080p 視窗化遊戲、預設 `Timing = 0`、開啟開發者模式錄影）：

| 版本階段 | Kanade（小雞）均分 / 最高 | Roboco 均分 / 最高 | 10 局總平均 / 中位數 | `999` 滿分率 | 關鍵實機表現 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| 上游基準 (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | 易雙連跳與減速早落 |
| **V1.0.0 (`V0.5.1` 核心 + `V0.6` 介面)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` 場次 `>= 621`**、**`55.2–55.6 FPS`**、**`0` 次卡頓死** |

完整從上游 `v1.3.3` 一路演進至 `v1.0.0` 的實驗數據、失敗案例解剖與演算法原理皆已整理公開，歡迎開發者與同好參考：
- [從上游到目前的核心演進總覽（繁中）](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [完整實機基準測試紀錄（Benchmark）](docs/BENCHMARK.md)
- [演算法實驗與對照日誌（Experiments）](docs/EXPERIMENTS.md)
- [實機失敗影格解剖報告（Failure Analysis）](docs/FAILURE_ANALYSIS.md)
- [版本變更日誌（CHANGELOG）](CHANGELOG.md)

---

## 相較上游的五大核心改進

1. **抗巨碗／濃煙微調 + 無損 `384×640` 矩形模型（`-39.6%` 運算量）**
   - 針對轉繩角色施放「巨型碗公」與「濃白煙霧」遮擋場景進行零洩漏微調，盲測困難組漏檢／縮框減少 **`66.7%`**、Roboco 失誤窗漏檢從 32 次降至 **1 次（`-96.9%`）**。
   - 去除正方形 `640×640` 上下高達 `43.75%` 的無效灰邊，改採 **`384×640` 矩形輸入**，保持繩子與黃標實際像素解析度 100% 無損，同時讓 DirectML 推論加速 **`37.7%`（`12.07 -> 7.52 ms`）**。
2. **TensorRT CUDA Graph 單次提交管線（消除 WDDM 搶排程卡頓）**
   - 透過純 `ctypes` 將 `HtoD -> GPU 正規化 -> execute_async_v3 -> DtoH` 錄製為單一 CUDA Graph（`cuGraphLaunch`，不需 `torch`），實機與遊戲併行推論延遲由 `6.4 -> 4.3 ms (-33%)`、`>33 ms` 卡頓幀大減 **`-88.9%`**、因 GPU 卡頓造成的扣血降至 **`0 / 22`**。
3. **Key-Up 物理高跳與急煞對策（`v05_arc_bw_brake_hold`）**
   - 實證遊戲為「放開按鍵瞬間起跳」，引入 `100–115 ms` 長按高跳破解紅火加速減速陷阱；搭配 `1/f` 不對稱 `floor HALF_B` 提前補償、Kalman 同家族相位繼承、以及針對「藍風結束頂端急煞」的閉迴路防線（實機 `81 / 81` 次 **100% 過關**）。
4. **跨電腦泛用化與新版操作介面**
   - **自動延遲補償（`AutoLatencyCompensator`）**：自動量測不同電腦的控制耗時與擷取模式（`DXGI` vs `MSS`）並平滑修正節拍，協助各類硬體對齊起跳基準。
   - **一鍵環境健檢（`Env Check`）**：開局前檢查顯卡後端／TensorRT 快取、16:9 視窗與主螢幕位置、管理員權限一致與否（防 UIPI 擋點擊），並提醒關閉 HDR／夜間光線。
   - 支援手動切換 `自動 / TensorRT / DirectML` 後端、即時 FPS／延遲監控條與六國語言介面。

---

## 快速開始（免安裝 `.exe` 版，一般玩家推薦）

1. 前往右側 **[Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest)** 下載 `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip`。
2. 將**整個資料夾完整解壓縮**（請勿只單獨移動 `.exe`，需保留同層的 `_internal/` 資料夾）。
3. **NVIDIA 顯卡達 `999` 必裝／強烈建議：加裝 TensorRT 加速包**
   - 請從同一個 [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) 頁面下載 `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`，解壓覆蓋進 `Holodori-Auto-Jumper.exe` 同層資料夾（確保 `accelerators/tensorrt/` 位於 `.exe` 旁邊），並保持後端為「自動」或「TensorRT」。
   - 首次啟動 TensorRT 需編譯專屬本機顯卡的快取引擎，約需等待 **4–8 分鐘**（完成後之後皆秒開）。
4. **AMD／Intel 顯卡或未裝 TensorRT 的 N 卡（基礎 DirectML 相容模式）**：
   - 直接雙擊 `Holodori-Auto-Jumper.exe` 即可透過內建 **DirectML** 免裝 Python 執行；惟受限高分段推論延遲，目前實測分數多停在 **`100` 多分左右**（非 `999` 效能保證）。建議保持 **「自動延遲補償」** 開啟，並可視情況把 **「起跳時機」** 調早（例如 `-10` ~ `-30 ms`）微調。
5. 開局前先點一下介面的 **「環境健檢」** 確認皆為綠燈，進入《hololive Dreams》跳繩畫面後點擊 **「開始」**（或按 `F8`）即可。

> **角色選用建議：** 請選用**頭頂沒有高帽或垂飾遮擋黃色三角形標記**的角色（實測 **奏 Kanade**、**蘿蔔子 Roboco-san** 皆可突破 999），並建議關閉 Windows HDR、夜間光線與顯卡濾鏡。

---

## 從原始碼執行（`.py` 版）與自行打包

需使用 **Windows 10/11 x64** 與 **Python 3.13**：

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

> 提醒：`requirements.txt` 內的 `ddddocr` 會連帶裝入 CPU 版 `onnxruntime`，因此務必緊接著執行 `--force-reinstall --no-deps onnxruntime-directml==1.24.4` 恢復 DirectML 支援。

### 自行打包跳繩專用免安裝 `.exe`
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

### 執行完整測試套件
```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location components/jump_rope
python -m pytest -q -m "not gui"
python -m pytest -q -m gui
```

---

## 介面選項與進階說明

- **環境健檢（Env Check）**：快速檢查 GPU 後端、遊戲視窗比例（建議 16:9 如 `1280×720` 或 `1920×1080`）、主螢幕定位與 Windows 權限一致性（遊戲若以系統管理員啟動，本工具也需以系統管理員啟動）。
- **自動延遲補償（Auto Latency）**：**建議保持開啟（預設）**。自動根據目前電腦與擷取方式的延遲進行平滑校正，協助適配不同硬體環境（若使用 DirectML 跑高分段，仍可視手感微調起跳時機，實測多落在 `100` 多分）。僅當你想純靠上方滑桿固定提早/推遲毫秒數時才需關閉。
- **開發者模式（Developer Mode）**：**一般遊玩時請保持關閉**（開啟會持續將影像編碼存檔並加重 CPU/磁碟負擔）。僅在要回報 Bug 或進行失誤分析時勾選，資料僅儲存於本機 `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions` 並打包 `diagnostics.zip`，絕不會自動上傳任何資料。

---

## 開源致謝與授權聲明

由衷感謝 **harrykuang-dev** 建立並開源了奠定本專案基礎的原始跳繩自動化專案：
- **原始跳繩專案：** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **視覺模型基礎：** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics)（AGPL-3.0）
- **遊戲著作權：** 《hololive Dreams》相關畫面與角色權利歸屬 © COVER / © QualiArts, Inc.，不受本專案授權變更影響。

本專案之跳繩程式本體、控制器、訓練與匯出工具及衍生 YOLO 權重均依上游規範採用 **AGPL-3.0-only** 授權釋出。詳細授權與來源清單請見 [`LICENSES.md`](LICENSES.md)、[`components/jump_rope/LICENSE`](components/jump_rope/LICENSE) 與 [`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md)。
