# Holodori Auto Jumper（ホロボム 大なわとび最適化版）

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper（`v1.0.0`）** は、*hololive Dreams* のミニゲーム「大なわとび（Hoppin' Rope）」向けに精度と低遅延を追求した Windows 用自動ジャンプツールです。原作者によるオープンソースプロジェクト [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)（`v1.3.3`）をベースにフォークし、大幅な最適化を行っています。

遮蔽耐性のファインチューニング、ロスレス `384×640` 矩形推論、CUDA Graph 単一サブミッション、物理制御ステートマシンの刷新により、**NVIDIA GPU + TensorRT FP16 + CUDA Graph** 環境での実機平均スコアをオリジナル版の `~151–278` から **平均 `800.50` / 中央値 `868.0`** まで引き上げ、**公式カンスト `999` 達成率 `50.0%`（ハート 1～2 残し）** を記録しました。

> **重要なハードウェア・スコアに関する注意：**
> - **`999` 達成（平均 `800.50`）は「NVIDIA GPU + TensorRT 追加パック（`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`）」環境でのみ検証されています。**
> - **DirectML**（AMD / Intel GPU、または TensorRT 未導入の NVIDIA GPU）は**基本互換モード**として Python 不要で動作しますが、高スコア帯での推論遅延・ジッターにより、実機スコアは **`100` 点台程度**にとどまります。

---

## 実機ベンチマーク比較

測定環境：RTX 4050 Laptop（**TensorRT FP16 + CUDA Graph**、1080p ウィンドウ表示、デフォルト設定 `Timing = 0`、開発者モード記録有効）：

| バージョン | 奏（Kanade）平均 / 最高 | ロボ子さん 平均 / 最高 | 合計平均 / 中央値 | `999` カンスト率 | 主な改善ポイント |
| :--- | :---: | :---: | :---: | :---: | :--- |
| オリジナル基準 (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | 二重ジャンプや減速時の早着地が多発 |
| **V1.0.0 (`V0.5.1` コア + `V0.6` UI)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` が `>= 621`**、**`55.2–55.6 FPS`**、**GPU 遅延落ち `0` 回** |

`v1.3.3` から `v1.0.0` までの全実験ログ・失敗フレーム分析・技術詳細はこちら：
- [上流版からの主な改善点まとめ（繁体字中国語）](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [実機ベンチマーク一覧（Benchmark）](docs/BENCHMARK.md)
- [実験ログ（Experiments）](docs/EXPERIMENTS.md)
- [失敗解析レポート（Failure Analysis）](docs/FAILURE_ANALYSIS.md)
- [更新履歴（CHANGELOG）](CHANGELOG.md)

---

## オリジナル版からの5大強化ポイント

1. **大ボウル・煙エフェクト耐性 ＋ ロスレス `384×640` 矩形モデル（計算量 `-39.6%`）**
   - 巨大ボウルや濃煙でロープが隠れる場面をリークなしで追加学習し、難所テストでの未検出／枠縮小を **`-66.7%`**、ロボ子さん失敗区間の未検出を 32 回から **1 回（`-96.9%`）** まで削減しました。
   - 正方形 `640×640` 入力の上下 `43.75%` を占めていた無効なグレー余白を削り、**`384×640` 矩形入力**へ変更。ロープと黄マーカーの実ピクセル解像度を一切落とさず、DirectML 推論速度を **`37.7%`（`12.07 -> 7.52 ms`）** 高速化しました。
2. **TensorRT CUDA Graph 単一サブミッション（WDDM 遅延の解消）**
   - `ctypes` のみを用いて（`torch` 不要）`HtoD -> 正規化 -> execute_async_v3 -> DtoH` を 1 つの CUDA Graph（`cuGraphLaunch`）に記録。実機ゲーム併走時の推論遅延を `6.4 -> 4.3 ms (-33%)`、`>33 ms` コマ落ちを **`-88.9%`** 削減し、GPU 詰まりによるミスを **`0 / 22`** に抑えました。
3. **Key-Up 物理ハイジャンプ＆急ブレーキ対策（`v05_arc_bw_brake_hold`）**
   - キーを「離した瞬間」にジャンプするゲーム物理を実証し、`100–115 ms` ホールドによるハイジャンプで赤炎ギミックの減速トラップを突破。さらに `1/f` 非対称 `floor HALF_B` 補正、Kalman 同系統位相継承、青風終了直後の頂上急ブレーキ対策により実機 **`81 / 81`（100%）** 回避を達成しました。
4. **他環境向けの自動補正と新 UI**
   - **自動遅延補正（`AutoLatencyCompensator`）**：PC ごとの制御処理時間とキャプチャー方式（`DXGI` / `MSS`）を自動計測してタイミングを平滑補正します。
   - **環境チェック（`Env Check`）**：GPU バックエンド、16:9 ゲームウィンドウとメインモニター配置、管理者権限の一致（UIPI ブロック防止）、HDR／夜間モードのオフ推奨を開局前に確認できます。
   - `自動 / TensorRT / DirectML` の手動切替、リアルタイム FPS／遅延表示、6 言語 UI に対応しています。

---

## クイックスタート（インストール不要 `.exe` 版・通常利用向け）

1. 右側の **[Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest)** から `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip` をダウンロードします。
2. **フォルダ全体**を解凍してください（`Holodori-Auto-Jumper.exe` 単体で移動せず、同じフォルダの `_internal/` を残してください）。
3. **NVIDIA GPU で `999` を狙う場合（必須・強く推奨）：TensorRT 追加パックを導入**
   - 同じ [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) ページから `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip` をダウンロードし、`Holodori-Auto-Jumper.exe` と同じフォルダへ展開（`accelerators/tensorrt/` が `.exe` の隣にある状態）して、バックエンドを「自動」または「TensorRT」にします。
   - 初回のみ GPU 用エンジンの構築に **4～8 分**かかります（2 回目以降は即起動）。
4. **AMD / Intel GPU または TensorRT 未導入時（DirectML 基本互換モード）**：
   - `Holodori-Auto-Jumper.exe` をそのまま起動すると内蔵 **DirectML** で動作しますが、高速域の推論遅延により実測スコアは **`100` 点台程度**になります（`999` 保証対象外）。「自動遅延補正」はオンのままにし、必要に応じてジャンプタイミングを早め（`-10`～`-30 ms`）に調整してみてください。
5. UI 右下の **「環境チェック」** で正常を確認し、*hololive Dreams* のなわとび画面に入って **「開始」**（または `F8`）を押してください。

> **キャラクター選びのヒント：** 頭上の黄色の三角マーカーを隠す**高い帽子や大きな頭飾りのないキャラ**をおすすめします（**音乃瀬奏**、**ロボ子さん** で `999` 達成を確認済み）。Windows HDR・夜間モード・GPU カラーフィルターはオフにしてください。

---

## ソースコードから実行（`.py` 版）＆ ビルド

**Windows 10/11 x64** と **Python 3.13** が必要です：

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

### 単体 `.exe` をビルドする
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

### テストを実行する
```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location components/jump_rope
python -m pytest -q -m "not gui"
python -m pytest -q -m gui
```

---

## UI オプションの説明

- **環境チェック（Env Check）**：GPU バックエンド、16:9 ウィンドウ比率、メインモニター配置、ゲームとツールの権限一致（ゲームを管理者実行している場合はツールも管理者実行が必要）を確認します。
- **自動遅延補正（Auto Latency）**：**既定でオンのまま**にしてください。PC ごとの遅延に合わせて自動補正を行います（DirectML での高速域は遅延の影響を受けやすく、通常 `100` 点台程度で頭打ちになるため必要に応じて手動スライダーも併用してください）。手動スライダーのみで固定調整したい場合のみオフにしてください。
- **開発者モード（Developer Mode）**：**通常プレイ時はオフ**を推奨します（録画・JSON 保存による負荷が増えます）。不具合報告や原因調査時のみオンにしてください。データはローカルの `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions` のみに保存され、自動送信は一切行われません。

---

## 謝辞とライセンス

本プロジェクトの土台となるオリジナルの自動なわとびツールを開発・公開してくださった **harrykuang-dev** 氏に深く感謝いたします。
- **オリジナルプロジェクト：** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **ベース検出モデル：** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics)（AGPL-3.0）
- **ゲームの権利表記：** *hololive Dreams* © COVER / © QualiArts, Inc.（本リポジトリのライセンス対象外）

本リポジトリのジャンププログラム本体・コントローラー・学習／エクスポートツールおよび派生 YOLO 重みファイルは **AGPL-3.0-only** でライセンスされています。詳細は [`LICENSES.md`](LICENSES.md)、[`components/jump_rope/LICENSE`](components/jump_rope/LICENSE)、[`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md) をご覧ください。
