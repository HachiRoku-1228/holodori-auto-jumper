# Holodori Auto Jumper (홀로라이브 드림즈 자동 줄넘기 최적화판)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper (`v1.0.0`)** 는 *hololive Dreams* 의 미니게임 **점핑 로프 (Hoppin' Rope)** 를 위한 고정밀·저지연 Windows 자동 점프 프로그램입니다. 원작 오픈소스 프로젝트 [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto) (`v1.3.3`) 에서 포크하여 대대적으로 최적화했습니다.

가림(오클루전) 대응 파인튜닝, 무손실 `384×640` 직사각형 추론, CUDA Graph 단일 제출, 물리 기반 제어 상태 머신 개선을 통해 **NVIDIA GPU + TensorRT FP16 + CUDA Graph** 환경에서 실기 평균 점수를 원본 `~151–278` 점에서 **전체 평균 `800.50` / 중앙값 `868.0`** 으로 끌어올렸으며, **공식 상한 `999` 점 달성률 `50.0%` (하트 1–2개 유지)** 를 달성했습니다.

> **중요 하드웨어 및 점수 안내:**
> - **`999` 점 달성(평균 `800.50`)은 현재「NVIDIA GPU + TensorRT 추가 팩(`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`)」환경에서만 검증되었습니다.**
> - **DirectML**(AMD / Intel GPU, 또는 TensorRT 미설치 NVIDIA GPU)은 Python 없이 실행되는 **기본 호환 모드**이지만, 고속 구간에서의 추론 지연 및 프레임 지터로 인해 실측 점수는 약 **`100+` 점 수준**에 머뭅니다.

---

## 실기 벤치마크 요약

측정 환경: RTX 4050 Laptop (**TensorRT FP16 + CUDA Graph**, 1080p 창 모드 게임, 기본값 `Timing = 0`, 개발자 모드 기록 활성):

| 버전 | 카나데 평균 / 최고 | 로보코 평균 / 최고 | 종합 평균 / 중앙값 | `999` 만점률 | 주요 성과 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| 원본 기준 (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | 이중 점프 및 감속 조기 착지 빈발 |
| **V1.0.0 (`V0.5.1` 코어 + `V0.6` UI)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` 판 `>= 621`**, **`55.2–55.6 FPS`**, **GPU 지연 탈락 `0`회** |

`v1.3.3` 부터 `v1.0.0` 까지의 전체 실험 및 실패 분석 문서는 아래에서 확인할 수 있습니다:
- [원본 대비 주요 개선 총정리 (번체 중문)](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [실기 벤치마크 기록 (Benchmark)](docs/BENCHMARK.md)
- [실험 로그 (Experiments)](docs/EXPERIMENTS.md)
- [실패 프레임 분석 보고서 (Failure Analysis)](docs/FAILURE_ANALYSIS.md)
- [변경 내역 (CHANGELOG)](CHANGELOG.md)

---

## 원본 대비 5대 핵심 개선

1. **거대 그릇·연기 가림 미세조정 + 무손실 `384×640` 직사각형 모델 (`-39.6%` 연산량)**
   - 줄을 돌리는 캐릭터의 대형 그릇·짙은 연기 가림을 데이터 누수 없이 재학습해 블라인드 난제 미검출·축소를 **`-66.7%`**, 로보코 실패 구간 미검출을 32회에서 **1회 (`-96.9%`)** 로 줄였습니다.
   - 정사각형 `640×640` 입력 상하 `43.75%` 의 불필요한 회색 여백을 제거한 **`384×640` 직사각형 모델**로 전환하여 화질 손실 없이 DirectML 추론 속도를 **`37.7%` (`12.07 -> 7.52 ms`)** 단축했습니다.
2. **TensorRT CUDA Graph 단일 제출 파이프라인**
   - `torch` 의존성 없이 순수 `ctypes` 로 `HtoD -> 정규화 -> execute_async_v3 -> DtoH` 를 단일 CUDA Graph (`cuGraphLaunch`) 로 캡처하여 WDDM 컨텍스트 전환 병목을 해소했습니다 (`6.4 -> 4.3 ms [-33%]`, `>33 ms` 프레임 드랍 **`-88.9%`**, GPU 스톨 실수 **`0 / 22`**).
3. **Key-Up 물리 하이점프 & 급정거 방어 (`v05_arc_bw_brake_hold`)**
   - 키를 떼는 순간 점프가 발동하는 물리 특성을 규명해 `100–115 ms` 홀드 하이점프로 붉은 불꽃 감속 함정을 돌파했고, `1/f` 비대칭 `floor HALF_B` 보정 및 푸른 바람 종료 직후 상단 급브레이크 방어(`81 / 81`, **100%** 생존)를 구현했습니다.
4. **타 환경 범용화 & 업그레이드된 UI**
   - **자동 지연 보정 (`AutoLatencyCompensator`)**: PC 별 제어 지연과 캡처 백엔드 (`DXGI` / `MSS`) 를 자동 측정해 타이밍을 보정합니다.
   - **환경 점검 (`Env Check`)**: GPU 백엔드, 16:9 창 비율 및 주 모니터 위치, 관리자 권한 일치(UIPI 입력 차단 방지), HDR/야간 모드 해제 여부를 시작 전에 점검합니다.
   - `자동 / TensorRT / DirectML` 선택 드롭다운, 실시간 FPS/지연 모니터링 바, 6개국어 UI를 지원합니다.

---

## 빠른 시작 (무설치 `.exe` 버전 — 일반 사용자 권장)

1. 오른쪽 **[Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest)** 에서 `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip` 을 다운로드합니다.
2. **전체 폴더의 압축을 해제**하세요 (`Holodori-Auto-Jumper.exe` 와 `_internal/` 폴더가 함께 있어야 합니다).
3. **NVIDIA GPU (`999` 점 달성 시 필수 / 강력 권장): TensorRT 추가 팩 설치**
   - 같은 [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) 페이지에서 `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip` 을 받아 `Holodori-Auto-Jumper.exe` 가 있는 폴더에 압축 해제하세요(`accelerators/tensorrt/` 가 `.exe` 옆에 위치). 백엔드는 「자동」 또는 「TensorRT」를 유지합니다.
   - 첫 실행 시 현재 GPU용 엔진 컴파일에 **4~8분**이 소요되며 이후 즉시 실행됩니다.
4. **AMD / Intel GPU 또는 TensorRT 미설치 환경(DirectML 기본 호환 모드)**:
   - `Holodori-Auto-Jumper.exe` 를 바로 실행하면 내장 **DirectML** 로 동작하지만, 고속 구간 추론 지연으로 인해 실측 점수는 약 **`100+` 점 수준**에 머뭅니다(`999` 보장 대상 외). **「자동 지연 보정」** 은 켜 둔 상태로 두고, 필요 시 점프 타이밍을 조금 더 이르게(`-10`~`-30 ms`) 조절해 보세요.
5. UI 의 **「환경 점검」** 으로 정상 상태를 확인한 뒤 게임 줄넘기 화면에서 **「시작」** (또는 `F8`) 을 누르세요.

> **캐릭터 선택 팁:** 머리 위 노란 삼각형 마커를 가리는 **큰 모자나 높은 장식이 없는 캐릭터**를 권장합니다(카나데·로보코 `999` 검증 완료). Windows HDR, 야간 모드, GPU 색상 필터는 꺼 두세요.

---

## 소스 코드로 실행 (`.py`) 및 빌드

**Windows 10/11 x64** 및 **Python 3.13** 이 필요합니다:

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

### 단독 `.exe` 빌드
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

### 테스트 실행
```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location components/jump_rope
python -m pytest -q -m "not gui"
python -m pytest -q -m gui
```

---

## UI 옵션 안내

- **환경 점검 (Env Check)**: GPU 백엔드, 16:9 게임 창, 주 모니터 여부, 게임과 프로그램의 권한 일치를 확인합니다.
- **자동 지연 보정 (Auto Latency)**: **기본 켜짐 상태를 권장**합니다. PC 환경별 지연에 맞춰 자동 보정합니다(단, DirectML 고속 구간은 추론 지연 영향으로 보통 `100+` 점 수준에 머물며 필요 시 수동 조절을 병행하세요). 수동 슬라이더 값만 고정해 사용하려면 끄세요.
- **개발자 모드 (Developer Mode)**: **일반 플레이 시 꺼 두세요** (스크린샷 및 JSON 저장으로 부하가 증가합니다). 버그 제보나 실패 분석 시에만 켜면 `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions` 에만 로컬 저장되며 자동 업로드되지 않습니다.

---

## 감사 인사 및 라이선스

본 프로젝트의 토대가 된 원본 자동 줄넘기 오픈소스를 제작·공개해 주신 **harrykuang-dev** 님께 깊이 감사드립니다:
- **원본 프로젝트:** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **기반 탐지 모델:** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics) (AGPL-3.0)
- **게임 저작권:** *hololive Dreams* © COVER / © QualiArts, Inc. (본 저장소 라이선스 적용 제외)

본 저장소의 줄넘기 프로그램, 컨트롤러, 학습/내보내기 도구 및 파생 YOLO 가중치는 **AGPL-3.0-only** 를 따릅니다. 자세한 내용은 [`LICENSES.md`](LICENSES.md), [`components/jump_rope/LICENSE`](components/jump_rope/LICENSE), [`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md) 를 참고하세요.
