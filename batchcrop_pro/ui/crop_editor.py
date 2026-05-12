"""Interactive crop editor widget with handles, grid, and before/after view."""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QSizeF, QPoint
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QPixmap, QPainterPath, QFont, QCursor, QImage,
)
from PyQt6.QtWidgets import QWidget, QSizePolicy

from ..models.crop_profile import CropSettings, CropType, ASPECT_RATIOS
from ..utils.logger import get_logger

log = get_logger(__name__)

HANDLE_SIZE = 10
MIN_CROP_PX = 10    # minimum crop dimension in widget pixels
BORDER_COLOR = QColor("#4c6ef5")
HANDLE_FILL = QColor("#ffffff")
OVERLAY_COLOR = QColor(0, 0, 0, 130)
GRID_COLOR = QColor(255, 255, 255, 55)
EDGE_HIGHLIGHT = QColor(255, 255, 255, 25)

# Handle names → which edges they affect
HANDLES = {
    "tl": ("left", "top"),
    "tc": (None,   "top"),
    "tr": ("right","top"),
    "ml": ("left",  None),
    "mr": ("right", None),
    "bl": ("left", "bottom"),
    "bc": (None,   "bottom"),
    "br": ("right","bottom"),
}
CURSORS = {
    "tl": Qt.CursorShape.SizeFDiagCursor,
    "tr": Qt.CursorShape.SizeBDiagCursor,
    "bl": Qt.CursorShape.SizeBDiagCursor,
    "br": Qt.CursorShape.SizeFDiagCursor,
    "tc": Qt.CursorShape.SizeVerCursor,
    "bc": Qt.CursorShape.SizeVerCursor,
    "ml": Qt.CursorShape.SizeHorCursor,
    "mr": Qt.CursorShape.SizeHorCursor,
}


class CropEditor(QWidget):
    """Interactive crop-rect editor. Crop rect stored in image pixel coordinates."""

    crop_changed = pyqtSignal(QRectF)   # image-space QRectF

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap: Optional[QPixmap] = None
        self._image_path: Optional[Path] = None
        self._image_w = 0
        self._image_h = 0
        self._image_rect = QRectF()         # where image is drawn in widget

        # Crop rect in image coordinates (pixels)
        self._crop_rect = QRectF()
        self._aspect_ratio: Optional[float] = None
        self._show_grid = True

        # Interaction state
        self._mouse_state: str = "none"     # none | drag | resize | draw
        self._active_handle: Optional[str] = None
        self._drag_origin = QPointF()
        self._rect_origin = QRectF()

        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(300, 240)
        self.setCursor(Qt.CursorShape.CrossCursor)

    # ─────────────────────────── Public API ───────────────────────────── #

    def load_image(self, path: Path):
        self._image_path = path
        self._pixmap = None
        try:
            from PIL import Image, ImageOps
            import io

            pil = Image.open(path)
            pil = ImageOps.exif_transpose(pil)
            pil = pil.convert("RGBA")
            self._image_w, self._image_h = pil.size
            data = pil.tobytes("raw", "RGBA")
            # bytes_per_line explicit; .copy() makes QImage own the buffer
            qi = QImage(data, self._image_w, self._image_h,
                        self._image_w * 4, QImage.Format.Format_RGBA8888).copy()
            self._pixmap = QPixmap.fromImage(qi)
        except Exception as e:
            log.warning("CropEditor: failed to load %s: %s", path, e)
            self._pixmap = None
            self._image_w = self._image_h = 0

        self._update_image_rect()
        self._reset_crop()
        self.update()

    def set_crop_settings(self, settings: CropSettings):
        """Apply crop settings model to the editor view."""
        self._aspect_ratio = settings.aspect_ratio
        if self._image_w and self._image_h:
            self._apply_settings(settings)
        self.update()

    def get_crop_rect_normalized(self) -> tuple[float, float, float, float]:
        """Return crop as (x, y, w, h) fractions of image size."""
        if not self._crop_rect.isValid() or not self._image_w:
            return (0.0, 0.0, 1.0, 1.0)
        iw, ih = self._image_w, self._image_h
        return (
            self._crop_rect.x() / iw,
            self._crop_rect.y() / ih,
            self._crop_rect.width() / iw,
            self._crop_rect.height() / ih,
        )

    def set_show_grid(self, show: bool):
        self._show_grid = show
        self.update()

    def set_aspect_ratio(self, ratio: Optional[float]):
        self._aspect_ratio = ratio
        if self._crop_rect.isValid() and ratio is not None:
            self._snap_crop_to_ratio()
        self.update()

    # ─────────────────────────── Rendering ────────────────────────────── #

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor("#12132a"))

        if not self._pixmap:
            painter.setPen(QColor("#555"))
            painter.setFont(QFont("Sans", 12))
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter,
                "Select an image to begin cropping"
            )
            painter.end()
            return

        painter.drawPixmap(self._image_rect.toRect(), self._pixmap)

        if self._crop_rect.isValid():
            wc = self._img_to_wgt_rect(self._crop_rect)
            self._draw_overlay(painter, wc)
            self._draw_crop_border(painter, wc)
            if self._show_grid:
                self._draw_thirds(painter, wc)
            self._draw_handles(painter, wc)
            self._draw_dimensions(painter, wc)

        painter.end()

    def _draw_overlay(self, p: QPainter, wc: QRectF):
        path = QPainterPath()
        path.addRect(QRectF(self.rect()))
        path.addRect(wc)
        p.fillPath(path, OVERLAY_COLOR)
        # Subtle edge highlight inside image area
        p.setPen(QPen(EDGE_HIGHLIGHT, 1))
        p.drawRect(self._image_rect)

    def _draw_crop_border(self, p: QPainter, wc: QRectF):
        p.setPen(QPen(BORDER_COLOR, 1.5, Qt.PenStyle.SolidLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(wc)

    def _draw_thirds(self, p: QPainter, wc: QRectF):
        p.setPen(QPen(GRID_COLOR, 1, Qt.PenStyle.DashLine))
        for i in [1, 2]:
            x = wc.x() + wc.width() * i / 3
            y = wc.y() + wc.height() * i / 3
            p.drawLine(QPointF(x, wc.y()), QPointF(x, wc.bottom()))
            p.drawLine(QPointF(wc.x(), y), QPointF(wc.right(), y))

    def _draw_handles(self, p: QPainter, wc: QRectF):
        rects = self._handle_rects(wc)
        p.setPen(QPen(BORDER_COLOR, 1.5))
        p.setBrush(HANDLE_FILL)
        for r in rects.values():
            p.drawRect(r)

    def _draw_dimensions(self, p: QPainter, wc: QRectF):
        if not self._crop_rect.isValid():
            return
        cw = int(self._crop_rect.width())
        ch = int(self._crop_rect.height())
        text = f"{cw} × {ch}"
        p.setPen(QColor("#c0c8ff"))
        p.setFont(QFont("Sans", 9))
        tx = wc.x() + 6
        ty = wc.y() - 6
        if ty < 16:
            ty = wc.y() + 18
        p.drawText(QPointF(tx, ty), text)

    # ─────────────────────────── Mouse events ─────────────────────────── #

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()

        if self._crop_rect.isValid():
            wc = self._img_to_wgt_rect(self._crop_rect)
            handle = self._handle_hit(pos, wc)
            if handle:
                self._mouse_state = "resize"
                self._active_handle = handle
                self._drag_origin = pos
                self._rect_origin = QRectF(self._crop_rect)
                return
            if wc.contains(pos):
                self._mouse_state = "drag"
                self._drag_origin = pos
                self._rect_origin = QRectF(self._crop_rect)
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                return

        if self._image_rect.contains(pos):
            ip = self._wgt_to_img(pos)
            self._crop_rect = QRectF(ip, QSizeF(1, 1))
            self._mouse_state = "draw"
            self._drag_origin = pos
            self._rect_origin = QRectF(self._crop_rect)

    def mouseMoveEvent(self, event):
        pos = event.position()

        if self._mouse_state == "drag":
            self._do_drag(pos)
        elif self._mouse_state == "resize":
            self._do_resize(pos)
        elif self._mouse_state == "draw":
            self._do_draw(pos)
        else:
            self._update_cursor(pos)

        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._mouse_state != "none":
            self._mouse_state = "none"
            self._active_handle = None
            self._normalize_crop()
            self.crop_changed.emit(QRectF(self._crop_rect))
        self._update_cursor(event.position())

    def resizeEvent(self, event):
        self._update_image_rect()
        super().resizeEvent(event)

    # ─────────────────────────── Interaction logic ────────────────────── #

    def _do_drag(self, pos: QPointF):
        dx_img, dy_img = self._wgt_delta_to_img(pos - self._drag_origin)
        new = QRectF(self._rect_origin)
        new.translate(dx_img, dy_img)
        new = self._clamp_rect_to_image(new)
        self._crop_rect = new

    def _do_resize(self, pos: QPointF):
        dx_img, dy_img = self._wgt_delta_to_img(pos - self._drag_origin)
        new = QRectF(self._rect_origin)
        h_edges = HANDLES[self._active_handle]

        if h_edges[0] == "left":
            new.setLeft(new.left() + dx_img)
        elif h_edges[0] == "right":
            new.setRight(new.right() + dx_img)
        if h_edges[1] == "top":
            new.setTop(new.top() + dy_img)
        elif h_edges[1] == "bottom":
            new.setBottom(new.bottom() + dy_img)

        # enforce min size
        if new.width() < MIN_CROP_PX:
            new.setWidth(MIN_CROP_PX)
        if new.height() < MIN_CROP_PX:
            new.setHeight(MIN_CROP_PX)

        if self._aspect_ratio is not None:
            new = self._enforce_ratio_on_resize(new, self._active_handle)

        new = self._clamp_rect_to_image(new)
        self._crop_rect = new

    def _do_draw(self, pos: QPointF):
        img_start = self._wgt_to_img(self._drag_origin)
        img_end = self._wgt_to_img(pos)

        # Clamp
        iw, ih = float(self._image_w), float(self._image_h)
        img_end = QPointF(max(0, min(iw, img_end.x())), max(0, min(ih, img_end.y())))

        x1, x2 = sorted([img_start.x(), img_end.x()])
        y1, y2 = sorted([img_start.y(), img_end.y()])
        new = QRectF(QPointF(x1, y1), QPointF(max(x1 + 1, x2), max(y1 + 1, y2)))

        if self._aspect_ratio is not None:
            # Maintain ratio while drawing
            w = new.width()
            h = w / self._aspect_ratio
            if img_end.y() < img_start.y():
                new.setTop(new.bottom() - h)
            else:
                new.setBottom(new.top() + h)

        self._crop_rect = new

    def _update_cursor(self, pos: QPointF):
        if not self._crop_rect.isValid():
            self.setCursor(Qt.CursorShape.CrossCursor)
            return
        wc = self._img_to_wgt_rect(self._crop_rect)
        handle = self._handle_hit(pos, wc)
        if handle:
            self.setCursor(CURSORS.get(handle, Qt.CursorShape.SizeAllCursor))
        elif wc.contains(pos):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        elif self._image_rect.contains(pos):
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    # ─────────────────────────── Coordinate helpers ───────────────────── #

    def _update_image_rect(self):
        if not self._pixmap:
            self._image_rect = QRectF()
            return
        pw, ph = self._image_w or 1, self._image_h or 1
        ww, wh = self.width(), self.height()
        scale = min(ww / pw, wh / ph) * 0.96
        dw, dh = pw * scale, ph * scale
        self._image_rect = QRectF((ww - dw) / 2, (wh - dh) / 2, dw, dh)

    @property
    def _scale_x(self) -> float:
        if not self._image_w or not self._image_rect.width():
            return 1.0
        return self._image_rect.width() / self._image_w

    @property
    def _scale_y(self) -> float:
        if not self._image_h or not self._image_rect.height():
            return 1.0
        return self._image_rect.height() / self._image_h

    def _img_to_wgt(self, p: QPointF) -> QPointF:
        return QPointF(
            self._image_rect.x() + p.x() * self._scale_x,
            self._image_rect.y() + p.y() * self._scale_y,
        )

    def _wgt_to_img(self, p: QPointF) -> QPointF:
        return QPointF(
            (p.x() - self._image_rect.x()) / self._scale_x,
            (p.y() - self._image_rect.y()) / self._scale_y,
        )

    def _img_to_wgt_rect(self, r: QRectF) -> QRectF:
        tl = self._img_to_wgt(r.topLeft())
        br = self._img_to_wgt(r.bottomRight())
        return QRectF(tl, br)

    def _wgt_delta_to_img(self, d: QPointF) -> tuple[float, float]:
        return d.x() / self._scale_x, d.y() / self._scale_y

    def _clamp_rect_to_image(self, r: QRectF) -> QRectF:
        iw, ih = float(self._image_w), float(self._image_h)
        left = max(0, min(r.left(), iw - r.width()))
        top = max(0, min(r.top(), ih - r.height()))
        w = min(r.width(), iw)
        h = min(r.height(), ih)
        return QRectF(left, top, w, h)

    def _handle_rects(self, wc: QRectF) -> dict[str, QRectF]:
        hw = HANDLE_SIZE / 2
        cx, cy = wc.center().x(), wc.center().y()
        x1, y1 = wc.left(), wc.top()
        x2, y2 = wc.right(), wc.bottom()
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        s = HANDLE_SIZE
        return {
            "tl": QRectF(x1 - hw, y1 - hw, s, s),
            "tc": QRectF(mx - hw, y1 - hw, s, s),
            "tr": QRectF(x2 - hw, y1 - hw, s, s),
            "ml": QRectF(x1 - hw, my - hw, s, s),
            "mr": QRectF(x2 - hw, my - hw, s, s),
            "bl": QRectF(x1 - hw, y2 - hw, s, s),
            "bc": QRectF(mx - hw, y2 - hw, s, s),
            "br": QRectF(x2 - hw, y2 - hw, s, s),
        }

    def _handle_hit(self, pos: QPointF, wc: QRectF) -> Optional[str]:
        for name, rect in self._handle_rects(wc).items():
            expanded = rect.adjusted(-4, -4, 4, 4)
            if expanded.contains(pos):
                return name
        return None

    # ─────────────────────────── Crop helpers ─────────────────────────── #

    def _reset_crop(self):
        if self._image_w and self._image_h:
            self._crop_rect = QRectF(0, 0, self._image_w, self._image_h)
        else:
            self._crop_rect = QRectF()

    def _normalize_crop(self):
        if self._crop_rect.isValid():
            self._crop_rect = self._crop_rect.normalized()

    def _snap_crop_to_ratio(self):
        if not self._aspect_ratio or not self._crop_rect.isValid():
            return
        r = self._crop_rect
        cw, ch = r.width(), r.height()
        if cw / ch > self._aspect_ratio:
            new_w = ch * self._aspect_ratio
            r.setLeft(r.center().x() - new_w / 2)
            r.setRight(r.center().x() + new_w / 2)
        else:
            new_h = cw / self._aspect_ratio
            r.setTop(r.center().y() - new_h / 2)
            r.setBottom(r.center().y() + new_h / 2)
        self._crop_rect = self._clamp_rect_to_image(r)

    def _enforce_ratio_on_resize(self, r: QRectF, handle: str) -> QRectF:
        ratio = self._aspect_ratio
        if ratio is None:
            return r
        h_edges = HANDLES[handle]
        if "top" in h_edges or "bottom" in h_edges:
            new_w = r.height() * ratio
            r.setLeft(r.center().x() - new_w / 2)
            r.setRight(r.center().x() + new_w / 2)
        else:
            new_h = r.width() / ratio
            r.setTop(r.center().y() - new_h / 2)
            r.setBottom(r.center().y() + new_h / 2)
        return r

    def _apply_settings(self, settings: CropSettings):
        iw, ih = float(self._image_w), float(self._image_h)
        if settings.crop_type in (CropType.FREEFORM, CropType.ASPECT_RATIO):
            self._crop_rect = QRectF(
                settings.x * iw,
                settings.y * ih,
                settings.w * iw,
                settings.h * ih,
            )
            if settings.crop_type == CropType.ASPECT_RATIO and settings.aspect_ratio:
                self._snap_crop_to_ratio()
        elif settings.crop_type == CropType.CENTER:
            cw = min(settings.center_width, int(iw))
            ch = min(settings.center_height, int(ih))
            self._crop_rect = QRectF((iw - cw) / 2, (ih - ch) / 2, cw, ch)
        elif settings.crop_type == CropType.FIXED_SIZE:
            fw = min(settings.fixed_width, int(iw))
            fh = min(settings.fixed_height, int(ih))
            self._crop_rect = QRectF((iw - fw) / 2, (ih - fh) / 2, fw, fh)
        else:
            self._reset_crop()
