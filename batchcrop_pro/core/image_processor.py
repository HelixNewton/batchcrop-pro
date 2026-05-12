"""Image loading, cropping, and saving with EXIF preservation."""

from pathlib import Path
from typing import Optional, Tuple
from PIL import Image, ImageOps

from ..models.crop_profile import CropSettings, OutputSettings, CropType
from ..utils.config import SUPPORTED_FORMATS
from ..utils.logger import get_logger
from .crop_engine import CropEngine, Box

log = get_logger(__name__)

FORMAT_MAP = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "webp": "WEBP",
    "bmp": "BMP",
    "tiff": "TIFF",
    "tif": "TIFF",
}

SAVE_KWARGS: dict[str, dict] = {
    "JPEG": {"optimize": True},
    "PNG": {"optimize": True},
    "WEBP": {},
    "BMP": {},
    "TIFF": {"compression": "tiff_lzw"},
}


class ImageProcessor:
    def __init__(self):
        self._engine = CropEngine()

    def process(
        self,
        src: Path,
        crop: CropSettings,
        output: OutputSettings,
    ) -> Path:
        """Load, crop, and save. Returns output path."""
        img, exif_bytes = self._load(src)
        img = ImageOps.exif_transpose(img)  # auto-rotate by EXIF orientation

        box = self._compute_box(img, crop, src)
        cropped = img.crop(box)

        out_path = self._resolve_output_path(src, output)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        self._save(cropped, out_path, output, exif_bytes if output.preserve_exif else None)
        log.debug("Saved %s → %s (box=%s)", src.name, out_path.name, box)
        return out_path

    # ------------------------------------------------------------------ #
    # Internals                                                             #
    # ------------------------------------------------------------------ #

    def _load(self, path: Path) -> Tuple[Image.Image, Optional[bytes]]:
        img = Image.open(path)
        exif_bytes: Optional[bytes] = None
        try:
            exif_bytes = img.info.get("exif")
        except Exception:
            pass
        # Convert to RGB for consistent processing (preserve alpha separately)
        if img.mode == "RGBA":
            img = img.convert("RGBA")
        elif img.mode not in ("RGB", "L", "RGBA"):
            img = img.convert("RGB")
        return img, exif_bytes

    def _compute_box(self, img: Image.Image, crop: CropSettings, src: Path) -> Box:
        if crop.crop_type == CropType.SMART:
            try:
                import numpy as np
                arr = np.array(img.convert("RGB"))
                return self._engine.smart_crop_from_array(
                    arr, crop.center_width, crop.center_height
                )
            except Exception as e:
                log.warning("Smart crop failed for %s: %s – using center", src.name, e)
        result = self._engine.compute(img, crop)
        return result.box

    def _resolve_output_path(self, src: Path, output: OutputSettings) -> Path:
        out_dir = Path(output.output_dir) if output.output_dir else src.parent

        if output.format == "same":
            ext = src.suffix
        else:
            ext = "." + output.format.lstrip(".")

        if output.auto_rename:
            name = output.rename_pattern.format(
                stem=src.stem,
                suffix=ext,
                name=src.name,
            )
        else:
            name = src.stem + ext

        target = out_dir / name
        if not output.overwrite:
            target = self._unique_path(target)
        return target

    @staticmethod
    def _unique_path(path: Path) -> Path:
        if not path.exists():
            return path
        stem, suffix = path.stem, path.suffix
        parent = path.parent
        for i in range(1, 10000):
            candidate = parent / f"{stem}_{i}{suffix}"
            if not candidate.exists():
                return candidate
        return path  # give up deduplicating

    def _save(
        self,
        img: Image.Image,
        path: Path,
        output: OutputSettings,
        exif_bytes: Optional[bytes],
    ):
        fmt_key = path.suffix.lstrip(".").upper()
        if fmt_key == "JPG":
            fmt_key = "JPEG"
        if fmt_key not in SAVE_KWARGS:
            fmt_key = "JPEG"

        kwargs = dict(SAVE_KWARGS[fmt_key])
        if fmt_key == "JPEG":
            kwargs["quality"] = output.quality
            if exif_bytes:
                kwargs["exif"] = exif_bytes
            # JPEG can't save RGBA
            if img.mode == "RGBA":
                img = img.convert("RGB")
        elif fmt_key == "PNG" and exif_bytes:
            # PIL PNG exif support varies; best-effort
            try:
                kwargs["exif"] = exif_bytes
            except Exception:
                pass
        elif fmt_key == "WEBP":
            kwargs["quality"] = output.quality
            if exif_bytes:
                kwargs["exif"] = exif_bytes

        img.save(path, format=fmt_key, **kwargs)

    # ------------------------------------------------------------------ #
    # Utility                                                               #
    # ------------------------------------------------------------------ #

    @staticmethod
    def is_supported(path: Path) -> bool:
        return path.suffix.lower() in SUPPORTED_FORMATS

    @staticmethod
    def generate_thumbnail(path: Path, size: int = 140) -> Optional[Image.Image]:
        try:
            img = Image.open(path)
            img = ImageOps.exif_transpose(img)
            img.thumbnail((size, size), Image.LANCZOS)
            return img
        except Exception as e:
            log.debug("Thumbnail failed for %s: %s", path, e)
            return None
