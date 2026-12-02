# GOAL: Hoppin' Rope 自主迭代開發規範（V0.3.2 → V0.4 抗遮擋微調 → V1.0 999 滿分）

> **用途：** 本文件為搭配 `/goal` 指令執行長時程自主研發與迭代的完整目標規格書。所有路徑、工具鏈、安全邊界、資料管線與驗收閘門皆已針對目前實測狀態（V0.3.2 commit `799fea8`）校準完畢，旨在零過擬合的前提下將 *hololive Dreams* 跳繩機器人從 `438.9` 均分／`831` PB 推進至 **V0.4（`>= 750–900`）→ V1.0（`>= 90%` 達成 999 官方封頂）**。

---

## 一、現況基線與北極星目標

- **主攻角色：** **Otonose Kanade**（衝擊官方 999 封頂，單局約 14 分鐘／`~50,000` 幀）。
- **抗壓對照組：** **Roboco-san**（深色外觀＋GOD 級重度遮擋壓力測試）。
- **現況基線（V0.3.1 實測 → V0.3.2 `799fea8` 預備完畢）：**
  - **V0.3.1 實測（`diag_25..26`）：** Kanade 均分 **`448.7`**（**歷史新高 `831` PB**，`66.7% >= 300`，`33.3% >= 500`，`16.7% >= 750`）；Roboco 均分 **`424.25`**（**`100% >= 389`**，`25.0% >= 500`）；10 局合計 **`438.9`**。
  - **V0.3.2（`799fea8`，當前 HEAD）：** 已完成 999 長局診斷容量擴充（`24 MB` 壓縮 / `384 MB` 原始 / `60 MB` ZIP 上限，涵蓋 `~78,000` 幀不截斷）、`arc` 同模式反向突變門檻（`residual < -0.11`，離線救援 `112392 F3`）與 `HALF_A` 地板 `80 ms` 晚跳救援（離線救援 `698574`，`HALF_B` 嚴格維持 `110 ms`）；`pytest -q` **`311 passed`**，82 局離線重播 `early_floor=0, early_arc=0, dt<350=0, wipes: 69->18 (-73.9%), floor_tp: 1522->24 (-98.4%)`。
  - **已確認的 400–550 天花板真因：** 算力與推論精度已透過實測排除（`tensorrt-fp16` P50 = `8.59 ms`，且 120 幀失敗截圖測試證實 FP16 與 DirectML-FP32 檢出結果 `103/120` 完全一致、共同漏檢 `17/120`）。剩餘 `diag_26`（`402850 F2`、`076578 F2`、`635292 F1`）的 `HALF_B` 相位落後皆源自 **GOD 級巨碗＋濃煙遮擋導致 YOLO26n 漏檢／縮框**，無法靠純控制時機微調克服。
- **階段驗收目標：**
  - **V0.4（本 `/goal` 首要交付）：** 完成 YOLO26n 巨碗／濃煙抗遮擋微調與雙後端匯出驗證 → 實機目標 10 局均分 **`>= 750–900`**，Kanade `>= 50%` 突破 `750`、顯著降低 Roboco `HALF_B` 遮擋相位滯後。
  - **V1.0：** **20 局實機連測，`999` 官方封頂達成率 `>= 90%`**（達成後再統一解鎖 UI 美化與一鍵啟動器改版）。

---

## 二、專案路徑、隔離工具鏈與安全紅線（固定不變）

- **開發工作區（Branch `feature/jump-rope-optimization`）：** `D:\Holodori_JumpingRope\hoppin-rope-opt`
- **唯讀參考對照（嚴禁修改）：** `D:\Holodori_JumpingRope\Holodori-auto-reference`
- **實機資料語料庫：** `D:\Holodori_JumpingRope\Holodori-videos`（現有 `65` 份 `diagnostics.json`／`82` 有效局／`6,375` 張 `.jpg` 截圖含 `5,243` 張 `failure-window`／`8` 段 `.mp4` 錄影）
- **執行期 `.venv`（嚴禁污染！）：** `D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe`（Windows 11 + RTX 4050 Laptop GPU，含 `onnxruntime-directml==1.24.4` 與 `tensorrt`；**嚴禁在 `.venv` 安裝 `torch` 或 `onnxruntime-gpu`**）
- **獨立訓練環境（V0.4 專用）：** `D:\Holodori_JumpingRope\hoppin-rope-opt\.training-venv`（依 `components/jump_rope/training/requirements.txt` 安裝支援 CUDA 12.x 的 `torch` + `ultralytics` + `onnx`，訓練中間產物一律放在 `training-work/v04/`，兩者皆須保持在 `.gitignore` 中）
- **Git 執行檔：** `D:\Holodori_JumpingRope\.tools\mingit\cmd\git.exe`
- **關鍵既有權重與契約檔：**
  - 來源權重：`components/jump_rope/models/rope.pt`（YOLO26n Detect，類別 `0: visible_rope`, `1: player_marker`，`640x640` letterbox，NMS-free 輸出 `[1, 300, 6]`，門檻 `0.15`；注意 `annotations/` 原始標註資料包未隨 repo 發佈）
  - 匯出與轉換工具：`components/jump_rope/training/export_model.py`、`components/jump_rope/tools/prepare_fp16_model.py`、`components/jump_rope/tools/prepare_directml_model.py`、`components/jump_rope/models/directml-graph.json`、`components/jump_rope/training/recipe.json`
- **硬性禁區與反過擬合經驗守則：**
  1. 嚴禁從零重寫控制器或更換模型架構（維持 YOLO26n + `tensorrt-fp16` / `onnx-directml` + `AGENTS.md` + `AGPL-3.0` + 開場接管驗證跳 `tap_idx=1`）。
  2. 嚴禁修改 `Holodori-auto-reference/`、`cooking`/`fishing`/`high_low`/`puka_puka`、全域環境變數或系統驅動；嚴禁對遊戲視窗送出真實按鍵測試。
  3. **UI 凍結原則：** 分數穩定達標前**絕不修改 UI**。
  4. **禁止重蹈歷史過擬合／退化覆轍：** 不得全域延後 `HALF_B` 超過 `ec=385 ms`、不得重新開啟 `arc_phase_gate_cycles`（V0.2.3 陷阱）、不得開啟單向 `adaptive_freq` 或 Kalman `2.5x beta`（V0.3 頻率棘輪）、不得把持續性的 `red_fire` 靈氣誤當單次急煞車而強制 `55 ms` 長跳（僅在未來有明確需求時才允許考慮「負載／邊緣觸發 onset-edge」實驗）。
  5. 回報一律使用**繁體中文**＋程式碼符號保留英文＋`file:///` 可點擊連結，所有數據必須來自實際工具輸出。

---

## 三、V0.4 自主執行管線（Goal 階段任務清單與硬性退出閘門）

執行 `/goal` 時，請依序推進以下 **Phase 0 → Phase 5**，每階段必須通過退出閘門（Exit Gate）才可進入下一階段；若模型驗證未達標，禁止替換線上 `components/jump_rope/models/rope.*` 檔案：

### Phase 0 — 獨立訓練環境與重度遮擋基準集建置（`training-work/v04/`）
1. 建立 `.training-venv`（Python 3.13 / `.venv` 同基底或系統支援的 CUDA PyTorch 版本）並安裝 Ultralytics / PyTorch CUDA / `onnx`，實測確認 `torch.cuda.is_available() == True`（NVIDIA RTX 4050）。
2. 從 `D:\Holodori_JumpingRope\Holodori-videos`（優先涵蓋 `diag_21..diag_26` 與早期代表局）**依完整場次（Session ID）嚴格切分**，預先鎖定 **Held-Out 評估基準集（嚴禁參與任何訓練或調參）**：
   - **重度遮擋困難集（`>= 150–250` 幀）：** 包含 `402850 / 076578 / 635292 / 977770 / 590842 / 222320` 等巨碗遮擋、綠／白濃煙遮擋與 Roboco 深色低對比樣本，以及數段連續失敗視窗序列。
   - **純淨對照集（`>= 150` 幀）：** 正常無遮擋之 Kanade 與 Roboco 各分數段（`floor`、`arc`、`arc_alternate`）。
   - **負樣本集：** 僅有背景／結算／空轉無繩瞬間，檢驗誤報率（FP）。
3. 先用現有 `models/rope.pt` / `models/rope.fp16.onnx` 跑出完整的 **Baseline Vision Metrics**（檢出率、平均置信度、框寬/高覆蓋率、與 TensorRT FP16 P50/P95 延遲），存於 `training-work/v04/baseline_metrics.json`。

### Phase 1 — 防遺忘「真實錨點 ＋ 物理合成遮擋」資料集建置（`training-work/v04/dataset/`）
因 repo 不含 `annotations/`，必須透過高純度自我蒸餾（Self-Distillation Anchors）＋ 物理真實遮擋合成＋時序偽標籤建構資料集：
1. **高品質乾淨錨點（Clean Anchors，佔總訓練量 ~40%）：** 從**非測試場次**的 `Holodori-videos` 截圖與 `.mp4` 抽幀（涵蓋 Kanade、Roboco、Pekora；低/中/GOD 高分；`floor`/`arc`/`arc_alternate`），使用 `models/rope.pt` 推論並嚴格篩選高置信度且物理幾何合理的 `visible_rope (0)` ＋ `player_marker (1)` 框作為保留原能力之錨點（不讓模型忘記正常表現）。
2. **物理合成巨碗／濃煙遮擋資料（Synthetic Hard-Occlusion Pairs，佔 ~45%）：**
   - 直接從真實 `failure-window` 截圖擷取並整理多樣化的**巨碗局部／完整貼圖**與**綠／白／黃stage-smoke 半透明煙霧層**。
   - 將不同尺度、透明度與位置之巨碗與濃煙隨機疊加在乾淨錨點圖的繩索關鍵段（特別針對 `HALF_B` 低掃段與 `player_marker` 周圍），**Ground Truth 邊界框保留未遮擋時的真實完整物理繩索框與角色標記框**——直接教會 YOLO26n 在半遮擋與霧化下不縮框、不漏檢！
3. **真實時序內插困難樣本（Temporal-Interpolated Real Failure Frames，佔 ~15%）：**
   - 針對真實連續幀中僅短暫漏檢 `1–3` 幀的濃煙／巨碗間隔（前後 `t-1`、`t+1` 高置信存在且相位連續），利用運動學插值產生嚴格篩選後的真實困難框，並輸出抽樣預覽圖（contact sheet）以視覺人工／程式雙重檢查確認無漂移誤標後始納入訓練集。
4. 嚴格檢查 `train` 與 `val`（含 Phase 0 Held-Out）**0 場次洩漏（zero recording group overlap）**與類別標籤格式檢查。

### Phase 2 — 保守低學習率微調（Fine-Tune from `models/rope.pt`）
1. 以 `components/jump_rope/models/rope.pt` 為初始權重（嚴禁從頭訓練），基於 `training/recipe.json` 設定幾何安全參數（`imgsz=640`, `optimizer=AdamW`, `cos_lr=True`, `fliplr=0.0`, `flipud=0.0`, `mosaic=0.0`, `degrees=0.0`, `hsv_h=0.01` —— 保持左右甩繩方向與 ROI 物理空間不反轉）。
2. 採用保守微調學習率與早停策略（如 `lr0=0.0001–0.0002`、`epochs=25–40`、`patience=10`、`batch=8`、`seed=26023`），每次實驗使用全新輸出目錄（`training-work/v04/run_01` 等），比較不同資料配比並擇優。

### Phase 3 — 雙後端匯出與契約校驗
1. 使用 `components/jump_rope/training/export_model.py` 從候選 `best.pt` 匯出未簡化 NMS-free FP32 ONNX（`imgsz=640`, `batch=1`, `dynamic=False`, `simplify=False`, `nms=False`, `opset=17`）。
2. 確認輸出張量形狀維持 `[1, 300, 6]`、類別索引維持 `0=visible_rope` / `1=player_marker`、置信度 `0.15` 閾值分布正常。
3. 以 `components/jump_rope/tools/prepare_fp16_model.py` 生成候選 FP16 圖（保留 FP32 輸入輸出），並以 `prepare_directml_model.py` 對應邏輯生成候選 DirectML 圖（重寫 `/model.23/Mod`，驗證 initializer 數量與內容 100% 一致）。

### Phase 4 — 嚴格量化驗收閘門（全數通過始可升級 `components/jump_rope/models/`）
候選模型必須於**未置換正式檔的隔離評測狀態**下同時滿足以下 4 道硬性閘門，否則退回調整資料／超參：
1. **重度遮擋召回率大幅提升：** Held-Out 巨碗／濃煙困難集之漏檢率顯著下降（目標盲區漏檢數降低 `>= 40%`，且可見框寬/高縮水明顯緩解），同時背景／空場誤報率不惡化。
2. **乾淨畫面零退化：** Held-Out 純淨對照集（Kanade 與 Roboco）檢出率維持 **`>= 99.5%`**，與原始 `rope.onnx` 相較中心 Y 偏差平均 **`< 1.5 px`**、平均 **`IoU >= 0.92`**。
3. **雙後端與推論延遲不失守：**
   - 使用執行期 `.venv` 實測候選引擎（先建置隔離 cache），確認 `tensorrt-fp16` **P50 `< 9.0 ms`（P95 `< 12.0 ms`）**；`onnx-directml` `--check-only` 全圖跑於 GPU（無 CPU fallback）。
4. **端到端控制器＆全量回歸測試：**
   - 將候選模型實際跑在 `402850 / 076578 / 635292 / 977770 / 590842` 的 `failure-window` 連續幀並接入 `V02KalmanPolicy` 驗證 **HMM `HALF_B` 相位滯後確實被消除或提前觸發救援**。
   - 若升級正式模型，同步更新 `tools/prepare_directml_model.py` 的 `SOURCE_SHA256` 與 `models/directml-graph.json`，並確保 `pytest -q`（含 `test_directml_contract.py`）**`0 failed`** 且 82 局 `tools/replay_ab.py`（`early_floor=0, early_arc=0, dt<350=0, min_match>=92%`）全數通過。

### Phase 5 — 安全換裝、完整備份、文件同步與實機驗收準備
1. 在 commit / `docs/` 中明確記錄舊版 `rope.*` SHA256（隨時可 `git checkout` 回滾），正式提交新版 `models/rope.pt`、`rope.onnx`、`rope.fp16.onnx`、`rope.directml.onnx`、`directml-graph.json` 與對應 `prepare_directml_model.py` 契約。
2. 確認 `.training-venv/` 與 `training-work/` 皆不進入 git staged / untracked 污染，完整更新 `CHANGELOG.md` 與 `docs/`（`BENCHMARK.md`、`EXPERIMENTS.md`、`FAILURE_ANALYSIS.md`、`PROGRESS.md`、`NEXT_TASK.md`），提交乾淨 commit 至 `feature/jump-rope-optimization`。
3. 停止並向使用者交付清晰的 **Phase C V0.4 實機測試指引**（`main_ui.py`、`tensorrt-fp16`、時機 `0`、開發者模式 ON；Kanade 6 局 + Roboco 4 局）。

---

## 四、V0.4 實機回測後的 V1.0 999 滿分收尾迴圈

1. 取得使用者 V0.4 實機 10 局後（拜 V0.3.2 `24 MB` 診斷上限所賜，即使打到 `800–999` 也不會再有幀數截斷！），對任何殘餘失誤重新執行 100% 鑑識拆解：
   - 若見明確可修的動態物理缺口（例如僅在 **慢速特效剛亮起的上升緣 onset edge** 發生的個別急煞車——切記不可套用於持續亮燈期間），小步實作並經過全量歷史局重播閘門。
   - 若多數局已可穩定抵達 750–999，整理 `ring_diagnostics.py` 輕量模式與最終穩定參數，跑 **20 局連測驗證 `>= 90%` 達成 999 封頂**。
2. **里程碑收官：** 於 999 達標後，最後執行使用者期望的 **UI 美化與啟動器整理**。
