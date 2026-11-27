"""把工具挂到资源管理器右键菜单和开机自启热键上（只写 HKCU，不需要管理员）。

    python install.py            # 安装
    python install.py --uninstall  # 卸载
"""

from __future__ import annotations

import argparse
import os
import sys
import winreg

from translate_it.paths import project_dir, pythonw

MENU_KEY = "TranslateIt"
MENU_TEXT = "翻译并复制为项目名"
HOTKEY_RUN_VALUE = "TranslateItHotkey"

# (根键下的路径, 命令里用哪个占位符)
MENU_TARGETS = [
    (rf"Software\Classes\Directory\shell\{MENU_KEY}", "%1"),  # 右键文件夹
    (rf"Software\Classes\Directory\Background\shell\{MENU_KEY}", "%V"),  # 文件夹空白处
    (rf"Software\Classes\*\shell\{MENU_KEY}", "%1"),  # 右键文件
]


def _command(placeholder: str) -> str:
    launcher = os.path.join(project_dir(), "run_translate.py")
    return f'"{pythonw()}" "{launcher}" --path "{placeholder}"'


def _write(key_path: str, placeholder: str) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, MENU_TEXT)
        winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f"{pythonw()},0")
        winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Single")
        with winreg.CreateKeyEx(key, "command", 0, winreg.KEY_WRITE) as cmd:
            winreg.SetValueEx(cmd, "", 0, winreg.REG_SZ, _command(placeholder))


def _delete_tree(root: int, path: str) -> bool:
    try:
        winreg.DeleteKey(root, path + r"\command")
    except FileNotFoundError:
        pass
    try:
        winreg.DeleteKey(root, path)
        return True
    except FileNotFoundError:
        return False


def _write_hotkey_run(enable: bool) -> None:
    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            hotkey = os.path.join(project_dir(), "hotkey.py")
            winreg.SetValueEx(key, HOTKEY_RUN_VALUE, 0, winreg.REG_SZ, f'"{pythonw()}" "{hotkey}"')
        else:
            try:
                winreg.DeleteValue(key, HOTKEY_RUN_VALUE)
            except FileNotFoundError:
                pass


def install() -> int:
    for key_path, placeholder in MENU_TARGETS:
        _write(key_path, placeholder)
    _write_hotkey_run(True)
    print("已安装：")
    print("  · 文件夹 / 文件 / 文件夹空白处 右键 →「翻译并复制为项目名」")
    print("  · Ctrl+Alt+T 全局热键（先选中文字或按 Ctrl+C，热键会自己复制）")
    print("  · 开机自启已写入 HKCU\\...\\Run")
    print()
    print("Windows 11 里第三方菜单在「显示更多选项」（Shift+F10 可直接看到）。")
    return 0


def uninstall() -> int:
    removed = 0
    for key_path, _placeholder in MENU_TARGETS:
        if _delete_tree(winreg.HKEY_CURRENT_USER, key_path):
            removed += 1
    _write_hotkey_run(False)
    print(f"已移除 {removed} 个右键菜单项，热键自启已删除。")
    print("如果热键进程还在跑，注销或重启后彻底消失。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="install")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args(argv)
    return uninstall() if args.uninstall else install()


if __name__ == "__main__":
    sys.exit(main())