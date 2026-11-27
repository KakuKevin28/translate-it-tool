"""中文 -> 英文项目名规范化。

规则（与 README「命名规范」一节一致）：
- 默认 kebab-case：user-login-page
- 中文标点、空格、下划线、斜杠等一律视为词边界
- camelCase / PascalCase 先拆词再按目标风格重连
- 去掉句首冠词 a / an / the
- 连续分隔符合并，首尾不留分隔符
- 长度上限 50（按词边界截断，超长单词本身不截）
- 保留文件扩展名，点开头的隐藏文件整体当成名字
"""

from __future__ import annotations

import re

STYLES = ("kebab", "snake", "pascal")
DEFAULT_STYLE = "kebab"
MAX_LEN = 50

# 只去冠词，不动 to/for/of —— 去掉它们会毁掉 to-do、log-in 这类词
_DROP = {"a", "an", "the"}

# 需要整体保留的双扩展名，否则 data-backup.tar.gz 会变成 data-backup-tar.gz
_DOUBLE_EXTS = (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst", ".tar.7z", ".min.js", ".min.css")

_NON_WORD = re.compile(r"[^A-Za-z0-9]+")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def split_words(text: str) -> list[str]:
    """把任意文本拆成英文单词列表。"""
    spaced = _CAMEL_BOUNDARY.sub(" ", text)
    return [w for w in _NON_WORD.split(spaced) if w]


def split_ext(filename: str) -> tuple[str, str]:
    """拆出扩展名。'.gitignore' -> ('.gitignore', '')，'a.tar.gz' -> ('a', '.tar.gz')。"""
    if not filename:
        return "", ""
    low = filename.lower()
    for combo in _DOUBLE_EXTS:
        if low.endswith(combo) and len(filename) > len(combo):
            return filename[: -len(combo)], filename[-len(combo):]
    dot = filename.rfind(".")
    if dot <= 0:  # 没有点，或是 .gitignore 这种点开头
        return filename, ""
    return filename[:dot], filename[dot:]


def _truncate(name: str, sep: str, max_len: int) -> str:
    if len(name) <= max_len:
        return name
    parts = name.split(sep)
    out: list[str] = []
    total = 0
    for part in parts:
        extra = len(part) + (len(sep) if out else 0)
        if total + extra > max_len:
            break
        out.append(part)
        total += extra
    if not out:  # 第一个词就超长，硬截
        return name[:max_len].rstrip(sep)
    return sep.join(out)


def normalize(text: str, style: str = DEFAULT_STYLE, max_len: int = MAX_LEN) -> str:
    """把英文文本规范成项目名。text 必须已经不含中文。"""
    if style not in STYLES:
        raise ValueError(f"unknown style: {style}")

    words = [w.lower() for w in split_words(text)]
    if not words:
        raise ValueError("没有可用的英文字母")
    kept = [w for w in words if w not in _DROP]
    words = kept or words

    if style == "kebab":
        name = _truncate("-".join(words), "-", max_len)
    elif style == "snake":
        name = _truncate("_".join(words), "_", max_len)
    else:  # pascal
        name = "".join(w[:1].upper() + w[1:] for w in words)
        name = name[:max_len]

    # 纯数字开头不是合法项目名，补前缀
    if name[0].isdigit():
        name = ("n-" if style == "kebab" else "n_" if style == "snake" else "N") + name
    return name


def compose(english: str, filename: str, style: str = DEFAULT_STYLE, max_len: int = MAX_LEN) -> str:
    """英文正文 + 原文件名 -> 最终文件名。保留扩展名和 .env 这类前导点。"""
    stem, ext = split_ext(filename)
    base = normalize(english, style, max_len)
    if stem.startswith("."):
        return "." + base + ext
    return base + ext


def normalize_filename(filename: str, style: str = DEFAULT_STYLE, max_len: int = MAX_LEN) -> str:
    """规范化文件名，保留扩展名。入参必须已不含中文。"""
    stem, _ext = split_ext(filename)
    if not stem:
        raise ValueError("文件名为空")
    return compose(stem, filename, style, max_len)


def has_chinese(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def looks_english(text: str) -> bool:
    """纯 ASCII 且没有中文字符，就当作已经是英文，跳过在线翻译。"""
    return bool(text.strip()) and text.isascii() and not has_chinese(text)