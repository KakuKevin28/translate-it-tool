"""全局热键 Ctrl+Alt+T：先替你复制选中内容，再翻译成项目名并放进剪贴板。

开机自启由 install.py 写进 HKCU 的 Run 键；也可以直接 `pythonw hotkey.py` 手动跑。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time

from ctypes import wintypes

from translate_it.clipboard import get_text
from translate_it.paths import project_dir, pythonw

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
VK_CONTROL = 0x11
VK_C = 0x43
VK_T = 0x54
KEYEVENTF_KEYUP = 0x0002
MUTEX_NAME = "TranslateItHotkeySingleton"

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.POINTER(wintypes.ULONG)]


def _already_running() -> bool:
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return ctypes.get_last_error() == 183 and bool(handle)  # ERROR_ALREADY_EXISTS


def _send_copy() -> None:
    """把前台窗口当前的选中内容复制到剪贴板。"""
    user32.keybd_event(VK_CONTROL, 0, 0, None)
    user32.keybd_event(VK_C, 0, 0, None)
    user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, None)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, None)


def _clipboard_seq() -> int:
    user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
    return user32.GetClipboardSequenceNumber()


def _capture_selection(timeout: float = 1.2) -> str | None:
    """按 Ctrl+C 后等剪贴板真正翻新，返回新内容；超时说明没抓到选中文本。"""
    before = _clipboard_seq()
    _send_copy()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(0.05)
        if _clipboard_seq() == before:
            continue
        text = get_text().strip()
        if text:
            return text
        before = _clipboard_seq()  # 复制了个空内容，继续等下一次变化
    return None


def _launch() -> None:
    text = _capture_selection()
    launcher = os.path.join(project_dir(), "run_translate.py")
    args = [pythonw(), launcher, "--text", text] if text else [pythonw(), launcher, "--clipboard"]
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, creationflags=flags, close_fds=True)


def main() -> int:
    if _already_running():
        return 0
    if not user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_T):
        ctypes.windll.user32.MessageBoxW(None, "Ctrl+Alt+T 已被其他程序占用，热键未启用。", "TranslateIt", 0x10)
        return 1
    msg = wintypes.MSG()
    try:
        while True:
            got = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if got in (0, -1):
                break
            if msg.message == WM_HOTKEY and msg.wParam == 1:
                _launch()
    finally:
        user32.UnregisterHotKey(None, 1)
    return 0


if __name__ == "__main__":
    sys.exit(main())