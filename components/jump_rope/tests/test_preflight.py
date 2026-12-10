"""Unit tests for cross-machine environment preflight diagnostics."""
from preflight import (
    check_game_window,
    check_gpu_backend,
    check_privileges,
    run_preflight,
)


def _nvidia():
    return {'device_id': 1, 'name': 'NVIDIA GeForce RTX 4050 Laptop GPU', 'vendor_id': 0x10DE}


def _intel():
    return {'device_id': 0, 'name': 'Intel(R) UHD Graphics', 'vendor_id': 0x8086}


def test_gpu_backend_auto_and_explicit_modes():
    item, summary, cached = check_gpu_backend(
        'auto',
        adapters_fn=lambda: [_nvidia(), _intel()],
        trt_cached_fn=lambda: True,
        has_trt_fn=lambda: True,
    )
    assert item.status == 'ok' and cached is True and 'TRT cached' in summary

    item_uncached, summary_uncached, cached2 = check_gpu_backend(
        'gpu',
        adapters_fn=lambda: [_nvidia()],
        trt_cached_fn=lambda: False,
        has_trt_fn=lambda: True,
    )
    assert item_uncached.status == 'warn' and cached2 is False and '4-8 min' in item_uncached.detail
    assert '1st run' in summary_uncached

    item_no_nv, _, _ = check_gpu_backend(
        'gpu',
        adapters_fn=lambda: [_intel()],
        trt_cached_fn=lambda: False,
        has_trt_fn=lambda: True,
    )
    assert item_no_nv.status == 'error'

    item_dml, _, _ = check_gpu_backend(
        'directml',
        adapters_fn=lambda: [_intel()],
        trt_cached_fn=lambda: False,
        has_trt_fn=lambda: False,
    )
    assert item_dml.status == 'ok' and 'DirectML' in item_dml.detail

    item_none, _, _ = check_gpu_backend('auto', adapters_fn=lambda: [])
    assert item_none.status == 'error'


def test_game_window_aspect_and_monitor_checks():
    item_missing, hwnd = check_game_window(find_window_fn=lambda *_: 0)
    assert item_missing.status == 'warn' and hwnd is None

    item_min, _ = check_game_window(find_window_fn=lambda *_: 42, is_iconic_fn=lambda _h: True)
    assert item_min.status == 'warn' and 'minimized' in item_min.detail

    item_ok, h = check_game_window(
        find_window_fn=lambda *_: 99,
        is_iconic_fn=lambda _h: False,
        client_rect_fn=lambda _h: (0, 0, 1280, 720),
        client_to_screen_fn=lambda _h, _pt: (100, 100),
        system_metrics_fn=lambda idx: 1920 if idx == 0 else 1080,
    )
    assert item_ok.status == 'ok' and h == 99 and '16:9' in item_ok.detail

    item_bad_ratio, _ = check_game_window(
        find_window_fn=lambda *_: 99,
        is_iconic_fn=lambda _h: False,
        client_rect_fn=lambda _h: (0, 0, 1720, 720),
        client_to_screen_fn=lambda _h, _pt: (0, 0),
        system_metrics_fn=lambda idx: 2560 if idx == 0 else 1080,
    )
    assert item_bad_ratio.status == 'error' and 'not 16:9' in item_bad_ratio.detail

    item_off_primary, _ = check_game_window(
        find_window_fn=lambda *_: 99,
        is_iconic_fn=lambda _h: False,
        client_rect_fn=lambda _h: (0, 0, 1280, 720),
        client_to_screen_fn=lambda _h, _pt: (1920, 0),
        system_metrics_fn=lambda idx: 1920 if idx == 0 else 1080,
    )
    assert item_off_primary.status == 'warn' and 'primary monitor' in item_off_primary.detail


def test_privileges_uipi_mismatch_and_full_report():
    mismatch = check_privileges(123, is_admin_fn=lambda: False, target_elevated_fn=lambda _h: True)
    assert mismatch.status == 'error' and 'Administrator' in mismatch.detail

    matched = check_privileges(123, is_admin_fn=lambda: False, target_elevated_fn=lambda _h: False)
    assert matched.status == 'ok'

    report = run_preflight(
        backend='auto',
        adapters_fn=lambda: [_nvidia()],
        trt_cached_fn=lambda: True,
        has_trt_fn=lambda: True,
        find_window_fn=lambda *_: 0,
        is_admin_fn=lambda: False,
        target_elevated_fn=lambda _h: False,
    )
    assert len(report.items) == 4
    assert report.trt_cached is True
    assert report.summary_status == 'warn'  # window not open yet
