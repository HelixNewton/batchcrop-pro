"""Batch processing progress dialog."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QPlainTextEdit, QFrame,
)
from PyQt6.QtGui import QTextCursor

from ..utils.logger import get_logger

log = get_logger(__name__)


class ProgressDialog(QDialog):
    cancel_requested = pyqtSignal()

    def __init__(self, total: int, parent=None):
        super().__init__(parent)
        self._total = total
        self._done = 0
        self._errors = 0
        self._finished = False

        self.setWindowTitle("Processing…")
        self.setMinimumWidth(560)
        self.setMinimumHeight(340)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.CustomizeWindowHint |
            Qt.WindowType.WindowTitleHint
        )
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(16, 16, 16, 16)

        # Title
        title = QLabel("Batch Processing")
        title.setObjectName("heading")
        root.addWidget(title)

        # Stats row
        stats = QHBoxLayout()
        self._status_lbl = QLabel(f"0 / {self._total}")
        self._status_lbl.setObjectName("heading")
        stats.addWidget(self._status_lbl)
        stats.addStretch()
        self._pct_lbl = QLabel("0%")
        self._pct_lbl.setStyleSheet("color:#4c6ef5;font-weight:700;font-size:16px;")
        stats.addWidget(self._pct_lbl)
        root.addLayout(stats)

        # Progress bar
        self._bar = QProgressBar()
        self._bar.setRange(0, self._total)
        self._bar.setValue(0)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(14)
        root.addWidget(self._bar)

        # Error / success mini-stat
        stat_row = QHBoxLayout()
        self._ok_lbl = QLabel("✓ 0 done")
        self._ok_lbl.setStyleSheet("color:#81c784;font-weight:600;")
        stat_row.addWidget(self._ok_lbl)
        stat_row.addStretch()
        self._err_lbl = QLabel("✗ 0 errors")
        self._err_lbl.setStyleSheet("color:#e57373;font-weight:600;")
        stat_row.addWidget(self._err_lbl)
        root.addLayout(stat_row)

        # Log output
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(5000)
        self._log.setPlaceholderText("Processing log…")
        root.addWidget(self._log, 1)

        # Separator
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background:#2d2f4a;max-height:1px;")
        root.addWidget(sep)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("danger")
        self._cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self._cancel_btn)
        self._close_btn = QPushButton("Close")
        self._close_btn.setEnabled(False)
        self._close_btn.setObjectName("primary")
        self._close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self._close_btn)
        root.addLayout(btn_row)

    # ── Slots called by BatchProcessor signals ────────────────────────── #

    def on_progress(self, done: int, total: int):
        self._done = done
        self._bar.setMaximum(total)
        self._bar.setValue(done)
        pct = int(done / total * 100) if total else 0
        self._status_lbl.setText(f"{done} / {total}")
        self._pct_lbl.setText(f"{pct}%")
        ok = done - self._errors
        self._ok_lbl.setText(f"✓ {ok} done")

    def on_item_done(self, path_str: str, success: bool, message: str):
        from pathlib import Path
        name = Path(path_str).name
        if success:
            out_name = Path(message).name if message else ""
            self._append_log(f"✓  {name}  →  {out_name}", "#81c784")
        else:
            self._errors += 1
            self._err_lbl.setText(f"✗ {self._errors} errors")
            self._append_log(f"✗  {name}  ERROR: {message}", "#e57373")

    def on_log(self, msg: str):
        self._append_log(msg, "#8898cc")

    def on_finished(self, done: int, errors: int):
        self._finished = True
        self._cancel_btn.setEnabled(False)
        self._close_btn.setEnabled(True)

        if errors == 0:
            self.setWindowTitle(f"Done – {done} images processed")
            self._append_log(f"\nAll {done} images processed successfully.", "#81c784")
        else:
            self.setWindowTitle(f"Finished – {done} OK, {errors} errors")
            self._append_log(f"\nFinished: {done} OK, {errors} errors.", "#ffb74d")

    def on_cancelled(self):
        self._finished = True
        self._cancel_btn.setEnabled(False)
        self._close_btn.setEnabled(True)
        self.setWindowTitle("Cancelled")
        self._append_log("\nProcessing cancelled by user.", "#ffb74d")

    # ── Internals ─────────────────────────────────────────────────────── #

    def _on_cancel(self):
        self._cancel_btn.setEnabled(False)
        self._cancel_btn.setText("Cancelling…")
        self.cancel_requested.emit()

    def _append_log(self, text: str, color: str = "#a0b0d0"):
        self._log.appendHtml(f'<span style="color:{color};">{text}</span>')
        self._log.moveCursor(QTextCursor.MoveOperation.End)

    def closeEvent(self, event):
        if not self._finished:
            event.ignore()
        else:
            super().closeEvent(event)
