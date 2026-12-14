# Holodori Auto Jumper（蹦蹦大跳绳优化版）

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper（`v1.0.0`）** 是专为《hololive Dreams》小游戏“蹦蹦大跳绳（Hoppin' Rope）”打造的高精度、低延迟 Windows 自动跳绳工具。本项目分叉并深度优化自原作者开源的 [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)（`v1.3.3`）。

通过模型抗遮挡微调、无损 `384×640` 矩形推理、CUDA Graph 单次提交与物理状态机升级，在 **NVIDIA 显卡搭配 TensorRT FP16 + CUDA Graph** 下，实机平均分数从上游的 `~151–278` 分大幅提升至 **总平均 `800.50` 分 / 中位数 `868.0` 分**，并达成 **官方 `999` 分封顶达成率 `50.0%`（保留 1–2 颗爱心）**。

> **重要硬件与分数提醒：**
> - **达到 `999` 封顶（均分 `800.50`）目前仅于“NVIDIA 显卡 + TensorRT 加速包（`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`）”验证达成。**
> - **DirectML**（AMD / Intel 显卡，或未安装 TensorRT 加速包的 N 卡）属于**基础兼容模式**（开箱即跑），但受限于高分段绳速下的推理延迟与帧率抖动，实测分数多落在 **`100` 多分左右**。

---

## 实机成绩对比

测试环境：RTX 4050 Laptop（**TensorRT FP16 + CUDA Graph**、1080p 窗口化游戏、默认 `Timing = 0`、开启开发者模式录制）：

| 版本阶段 | Kanade（小鸡）均分 / 最高 | Roboco 均分 / 最高 | 10 局总平均 / 中位数 | `999` 满分率 | 关键实机表现 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| 上游基准 (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | 易双连跳与减速早落 |
| **V1.0.0 (`V0.5.1` 核心 + `V0.6` 界面)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` 场次 `>= 621`**、**`55.2–55.6 FPS`**、**`0` 次卡顿死** |

完整从 `v1.3.3` 一路演进至 `v1.0.0` 的实验数据、失败帧解剖与算法原理均已整理公开，欢迎参考：
- [从上游到目前的核心演进总览（繁中）](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [完整实机基准测试记录（Benchmark）](docs/BENCHMARK.md)
- [算法实验与对照日志（Experiments）](docs/EXPERIMENTS.md)
- [实机失败帧解剖报告（Failure Analysis）](docs/FAILURE_ANALYSIS.md)
- [版本变更日志（CHANGELOG）](CHANGELOG.md)

---

## 相较上游的五大核心改进

1. **抗巨碗／浓烟微调 + 无损 `384×640` 矩形模型（`-39.6%` 计算量）**
   - 针对转绳角色施放“巨型碗”与“浓白烟雾”遮挡场景进行零泄漏微调，盲测困难组漏检／缩框减少 **`66.7%`**、Roboco 失误窗漏检从 32 次降至 **1 次（`-96.9%`）**。
   - 去除正方形 `640×640` 上下高达 `43.75%` 的无效灰边，改用 **`384×640` 矩形输入**，保持绳子与黄标实际像素分辨率 100% 无损，同时让 DirectML 推理加速 **`37.7%`（`12.07 -> 7.52 ms`）**。
2. **TensorRT CUDA Graph 单次提交管线（消除 WDDM 抢调度卡顿）**
   - 通过纯 `ctypes` 将 `HtoD -> GPU 归一化 -> execute_async_v3 -> DtoH` 录制为单一 CUDA Graph（`cuGraphLaunch`，无需 `torch`），实机与游戏并行推理延迟由 `6.4 -> 4.3 ms (-33%)`、`>33 ms` 卡顿帧大减 **`-88.9%`**、因 GPU 卡顿造成的掉血降至 **`0 / 22`**。
3. **Key-Up 物理高跳与急刹对策（`v05_arc_bw_brake_hold`）**
   - 实证游戏为“松开按键瞬间起跳”，引入 `100–115 ms` 长按高跳破解红火加速减速陷阱；搭配 `1/f` 不对称 `floor HALF_B` 提前补偿、Kalman 同家族相位继承、以及针对“蓝风结束顶端急刹”的闭环防线（实机 `81 / 81` 次 **100% 过关**）。
4. **跨硬件泛用化与新版操作界面**
   - **自动延迟补偿（`AutoLatencyCompensator`）**：自动测量不同电脑的控制耗时与捕获方式（`DXGI` vs `MSS`）并平滑修正节拍，协助各类硬件对齐起跳基准。
   - **一键环境体检（`环境体检`）**：开局前检查显卡后端／TensorRT 缓存、16:9 窗口与主屏幕位置、管理员权限一致与否（防 UIPI 拦截点击），并提醒关闭 HDR／夜间模式。
   - 支持手动切换 `自动 / TensorRT / DirectML` 后端、实时 FPS／延迟监控条与六国语言界面。

---

## 快速开始（免安装 `.exe` 版，普通玩家推荐）

1. 前往右侧 **[Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest)** 下载 `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip`。
2. 将**整个文件夹完整解压**（请勿只单独移动 `.exe`，需保留同层的 `_internal/` 文件夹）。
3. **NVIDIA 显卡冲 `999` 必装／强烈推荐：加装 TensorRT 加速包**
   - 请从同一个 [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) 页面下载 `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`，解压覆盖进 `Holodori-Auto-Jumper.exe` 同级文件夹（确保 `accelerators/tensorrt/` 位于 `.exe` 旁边），并保持后端为“自动”或“TensorRT”。
   - 首次启动 TensorRT 需编译当前显卡缓存引擎，约需等待 **4–8 分钟**（完成后以后均秒开）。
4. **AMD / Intel 显卡或未装 TensorRT 的 N 卡（基础 DirectML 兼容模式）**：
   - 直接双击 `Holodori-Auto-Jumper.exe` 即可通过内置 **DirectML** 免装 Python 运行；但受限于高分段推理延迟，目前实测分数多停在 **`100` 多分左右**（非 `999` 性能保证）。建议保持 **“自动延迟补偿”** 开启，并可视情况把 **“起跳时机”** 调早（例如 `-10` ~ `-30 ms`）微调。
5. 开局前先点击界面的 **“环境体检”** 确认全部绿灯，进入《hololive Dreams》跳绳界面后点击 **“开始”**（或按 `F8`）即可。

> **角色选用建议：** 请选用**头顶没有高帽或垂饰遮挡黄色三角形标记**的角色（实测 **奏 Kanade**、**萝卜子 Roboco-san** 均可突破 999），并建议关闭 Windows HDR、夜间模式和显卡滤镜。

---

## 从源码运行（`.py` 版）与自行打包

需使用 **Windows 10/11 x64** 与 **Python 3.13**：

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

> 提示：`requirements.txt` 中的 `ddddocr` 会连带安装 CPU 版 `onnxruntime`，因此务必紧接着执行 `--force-reinstall --no-deps onnxruntime-directml==1.24.4` 恢复 DirectML 支持。

### 自行打包跳绳专用免安装 `.exe`
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

### 运行完整测试套件
```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location components/jump_rope
python -m pytest -q -m "not gui"
python -m pytest -q -m gui
```

---

## 界面选项与高级说明

- **环境体检（Env Check）**：快速检查 GPU 后端、游戏窗口比例（建议 16:9 如 `1280×720` 或 `1920×1080`）、主屏幕位置及 Windows 权限一致性（游戏若以管理员运行，本工具也需以管理员运行）。
- **自动延迟补偿（Auto Latency）**：**建议保持开启（默认）**。自动根据当前设备与捕获方式的延迟进行平滑校准，协助适配不同硬件环境（若使用 DirectML 跑高分段，仍可视手感微调起跳时机，实测多落在 `100` 多分）。仅当你希望纯靠上方滑块固定提前/推迟毫秒数时再关闭。
- **开发者模式（Developer Mode）**：**日常游玩请保持关闭**（开启会持续编码保存截图并增加 CPU/磁盘负担）。仅在需要反馈 Bug 或进行失误分析时勾选，数据仅保存在本地 `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions` 并打包 `diagnostics.zip`，绝不会自动上传任何数据。

---

## 开源致谢与许可声明

衷心感谢 **harrykuang-dev** 创建并开源了奠定本项目基础的原始跳绳自动化项目：
- **原始跳绳项目：** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **视觉模型基础：** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics)（AGPL-3.0）
- **游戏著作权：** 《hololive Dreams》相关画面与角色权利归属 © COVER / © QualiArts, Inc.，不受本项目许可变更影响。

本项目之跳绳程序本体、控制器、训练与导出工具及衍生 YOLO 权重均依上游规范采用 **AGPL-3.0-only** 许可发布。详细许可与来源清单请参阅 [`LICENSES.md`](LICENSES.md)、[`components/jump_rope/LICENSE`](components/jump_rope/LICENSE) 与 [`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md)。
