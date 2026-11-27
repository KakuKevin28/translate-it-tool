"""路径与配置落点。"""

from __future__ import annotations

import os

APP_NAME = "TranslateIt"


def app_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def project_dir() -> str:
    """本工具源码根目录（translate_it 的上一级）。"""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pythonw() -> str:
    """无控制台的解释器路径，找不到就退回 python.exe。"""
    import sys

    exe = sys.executable
    candidate = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return candidate if os.path.exists(candidate) else exe