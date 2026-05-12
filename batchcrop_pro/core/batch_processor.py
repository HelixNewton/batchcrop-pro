"""Parallel batch processing with Qt signal integration."""

import traceback
from concurrent.futures import ProcessPoolExecutor, Future, as_completed
from pathlib import Path
from typing import List

from PyQt6.QtCore import QObject, pyqtSignal, QThread

from ..models.image_item import ImageItem, ImageStatus
from ..models.crop_profile import CropSettings, OutputSettings
from ..utils.config import get_config
from ..utils.logger import get_logger

log = get_logger(__name__)


def _process_one(src_str: str, crop_dict: dict, output_dict: dict) -> dict:
    """Top-level function (picklable) for worker processes."""
    from ..core.image_processor import ImageProcessor
    from ..models.crop_profile import CropSettings, OutputSettings

    src = Path(src_str)
    crop = CropSettings.from_dict(crop_dict)
    out = OutputSettings.from_dict(output_dict)
    processor = ImageProcessor()
    try:
        out_path = processor.process(src, crop, out)
        return {"src": src_str, "out": str(out_path), "error": None}
    except Exception as e:
        return {"src": src_str, "out": None, "error": str(e)}


class BatchWorker(QObject):
    """Runs in a QThread; drives ProcessPoolExecutor for CPU-bound work."""

    progress = pyqtSignal(int, int)            # done, total
    item_done = pyqtSignal(str, bool, str)      # path, success, message
    finished = pyqtSignal(int, int)             # done_count, error_count
    log_message = pyqtSignal(str)

    def __init__(self, items: List[ImageItem], crop: CropSettings, output: OutputSettings):
        super().__init__()
        self._items = items
        self._crop_dict = crop.to_dict()
        self._output_dict = output.to_dict()
        self._cancelled = False
        self._workers = get_config().get("parallel_workers", 4)

    def cancel(self):
        self._cancelled = True

    def run(self):
        total = len(self._items)
        done = 0
        errors = 0

        self.log_message.emit(f"Starting batch: {total} image(s), {self._workers} workers")

        with ProcessPoolExecutor(max_workers=self._workers) as pool:
            future_map: dict[Future, ImageItem] = {}

            for item in self._items:
                if self._cancelled:
                    break
                f = pool.submit(_process_one, str(item.path), self._crop_dict, self._output_dict)
                future_map[f] = item

            for future in as_completed(future_map):
                if self._cancelled:
                    break
                item = future_map[future]
                try:
                    result = future.result()
                    if result["error"]:
                        errors += 1
                        msg = result["error"]
                        self.item_done.emit(str(item.path), False, msg)
                        self.log_message.emit(f"ERROR {item.filename}: {msg}")
                    else:
                        item.output_path = Path(result["out"])
                        self.item_done.emit(str(item.path), True, result["out"])
                        self.log_message.emit(f"OK    {item.filename} → {Path(result['out']).name}")
                except Exception as e:
                    errors += 1
                    msg = traceback.format_exc()
                    self.item_done.emit(str(item.path), False, str(e))
                    self.log_message.emit(f"ERROR {item.filename}: {e}")
                finally:
                    done += 1
                    self.progress.emit(done, total)

        self.finished.emit(done - errors, errors)
        self.log_message.emit(
            f"Batch complete: {done - errors} succeeded, {errors} failed"
        )


class BatchProcessor(QObject):
    """High-level controller: spins up QThread + BatchWorker."""

    progress = pyqtSignal(int, int)
    item_done = pyqtSignal(str, bool, str)
    finished = pyqtSignal(int, int)
    log_message = pyqtSignal(str)
    started = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread: QThread | None = None
        self._worker: BatchWorker | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def start(self, items: List[ImageItem], crop: CropSettings, output: OutputSettings):
        if self.is_running:
            log.warning("Batch already running")
            return

        # Mark all items queued
        for item in items:
            item.status = ImageStatus.QUEUED

        self._thread = QThread()
        self._worker = BatchWorker(items, crop, output)
        self._worker.moveToThread(self._thread)

        # Wire signals
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self.progress)
        self._worker.item_done.connect(self._on_item_done)
        self._worker.finished.connect(self._on_finished)
        self._worker.log_message.connect(self.log_message)
        self._worker.finished.connect(self._thread.quit)

        self._thread.start()
        self.started.emit()

    def cancel(self):
        if self._worker:
            self._worker.cancel()

    def _on_item_done(self, path_str: str, success: bool, message: str):
        # Find item and update status; emit upward
        self.item_done.emit(path_str, success, message)

    def _on_finished(self, done: int, errors: int):
        self.finished.emit(done, errors)
        self._thread = None
        self._worker = None
