"""GUI tests for V0.6 backend selector, auto latency toggle, telemetry, and preflight dialog."""
from types import SimpleNamespace
import tkinter as tk
from unittest.mock import Mock, patch
import pytest

import main_ui
from preflight import PreflightItem, PreflightReport

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def fake_global_listener(monkeypatch):
    monkeypatch.setattr(
        main_ui,
        'GlobalHotkey',
        lambda *_: SimpleNamespace(start=Mock(), configure=Mock(), close=Mock()),
    )


@pytest.fixture
def root(tk_runtime):
    return tk.Toplevel(tk_runtime)


def dispose(root, app):
    app.hotkey.close()
    app.logger.removeHandler(app.log_handler)
    for callback in root.tk.splitlist(root.tk.call('after', 'info')):
        root.after_cancel(callback)
    root.destroy()


def test_backend_selector_and_auto_latency_wire_into_session_and_lock(root):
    root.withdraw()
    factory = Mock(
        side_effect=lambda config, **kw: SimpleNamespace(
            config=config,
            completed_rounds=0,
            inputs=0,
            live_stats={},
            stop_reason='round_finished',
            directory=None,
            run=Mock(),
            stop=Mock(),
        )
    )
    app = main_ui.JumpRopeApp(root, session_factory=factory)
    try:
        # Select DirectML (index 2), uncheck auto latency
        app.backend_choice.current(2)
        app._backend_selected()
        assert app._selected_backend() == 'directml'
        # Switching UI language preserves selected backend key
        app.language.set('English')
        app.apply_language()
        assert app._selected_backend() == 'directml'
        assert 'DirectML' in app.backend_display.get()

        app.auto_latency.set(False)
        with patch('main_ui.threading.Thread') as thread:
            thread.return_value.is_alive.return_value = False
            app.start()
            cfg = factory.call_args.args[0]
            assert cfg.backend == 'directml'
            assert cfg.auto_latency is False
            assert app.backend_choice.instate(['disabled'])
            assert app.auto_latency_check.instate(['disabled'])
            assert app.preflight_button.instate(['disabled'])
        app.set_controls(False)
        assert not app.preflight_button.instate(['disabled'])
    finally:
        dispose(root, app)


def test_model_loading_and_runtime_info_messages_update_ui(root):
    root.withdraw()
    app = main_ui.JumpRopeApp(root)
    try:
        app._trt_cached = False
        app.messages.put(('model_loading', 'auto'))
        app.poll()
        assert '4–8' in app.status.cget('text')

        app.messages.put(('runtime_info', {'backend': 'tensorrt-fp16', 'cuda_graph': True}))
        app.poll()
        assert 'CUDA Graph' in app.telemetry_label.cget('text')
        assert app._trt_cached is True
    finally:
        dispose(root, app)


def test_preflight_dialog_displays_report_and_rechecks(root):
    root.withdraw()
    sample = PreflightReport(
        items=(
            PreflightItem('gpu_backend', 'ok', 'NVIDIA TRT Ready'),
            PreflightItem('game_window', 'ok', 'Detected 1280x720 (16:9)'),
            PreflightItem('privileges', 'ok', 'Privileges matched'),
            PreflightItem('display_advisory', 'ok', 'HDR off'),
        ),
        gpu_summary='RTX 4050 · TRT cached',
        trt_cached=True,
        summary_status='ok',
    )
    app = main_ui.JumpRopeApp(root)
    try:
        with patch('main_ui.run_preflight', return_value=sample) as mock_pre:
            app.show_preflight()
            root.update()
            dialog = app.preflight_dialog
            assert dialog.winfo_exists() and mock_pre.call_count == 1
            # Re-opening raises existing dialog cleanly
            app.show_preflight()
            assert app.preflight_dialog is dialog
            dialog.destroy()
    finally:
        dispose(root, app)


def test_release_version_urls_and_help_dialog_across_languages(root):
    from app_locale import LANGUAGES
    assert main_ui.APP_VERSION == '1.0.0'
    assert main_ui.PROJECT_URL == 'https://github.com/HachiRoku-1228/holodori-auto-jumper'
    app = main_ui.JumpRopeApp(root)
    try:
        for lang in LANGUAGES:
            app.language.set(lang)
            app.apply_language()
            app.show_help()
            root.update()
            dialog = app.help_dialog
            assert dialog.winfo_exists()
            dialog.destroy()
    finally:
        dispose(root, app)
