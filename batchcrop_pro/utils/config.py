"""Application configuration management."""

import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path.home() / ".config" / "batchcrop_pro"
CONFIG_FILE = CONFIG_DIR / "config.json"
PROFILES_DIR = CONFIG_DIR / "profiles"
LOG_FILE = Path.home() / ".local" / "share" / "batchcrop_pro" / "app.log"

SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}

DEFAULT_CONFIG: dict[str, Any] = {
    "theme": "dark",
    "thumbnail_size": 140,
    "output_dir": str(Path.home() / "Pictures" / "BatchCrop_Output"),
    "output_format": "same",
    "output_quality": 90,
    "preserve_exif": True,
    "auto_rename": False,
    "rename_pattern": "{stem}_cropped{suffix}",
    "parallel_workers": min(os.cpu_count() or 4, 8),
    "show_grid": True,
    "last_import_dir": str(Path.home()),
    "last_output_dir": str(Path.home() / "Pictures"),
    "recent_profiles": [],
    "default_crop_type": "freeform",
    "default_aspect_ratio": "free",
}


class Config:
    def __init__(self):
        self._data: dict[str, Any] = dict(DEFAULT_CONFIG)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        self._load()

    def _load(self):
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE) as f:
                    saved = json.load(f)
                self._data.update(saved)
            except Exception:
                pass

    def save(self):
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            json.dump(self._data, f, indent=2)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any):
        self._data[key] = value

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __setitem__(self, key: str, value: Any):
        self._data[key] = value


_config: Config | None = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config
