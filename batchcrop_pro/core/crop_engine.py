"""Crop computation algorithms - pure logic, no UI dependencies."""

from dataclasses import dataclass
from typing import Optional, Tuple
from PIL import Image

from ..models.crop_profile import CropSettings, CropType
from ..utils.logger import get_logger

log = get_logger(__name__)

Box = Tuple[int, int, int, int]  # left, top, right, bottom


@dataclass
class CropResult:
    box: Box
    method: str


class CropEngine:
    """Computes crop boxes for various crop strategies."""

    def compute(self, img: Image.Image, settings: CropSettings) -> CropResult:
        w, h = img.size
        dispatch = {
            CropType.FREEFORM: self._freeform,
            CropType.ASPECT_RATIO: self._aspect_ratio,
            CropType.FIXED_SIZE: self._fixed_size,
            CropType.PERCENTAGE: self._percentage,
            CropType.CENTER: self._center,
            CropType.SMART: self._smart,
        }
        fn = dispatch.get(settings.crop_type, self._freeform)
        return fn(w, h, settings)

    # ------------------------------------------------------------------ #
    # Crop strategies                                                       #
    # ------------------------------------------------------------------ #

    def _freeform(self, w: int, h: int, s: CropSettings) -> CropResult:
        box = self._fraction_box(w, h, s.x, s.y, s.w, s.h)
        return CropResult(box, "freeform")

    def _aspect_ratio(self, w: int, h: int, s: CropSettings) -> CropResult:
        ratio = s.aspect_ratio
        if ratio is None:
            return self._freeform(w, h, s)
        # Apply the stored fraction crop, then snap to ratio
        box = self._fraction_box(w, h, s.x, s.y, s.w, s.h)
        box = self._snap_to_ratio(box, ratio, w, h)
        return CropResult(box, f"aspect_ratio({s.aspect_ratio_key})")

    def _fixed_size(self, w: int, h: int, s: CropSettings) -> CropResult:
        fw, fh = min(s.fixed_width, w), min(s.fixed_height, h)
        cx, cy = w // 2, h // 2
        left = max(0, cx - fw // 2)
        top = max(0, cy - fh // 2)
        box = (left, top, left + fw, top + fh)
        return CropResult(box, f"fixed({fw}x{fh})")

    def _percentage(self, w: int, h: int, s: CropSettings) -> CropResult:
        pl = int(w * s.percent_left / 100)
        pt = int(h * s.percent_top / 100)
        pr = int(w * s.percent_right / 100)
        pb = int(h * s.percent_bottom / 100)
        box = (pl, pt, max(pl + 1, w - pr), max(pt + 1, h - pb))
        return CropResult(box, "percentage")

    def _center(self, w: int, h: int, s: CropSettings) -> CropResult:
        cw, ch = min(s.center_width, w), min(s.center_height, h)
        left = (w - cw) // 2
        top = (h - ch) // 2
        box = (left, top, left + cw, top + ch)
        return CropResult(box, f"center({cw}x{ch})")

    def _smart(self, w: int, h: int, s: CropSettings) -> CropResult:
        """Try face detection → saliency → centre fallback."""
        try:
            import cv2
            import numpy as np
        except ImportError:
            log.debug("opencv not available; falling back to center crop for smart mode")
            return self._center(w, h, s)

        # We need a PIL image here - handled in image_processor which passes img
        # Smart crop falls back to center here; real implementation in image_processor
        return self._center(w, h, s)

    def smart_crop_from_array(
        self,
        arr,  # numpy uint8 HxWx3
        target_w: int,
        target_h: int,
    ) -> Box:
        """Face-aware / saliency-aware crop returning pixel box."""
        try:
            import cv2
            import numpy as np
        except ImportError:
            h, w = arr.shape[:2]
            return self._center(w, h, CropSettings(
                crop_type=CropType.CENTER,
                center_width=min(target_w, w),
                center_height=min(target_h, h),
            )).box

        h, w = arr.shape[:2]
        cx, cy = w // 2, h // 2  # default centre

        # Try face detection
        try:
            import importlib.resources
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            cascade = cv2.CascadeClassifier(cascade_path)
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
            if len(faces) > 0:
                # Centre on the mean face position
                fx = int(np.mean([f[0] + f[2] / 2 for f in faces]))
                fy = int(np.mean([f[1] + f[3] / 2 for f in faces]))
                cx, cy = fx, fy
                log.debug("Smart crop: found %d face(s), centring at (%d, %d)", len(faces), cx, cy)
        except Exception as e:
            log.debug("Face detection failed: %s", e)

        tw = min(target_w, w)
        th = min(target_h, h)
        left = max(0, min(cx - tw // 2, w - tw))
        top = max(0, min(cy - th // 2, h - th))
        return (left, top, left + tw, top + th)

    # ------------------------------------------------------------------ #
    # Helpers                                                               #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _fraction_box(w: int, h: int, x: float, y: float, fw: float, fh: float) -> Box:
        left = max(0, int(x * w))
        top = max(0, int(y * h))
        right = min(w, int((x + fw) * w))
        bottom = min(h, int((y + fh) * h))
        right = max(left + 1, right)
        bottom = max(top + 1, bottom)
        return (left, top, right, bottom)

    @staticmethod
    def _snap_to_ratio(box: Box, ratio: float, img_w: int, img_h: int) -> Box:
        left, top, right, bottom = box
        bw = right - left
        bh = bottom - top
        if bw / bh > ratio:
            new_w = int(bh * ratio)
            cx = (left + right) // 2
            left = max(0, cx - new_w // 2)
            right = min(img_w, left + new_w)
        else:
            new_h = int(bw / ratio)
            cy = (top + bottom) // 2
            top = max(0, cy - new_h // 2)
            bottom = min(img_h, top + new_h)
        return (left, top, right, bottom)
