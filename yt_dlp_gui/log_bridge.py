"""日志桥接：把 YoutubeDL 的 logger 输出转发到线程安全队列，供 UI 日志面板消费。"""

from __future__ import annotations

import datetime
import queue
from dataclasses import dataclass


LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass
class LogEntry:
    """单条日志。"""

    timestamp: str
    level: str
    source: str
    message: str

    def render(self) -> str:
        return f"[{self.timestamp}] [{self.level}] [{self.source}] {self.message}"


class GuiLogger:
    """实现 yt-dlp 要求的 logger 协议（debug/info/warning/error）。"""

    def __init__(self, log_queue: "queue.Queue", source: str):
        self._queue = log_queue
        self._source = source

    def _emit(self, level: str, message: str) -> None:
        now = datetime.datetime.now().strftime("%H:%M:%S")
        entry = LogEntry(now, level, self._source, str(message).rstrip())
        self._queue.put(entry)

    def debug(self, message: str) -> None:
        self._emit("DEBUG", message)

    def info(self, message: str) -> None:
        self._emit("INFO", message)

    def warning(self, message: str) -> None:
        self._emit("WARNING", message)

    def error(self, message: str) -> None:
        self._emit("ERROR", message)


class LogHub:
    """全局日志中心，管理队列并提供便捷方法。"""

    def __init__(self):
        self._queue: "queue.Queue[LogEntry]" = queue.Queue()

    def create_logger(self, source: str) -> GuiLogger:
        return GuiLogger(self._queue, source)

    def log(self, level: str, source: str, message: str) -> None:
        self.create_logger(source)._emit(level, message)

    def drain(self) -> list[LogEntry]:
        """取出当前缓冲的全部日志，非阻塞。"""
        entries = []
        while True:
            try:
                entries.append(self._queue.get_nowait())
            except queue.Empty:
                return entries
