"""Crop profile and settings models."""

import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Optional

from ..utils.config import PROFILES_DIR


class CropType(Enum):
    FREEFORM = "freeform"
    ASPECT_RATIO = "aspect_ratio"
    FIXED_SIZE = "fixed_size"
    PERCENTAGE = "percentage"
    CENTER = "center"
    SMART = "smart"

    @property
    def label(self) -> str:
        return {
            CropType.FREEFORM: "Freeform",
            CropType.ASPECT_RATIO: "Aspect Ratio",
            CropType.FIXED_SIZE: "Fixed Size",
            CropType.PERCENTAGE: "Percentage",
            CropType.CENTER: "Center Crop",
            CropType.SMART: "Smart / Auto",
        }[self]


ASPECT_RATIOS = {
    "free": None,
    "1:1": 1.0,
    "4:3": 4 / 3,
    "3:4": 3 / 4,
    "16:9": 16 / 9,
    "9:16": 9 / 16,
    "3:2": 3 / 2,
    "2:3": 2 / 3,
    "5:4": 5 / 4,
    "4:5": 4 / 5,
    "21:9": 21 / 9,
    "2:1": 2.0,
    "1:2": 0.5,
}


@dataclass
class CropSettings:
    crop_type: CropType = CropType.FREEFORM
    aspect_ratio_key: str = "free"

    # Freeform / aspect_ratio: crop rect as fractions 0..1 of image
    x: float = 0.0
    y: float = 0.0
    w: float = 1.0
    h: float = 1.0

    # Fixed size (pixels)
    fixed_width: int = 800
    fixed_height: int = 600

    # Percentage
    percent_left: float = 0.0
    percent_top: float = 0.0
    percent_right: float = 0.0
    percent_bottom: float = 0.0

    # Center crop
    center_width: int = 512
    center_height: int = 512

    @property
    def aspect_ratio(self) -> Optional[float]:
        return ASPECT_RATIOS.get(self.aspect_ratio_key)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["crop_type"] = self.crop_type.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "CropSettings":
        d = dict(d)
        d["crop_type"] = CropType(d.get("crop_type", "freeform"))
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class OutputSettings:
    output_dir: str = ""
    format: str = "same"       # same | jpg | png | webp | bmp | tiff
    quality: int = 90
    preserve_exif: bool = True
    auto_rename: bool = False
    rename_pattern: str = "{stem}_cropped{suffix}"
    overwrite: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "OutputSettings":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class CropProfile:
    name: str = "Default"
    crop: CropSettings = field(default_factory=CropSettings)
    output: OutputSettings = field(default_factory=OutputSettings)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "crop": self.crop.to_dict(),
            "output": self.output.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CropProfile":
        return cls(
            name=d.get("name", "Default"),
            crop=CropSettings.from_dict(d.get("crop", {})),
            output=OutputSettings.from_dict(d.get("output", {})),
        )

    def save(self, path: Optional[Path] = None):
        if path is None:
            safe_name = "".join(c if c.isalnum() or c in "_ -" else "_" for c in self.name)
            path = PROFILES_DIR / f"{safe_name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
        return path

    @classmethod
    def load(cls, path: Path) -> "CropProfile":
        with open(path) as f:
            return cls.from_dict(json.load(f))

    @staticmethod
    def list_saved() -> list[Path]:
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        return sorted(PROFILES_DIR.glob("*.json"))
