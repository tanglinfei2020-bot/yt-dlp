"""模态对话框：添加下载、应用设置。"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .download_manager import FORMAT_PRESETS


BROWSER_CHOICES = ["", "chrome", "edge", "firefox", "brave", "opera", "safari", "chromium"]
THEME_CHOICES = ["light", "dark"]


class _Modal(tk.Toplevel):
    """模态对话框基类。"""

    def __init__(self, parent, title: str, width: int = 520, height: int = 420):
        super().__init__(parent)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result = None
        self._center(parent)

    def _center(self, parent) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")


class AddDownloadDialog(_Modal):
    """添加下载任务对话框：多行 URL + 格式预设。"""

    def __init__(self, parent, settings):
        super().__init__(parent, "添加下载", 560, 460)
        self._settings = settings
        self._build()

    def _build(self) -> None:
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="视频链接（每行一个，支持播放列表）：").pack(anchor="w")
        self.url_text = tk.Text(frame, height=10, wrap="word",
                                font=("Segoe UI", 10), relief="solid", borderwidth=1)
        self.url_text.pack(fill="both", expand=True, pady=(6, 12))
        option_row = ttk.Frame(frame)
        option_row.pack(fill="x")
        ttk.Label(option_row, text="格式预设：").pack(side="left")
        self.format_var = tk.StringVar(value=self._settings.default_format)
        format_box = ttk.Combobox(
            option_row, textvariable=self.format_var, state="readonly",
            values=list(FORMAT_PRESETS.keys()), width=14)
        format_box.pack(side="left", padx=(8, 20))
        self.subtitle_var = tk.BooleanVar(value=self._settings.write_subtitles)
        ttk.Checkbutton(option_row, text="下载字幕",
                        variable=self.subtitle_var).pack(side="left")
        ttk.Label(frame, text=f"保存目录：{self._settings.download_dir}",
                  style="Muted.TLabel").pack(anchor="w", pady=(12, 0))
        button_row = ttk.Frame(frame)
        button_row.pack(fill="x", side="bottom", pady=(14, 0))
        ttk.Button(button_row, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(button_row, text="开始下载", style="Accent.TButton",
                   command=self._on_ok).pack(side="right", padx=(0, 10))

    def _on_ok(self) -> None:
        urls = [line for line in self.url_text.get("1.0", "end").splitlines()
                if line.strip()]
        if not urls:
            messagebox.showwarning("提示", "请输入至少一个链接", parent=self)
            return
        self.result = {
            "urls": urls,
            "format": self.format_var.get(),
            "subtitles": self.subtitle_var.get(),
        }
        self.destroy()


class SettingsDialog(_Modal):
    """应用设置对话框。"""

    def __init__(self, parent, settings):
        super().__init__(parent, "设置", 580, 560)
        self._settings = settings
        self._vars = {}
        self._build()

    def _build(self) -> None:
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill="both", expand=True)
        self._add_path_row(frame, "下载目录", "download_dir", directory=True)
        self._add_path_row(frame, "FFmpeg 位置", "ffmpeg_location", directory=True)
        self._add_entry(frame, "代理（如 socks5://127.0.0.1:1080）", "proxy")
        self._add_entry(frame, "限速（如 2M）", "ratelimit")
        self._add_spin(frame, "最大并发任务数", "max_concurrent", 1, 10)
        self._add_combo(frame, "主题", "theme", THEME_CHOICES)
        self._add_combo(frame, "默认格式", "default_format", list(FORMAT_PRESETS))
        self._add_combo(frame, "Cookie 浏览器", "cookies_browser", BROWSER_CHOICES)
        self._add_check(frame, "下载普通字幕", "write_subtitles")
        self._add_check(frame, "下载自动字幕", "auto_subtitles")
        self._add_check(frame, "嵌入缩略图", "embed_thumbnail")
        button_row = ttk.Frame(frame)
        button_row.pack(fill="x", side="bottom", pady=(14, 0))
        ttk.Button(button_row, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(button_row, text="保存", style="Accent.TButton",
                   command=self._on_save).pack(side="right", padx=(0, 10))

    def _add_entry(self, parent, label: str, key: str) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=26).pack(side="left")
        var = tk.StringVar(value=getattr(self._settings, key))
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
        self._vars[key] = var

    def _add_spin(self, parent, label: str, key: str, minimum: int, maximum: int) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=26).pack(side="left")
        var = tk.IntVar(value=getattr(self._settings, key))
        ttk.Spinbox(row, from_=minimum, to=maximum, textvariable=var,
                    width=8).pack(side="left")
        self._vars[key] = var

    def _add_combo(self, parent, label: str, key: str, values: list) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=26).pack(side="left")
        var = tk.StringVar(value=getattr(self._settings, key))
        ttk.Combobox(row, textvariable=var, values=values, state="readonly",
                     width=18).pack(side="left")
        self._vars[key] = var

    def _add_check(self, parent, label: str, key: str) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        var = tk.BooleanVar(value=getattr(self._settings, key))
        ttk.Checkbutton(row, text=label, variable=var).pack(side="left")
        self._vars[key] = var

    def _add_path_row(self, parent, label: str, key: str, directory: bool) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=26).pack(side="left")
        var = tk.StringVar(value=getattr(self._settings, key))
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="浏览…",
                   command=lambda: self._pick_directory(var)).pack(side="left", padx=6)
        self._vars[key] = var

    @staticmethod
    def _pick_directory(var) -> None:
        selected = filedialog.askdirectory()
        if selected:
            var.set(selected)

    def _on_save(self) -> None:
        for key, var in self._vars.items():
            setattr(self._settings, key, var.get())
        self._settings.save()
        self.result = self._settings
        self.destroy()
