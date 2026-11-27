"""结果弹窗：深色紧凑卡（方案 A）。

不依赖 ttk —— ttk 的深色化在 Windows 上很别扭，全部用 tk.Frame/Label 手绘。
"""

from __future__ import annotations

import tkinter as tk

from . import clipboard
from .naming import MAX_LEN, STYLES, compose, normalize

# 配色
BG = "#1c1f24"
BAR = "#17191d"
BORDER = "#262b33"
CARD = "#15181c"
LABEL = "#6b7481"
SRC_FG = "#b6bec9"
OUT_BG = "#10231a"
OUT_BORDER = "#1f6b45"
OUT_FG = "#4ade80"
BTN_BG = "#23272e"
BTN_FG = "#d5dae2"
PRIMARY_BG = "#1d7a4f"
PRIMARY_FG = "#eafff2"
HINT = "#5b636e"

FONT_UI = ("Microsoft YaHei UI", 10)
FONT_SMALL = ("Microsoft YaHei UI", 8)
FONT_TITLE = ("Microsoft YaHei UI", 9)
FONT_SRC = ("Microsoft YaHei UI", 10)
FONT_OUT = ("Cascadia Code", 17, "bold")
FONT_BTN = ("Microsoft YaHei UI", 10)


def _dpi_aware() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class ResultWindow:
    def __init__(
        self,
        source: str,
        english: str,
        *,
        style: str = "kebab",
        filename: str | None = None,
        on_rename=None,
    ) -> None:
        """filename 不为空表示"对某个文件/文件夹命名"模式，重命名按钮才出现。"""
        _dpi_aware()
        self.source = source
        self.english = english
        self.style = style
        self.filename = filename
        self.on_rename = on_rename
        self._copied_at_reset = None

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.985)
        except tk.TclError:
            pass

        self._build()
        self._place()
        self._refresh_result()
        self.copy()

        self.root.bind("<Escape>", lambda _e: self.root.destroy())
        self.root.bind("<Return>", lambda _e: self.copy(close=True))

    # ---------- 布局 ----------
    def _build(self) -> None:
        outer = tk.Frame(self.root, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        outer.pack(fill="both", expand=True)

        bar = tk.Frame(outer, bg=BAR, height=34)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="Translate → Project Name", bg=BAR, fg=LABEL, font=FONT_TITLE).pack(
            side="left", padx=12
        )
        close = tk.Label(bar, text="✕", bg=BAR, fg=LABEL, font=FONT_UI, padx=12, cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda _e: self.root.destroy())
        close.bind("<Enter>", lambda _e: close.configure(fg="#ff6b6b"))
        close.bind("<Leave>", lambda _e: close.configure(fg=LABEL))
        for seq in ("<Button-1>", "<B1-Motion>"):
            bar.bind(seq, self._drag)
        bar.bind("<Button-1>", self._drag)

        body = tk.Frame(outer, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=(10, 0))

        tk.Label(body, text="原文", bg=BG, fg=LABEL, font=FONT_SMALL, anchor="w").pack(fill="x")
        shown = self.source if len(self.source) <= 80 else self.source[:77] + "…"
        src = tk.Label(
            body, text=shown, bg=CARD, fg=SRC_FG, font=FONT_SRC, anchor="w", justify="left",
            wraplength=400, padx=10, pady=7,
        )
        src.pack(fill="x", pady=(4, 0))
        src.bind("<Button-1>", lambda _e: self._drag(_e))

        tk.Label(body, text="↓", bg=BG, fg="#4a525e", font=FONT_SMALL).pack(pady=(6, 2))
        tk.Label(body, text="项目名", bg=BG, fg=LABEL, font=FONT_SMALL, anchor="w").pack(fill="x")

        self.out_frame = tk.Frame(
            body, bg=OUT_BG, highlightthickness=1, highlightbackground=OUT_BORDER
        )
        self.out_frame.pack(fill="x", pady=(4, 0))
        self.out = tk.Label(
            self.out_frame, text="", bg=OUT_BG, fg=OUT_FG, font=FONT_OUT,
            anchor="w", justify="left", wraplength=400, padx=10, pady=9,
        )
        self.out.pack(fill="x")

        chips = tk.Frame(body, bg=BG)
        chips.pack(fill="x", pady=(10, 0))
        self.chips: dict[str, tk.Label] = {}
        for key, text in (("kebab", "kebab-case"), ("snake", "snake_case"), ("pascal", "PascalCase")):
            lbl = tk.Label(
                chips, text=text, bg="#1a1d22", fg="#8b939f", font=FONT_SMALL,
                padx=8, pady=3, cursor="hand2",
            )
            lbl.pack(side="left", padx=(0, 6))
            lbl.bind("<Button-1>", lambda _e, k=key: self._set_style(k))
            self.chips[key] = lbl

        self.status = tk.Label(chips, text="", bg=BG, fg=HINT, font=FONT_SMALL)
        self.status.pack(side="right")

        foot = tk.Frame(outer, bg=BG)
        foot.pack(fill="x", padx=14, pady=(12, 12))
        self.btn_copy = self._button(foot, "复制到剪贴板", self.copy, primary=True)
        self.btn_copy.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if self.filename:
            self.btn_rename = self._button(foot, "重命名", self._rename)
            self.btn_rename.pack(side="left", fill="x", expand=True)
        else:
            self._button(foot, "关闭", self.root.destroy).pack(side="left", fill="x", expand=True)

        tk.Label(
            outer, text="已自动复制 · Esc 关闭 · Enter 再复制", bg=BG, fg=HINT, font=FONT_SMALL
        ).pack(pady=(0, 10))

    def _button(self, parent, text, command, *, primary=False):
        lbl = tk.Label(
            parent, text=text, bg=PRIMARY_BG if primary else BTN_BG,
            fg=PRIMARY_FG if primary else BTN_FG, font=FONT_BTN, pady=8, cursor="hand2",
        )
        lbl.bind("<Button-1>", lambda _e: command())
        return lbl

    def _place(self) -> None:
        self.root.update_idletasks()
        w = 460
        h = self.root.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw - w - 48
        y = max(80, sh // 2 - h // 2 - 60)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # ---------- 行为 ----------
    def _drag(self, event) -> None:
        self.root.geometry(f"+{event.x_root - 40}+{event.y_root - 12}")

    def current_name(self) -> str:
        # self.english 已经是英文；filename 只用来取扩展名和前导点
        if self.filename:
            return compose(self.english, self.filename, self.style, MAX_LEN)
        return normalize(self.english, self.style, MAX_LEN)

    def _refresh_result(self) -> None:
        try:
            name = self.current_name()
        except ValueError as exc:
            name = f"（无法生成：{exc}）"
        self.out.configure(text=name)
        for key, lbl in self.chips.items():
            on = key == self.style
            lbl.configure(
                bg="#12261c" if on else "#1a1d22",
                fg="#6ee7a0" if on else "#8b939f",
            )
        self.root.update_idletasks()

    def _set_style(self, style: str) -> None:
        self.style = style
        self._refresh_result()

    def copy(self, close: bool = False) -> None:
        try:
            name = self.current_name()
        except ValueError:
            return
        if clipboard.set_text(name):
            self.status.configure(text="已复制", fg="#6ee7a0")
            self.root.after(1400, lambda: self.status.configure(text="", fg=HINT))
        else:
            self.status.configure(text="剪贴板被占用", fg="#ff6b6b")
        if close:
            self.root.destroy()

    def _rename(self) -> None:
        if not self.on_rename:
            return
        try:
            self.on_rename(self.current_name())
        except Exception as exc:  # 重命名失败要让用户看到原因
            self.status.configure(text=str(exc)[:40], fg="#ff6b6b")
            return
        self.root.destroy()

    def run(self) -> None:
        if self.style not in STYLES:
            self.style = "kebab"
        self.root.mainloop()


def show_error(message: str, source: str = "") -> None:
    """错误弹窗：保持同一套视觉，不让用户在控制台里找原因。"""
    _dpi_aware()
    root = tk.Tk()
    root.overrideredirect(True)
    root.configure(bg=BG)
    root.attributes("-topmost", True)
    w = 420
    frame = tk.Frame(root, bg=BG, highlightthickness=1, highlightbackground="#6b2b2b")
    frame.pack(fill="both", expand=True)
    tk.Label(frame, text="翻译失败", bg=BG, fg="#ff8080", font=FONT_UI).pack(
        anchor="w", padx=14, pady=(14, 4)
    )
    if source:
        tk.Label(
            frame, text=source[:60], bg=BG, fg=SRC_FG, font=FONT_SMALL, wraplength=380,
            justify="left", anchor="w",
        ).pack(fill="x", padx=14)
    tk.Label(
        frame, text=message, bg=BG, fg="#b6bec9", font=FONT_SMALL, wraplength=380,
        justify="left", anchor="w",
    ).pack(fill="x", padx=14, pady=(8, 6))
    tk.Label(frame, text="原剪贴板内容已保留，按 Esc 或点此关闭", bg=BG, fg=HINT, font=FONT_SMALL).pack(
        padx=14, pady=(0, 6)
    )
    btn = tk.Label(frame, text="知道了", bg=BTN_BG, fg=BTN_FG, font=FONT_UI, pady=7, cursor="hand2")
    btn.pack(fill="x", padx=14, pady=(0, 14))
    btn.bind("<Button-1>", lambda _e: root.destroy())
    root.bind("<Escape>", lambda _e: root.destroy())
    root.update_idletasks()
    h = root.winfo_reqheight()
    x = root.winfo_screenwidth() - w - 48
    y = max(80, root.winfo_screenheight() // 2 - h // 2 - 60)
    root.geometry(f"{w}x{h}+{x}+{y}")
    root.mainloop()