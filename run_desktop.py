#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""桌面版启动入口。"""
import sys
import traceback
from pathlib import Path


def _install_error_log():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    log_dir = base / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    def hook(exc_type, exc, tb):
        try:
            with open(log_dir / "desktop.log", "a", encoding="utf-8") as f:
                f.write("\n[UNCAUGHT] " + "".join(traceback.format_exception(exc_type, exc, tb)) + "\n")
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


_install_error_log()

from desktop_main import main

if __name__ == "__main__":
    sys.exit(main())
