"""Shared pytest fixtures for jump_rope tests."""
import tkinter as tk
import pytest


@pytest.fixture(scope='session')
def tk_runtime():
    # Repeated Tk() interpreters in one process intermittently lose Tcl's
    # library loader on this Python/Tk build. Share one Tk root per session.
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()
