"""Image item data model."""

from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Optional


class ImageStatus(Enum):
    PENDING = auto()
    QUEUED = auto()
    PROCESSING = auto()
    DONE = auto()
    ERROR = auto()
    SKIPPED = auto()

    @property
    def label(self) -> str:
        return self.name.capitalize()

    @property
    def color(self) -> str:
        return {
            ImageStatus.PENDING: "#888888",
            ImageStatus.QUEUED: "#4fc3f7",
            ImageStatus.PROCESSING: "#ffb74d",
            ImageStatus.DONE: "#81c784",
            ImageStatus.ERROR: "#e57373",
            ImageStatus.SKIPPED: "#ce93d8",
        }[self]


@dataclass
class ImageItem:
    path: Path
    status: ImageStatus = ImageStatus.PENDING
    error_message: str = ""
    width: int = 0
    height: int = 0
    file_size: int = 0
    output_path: Optional[Path] = None
    _thumbnail_cache: Optional[object] = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if isinstance(self.path, str):
            self.path = Path(self.path)

    @property
    def filename(self) -> str:
        return self.path.name

    @property
    def stem(self) -> str:
        return self.path.stem

    @property
    def suffix(self) -> str:
        return self.path.suffix.lower()

    @property
    def display_size(self) -> str:
        if self.width and self.height:
            return f"{self.width}×{self.height}"
        return "?"

    @property
    def display_filesize(self) -> str:
        if not self.file_size:
            return ""
        for unit in ("B", "KB", "MB", "GB"):
            if self.file_size < 1024:
                return f"{self.file_size:.0f} {unit}"
            self.file_size /= 1024
        return f"{self.file_size:.1f} GB"

    def load_metadata(self) -> bool:
        try:
            from PIL import Image

            stat = self.path.stat()
            self.file_size = stat.st_size
            with Image.open(self.path) as img:
                self.width, self.height = img.size
            return True
        except Exception as e:
            self.error_message = str(e)
            return False

    def reset(self):
        self.status = ImageStatus.PENDING
        self.error_message = ""
        self.output_path = None
