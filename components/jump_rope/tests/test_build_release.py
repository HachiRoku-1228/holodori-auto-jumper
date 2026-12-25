"""Check the portable build command without invoking PyInstaller."""
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch


def test_build_filters_unavailable_stdlib_but_keeps_explicit_imports():
    script = Path(__file__).resolve().parents[1] / 'tools' / 'build_release.py'
    modules = frozenset({
        'json', 'this', '_testcapi', '_missing_stdlib_for_build_test',
    })
    with (
        patch.object(sys, 'argv', [str(script)]),
        patch.object(sys, 'stdlib_module_names', modules),
        patch.object(subprocess, 'run') as run,
    ):
        runpy.run_path(str(script), run_name='__main__')

    run.assert_called_once()
    command = run.call_args.args[0]
    hidden = {value for flag, value in zip(command, command[1:]) if flag == '--hidden-import'}
    assert {'json', 'controller.policy', 'win32timezone', 'dxcam', 'holodori.accelerator'} <= hidden
    assert hidden.isdisjoint({'this', '_testcapi', '_missing_stdlib_for_build_test'})
