"""命令行入口。

    python -m translate_it --text "用户登录页面"      # 打印 user-login-page
    python -m translate_it --clipboard                # 剪贴板中文 -> 剪贴板英文
    python -m translate_it --path "D:\\项目\\用户登录页面"  # 用文件夹名生成
"""

from __future__ import annotations

import argparse
import os
import sys

from . import clipboard, naming, translate


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _english_of(text: str) -> str:
    """中文就翻译，已经是英文就原样用，省一次网络请求。"""
    text = text.strip()
    if not text:
        raise ValueError("没有可处理的内容")
    if naming.looks_english(text) and not naming.has_chinese(text):
        return text
    return translate.translate(text)


def build(source: str, style: str = naming.DEFAULT_STYLE, filename: str | None = None) -> str:
    """source 是要翻译的文本；filename 只用来保留扩展名。"""
    english = _english_of(source)
    if filename:
        return naming.compose(english, filename, style)
    return naming.normalize(english, style)


def _rename(old_path: str, new_name: str) -> str:
    """在原目录里改名，返回新路径。目标已存在时抛错而不是覆盖。"""
    folder = os.path.dirname(old_path.rstrip("\\/"))
    new_path = os.path.join(folder, new_name)
    if os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(old_path):
        raise FileExistsError(f"已存在同名项：{new_name}")
    os.rename(old_path, new_path)
    return new_path


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = argparse.ArgumentParser(prog="translate_it", add_help=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="直接给中文文本")
    group.add_argument("--clipboard", action="store_true", help="读剪贴板，结果写回剪贴板")
    group.add_argument("--path", help="给文件或文件夹路径，用它的名字生成")
    parser.add_argument("--style", default=naming.DEFAULT_STYLE, choices=naming.STYLES)
    parser.add_argument("--no-ui", action="store_true", help="只写剪贴板并打印，不弹窗")
    parser.add_argument("--rename", action="store_true", help="配合 --path：直接改名，失败回滚")
    args = parser.parse_args(argv)

    # 1. 拿到原文
    source = ""
    filename = None
    target_path = None
    if args.text is not None:
        source = args.text
    elif args.clipboard:
        source = clipboard.get_text()
        if not source.strip():
            msg = "剪贴板里没有文字，先选中中文再按 Ctrl+C"
            if args.no_ui:
                print(msg, file=sys.stderr)
            else:
                from . import ui

                ui.show_error(msg)
            return 2
    else:
        target_path = os.path.abspath(args.path)
        if not os.path.exists(target_path):
            msg = f"路径不存在：{target_path}"
            if args.no_ui:
                print(msg, file=sys.stderr)
            else:
                from . import ui

                ui.show_error(msg)
            return 2
        filename = os.path.basename(target_path.rstrip("\\/"))
        source = naming.split_ext(filename)[0]

    # 2. 翻译 + 规范
    try:
        english = _english_of(source)
        name = naming.compose(english, filename, args.style) if filename else naming.normalize(english, args.style)
    except (ValueError, translate.TranslateError) as exc:
        if args.no_ui:
            print(f"失败：{exc}", file=sys.stderr)
        else:
            from . import ui

            ui.show_error(str(exc), source)
        return 1

    # 3. 直接改名模式（无弹窗）
    if args.rename and target_path:
        try:
            new_path = _rename(target_path, name)
        except OSError as exc:
            print(f"重命名失败：{exc}", file=sys.stderr)
            return 3
        clipboard.set_text(name)
        print(new_path)
        return 0

    # 4. 写剪贴板
    if not clipboard.set_text(name):
        print("写入剪贴板失败（可能被其他程序占用），请重试", file=sys.stderr)
        return 4
    print(name)

    # 5. 弹窗
    if not args.no_ui:
        from . import ui

        def do_rename(new_name: str) -> None:
            if target_path:
                _rename(target_path, new_name)

        window = ui.ResultWindow(
            source=source,
            english=english,
            style=args.style,
            filename=filename,
            on_rename=do_rename if (target_path and args.rename is False) else None,
        )
        window.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())