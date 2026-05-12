"""Thumbnail grid widget with drag-and-drop and async loading."""

from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import (
    Qt, pyqtSignal, QSize, QObject, QRunnable, QThreadPool,
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QColor, QFont, QDragEnterEvent, QDropEvent,
    QImage,
)
from PyQt6.QtWidgets import (
    QListWidget, QListWidgetItem, QAbstractItemView, QStyledItemDelegate,
    QStyleOptionViewItem, QStyle,
)

from ..models.image_item import ImageItem, ImageStatus
from ..utils.config import SUPPORTED_FORMATS
from ..utils.logger import get_logger

log = get_logger(__name__)

THUMB_SIZE = 140
ITEM_SIZE = THUMB_SIZE + 24
STATUS_COLORS = {
    ImageStatus.PENDING: QColor("#888888"),
    ImageStatus.QUEUED: QColor("#4fc3f7"),
    ImageStatus.PROCESSING: QColor("#ffb74d"),
    ImageStatus.DONE: QColor("#81c784"),
    ImageStatus.ERROR: QColor("#e57373"),
    ImageStatus.SKIPPED: QColor("#ce93d8"),
}


# ─────────────────────────────── async thumb loader ───────────────────────── #

class _ThumbSignals(QObject):
    # Emits QImage (thread-safe), NOT QPixmap (GUI-thread only)
    loaded = pyqtSignal(str, QImage)
    failed = pyqtSignal(str)


class _ThumbTask(QRunnable):
    def __init__(self, path: Path, size: int):
        super().__init__()
        # False = Python (not Qt) owns this object's lifetime.
        # With True (default), Qt deletes the C++ QRunnable after run() while
        # Python may still hold a reference → crash.
        self.setAutoDelete(False)
        self._path = path
        self._size = size
        self.signals = _ThumbSignals()

    def run(self):
        try:
            from PIL import Image, ImageOps

            img = Image.open(self._path)
            img = ImageOps.exif_transpose(img)
            img.thumbnail((self._size, self._size), Image.LANCZOS)
            img = img.convert("RGBA")
            w, h = img.size
            data = img.tobytes("raw", "RGBA")
            # Explicit bytes_per_line; .copy() makes QImage own the buffer so
            # `data` and `img` can be freed safely after this line.
            qi = QImage(data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
            self.signals.loaded.emit(str(self._path), qi)
        except Exception as e:
            log.debug("Thumb load failed %s: %s", self._path.name, e)
            self.signals.failed.emit(str(self._path))


# ─────────────────────────────── delegate ─────────────────────────────────── #

class ThumbnailDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._placeholder = self._make_placeholder()

    def _make_placeholder(self) -> QPixmap:
        px = QPixmap(THUMB_SIZE, THUMB_SIZE)
        px.fill(QColor("#12132a"))
        p = QPainter(px)
        p.setPen(QColor("#383a5a"))
        p.drawRect(0, 0, THUMB_SIZE - 1, THUMB_SIZE - 1)
        p.setPen(QColor("#555"))
        p.setFont(QFont("Sans", 9))
        p.drawText(px.rect(), Qt.AlignmentFlag.AlignCenter, "Loading…")
        p.end()
        return px

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        painter.save()
        item: ImageItem = index.data(Qt.ItemDataRole.UserRole)
        if not item:
            painter.restore()
            return

        rect = option.rect
        bx, by = rect.x() + 4, rect.y() + 4
        bw, bh = rect.width() - 8, rect.height() - 8

        state = option.state
        if state & QStyle.StateFlag.State_Selected:
            painter.fillRect(rect, QColor("#2a3a7a"))
        elif state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, QColor("#1e2040"))

        thumb: Optional[QPixmap] = index.data(Qt.ItemDataRole.DecorationRole)
        px = thumb if (thumb and not thumb.isNull()) else self._placeholder

        tw, th = px.width(), px.height()
        tx = bx + (bw - tw) // 2
        ty = by + (bh - th - 18) // 2
        painter.drawPixmap(tx, ty, px)

        dot_color = STATUS_COLORS.get(item.status, QColor("#888"))
        painter.setBrush(dot_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(bx + bw - 14, by + 2, 10, 10)

        painter.setPen(QColor("#c0c8e0"))
        painter.setFont(QFont("Sans", 8))
        text_rect = rect.adjusted(4, rect.height() - 22, -4, -4)
        fm = painter.fontMetrics()
        name = fm.elidedText(item.filename, Qt.TextElideMode.ElideMiddle, text_rect.width())
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
            name,
        )

        if item.status == ImageStatus.ERROR:
            painter.fillRect(bx, by, bw, bh - 18, QColor(120, 0, 0, 80))

        painter.restore()

    def sizeHint(self, option, index):
        return QSize(ITEM_SIZE, ITEM_SIZE)


# ─────────────────────────────── main widget ──────────────────────────────── #

class ThumbnailWidget(QListWidget):
    images_added = pyqtSignal(list)
    selection_changed = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: dict[str, ImageItem] = {}
        # Keeps Python references to in-flight tasks alive so neither the task
        # nor its embedded _ThumbSignals QObject can be GC'd before the slot runs.
        self._active_tasks: set[_ThumbTask] = set()

        self._pool = QThreadPool.globalInstance()
        self._pool.setMaxThreadCount(4)

        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSpacing(6)
        self.setIconSize(QSize(THUMB_SIZE, THUMB_SIZE))
        self.setItemDelegate(ThumbnailDelegate(self))
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setUniformItemSizes(True)
        self.setWordWrap(True)
        self.setMouseTracking(True)
        self.itemSelectionChanged.connect(self._on_selection_changed)

    # ── Public API ──────────────────────────────────────────────────── #

    def add_paths(self, paths: List[Path]):
        new_items: list[ImageItem] = []
        for path in paths:
            if str(path) in self._items:
                continue
            if path.suffix.lower() not in SUPPORTED_FORMATS:
                log.debug("Skipping unsupported: %s", path)
                continue
            item = ImageItem(path=path)
            item.load_metadata()
            self._items[str(path)] = item
            new_items.append(item)
            self._add_list_item(item)
        if new_items:
            self.images_added.emit(new_items)
        return new_items

    def add_folder(self, folder: Path):
        paths = [
            p for p in sorted(folder.iterdir())
            if p.is_file() and p.suffix.lower() in SUPPORTED_FORMATS
        ]
        return self.add_paths(paths)

    def all_items(self) -> List[ImageItem]:
        return list(self._items.values())

    def selected_items(self) -> List[ImageItem]:
        result = []
        for li in self.selectedItems():
            item = li.data(Qt.ItemDataRole.UserRole)
            if item:
                result.append(item)
        return result

    def clear_all(self):
        self.clear()
        self._items.clear()
        # Tasks may still be running; leave _active_tasks intact so signals
        # deliver safely — the list-item check in _on_thumb_loaded handles
        # the case where the item no longer exists.

    def remove_selected(self):
        for li in self.selectedItems():
            item = li.data(Qt.ItemDataRole.UserRole)
            if item:
                self._items.pop(str(item.path), None)
            self.takeItem(self.row(li))

    def update_item_status(self, path_str: str, status: ImageStatus, msg: str = ""):
        item = self._items.get(path_str)
        if not item:
            return
        item.status = status
        item.error_message = msg
        for i in range(self.count()):
            li = self.item(i)
            if li and li.data(Qt.ItemDataRole.UserRole) is item:
                self.update(self.indexFromItem(li))
                break

    # ── Private helpers ──────────────────────────────────────────────── #

    def _add_list_item(self, image_item: ImageItem):
        li = QListWidgetItem(self)
        li.setData(Qt.ItemDataRole.UserRole, image_item)
        li.setSizeHint(QSize(ITEM_SIZE, ITEM_SIZE))
        li.setFlags(
            Qt.ItemFlag.ItemIsSelectable |
            Qt.ItemFlag.ItemIsEnabled |
            Qt.ItemFlag.ItemNeverHasChildren
        )
        self.addItem(li)
        self._load_thumbnail_async(image_item, li)

    def _load_thumbnail_async(self, image_item: ImageItem, list_item: QListWidgetItem):
        task = _ThumbTask(image_item.path, THUMB_SIZE)
        self._active_tasks.add(task)   # hold reference until slot fires

        task.signals.loaded.connect(
            lambda p, img, li=list_item, t=task: self._on_thumb_loaded(p, img, li, t)
        )
        task.signals.failed.connect(
            lambda p, t=task: self._active_tasks.discard(t)
        )
        self._pool.start(task)

    def _on_thumb_loaded(self, _path: str, image: QImage,
                         li: QListWidgetItem, task: _ThumbTask):
        # Release the reference — task can be GC'd from here on
        self._active_tasks.discard(task)
        try:
            # li may have been removed if the user cleared the list while loading
            if li and li.listWidget() is not None:
                px = QPixmap.fromImage(image)   # safe: main thread
                li.setData(Qt.ItemDataRole.DecorationRole, px)
                self.update(self.indexFromItem(li))
        except RuntimeError:
            pass  # list item was deleted before thumbnail arrived

    def _on_selection_changed(self):
        self.selection_changed.emit(self.selected_items())

    # ── Drag & Drop ──────────────────────────────────────────────────── #

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent):
        paths: list[Path] = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                paths.extend(
                    q for q in sorted(p.iterdir())
                    if q.is_file() and q.suffix.lower() in SUPPORTED_FORMATS
                )
            elif p.is_file():
                paths.append(p)
        self.add_paths(paths)
        event.acceptProposedAction()
