"""主窗口：工具栏 + 分类侧栏 + 下载列表 + 迷你模式，布局对标 Mister Download Manager。"""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from .dialogs import AddDownloadDialog, SettingsDialog
from .download_manager import STATUS_LABELS, DownloadManager
from .settings import AppSettings
from .theme import apply_theme


CATEGORIES = [
    ("all", "全部任务"),
    ("downloading", "下载中"),
    ("queued", "排队中"),
    ("paused", "已暂停"),
    ("completed", "已完成"),
    ("failed", "失败"),
    ("cancelled", "已取消"),
]

COLUMNS = ("title", "status", "progress", "size", "speed", "eta", "path")
COLUMN_HEADERS = {"title": "名称", "status": "状态", "progress": "进度",
                  "size": "大小", "speed": "速度", "eta": "剩余时间", "path": "保存位置"}


def format_bytes(value: float) -> str:
    """字节数人类可读化。"""
    if not value:
        return "-"
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024


def format_eta(seconds) -> str:
    """剩余秒数格式化为 hh:mm:ss。"""
    if not seconds:
        return "-"
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{sec:02d}"


class MainWindow(tk.Tk):
    """GUI 主窗口。"""

    def __init__(self):
        super().__init__()
        self.settings = AppSettings.load()
        self.manager = DownloadManager(self.settings)
        self.manager.set_change_listener(self.refresh_table)
        self.current_category = "all"
        self.mini_window = None
        self._configure_window()
        self._build_layout()
        self.after(1000, self._tick)

    def _configure_window(self) -> None:
        self.title("yt-dlp 下载管理器")
        self.geometry(f"{self.settings.window_width}x{self.settings.window_height}")
        self.minsize(900, 560)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        self.colors = apply_theme(self, self.settings.theme)
        self._build_toolbar()
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)
        self._build_content(body)
        self._build_statusbar()

    def _build_toolbar(self) -> None:
        toolbar = ttk.Frame(self, padding=(10, 8))
        toolbar.pack(fill="x")
        buttons = [
            ("＋ 添加下载", "Accent.TButton", self.open_add_dialog),
            ("继续", "TButton", self.action_resume),
            ("暂停", "TButton", self.action_pause),
            ("取消", "TButton", self.action_cancel),
            ("重试", "TButton", self.action_retry),
            ("删除", "TButton", self.action_remove),
            ("打开文件夹", "TButton", self.action_open_folder),
            ("迷你模式", "TButton", self.open_mini_mode),
            ("切换主题", "TButton", self.toggle_theme),
            ("设置", "TButton", self.open_settings),
        ]
        for text, style, command in buttons:
            ttk.Button(toolbar, text=text, style=style,
                       command=command).pack(side="left", padx=3)

    def _build_sidebar(self, parent) -> None:
        sidebar = ttk.Frame(parent, style="Sidebar.TFrame", width=190)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="  分类", style="Header.TLabel").pack(
            fill="x", pady=(14, 8))
        self.category_buttons = {}
        for key, label in CATEGORIES:
            button = ttk.Button(sidebar, text=f"  {label}",
                                style="Category.TButton",
                                command=lambda k=key: self.select_category(k))
            button.pack(fill="x", padx=8, pady=1)
            self.category_buttons[key] = button
        self.category_buttons["all"].state(["selected"])
        ttk.Label(sidebar, text="  统计", style="Header.TLabel").pack(
            fill="x", pady=(24, 6))
        self.stats_label = ttk.Label(sidebar, text="", style="SidebarMuted.TLabel",
                                     justify="left")
        self.stats_label.pack(fill="x", padx=14)

    def _build_content(self, parent) -> None:
        content = ttk.Frame(parent, padding=(12, 8))
        content.pack(side="left", fill="both", expand=True)
        paned = tk.PanedWindow(content, orient="vertical",
                               bg=self.colors["border"], sashwidth=5, bd=0)
        paned.pack(fill="both", expand=True)
        list_frame = ttk.Frame(paned)
        log_frame = ttk.Frame(paned)
        paned.add(list_frame, stretch="first")
        paned.add(log_frame, stretch="never")
        self._build_download_tree(list_frame)
        self._build_log_panel(log_frame)
        self._sort_state = {"column": "title", "reverse": False}
        self._build_context_menu()

    def _build_download_tree(self, frame) -> None:
        self.tree = ttk.Treeview(frame, columns=COLUMNS, show="headings",
                                 selectmode="extended")
        for column in COLUMNS:
            self.tree.heading(column, text=COLUMN_HEADERS[column],
                              command=lambda c=column: self._sort_by_column(c))
        widths = {"title": 260, "status": 80, "progress": 90, "size": 100,
                  "speed": 100, "eta": 90, "path": 240}
        for column, width in widths.items():
            self.tree.column(column, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _event: self.action_open_folder())
        self.tree.bind("<Button-3>", self._show_context_menu)

    def _build_log_panel(self, frame) -> None:
        header = ttk.Frame(frame)
        header.pack(fill="x", pady=(8, 4))
        ttk.Label(header, text="运行日志", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="清空日志",
                   command=self._clear_logs).pack(side="right")
        self.log_text = tk.Text(
            frame, height=10, wrap="word", relief="solid", borderwidth=1,
            font=("Consolas", 9), bg=self.colors["surface"],
            fg=self.colors["text"], insertbackground=self.colors["text"],
            state="disabled")
        log_scroll = ttk.Scrollbar(frame, orient="vertical",
                                   command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        level_colors = {
            "DEBUG": self.colors["muted"], "INFO": self.colors["text"],
            "WARNING": self.colors["warning"], "ERROR": self.colors["danger"]}
        for level, color in level_colors.items():
            self.log_text.tag_config(level, foreground=color)

    def _clear_logs(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _drain_logs(self) -> None:
        entries = self.manager.log_hub.drain()
        if not entries:
            return
        self.log_text.configure(state="normal")
        for entry in entries:
            self.log_text.insert("end", entry.render() + "\n", entry.level)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _build_context_menu(self) -> None:
        self.context_menu = tk.Menu(self, tearoff=0)
        actions = [("继续", self.action_resume), ("暂停", self.action_pause),
                   ("取消", self.action_cancel), ("重试", self.action_retry),
                   ("删除", self.action_remove),
                   ("打开文件夹", self.action_open_folder)]
        for label, command in actions:
            self.context_menu.add_command(label=label, command=command)

    def _show_context_menu(self, event) -> None:
        row_id = self.tree.identify_row(event.y)
        if row_id:
            if row_id not in self.tree.selection():
                self.tree.selection_set(row_id)
            self.context_menu.tk_popup(event.x_root, event.y_root)

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self, padding=(14, 6))
        bar.pack(fill="x", side="bottom")
        self.detail_label = ttk.Label(bar, text="未选择任务", style="Muted.TLabel")
        self.detail_label.pack(side="left")
        self.progress_bar = ttk.Progressbar(bar, length=260, mode="determinate")
        self.progress_bar.pack(side="right")

    # ---------- 数据刷新 ----------

    def _filtered_tasks(self) -> list:
        tasks = self.manager.tasks
        if self.current_category != "all":
            tasks = [task for task in tasks if task.status == self.current_category]
        column = self._sort_state["column"]
        reverse = self._sort_state["reverse"]
        return sorted(tasks, key=lambda task: getattr(task, column, "") or 0,
                      reverse=reverse)

    def refresh_table(self) -> None:
        selected = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())
        for task in self._filtered_tasks():
            row = self._task_row_values(task)
            tags = (task.task_id,)
            self.tree.insert("", "end", iid=task.task_id, values=row, tags=tags)
            if task.task_id in selected:
                self.tree.selection_add(task.task_id)
        self._update_stats()
        self._update_detail()

    def _task_row_values(self, task) -> tuple:
        return (task.title or task.url, STATUS_LABELS[task.status],
                f"{task.progress:.1f}%",
                format_bytes(task.total_bytes or task.downloaded_bytes),
                f"{format_bytes(task.speed)}/s" if task.speed else "-",
                format_eta(task.eta), task.filepath or "-")

    def _update_stats(self) -> None:
        stats = self.manager.statistics()
        text = (f"  总计：{stats['total']}\n"
                f"  下载中：{stats['downloading']}\n"
                f"  排队：{stats['queued']}\n"
                f"  已完成：{stats['completed']}\n"
                f"  失败：{stats['failed']}\n"
                f"  已下载：{format_bytes(stats['bytes'])}")
        self.stats_label.configure(text=text)

    def _update_detail(self) -> None:
        task = self._selected_task()
        if not task:
            self.detail_label.configure(text="未选择任务")
            self.progress_bar.configure(value=0)
            return
        detail = (f"{task.title or task.url}　|　{STATUS_LABELS[task.status]}　|　"
                  f"{task.progress:.1f}%　|　{format_bytes(task.speed)}/s　|　"
                  f"剩余 {format_eta(task.eta)}")
        if task.error:
            detail += f"　|　错误：{task.error}"
        self.detail_label.configure(text=detail)
        self.progress_bar.configure(value=task.progress)

    def _sort_by_column(self, column: str) -> None:
        if self._sort_state["column"] == column:
            self._sort_state["reverse"] = not self._sort_state["reverse"]
        else:
            self._sort_state = {"column": column, "reverse": False}
        self.refresh_table()

    # ---------- 交互动作 ----------

    def select_category(self, key: str) -> None:
        self.current_category = key
        for category, button in self.category_buttons.items():
            button.state(["selected"] if category == key else ["!selected"])
        self.refresh_table()

    def _selected_ids(self) -> list:
        return list(self.tree.selection())

    def _selected_task(self):
        ids = self._selected_ids()
        return self.manager.get_task(ids[0]) if ids else None

    def open_add_dialog(self) -> None:
        dialog = AddDownloadDialog(self, self.settings)
        self.wait_window(dialog)
        if not dialog.result:
            return
        result = dialog.result
        extra = {"writesubtitles": result["subtitles"]}
        self.manager.add_tasks(result["urls"], result["format"], extra)

    def open_settings(self) -> None:
        dialog = SettingsDialog(self, self.settings)
        self.wait_window(dialog)
        if dialog.result:
            self.manager.update_settings(self.settings)
            self._rebuild_ui()

    def toggle_theme(self) -> None:
        self.settings.theme = ("dark" if self.settings.theme == "light" else "light")
        self.settings.save()
        self._rebuild_ui()

    def _rebuild_ui(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        self.colors = apply_theme(self, self.settings.theme)
        self._build_layout()
        self.refresh_table()

    def action_resume(self) -> None:
        for task_id in self._selected_ids():
            self.manager.resume_task(task_id)

    def action_pause(self) -> None:
        for task_id in self._selected_ids():
            self.manager.pause_task(task_id)

    def action_cancel(self) -> None:
        if messagebox.askyesno("确认", "确定取消选中的任务吗？"):
            for task_id in self._selected_ids():
                self.manager.cancel_task(task_id)

    def action_retry(self) -> None:
        for task_id in self._selected_ids():
            self.manager.retry_task(task_id)

    def action_remove(self) -> None:
        if messagebox.askyesno("确认", "从列表移除选中任务（不删除已下载文件）？"):
            for task_id in self._selected_ids():
                self.manager.remove_task(task_id)

    def action_open_folder(self) -> None:
        task = self._selected_task()
        if not task or not task.filepath:
            return
        folder = os.path.dirname(os.path.abspath(task.filepath))
        self._open_path(folder)

    @staticmethod
    def _open_path(path: str) -> None:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])

    # ---------- 迷你模式 ----------

    def open_mini_mode(self) -> None:
        if self.mini_window and self.mini_window.winfo_exists():
            self.mini_window.lift()
            return
        self.mini_window = MiniMode(self, self.manager)

    # ---------- 定时与生命周期 ----------

    def _tick(self) -> None:
        self.refresh_table()
        self._drain_logs()
        if self.mini_window and self.mini_window.winfo_exists():
            self.mini_window.refresh()
        self.after(1000, self._tick)

    def _on_close(self) -> None:
        self.settings.window_width = self.winfo_width()
        self.settings.window_height = self.winfo_height()
        self.settings.save()
        self.destroy()


class MiniMode(tk.Toplevel):
    """置顶迷你窗口，仅展示活动下载。"""

    def __init__(self, parent, manager):
        super().__init__(parent)
        self.manager = manager
        self.title("迷你模式")
        self.geometry("340x180")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg=parent.colors["bg"])
        ttk.Label(self, text="活动下载", style="Title.TLabel").pack(
            anchor="w", padx=12, pady=(10, 4))
        self.text_label = ttk.Label(self, text="暂无活动任务", justify="left")
        self.text_label.pack(anchor="w", padx=12, pady=4)
        self.mini_progress = ttk.Progressbar(self, length=310, mode="determinate")
        self.mini_progress.pack(padx=12, pady=8)

    def refresh(self) -> None:
        active = [task for task in self.manager.tasks
                  if task.status == "downloading"]
        if not active:
            self.text_label.configure(text="暂无活动任务")
            self.mini_progress.configure(value=0)
            return
        task = active[0]
        text = (f"{task.title[:30]}\n{format_bytes(task.speed)}/s　"
                f"剩余 {format_eta(task.eta)}　（共 {len(active)} 个）")
        self.text_label.configure(text=text)
        self.mini_progress.configure(value=task.progress)
