# 從上游 `Holodori-Auto (v1.3.3)` 到本專案 `V0.6`：核心演進與技術亮點總覽

> 本文整理自上游專案 [`harrykuang-dev/Holodori-Auto`](https://github.com/harrykuang-dev/Holodori-Auto)（`v1.3.3` / 跳繩模組，源自 `HoppinRope`）分叉至今的所有實機驗證升級，供 GitHub 開源 `README`、Release Notes 與技術交流直接使用。

---

## 一、實機成果總覽（RTX 4050 Laptop + TensorRT FP16 / CUDA Graph，1080p 視窗化、Timing `0`）

| 版本階段 | Kanade（小雞）均分 / 最高 | Roboco 均分 / 最高 | 10 局總平均 / 中位數 | 999 滿分率 | 實機關鍵指標 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **上游基準 (`v1.3.3`)** | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | 單輪即停止；高延遲易雙連跳與早落 |
| **V0.1 – V0.2.4（FSM + Kalman + `floor` 反瞬移）** | `357.5` / `610` | `342.8` / `486` | `351.6` / — | `0%` | 建立抗重複狀態機與 Kalman 相位鎖定 |
| **V0.3.1 – V0.3.2（VFX 感知 + 同家族連續性）** | `448.7` / `831` | `424.3` / `518` | `438.9` / — | `0%` | 解決雙回合診斷截斷與 `arc` 切模式斷裂 |
| **V0.4（遮擋微調 YOLO 模型）** | `365.0` / `643` | `464.5` / `672` | — | `0%` | 強遮擋繩索檢出達 `99.1%–99.6%` |
| **V0.4.4 – V0.4.5（高跳系統 + 外科門控）** | `713.8–852.2` / **`999`** | `659.8–713.0` / **`999`** | `692.2–796.5` | `20%–30%` | 雙角色皆破 `999`，確立 Key-Up 物理模型 |
| **V0.5 – V0.5.1 / V0.6（`384×640` + CUDA Graph + `bw` 急煞修復）** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **90% 場次 `>= 621`**、**`55.2–55.6 FPS`**、**`0` 次 GPU 卡頓死** |

> 總計跨度：於 **NVIDIA + TensorRT** 下從上游平均 **151–278 分** 提升至 **800.50 分（中位數 868.0）**，達到官方計分上限 **`999` 分且保留 1–2 顆愛心**。
> **註記：** 上述 `800.50` / `999` 成績僅代表 **NVIDIA GPU + TensorRT FP16 + CUDA Graph**；使用 **DirectML**（非 N 卡或未裝 TensorRT 加速包）時，高分段繩速受限於較高推論延遲與抖動，實機分數通常停在 **`100` 多分左右**。

---

## 二、五大核心演進（我們比原版多做了什麼？）

### 1. 感知模型升級：抗大碗公／濃煙遮擋 + 無損 `384×640` 矩形降載
上游原版模型遇到轉繩角色的**巨型碗公與濃白煙霧遮擋**時，常出現完全漏檢或「框體縮水」誤導距離判斷；且使用正方形 `640×640` 輸入處理 `16:9` 畫面，導致高達 **43.75%**（上下共 280 px）全是無效灰色補邊。
- **V0.4 零洩漏抗遮擋微調：** 嚴格隔離測試資料（Zero-Session-Leak），加入「真實困難影格時間插值 + 保持完整真值框的合成碗公/煙霧覆蓋」進行微調（鎖定 `fliplr=0, mosaic=0` 保護空間幾何）。
  - 盲測困難組（`diag_25..26`）：漏檢/縮水率 `-66.7%`、`mean IoU` `0.34 -> 0.66`、Roboco 失誤窗漏檢 **`-81.3%`**。
- **V0.5 無損 `384×640` 矩形模型與泛用推論（`-39.6%` 計算量）：** 將模型與前處理（[model_runtime.py](../components/jump_rope/model_runtime.py)）改為支援任意 stride-32 矩形 `(H, W)`，經 10-epoch `rect=True` 微調後，運算量由 `5.3 -> 3.2 GFLOPs` 且盲測全面反超 `640×640`：
  - 極難遮擋 `HARD_17` 達 **`17/17` (`IoU 0.7725`)**、乾淨基準 `CLEAN_260` **`100% / 100%`**、Roboco 失誤窗漏檢再降到 **`1` 次（vs 原版 32 次，`-96.9%`）**。
  - DirectML 離線推論延遲大降 **`-37.7%`（`12.07 -> 7.52 ms`）**，大幅減輕 DirectML 基礎運算負擔（惟實機高分段 `999` 表現目前仍需搭配 NVIDIA TensorRT 與 CUDA Graph）。

### 2. GPU Runtime 革新：CUDA Graph 單次提交，解決 WDDM 搶排程
實機剖析（`diag_39` 前期）發現，Windows WDDM 下遊戲 DirectX 與 TensorRT CUDA 逐層提交上百個小 Kernel 會頻繁發生 Context Switch，使推論延遲膨脹至離線的兩倍。
- **V0.5.1 CUDA Graph 管線（[cuda_driver.py](../components/jump_rope/cuda_driver.py)、[model_runtime.py](../components/jump_rope/model_runtime.py)）：** 透過純 `ctypes` 綁定 CUDA Driver Graph API（零 `torch` 依賴），將 `HtoD -> GPU 正規化 -> TensorRT execute_async_v3 -> DtoH` 錄製為單一 Graph（`cuGraphLaunch`），失敗時自動無縫退回標準路徑。
- **實機成果：** 離線推論 `P50` **`3.51 -> 1.38 ms (-60.7%)`**；實機遊戲中併行推論 `P50` 由 `6.4 -> 4.3 ms (-33%)`、端到端延遲降至全專案最低 `11.4–11.8 ms`、**`FPS` 升至 `55.2–55.6 FPS`**、`>33 ms` 卡頓幀大減 **`-88.9%`**、因 GPU 卡頓導致的扣血徹底歸零（`0 / 22`）。

### 3. 物理與狀態估計：Kalman 濾波、反瞬移門控與免費 CPU 特效感知
原版每幀獨立查表估測相位，一遇到遮擋、角色裙襬反光或高速模式切換就容易劇烈跳變：
- **雙階段相位保護（[phase.py](../components/jump_rope/controller/phase.py)、[kalman_phase.py](../components/jump_rope/controller/kalman_phase.py)）：**
  - `floor` 因果相位門控 + 跨瞬間雙重閃爍記憶（`<=250 ms`），在 144 場離線重播中將 `floor` 相位瞬移從 **`4,397` 次壓低至 `69` 次（`-98.4%`）**。
  - `arc <-> arc_alternate` 同家族 Kalman 相位與頻率連續繼承 + 高空鏡像瞬移過濾（`v02_arc_teleport_hold`）＋ 下墜加速補救（`v02_arc_whip_rescue`）。
- **免費 CPU 轉繩特效（VFX）感知（[turner_vfx.py](../components/jump_rope/turner_vfx.py)）：** 僅針對轉繩NPC手部固定 ROI 做輕量 HSV 統計（幾乎 0 CPU 負荷），辨識 **紅火（急煞減速）** 與 **藍風（加速／技能結束急煞）** Aura 與冷卻計時（`blue_age_ms`）。

### 4. 控制策略突破：徹底破解雙模式陷阱與急煞早落
我們透過數十萬幀真實失敗錄影解剖，抓出原版卡死在 200 分的四個物理盲區並逐一擊破：
- **實證「放開按鍵瞬間起跳（Key-Up Physics）」：** 實測證明遊戲在鬆開按鍵時觸發起跳，且長按 `100–115 ms` 可拉高跳躍滯空並延後落地約 `+75–95 ms`（`h100/h115` 實機累計 **`> 300` 次全數 `100%` 存活**），成功破解高速紅火急煞落地撞繩陷阱。
- **不對稱 `floor HALF_B` 相位反比提前補償（`1/f`）：** 修正遊戲慢速下半圈判定點較早的物理不對稱性，消除慢速連掉兩心的問題。
- **`v05_arc_bw_brake_hold` 藍風餘波急煞防線：** 針對 `diag_37..38` 佔 28% 失誤的「藍風結束頂端急煞早落」，在 `blue_age_ms >= 450 ms` 且繩仍位於頂端（`y_top <= 0.15`）時閉迴路暫緩起跳，實機取得 **`81 / 81 (100%)` 完美過關率**。
- **反重複鎖死狀態機（FSM，[fsm_policy.py](../components/jump_rope/controller/fsm_policy.py)）：** 144 場重播中將原版 **1,551 次錯誤雙跳預約** 降至 **`0` 次**。

### 5. 跨硬體通用化、擷取備援與新版介面（V0.0 & V0.6）
為了讓不同配備的玩家下載後也能穩定拿高分：
- **自動端到端延遲補償（`AutoLatencyCompensator`，[timing_control.py](../components/jump_rope/timing_control.py)）：** 依據每台電腦實測的 `control_ms`、採樣半週期 `0.5 * dt_ms` 與擷取後端延遲偏差（`DXGI 0 ms` vs `MSS/Screen +6 ms`）動態平滑補償起跳時機，協助不同 GPU 適配起跳基準（可於 UI 一鍵開關；目前實機破 `999` 仍需搭配 NVIDIA TensorRT）。
- **DXGI 多顯卡探測 + `MssCapture` 自動降級（[vision.py](../components/jump_rope/vision.py)）：** 解決筆電雙顯卡（iGPU 驅動螢幕、dGPU 跑遊戲）造成的 DXGI 初始化失敗，並提供 `Auto / TensorRT / DirectML` 手動切換。
- **環境一鍵健檢與介面升級（[preflight.py](../components/jump_rope/preflight.py)、[main_ui.py](../components/jump_rope/main_ui.py)）：** 開局前自動檢查 16:9 視窗比例、是否位於主螢幕、系統管理員權限是否與遊戲一致（防 Windows UIPI 靜默擋點擊）、HDR/護眼濾鏡提醒，加上即時 FPS / 延遲監控條與「首次編譯 TensorRT 需等 4–8 分鐘」友善提示（完整支援六國語言）。

---

## 三、開源與引用聲明（AGPL-3.0）

- 本專案跳繩核心與衍生 YOLO 權重沿用上游規範，採用 **AGPL-3.0-only** 授權（詳見 `LICENSES.md` 與 `components/jump_rope/NOTICE.md`）。
- 公開發布至 GitHub 時請明確標註：**本專案改作並最佳化自 `harrykuang-dev/Holodori-Auto`（跳繩模組原源自 `HoppinRope`）**，保留原始版權聲明、對應授權文件與技術改進說明。
