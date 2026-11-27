"""翻译后端：Google 免费端点为主，MyMemory 兜底，结果写本地缓存。

两个接口都实测可用、无需 API key。失败时抛 TranslateError，
调用方负责给用户看人话，且绝不清空原剪贴板。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 8
CACHE_TTL = 30 * 24 * 3600  # 30 天
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TranslateItTool/1.0"


class TranslateError(RuntimeError):
    pass


def _cache_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "TranslateIt")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "cache.json")


def _load_cache() -> dict:
    try:
        with open(_cache_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_cache(cache: dict) -> None:
    path = _cache_path()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass  # 缓存失败不影响主流程


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8", "replace")


def _google(text: str) -> str:
    q = urllib.parse.quote(text)
    url = (
        "https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl=auto&tl=en&dt=t&q={q}"
    )
    data = json.loads(_get(url))
    # 结构：[[["User login page","用户登录页面",...]],null,"zh-CN",...]
    pieces = [seg[0] for seg in data[0] if seg and seg[0]]
    out = " ".join(p.strip() for p in pieces).strip()
    if not out:
        raise TranslateError("Google 返回空结果")
    return out


def _mymemory(text: str) -> str:
    q = urllib.parse.quote(text)
    url = f"https://api.mymemory.translated.net/get?q={q}&langpair=zh-CN|en"
    data = json.loads(_get(url))
    if data.get("responseStatus") != 200:
        raise TranslateError(f"MyMemory 状态 {data.get('responseStatus')}")
    out = str(data.get("responseData", {}).get("translatedText", "")).strip()
    if not out or "MYMEMORY WARNING" in out.upper():
        raise TranslateError("MyMemory 返回空结果")
    return out


def translate(text: str, use_cache: bool = True) -> str:
    """中文 -> 英文。已是英文则原样返回。"""
    text = " ".join(text.split())
    if not text:
        raise TranslateError("没有可翻译的内容")

    cache = _load_cache() if use_cache else {}
    hit = cache.get(text)
    if hit and time.time() - hit.get("t", 0) < CACHE_TTL:
        return hit["v"]

    errors: list[str] = []
    for name, fn in (("Google", _google), ("MyMemory", _mymemory)):
        try:
            result = fn(text)
        except urllib.error.URLError as exc:
            errors.append(f"{name}: 网络不可用 ({exc.reason})")
        except (OSError, ValueError, KeyError, IndexError, TranslateError) as exc:
            errors.append(f"{name}: {exc}")
        else:
            if use_cache:
                cache[text] = {"v": result, "t": time.time()}
                _save_cache(cache)
            return result

    raise TranslateError("翻译失败：" + "；".join(errors))