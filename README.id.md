# Holodori Auto Jumper

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Indonesian](README.id.md)

**Holodori Auto Jumper (`v1.0.0`)** adalah alat lompat otomatis Windows berpresisi tinggi dan latensi rendah untuk minigame lompat tali (*Hoppin' Rope*) di *hololive Dreams*, di-fork dan dioptimalkan secara mendalam dari proyek open-source asli [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto) (`v1.3.3`).

Melalui fine-tuning tahan oklusi, inferensi persegi panjang `384×640` tanpa kehilangan detail, eksekusi tunggal CUDA Graph, dan kontroler berbasis fisika, rata-rata skor langsung pada **GPU NVIDIA (dengan TensorRT FP16 + CUDA Graph)** meningkat dari `~151–278` pada versi asli menjadi **rata-rata `800.50` / median `868.0`**, dengan tingkat pencapaian **batas skor resmi `999` sebesar `50.0%`** (menyisakan 1–2 nyawa).

> **Catatan Penting Perangkat Keras & Skor:**
> - **Skor `999` (`800.50` rata-rata) saat ini hanya terverifikasi pada GPU NVIDIA dengan paket akselerasi TensorRT (`Holodori-Auto-Jumper-v1.0.0-tensorrt.zip`).**
> - **DirectML** (GPU AMD / Intel, atau NVIDIA tanpa paket TensorRT) berfungsi sebagai **mode kompatibilitas dasar** tanpa instalasi Python, tetapi karena latensi inferensi dan jitter pada kecepatan tinggi, skor langsung umumnya bertahan di sekitar **`~100+`**.

---

## Ringkasan Benchmark Langsung

Diuji pada RTX 4050 Laptop (**TensorRT FP16 + CUDA Graph**, jendela game 1080p, `Timing = 0` bawaan):

| Versi | Rata-rata / Maks Kanade | Rata-rata / Maks Roboco | Rata-rata / Median Gabungan | Tingkat `999` | Poin Penting |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Basis Asli (`v1.3.3`) | `278.5` / `288` | `151.0` / `201` | `~215` / — | `0%` | Sering lompat ganda & mendarat terlalu awal |
| **V1.0.0 (inti `V0.5.1` + UI `V0.6`)** | **`787.00`** / **`999`** | **`820.75`** / **`999`** | **`800.50` / `868.0`** | **`50.0% (5/10)`** | **`90%` ronde `>= 621`**, **`55.2–55.6 FPS`**, **`0`** gagal karena macet GPU |

Dokumentasi teknis lengkap evolusi algoritma tersedia di:
- [Ringkasan Evolusi dari Versi Hulu (Mandarin Tradisional)](docs/IMPROVEMENTS_FROM_UPSTREAM.md)
- [Catatan Benchmark Lengkap](docs/BENCHMARK.md)
- [Log Eksperimen](docs/EXPERIMENTS.md)
- [Analisis Kegagalan Frame](docs/FAILURE_ANALYSIS.md)
- [Catatan Perubahan (CHANGELOG)](CHANGELOG.md)

---

## Peningkatan Utama Dibandingkan Versi Asli

1. **Model Visi `384×640` Lossless & Tahan Oklusi (`-39.6%` komputasi)**
   - Fine-tuning YOLO26n terhadap gangguan mangkuk raksasa dan asap panggung (`miss_or_shrunk -66.7%`, kegagalan deteksi Roboco turun dari 32 menjadi **1 [`-96.9%`]**).
   - Menghapus padding abu-abu `43.75%` pada input persegi `640×640` menjadi **`384×640`**, mempercepat inferensi DirectML sebesar **`37.7%` (`12.07 -> 7.52 ms`)** tanpa menurunkan resolusi piksel tali/penanda.
2. **Pipeline Eksekusi Tunggal CUDA Graph (TensorRT)**
   - Menangkap `HtoD -> normalisasi -> execute_async_v3 -> DtoH` ke dalam satu CUDA Graph via `ctypes` (tanpa `torch`), menekan jeda antarmuka WDDM (`6.4 -> 4.3 ms` langsung; frame lambat `>33 ms` turun **`-88.9%`**; kegagalan macet GPU **`0 / 22`**).
3. **Lompatan Tinggi Fisika Key-Up & Penahan Rem Mendadak (`v05_arc_bw_brake_hold`)**
   - Membuktikan game melompat saat tombol dilepas; tahan tombol `100–115 ms` menembus perlambatan efek api merah, disertai kompensasi `1/f` `HALF_B`, kontinuitas Kalman `arc`, dan pelindung rem puncak akhir angin biru (`81 / 81` selamat **100%**).
4. **Generalisasi Lintas Perangkat Keras & UI Baru**
   - **Kompensasi Latensi Otomatis (`AutoLatencyCompensator`)** menyesuaikan timing berdasarkan latensi kontrol & mode tangkapan (`DXGI` / `MSS`).
   - **Cek Lingkungan (`Env Check`)** memeriksa backend GPU, jendela game 16:9, layar utama, kecocokan hak Admin (anti blokir UIPI), dan peringatan HDR.
   - Mendukung pemilih backend (`Auto` / `TensorRT` / `DirectML`), telemetri FPS/latensi langsung, dan 6 bahasa.

---

## Mulai Cepat (Versi Portabel `.exe` — Disarankan)

1. Unduh `Holodori-Auto-Jumper-v1.0.0-windows-x64.zip` dari **[Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest)**.
2. Ekstrak **seluruh folder** (jaga `Holodori-Auto-Jumper.exe` tetap bersama folder `_internal/`).
3. **GPU NVIDIA (Wajib untuk `999` — Sangat Disarankan): Pasang paket TensorRT**
   - Unduh `Holodori-Auto-Jumper-v1.0.0-tensorrt.zip` dari halaman [Releases](https://github.com/HachiRoku-1228/holodori-auto-jumper/releases/latest) yang sama dan ekstrak ke folder `Holodori-Auto-Jumper.exe` (pastikan `accelerators/tensorrt/` berada di sebelah `.exe`), lalu pilih backend `Auto` atau `TensorRT`.
   - Pembuatan cache pertama kali memakan waktu **4–8 menit** (langsung terbuka setelahnya).
4. **GPU AMD / Intel atau NVIDIA tanpa TensorRT (Mode Kompatibilitas Dasar DirectML):**
   - Jalankan `Holodori-Auto-Jumper.exe` langsung — **DirectML** berjalan tanpa Python, tetapi skor langsung pada kecepatan tinggi umumnya berkisar **`~100+`** (bukan jaminan `999`). Pertahankan **Auto Latency** aktif dan coba majukan **Jump Timing** (`-10` hingga `-30 ms`).
5. Klik **Cek Lingkungan** di UI untuk memastikan semua hijau, buka layar lompat tali di *hololive Dreams*, lalu tekan **Mulai** (`F8`).

> **Tips Karakter:** Hindari topi tinggi atau hiasan kepala yang menutupi tanda segitiga kuning di atas kepala karakter (teruji sangat baik pada Kanade dan Roboco). Matikan Windows HDR, Night Light, dan filter warna GPU.

---

## Jalankan dari Kode Sumber (`.py`) & Build

Membutuhkan **Windows 10/11 x64** dan **Python 3.13**:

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

### Build `.exe` Mandiri
```powershell
$env:PYTHONPATH = (Get-Location).Path
python components/jump_rope/tools/build_release.py --distpath dist --name Holodori-Auto-Jumper
python components/jump_rope/tools/package_release.py --core dist/Holodori-Auto-Jumper --output release_assets
```

---

## Ucapan Terima Kasih & Lisensi

Terima kasih sebesar-besarnya kepada **harrykuang-dev** yang telah membuat dan membuka kode sumber proyek otomatisasi lompat tali asli:
- **Proyek Asli:** [`harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto`](https://github.com/harrykuang-dev/Hololive-Dreams-Jump-Rope-Auto)
- **Arsitektur Deteksi Dasar:** [Ultralytics YOLO26](https://github.com/ultralytics/ultralytics) (AGPL-3.0)
- **Hak Game:** *hololive Dreams* © COVER / © QualiArts, Inc. (tidak dilisensikan ulang oleh repositori ini).

Program lompat tali, kontroler, alat pelatihan/ekspor, serta bobot turunan YOLO dalam repositori ini dilisensikan di bawah **AGPL-3.0-only**. Lihat [`LICENSES.md`](LICENSES.md), [`components/jump_rope/LICENSE`](components/jump_rope/LICENSE), dan [`components/jump_rope/NOTICE.md`](components/jump_rope/NOTICE.md).
