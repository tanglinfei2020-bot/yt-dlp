"""后台下载引擎：线程中运行 YoutubeDL，通过进度钩子回写任务状态。

设计要点：
- 任务状态机：queued → downloading → completed / failed / paused / cancelled
- 暂停以「取消当前下载 + 保留 .part 文件」实现，恢复时 yt-dlp 自动断点续传
- 工作线程通过信号量限制最大并发，UI 线程只读取任务属性（GIL 保证原子性）
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadCancelled


# 格式预设 → yt-dlp format 表达式
FORMAT_PRESETS = {
    "best": "bestvideo*+bestaudio/best",
    "2160p": "bestvideo[height<=2160]+bestaudio/best[height<=2160]",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "audio_mp3": "bestaudio/best",
    "audio_m4a": "bestaudio/best",
}

STATUS_LABELS = {
    "queued": "排队中",
    "downloading": "下载中",
    "paused": "已暂停",
    "completed": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
}


@dataclass
class DownloadTask:
    """单个下载任务的运行时状态。"""

    url: str
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = ""
    status: str = "queued"
    format_preset: str = "best"
    progress: float = 0.0
    downloaded_bytes: int = 0
    total_bytes: Optional[int] = None
    speed: float = 0.0
    eta: Optional[int] = None
    filepath: str = ""
    error: str = ""
    created_at: float = field(default_factory=time.time)
    cancel_requested: bool = False
    last_update: float = 0.0

    @property
    def is_audio(self) -> bool:
        return self.format_preset.startswith("audio")

    def to_row(self) -> tuple:
        """转换为表格行数据。"""
        return (self.task_id, self.title or self.url, STATUS_LABELS[self.status],
                self.progress, self.downloaded_bytes, self.total_bytes,
                self.speed, self.eta, self.filepath)


class DownloadManager:
    """管理全部下载任务与并发工作线程。"""

    def __init__(self, settings):
        self._settings = settings
        self._tasks: list[DownloadTask] = []
        self._lock = threading.Lock()
        self._semaphore = threading.Semaphore(settings.max_concurrent)
        self._on_change = None

    def set_change_listener(self, callback) -> None:
        self._on_change = callback

    def update_settings(self, settings) -> None:
        """设置变更后重建并发信号量。"""
        self._settings = settings
        self._semaphore = threading.Semaphore(max(1, settings.max_concurrent))

    @property
    def tasks(self) -> list[DownloadTask]:
        return list(self._tasks)

    def get_task(self, task_id: str) -> Optional[DownloadTask]:
        return next((task for task in self._tasks if task.task_id == task_id), None)

    def add_tasks(self, urls: list[str], format_preset: str,
                  extra: Optional[dict] = None) -> int:
        """批量创建任务并启动工作线程，返回新增数量。"""
        count = 0
        for url in (u.strip() for u in urls if u.strip()):
            task = DownloadTask(url=url, format_preset=format_preset)
            with self._lock:
                self._tasks.append(task)
            worker = threading.Thread(target=self._run_task,
                                      args=(task, extra or {}), daemon=True)
            worker.start()
            count += 1
        self._notify()
        return count

    def pause_task(self, task_id: str) -> None:
        task = self.get_task(task_id)
        if task and task.status == "downloading":
            task.cancel_requested = True

    def resume_task(self, task_id: str) -> None:
        task = self.get_task(task_id)
        if task and task.status in ("paused", "failed", "cancelled"):
            task.cancel_requested = False
            task.status = "queued"
            task.error = ""
            worker = threading.Thread(target=self._run_task,
                                      args=(task, {}), daemon=True)
            worker.start()
            self._notify()

    def cancel_task(self, task_id: str) -> None:
        task = self.get_task(task_id)
        if task and task.status in ("queued", "downloading", "paused"):
            task.cancel_requested = True
            task.status = "cancelled"
            self._notify()

    def remove_task(self, task_id: str) -> None:
        with self._lock:
            self._tasks = [t for t in self._tasks if t.task_id != task_id]
        self._notify()

    def retry_task(self, task_id: str) -> None:
        self.resume_task(task_id)

    def _build_options(self, task: DownloadTask, extra: dict) -> dict:
        """根据设置与任务构造 YoutubeDL 参数字典。"""
        settings = self._settings
        output_template = str(Path(settings.download_dir) / "%(title)s.%(ext)s")
        options = {
            "format": FORMAT_PRESETS.get(task.format_preset, FORMAT_PRESETS["best"]),
            "outtmpl": {"default": output_template},
            "noprogress": True,
            "ignoreerrors": False,
            "retries": 5,
            "continuedl": True,
            "progress_hooks": [lambda hook: self._progress_hook(task, hook)],
        }
        if settings.proxy:
            options["proxy"] = settings.proxy
        if settings.ratelimit:
            options["ratelimit"] = self._parse_rate(settings.ratelimit)
        if settings.ffmpeg_location:
            options["ffmpeg_location"] = settings.ffmpeg_location
        if settings.cookies_browser:
            options["cookiesfrombrowser"] = (settings.cookies_browser,)
        if task.format_preset == "audio_mp3":
            options["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]
        elif task.format_preset == "audio_m4a":
            options["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}]
        if settings.write_subtitles:
            options["writesubtitles"] = True
        if settings.auto_subtitles:
            options["writeautomaticsub"] = True
        if settings.embed_thumbnail:
            options["postprocessors"] = options.get("postprocessors", []) + [
                {"key": "EmbedThumbnail"}]
        options.update(extra)
        return options

    @staticmethod
    def _parse_rate(value: str) -> int:
        """把人类可读速率（如 2M）换算为字节/秒。"""
        value = value.strip().upper()
        units = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}
        if value and value[-1] in units:
            return int(float(value[:-1]) * units[value[-1]])
        return int(float(value))

    def _progress_hook(self, task: DownloadTask, hook: dict) -> None:
        """YoutubeDL 进度钩子，回写任务状态并处理取消/暂停。"""
        if task.cancel_requested:
            if task.status != "cancelled":
                task.status = "paused"
            raise DownloadCancelled("User requested stop")
        status = hook.get("status")
        if status == "downloading":
            task.status = "downloading"
            task.downloaded_bytes = hook.get("downloaded_bytes") or 0
            task.total_bytes = hook.get("total_bytes") or hook.get(
                "total_bytes_estimate")
            task.speed = hook.get("speed") or 0.0
            task.eta = hook.get("eta")
            if task.total_bytes:
                task.progress = min(
                    100.0, task.downloaded_bytes / task.total_bytes * 100)
            task.title = hook.get("info_dict", {}).get("title", task.title)
            task.last_update = time.time()
        elif status == "finished":
            task.progress = 100.0
            task.filepath = hook.get("filename", "")
            task.speed = 0.0
            task.eta = 0

    def _run_task(self, task: DownloadTask, extra: dict) -> None:
        """工作线程主体：获取信号量后执行下载。"""
        with self._semaphore:
            if task.cancel_requested or task.status == "cancelled":
                return
            task.status = "downloading"
            self._notify()
            options = self._build_options(task, extra)
            try:
                with YoutubeDL(options) as ydl:
                    info = ydl.extract_info(task.url, download=True)
                if info and not task.filepath:
                    task.filepath = info.get("requested_downloads", [{}])[
                        0].get("filepath", "")
                    task.title = info.get("title", task.title)
                if not task.cancel_requested:
                    task.status = "completed"
                    task.progress = 100.0
            except DownloadCancelled:
                pass
            except Exception as exc:  # 网络/解析/后处理错误统一回写
                if task.status != "cancelled":
                    task.status = "failed"
                    task.error = str(exc)[:300]
            finally:
                task.speed = 0.0
                self._notify()

    def _notify(self) -> None:
        if self._on_change:
            self._on_change()

    def statistics(self) -> dict:
        """汇总各状态任务数量与总下载字节。"""
        stats = {"total": len(self._tasks), "bytes": 0}
        for status in STATUS_LABELS:
            stats[status] = sum(1 for t in self._tasks if t.status == status)
        stats["bytes"] = sum(t.downloaded_bytes for t in self._tasks
                             if t.status == "completed")
        return stats
