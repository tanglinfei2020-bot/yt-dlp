"""yt-dlp 图形界面包，参考 Mister Download Manager 的页面与功能设计。

入口：
    python -m yt_dlp_gui
"""

from .app import MainWindow

__all__ = ["MainWindow", "main"]


def main() -> int:
    """启动 GUI 主窗口并进入事件循环。"""
    app = MainWindow()
    app.mainloop()
    return 0
