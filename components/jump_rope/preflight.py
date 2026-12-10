"""Read-only environment preflight diagnostics for universal GPU and Windows setup."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_TOKEN_QUERY = 0x0008
_TOKEN_ELEVATION = 20
_ERROR_ACCESS_DENIED = 5


@dataclass(frozen=True)
class PreflightItem:
    key: str
    status: str  # 'ok' | 'warn' | 'error'
    detail: str


@dataclass(frozen=True)
class PreflightReport:
    items: tuple[PreflightItem, ...]
    gpu_summary: str
    trt_cached: bool
    summary_status: str


def _has_tensorrt_component() -> bool:
    return (REPO_ROOT / 'accelerators' / 'tensorrt' / 'component.json').is_file()


def _model_sha256(models_dir: Path | None = None) -> str | None:
    path = (models_dir or (ROOT / 'models')) / 'rope.fp16.onnx'
    if not path.is_file():
        return None
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def is_tensorrt_cached(models_dir: Path | None = None) -> bool:
    """Return True if a compiled TensorRT engine matching rope.fp16.onnx already exists."""
    base = Path(
        os.environ.get(
            'JUMPROPE_ENGINE_CACHE',
            str(Path(os.environ.get('LOCALAPPDATA', str(ROOT))) / 'HololiveJumpRopeAuto' / 'models'),
        )
    )
    if not base.is_dir():
        return False
    expected_sha = _model_sha256(models_dir)
    try:
        for entry in base.iterdir():
            if not entry.is_dir():
                continue
            engine = entry / 'rope.engine'
            meta = entry / 'device.json'
            if not (engine.is_file() and meta.is_file()):
                continue
            try:
                record = json.loads(meta.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            key = record.get('key')
            if isinstance(key, dict):
                if expected_sha is None or key.get('model_sha256') == expected_sha:
                    return True
    except OSError:
        return False
    return False


def _is_current_process_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _is_window_process_elevated(hwnd: int) -> bool | None:
    """Return True if target hwnd runs elevated, False if not, None if unknown."""
    if not hwnd:
        return None
    try:
        import win32process

        _tid, pid = win32process.GetWindowThreadProcessId(int(hwnd))
        if not pid:
            return None
        kernel32 = ctypes.windll.kernel32
        advapi32 = ctypes.windll.advapi32
        proc = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not proc:
            err = ctypes.get_last_error() or kernel32.GetLastError()
            if err == _ERROR_ACCESS_DENIED and not _is_current_process_admin():
                return True
            return None
        try:
            token = wintypes.HANDLE()
            if not advapi32.OpenProcessToken(proc, _TOKEN_QUERY, ctypes.byref(token)):
                err = kernel32.GetLastError()
                if err == _ERROR_ACCESS_DENIED and not _is_current_process_admin():
                    return True
                return None
            try:
                elevated = wintypes.DWORD(0)
                ret_len = wintypes.DWORD(0)
                ok = advapi32.GetTokenInformation(
                    token,
                    _TOKEN_ELEVATION,
                    ctypes.byref(elevated),
                    ctypes.sizeof(elevated),
                    ctypes.byref(ret_len),
                )
                if ok:
                    return bool(elevated.value)
                return None
            finally:
                kernel32.CloseHandle(token)
        finally:
            kernel32.CloseHandle(proc)
    except Exception:
        return None


def _short_gpu_name(name: str) -> str:
    return (
        name.replace('NVIDIA GeForce ', '')
        .replace('Laptop GPU', '')
        .replace('(R)', '')
        .replace('(TM)', '')
        .strip()
    )


def check_gpu_backend(
    backend: str = 'auto',
    *,
    adapters_fn=None,
    trt_cached_fn=None,
    has_trt_fn=None,
) -> tuple[PreflightItem, str, bool]:
    backend = (backend or 'auto').strip().lower()
    if adapters_fn is None:
        from gpu_adapters import hardware_adapters

        adapters_fn = hardware_adapters
    if trt_cached_fn is None:
        trt_cached_fn = is_tensorrt_cached
    if has_trt_fn is None:
        has_trt_fn = _has_tensorrt_component

    try:
        adapters = list(adapters_fn())
    except Exception as error:
        return (
            PreflightItem('gpu_backend', 'error', f'GPU probe failed: {type(error).__name__}: {error}'),
            'GPU Error',
            False,
        )

    if not adapters:
        return (
            PreflightItem('gpu_backend', 'error', 'No DirectX 12 hardware GPU found (CPU inference unsupported).'),
            'No GPU',
            False,
        )

    primary = adapters[0]
    nvidia = next((a for a in adapters if a.get('vendor_id') == 0x10DE or 'nvidia' in a.get('name', '').lower()), None)
    has_trt = bool(has_trt_fn())
    cached = bool(trt_cached_fn()) if (nvidia and has_trt) else False
    gpu_label = _short_gpu_name((nvidia or primary).get('name', 'GPU'))

    if backend == 'directml':
        return (
            PreflightItem('gpu_backend', 'ok', f"DirectML selected on {primary['name']} (ready, no build needed)."),
            f'{gpu_label} · DirectML',
            cached,
        )

    if backend == 'gpu':
        if not nvidia:
            return (
                PreflightItem('gpu_backend', 'error', f"TensorRT requested, but no NVIDIA GPU found (detected: {primary['name']})."),
                f'{gpu_label} · No NVIDIA',
                False,
            )
        if not has_trt:
            return (
                PreflightItem('gpu_backend', 'error', 'TensorRT requested, but accelerators/tensorrt is not installed.'),
                f'{gpu_label} · No TRT',
                False,
            )
        if cached:
            return (
                PreflightItem('gpu_backend', 'ok', f"NVIDIA TensorRT FP16 ready on {nvidia['name']} (cached engine)."),
                f'{gpu_label} · TRT cached',
                True,
            )
        return (
            PreflightItem('gpu_backend', 'warn', f"NVIDIA GPU {nvidia['name']} ready; first run compiles TensorRT (~4-8 min once)."),
            f'{gpu_label} · TRT build 1st run',
            False,
        )

    # auto mode
    if nvidia and has_trt:
        if cached:
            return (
                PreflightItem('gpu_backend', 'ok', f"Auto -> TensorRT FP16 on {nvidia['name']} (cached engine)."),
                f'{gpu_label} · TRT cached',
                True,
            )
        return (
            PreflightItem('gpu_backend', 'warn', f"Auto -> TensorRT FP16 on {nvidia['name']} (first run compiles ~4-8 min once)."),
            f'{gpu_label} · TRT build 1st run',
            False,
        )
    return (
        PreflightItem('gpu_backend', 'ok', f"Auto -> DirectML on {primary['name']} (ready)."),
        f'{gpu_label} · DirectML',
        False,
    )


def check_game_window(
    window_title: str = 'hololive-Dreams',
    window_class: str = 'UnityWndClass',
    *,
    find_window_fn=None,
    client_rect_fn=None,
    client_to_screen_fn=None,
    is_iconic_fn=None,
    system_metrics_fn=None,
) -> tuple[PreflightItem, int | None]:
    try:
        import win32gui

        if find_window_fn is None:
            find_window_fn = win32gui.FindWindow
        if client_rect_fn is None:
            client_rect_fn = win32gui.GetClientRect
        if client_to_screen_fn is None:
            client_to_screen_fn = win32gui.ClientToScreen
        if is_iconic_fn is None:
            is_iconic_fn = win32gui.IsIconic
        if system_metrics_fn is None:
            user32 = ctypes.windll.user32
            system_metrics_fn = user32.GetSystemMetrics

        hwnd = int(find_window_fn(window_class, window_title) or 0)
    except Exception as error:
        return PreflightItem('game_window', 'warn', f'Window check unavailable: {error}'), None

    if not hwnd:
        return (
            PreflightItem('game_window', 'warn', f'Game window "{window_title}" not found yet. Open the game before pressing Start.'),
            None,
        )

    try:
        if is_iconic_fn(hwnd):
            return (
                PreflightItem('game_window', 'warn', 'Game window is minimized; restore it before starting.'),
                hwnd,
            )
        l, t, r, b = client_rect_fn(hwnd)
        w, h = r - l, b - t
        if w <= 0 or h <= 0:
            return PreflightItem('game_window', 'warn', f'Invalid client size {w}x{h}.'), hwnd
        x, y = client_to_screen_fn(hwnd, (0, 0))
        pw = int(system_metrics_fn(0))
        ph = int(system_metrics_fn(1))
        aspect_ok = abs((w / h) - (16.0 / 9.0)) <= 0.03
        on_primary = x >= 0 and y >= 0 and (x + w) <= pw and (y + h) <= ph
        if not aspect_ok:
            return (
                PreflightItem('game_window', 'error', f'Client {w}x{h} is not 16:9 ({w / h:.2f}). Switch game to 16:9 windowed mode.'),
                hwnd,
            )
        if not on_primary:
            return (
                PreflightItem('game_window', 'warn', f'Window {w}x{h} at ({x},{y}) extends outside primary {pw}x{ph}; move wholly onto primary monitor.'),
                hwnd,
            )
        return (
            PreflightItem('game_window', 'ok', f'Detected {w}x{h} (16:9) on primary monitor ({pw}x{ph}).'),
            hwnd,
        )
    except Exception as error:
        return PreflightItem('game_window', 'warn', f'Could not inspect game geometry: {error}'), hwnd


def check_privileges(
    hwnd: int | None,
    *,
    is_admin_fn=None,
    target_elevated_fn=None,
) -> PreflightItem:
    if is_admin_fn is None:
        is_admin_fn = _is_current_process_admin
    if target_elevated_fn is None:
        target_elevated_fn = _is_window_process_elevated

    is_admin = bool(is_admin_fn())
    if not hwnd:
        role = 'Administrator' if is_admin else 'Standard user'
        return PreflightItem('privileges', 'ok', f'Running as {role}. Match the game elevation if Start ignores clicks.')

    target_elevated = target_elevated_fn(hwnd)
    if target_elevated is True and not is_admin:
        return PreflightItem(
            'privileges',
            'error',
            'Game is elevated (Admin) while this app is Standard user — Windows will block jump clicks. Re-run as Administrator.',
        )
    if target_elevated is None:
        return PreflightItem('privileges', 'ok', 'Process privilege check OK (target elevation unreadable; ensure matching privileges).')
    role = 'Administrator' if is_admin else 'Standard user'
    return PreflightItem('privileges', 'ok', f'Privileges matched ({role}).')


def run_preflight(
    *,
    backend: str = 'auto',
    window_title: str = 'hololive-Dreams',
    window_class: str = 'UnityWndClass',
    adapters_fn=None,
    trt_cached_fn=None,
    has_trt_fn=None,
    find_window_fn=None,
    is_admin_fn=None,
    target_elevated_fn=None,
) -> PreflightReport:
    gpu_item, gpu_summary, trt_cached = check_gpu_backend(
        backend, adapters_fn=adapters_fn, trt_cached_fn=trt_cached_fn, has_trt_fn=has_trt_fn
    )
    win_item, hwnd = check_game_window(window_title, window_class, find_window_fn=find_window_fn)
    priv_item = check_privileges(hwnd, is_admin_fn=is_admin_fn, target_elevated_fn=target_elevated_fn)
    display_item = PreflightItem(
        'display_advisory',
        'ok',
        'Keep Windows HDR, Night Light, and GPU color filters OFF for accurate rope/VFX colors.',
    )
    items = (gpu_item, win_item, priv_item, display_item)
    statuses = {it.status for it in items}
    summary_status = 'error' if 'error' in statuses else ('warn' if 'warn' in statuses else 'ok')
    return PreflightReport(items=items, gpu_summary=gpu_summary, trt_cached=trt_cached, summary_status=summary_status)
