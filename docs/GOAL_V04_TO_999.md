# GOAL: Hoppin' Rope 自主迭代開發規範（V0.3 → V0.4 → 999 滿分）

> **用途：** 本文件為後續使用 `/goal` 或新對話接手迭代時的標準執行藍圖，確保每一輪都能以嚴謹數據驅動、無過擬合地將 *hololive Dreams* 跳繩機器人推進至 999 次封頂。

---

## 一、北極星目標與里程碑

- **主攻角色：** **Otonose Kanade**（衝擊官方 999 封頂，單局約 14 分鐘／零失誤或 `<= 2` 失誤）。
- **抗壓對照組：** **Roboco-san**（深色外觀＋重度遮擋壓力測試）。
- **階段驗收門檻：**
  - **V0.3（目前待實機 Phase B.7）：** 5–10 局實機均分 **`>= 500–750`**，顯著降低藍風加速晚跳、紅火煞車落地撞繩與超高速 `arc` 翻轉漏跳。
  - **V0.4：** 10 局實機均分 **`>= 750–900`**（補齊 GOD 級巨碗＋濃煙視覺感知與長局診斷容量）。
  - **V1.0：** **20 局實機連測，`999` 封頂達成率 `>= 90%`**（達成後再依使用者需求進行 UI 改版與一鍵啟動器整理）。

---

## 二、專案路徑與隔離工具鏈（固定不變）

- **開發工作區（Branch `feature/jump-rope-optimization`）：** `D:\Holodori_JumpingRope\hoppin-rope-opt`
- **唯讀參考對照（嚴禁修改）：** `D:\Holodori_JumpingRope\Holodori-auto-reference`
- **實機診斷與錄影資料夾：** `D:\Holodori_JumpingRope\Holodori-videos`
- **Python 執行檔：** `D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe`（Windows 11 + RTX 4050，使用 `onnxruntime-directml` + `tensorrt`；沒有 `torch`）
- **Git 執行檔：** `D:\Holodori_JumpingRope\.tools\mingit\cmd\git.exe`
- **單元測試指令（於 PowerShell 執行）：**
  ```powershell
  Set-Location D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope
  $env:PYTHONPATH = 'D:\Holodori_JumpingRope\hoppin-rope-opt'
  D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe -m pytest -q
  ```
- **全量離線 A/B 重播指令：**
  ```powershell
  Set-Location D:\Holodori_JumpingRope\hoppin-rope-opt
  D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe -u .\tools\replay_ab.py --policies baseline v02 --workers 8
  ```

---

## 三、硬性約束與防過擬合紀律

1. **禁止為了單一分數段犧牲整體穩定度或出現過擬合：** 優先依據物理不變量與遊戲官方視覺訊號（如 `turner_vfx`、運動學連續性），每一項改動都必須經過全量歷史局重播驗證。
2. **嚴格維護架構與系統邊界：**
   - 不得從零重寫，必須保留 YOLO26n、`tensorrt-fp16`（P50 `8.6 ms`）＋ `onnx-directml` 雙後端、`AGENTS.md` 多程序隔離、`AGPL-3.0` 聲明與開場接管驗證跳躍（`tap_idx=1`）。
   - 嚴禁修改 `Holodori-auto-reference/`、`cooking` / `fishing` / `high_low` / `puka_puka`、全域環境變數或系統驅動；嚴禁安裝 `onnxruntime-gpu`；嚴禁對真實遊戲視窗送出未經核准的測試輸入。
3. **階段性 UI 凍結：** 在分數穩定跨過里程碑之前不改動 UI 排版，僅在演算法達標後再統一改版。
4. **語言規範：** 所有回報一律使用**繁體中文**，程式碼符號與技術專有名詞保留英文，檔案路徑附帶 `file:///` 可點擊連結。

---

## 四、標準閉環迭代流程（每次實機匯出後依序執行）

### Phase 1：全量實機鑑識與歸因（Data-Driven Forensics）
1. 掃描新增 `diagnostics.json` 與 `failure-window/*.jpg` / `screenshots/*.jpg`，擷取每局真實 HUD 分數（建立拼圖確認數字，不只看點擊數）。
2. 將該批所有 `heart_loss` 與 `round_end` 整理成 100% 覆蓋的失誤柏拉圖（Pareto），區分：
   - **VFX / 變速類：** `turner_vfx`（`red_fire` / `blue_wind`）是否及時觸發、`55 ms` 高跳或 `-3 ms` 修剪是否命中、是否有跨循環滯空衝突；
   - **相位追蹤類：** `arc <-> arc_alternate` 切換、`floor` 跳變、`adaptive_freq` 追頻滯後或過衝；
   - **重度遮擋類：** 巨碗＋濃煙導致 `rope_xyxy=None` 或 `marker_xyxy=None` 連續漏檢。

### Phase 2：選擇最高槓桿的非過擬合升級
- **V0.3.x（微調與資料校準，如實機仍見調參空間）：**
  - 利用首次帶 `turner_vfx` 實機紀錄的 `diagnostics.json` 校準 `TurnerVfxDetector` 門檻（`latch_ms`、`red_fire_hold_ms`、`blue_wind_hold_trim_ms`、`adaptive_freq` 加速門檻）與 `v02_kalman_mode_flip_rescue` 邊界。
- **V0.4（突破 750 → 999 的關鍵結構升級）：**
  - **GOD 級巨碗＋濃煙視覺強化：** 實測已證實 `tensorrt-fp16` 與 `DirectML-FP32` 對濃煙漏檢率完全相同（`17/120` 共同漏檢），治本之道是蒐集 `Holodori-videos` 歷史重度遮擋截圖進行資料增強微調 YOLO26n，再重新匯出成 `rope.fp16.onnx`（維持 TensorRT FP16 `< 9 ms` 推論下大幅壓低濃煙漏檢與縮框）。
  - **調高長局診斷容量：** 當均分突破 `550–600` 時，調高 `session_diagnostics.py` 的 `trace_limit` / `ISSUE_LIMIT`（涵蓋 `999` 跳完整 ~50,000 幀，不截斷離線重播資料）。
- **V1.0（999 穩態壓測與 UI 改版）：**
  - 跑滿 20 局連測驗證 `>= 90%` 封頂率；可視需求啟用 `ring_diagnostics.py` 輕量長跑模式；最後依使用者需求進行 UI 介面與啟動器升級。

### Phase 3：強制離線回歸閘門（Gate — 全數通過始可交付）
1. 執行單元測試 `pytest -q`，必須 **`0 failed`**，並為每個新修復補齊迴歸單元測試。
2. 執行全量 `tools/replay_ab.py --policies baseline v02 --workers 8`，必須同時滿足：
   - `early_floor = 0`、`early_arc = 0`、`dt < 350 = 0`
   - `floor_tp <= 20`、`wipes` 不退化、`max_cpu95 <= 2.5 ms`
   - 近代實機軌跡（`diag_21`+）`match >= 95%`，目標失誤視窗確實獲得拯救。

### Phase 4：文件同步與乾淨提交
1. 更新 `CHANGELOG.md` 與 `docs/`（`BENCHMARK.md`、`FAILURE_ANALYSIS.md`、`EXPERIMENTS.md`、`PROGRESS.md`、`NEXT_TASK.md`），所有數據必須與實際輸出逐字一致。
2. 於 `feature/jump-rope-optimization` 分支提交乾淨 commit（排除臨時暫存與 `analysis_out/replay_ab.json`），確認 `git status` 乾淨後，交付下一批實機測試指引。
