"""GUI 配置持久化：以 JSON 形式存放在用户目录下。"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


CONFIG_DIR = Path(os.path.expanduser("~")) / ".yt-dlp-gui"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class AppSettings:
    """应用级设置，字段与设置对话框一一对应。"""

    download_dir: str = str(Path(os.path.expanduser("~")) / "Downloads")
    max_concurrent: int = 2
    theme: str = "light"
    proxy: str = ""
    ratelimit: str = ""
    ffmpeg_location: str = ""
    cookies_browser: str = ""
    default_format: str = "best"
    write_subtitles: bool = False
    auto_subtitles: bool = False
    embed_thumbnail: bool = False
    window_width: int = 1100
    window_height: int = 680
    extra_opts: dict = field(default_factory=dict)

    @classmethod
    def load(cls) -> "AppSettings":
        """读取配置；文件缺失或损坏时回退到默认值。"""
        if not CONFIG_FILE.exists():
            return cls()
        try:
            with CONFIG_FILE.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            known = {key: value for key, value in data.items()
                     if key in cls.__dataclass_fields__}
            return cls(**known)
        except (json.JSONDecodeError, TypeError, OSError):
            return cls()

    def save(self) -> None:
        """把当前设置写入磁盘，自动创建父目录。"""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with CONFIG_FILE.open("w", encoding="utf-8") as handle:
            json.dump(asdict(self), handle, ensure_ascii=False, indent=2)
