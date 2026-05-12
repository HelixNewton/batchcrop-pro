"""Main application window."""

from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import Qt, QSize, pyqtSlot
from PyQt6.QtGui import (
    QAction, QKeySequence, QIcon, QPixmap, QPainter, QColor, QFont,
)
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QToolBar, QStatusBar, QLabel, QPushButton, QFileDialog,
    QMessageBox, QFrame, QScrollArea, QApplication,
)

from ..models.image_item import ImageItem, ImageStatus
from ..models.crop_profile import CropSettings, OutputSettings, CropProfile
from ..core.batch_processor import BatchProcessor
from ..utils.config import get_config, SUPPORTED_FORMATS, LOG_FILE
from ..utils.logger import get_logger, setup_logger
from .thumbnail_widget import ThumbnailWidget
from .crop_editor import CropEditor
from .settings_panel import CropSettingsPanel, OutputSettingsPanel
from .progress_dialog import ProgressDialog

log = get_logger(__name__)


def _make_icon(color: str, size: int = 20) -> QIcon:
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(2, 2, size - 4, size - 4, 4, 4)
    p.end()
    return QIcon(px)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        setup_logger(log_file=LOG_FILE)
        self._cfg = get_config()
        self._crop_settings = CropSettings()
        self._output_settings = OutputSettings(
            output_dir=self._cfg.get("output_dir", "")
        )
        self._processor = BatchProcessor(self)
        self._undo_stack: list[CropSettings] = []
        self._preview_item: Optional[ImageItem] = None

        self._build_ui()
        self._build_menu()
        self._build_toolbar()
        self._connect_signals()
        self._apply_shortcuts()

        self.setWindowTitle("BatchCrop Pro")
        self.resize(1280, 780)
        self.setMinimumSize(900, 600)
        log.info("BatchCrop Pro started")

    # ──────────────────────────── UI construction ──────────────────────── #

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Main splitter (thumbnails | editor | settings) ────────────── #
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)

        # Left: thumbnail grid
        left = QWidget()
        left.setObjectName("panel")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(6, 6, 6, 6)
        ll.setSpacing(4)

        lbl = QLabel("Images")
        lbl.setObjectName("heading")
        ll.addWidget(lbl)

        self._thumb_widget = ThumbnailWidget()
        ll.addWidget(self._thumb_widget, 1)

        thumb_btns = QHBoxLayout()
        self._add_files_btn = QPushButton("Add Files")
        self._add_folder_btn = QPushButton("Add Folder")
        self._clear_btn = QPushButton("Clear")
        self._remove_btn = QPushButton("Remove Sel.")
        for btn in (self._add_files_btn, self._add_folder_btn, self._clear_btn, self._remove_btn):
            btn.setFixedHeight(28)
            thumb_btns.addWidget(btn)
        ll.addLayout(thumb_btns)

        self._img_count_lbl = QLabel("0 images")
        self._img_count_lbl.setStyleSheet("color:#666;font-size:11px;")
        ll.addWidget(self._img_count_lbl)

        splitter.addWidget(left)

        # Centre: crop editor
        center = QWidget()
        center.setObjectName("panel")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(6, 6, 6, 6)
        cl.setSpacing(4)

        editor_hdr = QHBoxLayout()
        editor_lbl = QLabel("Crop Editor")
        editor_lbl.setObjectName("heading")
        editor_hdr.addWidget(editor_lbl)
        editor_hdr.addStretch()
        self._apply_all_btn = QPushButton("Apply to All")
        self._apply_all_btn.setObjectName("primary")
        self._apply_all_btn.setFixedHeight(28)
        editor_hdr.addWidget(self._apply_all_btn)
        cl.addLayout(editor_hdr)

        self._crop_editor = CropEditor()
        cl.addWidget(self._crop_editor, 1)

        # Crop info bar
        info_bar = QHBoxLayout()
        self._crop_info_lbl = QLabel("No image loaded")
        self._crop_info_lbl.setStyleSheet("color:#666;font-size:11px;")
        info_bar.addWidget(self._crop_info_lbl)
        info_bar.addStretch()
        self._reset_crop_btn = QPushButton("Reset Crop")
        self._reset_crop_btn.setFixedHeight(26)
        info_bar.addWidget(self._reset_crop_btn)
        cl.addLayout(info_bar)

        splitter.addWidget(center)

        # Right: settings panel
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setFixedWidth(240)

        right = QWidget()
        right.setObjectName("panel")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 8, 8, 8)
        rl.setSpacing(6)

        rlbl = QLabel("Settings")
        rlbl.setObjectName("heading")
        rl.addWidget(rlbl)

        self._crop_settings_panel = CropSettingsPanel()
        rl.addWidget(self._crop_settings_panel, 1)

        right_scroll.setWidget(right)
        splitter.addWidget(right_scroll)

        splitter.setSizes([260, 760, 240])
        root.addWidget(splitter, 1)

        # ── Output bar ────────────────────────────────────────────────── #
        output_frame = QFrame()
        output_frame.setFrameShape(QFrame.Shape.StyledPanel)
        output_frame.setStyleSheet("background:#16172a;border-top:1px solid #2d2f4a;")
        output_layout = QVBoxLayout(output_frame)
        output_layout.setContentsMargins(0, 0, 0, 0)
        output_layout.setSpacing(0)

        self._output_panel = OutputSettingsPanel()
        output_layout.addWidget(self._output_panel)

        # Process buttons
        proc_bar = QHBoxLayout()
        proc_bar.setContentsMargins(8, 4, 8, 6)
        proc_bar.setSpacing(8)

        self._process_all_btn = QPushButton("Process All")
        self._process_all_btn.setObjectName("primary")
        self._process_all_btn.setFixedHeight(34)
        self._process_sel_btn = QPushButton("Process Selected")
        self._process_sel_btn.setFixedHeight(34)

        proc_bar.addWidget(self._process_all_btn)
        proc_bar.addWidget(self._process_sel_btn)
        proc_bar.addStretch()

        self._image_info_lbl = QLabel("")
        self._image_info_lbl.setStyleSheet("color:#555;font-size:11px;")
        proc_bar.addWidget(self._image_info_lbl)

        output_layout.addLayout(proc_bar)
        root.addWidget(output_frame)

        # ── Status bar ────────────────────────────────────────────────── #
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Ready – drag images or use Add Files to begin")

    def _build_menu(self):
        mb = self.menuBar()

        # File
        file_menu = mb.addMenu("File")
        self._act_add_files = QAction("Add Files…", self)
        self._act_add_folder = QAction("Add Folder…", self)
        self._act_clear = QAction("Clear All", self)
        file_menu.addAction(self._act_add_files)
        file_menu.addAction(self._act_add_folder)
        file_menu.addSeparator()
        file_menu.addAction(self._act_clear)
        file_menu.addSeparator()
        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

        # Edit
        edit_menu = mb.addMenu("Edit")
        self._act_select_all = QAction("Select All", self)
        self._act_select_none = QAction("Select None", self)
        self._act_remove_sel = QAction("Remove Selected", self)
        self._act_undo = QAction("Undo Crop Change", self)
        edit_menu.addAction(self._act_select_all)
        edit_menu.addAction(self._act_select_none)
        edit_menu.addAction(self._act_remove_sel)
        edit_menu.addSeparator()
        edit_menu.addAction(self._act_undo)

        # Process
        proc_menu = mb.addMenu("Process")
        self._act_process_all = QAction("Process All", self)
        self._act_process_sel = QAction("Process Selected", self)
        self._act_reset_status = QAction("Reset All Statuses", self)
        proc_menu.addAction(self._act_process_all)
        proc_menu.addAction(self._act_process_sel)
        proc_menu.addSeparator()
        proc_menu.addAction(self._act_reset_status)

        # View
        view_menu = mb.addMenu("View")
        self._act_toggle_grid = QAction("Show Grid", self)
        self._act_toggle_grid.setCheckable(True)
        self._act_toggle_grid.setChecked(True)
        view_menu.addAction(self._act_toggle_grid)

        # Profiles
        profiles_menu = mb.addMenu("Profiles")
        self._act_save_profile = QAction("Save Profile…", self)
        self._act_load_profile = QAction("Load Profile…", self)
        profiles_menu.addAction(self._act_save_profile)
        profiles_menu.addAction(self._act_load_profile)

        # Help
        help_menu = mb.addMenu("Help")
        act_shortcuts = QAction("Keyboard Shortcuts", self)
        act_shortcuts.triggered.connect(self._show_shortcuts)
        act_log = QAction("Open Log File", self)
        act_log.triggered.connect(self._open_log)
        act_about = QAction("About", self)
        act_about.triggered.connect(self._show_about)
        help_menu.addAction(act_shortcuts)
        help_menu.addAction(act_log)
        help_menu.addSeparator()
        help_menu.addAction(act_about)

    def _build_toolbar(self):
        tb = QToolBar("Main toolbar")
        tb.setIconSize(QSize(18, 18))
        tb.setMovable(False)
        self.addToolBar(tb)

        tb.addAction(_make_icon("#4c6ef5"), "Add Files", self._add_files)
        tb.addAction(_make_icon("#5c8a5c"), "Add Folder", self._add_folder)
        tb.addSeparator()
        tb.addAction(_make_icon("#c06020"), "Clear All", self._clear_all)
        tb.addSeparator()
        tb.addAction(_make_icon("#81c784"), "Process All", self._process_all)
        tb.addAction(_make_icon("#4fc3f7"), "Process Selected", self._process_selected)

    # ──────────────────────────── Signal wiring ────────────────────────── #

    def _connect_signals(self):
        # Thumbnails
        self._thumb_widget.images_added.connect(self._on_images_added)
        self._thumb_widget.selection_changed.connect(self._on_selection_changed)
        self._add_files_btn.clicked.connect(self._add_files)
        self._add_folder_btn.clicked.connect(self._add_folder)
        self._clear_btn.clicked.connect(self._clear_all)
        self._remove_btn.clicked.connect(self._remove_selected)

        # Crop editor
        self._crop_editor.crop_changed.connect(self._on_crop_changed)
        self._apply_all_btn.clicked.connect(self._apply_crop_to_all)
        self._reset_crop_btn.clicked.connect(self._reset_crop)

        # Settings panels
        self._crop_settings_panel.settings_changed.connect(self._on_crop_settings_changed)
        self._crop_settings_panel.connect_show_grid(
            lambda v: (self._crop_editor.set_show_grid(v),
                       self._act_toggle_grid.setChecked(v))
        )
        self._output_panel.settings_changed.connect(self._on_output_settings_changed)

        # Process buttons
        self._process_all_btn.clicked.connect(self._process_all)
        self._process_sel_btn.clicked.connect(self._process_selected)

        # Batch processor
        self._processor.progress.connect(self._on_batch_progress)
        self._processor.item_done.connect(self._on_item_done)
        self._processor.finished.connect(self._on_batch_finished)

        # Menu actions
        self._act_add_files.triggered.connect(self._add_files)
        self._act_add_folder.triggered.connect(self._add_folder)
        self._act_clear.triggered.connect(self._clear_all)
        self._act_select_all.triggered.connect(self._thumb_widget.selectAll)
        self._act_select_none.triggered.connect(self._thumb_widget.clearSelection)
        self._act_remove_sel.triggered.connect(self._remove_selected)
        self._act_undo.triggered.connect(self._undo_crop)
        self._act_process_all.triggered.connect(self._process_all)
        self._act_process_sel.triggered.connect(self._process_selected)
        self._act_reset_status.triggered.connect(self._reset_statuses)
        self._act_toggle_grid.toggled.connect(self._crop_editor.set_show_grid)
        self._act_save_profile.triggered.connect(self._save_profile)
        self._act_load_profile.triggered.connect(self._load_profile)

    def _apply_shortcuts(self):
        self._act_add_files.setShortcut(QKeySequence("Ctrl+O"))
        self._act_add_folder.setShortcut(QKeySequence("Ctrl+Shift+O"))
        self._act_select_all.setShortcut(QKeySequence("Ctrl+A"))
        self._act_process_all.setShortcut(QKeySequence("Ctrl+Return"))
        self._act_process_sel.setShortcut(QKeySequence("Ctrl+Shift+Return"))
        self._act_undo.setShortcut(QKeySequence("Ctrl+Z"))
        self._act_clear.setShortcut(QKeySequence("Ctrl+Shift+D"))
        self._act_remove_sel.setShortcut(QKeySequence("Delete"))

    # ──────────────────────────── Slots ────────────────────────────────── #

    @pyqtSlot()
    def _add_files(self):
        cfg = get_config()
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_FORMATS))
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add Images", cfg.get("last_import_dir", ""),
            f"Images ({exts});;All Files (*)"
        )
        if paths:
            cfg.set("last_import_dir", str(Path(paths[0]).parent))
            cfg.save()
            self._thumb_widget.add_paths([Path(p) for p in paths])

    @pyqtSlot()
    def _add_folder(self):
        cfg = get_config()
        folder = QFileDialog.getExistingDirectory(
            self, "Add Folder", cfg.get("last_import_dir", "")
        )
        if folder:
            cfg.set("last_import_dir", folder)
            cfg.save()
            added = self._thumb_widget.add_folder(Path(folder))
            self._status_bar.showMessage(f"Added {len(added)} images from folder")

    @pyqtSlot()
    def _clear_all(self):
        if not self._thumb_widget.all_items():
            return
        reply = QMessageBox.question(
            self, "Clear All", "Remove all images from the queue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._thumb_widget.clear_all()
            self._crop_editor.load_image.__func__  # just update display
            self._preview_item = None
            self._update_counts()

    @pyqtSlot()
    def _remove_selected(self):
        self._thumb_widget.remove_selected()
        self._update_counts()

    @pyqtSlot(list)
    def _on_images_added(self, items: List[ImageItem]):
        self._update_counts()
        if items and not self._preview_item:
            self._load_preview(items[0])

    @pyqtSlot(list)
    def _on_selection_changed(self, items: List[ImageItem]):
        if items:
            self._load_preview(items[0])

    def _load_preview(self, item: ImageItem):
        self._preview_item = item
        self._crop_editor.load_image(item.path)
        self._crop_editor.set_crop_settings(self._crop_settings)
        self._image_info_lbl.setText(
            f"{item.filename}  |  {item.display_size}  |  {item.display_filesize}"
        )
        self._update_crop_info()

    def _on_crop_changed(self, rect):
        x, y, w, h = self._crop_editor.get_crop_rect_normalized()
        # Push undo
        self._undo_stack.append(CropSettings(
            crop_type=self._crop_settings.crop_type,
            x=self._crop_settings.x,
            y=self._crop_settings.y,
            w=self._crop_settings.w,
            h=self._crop_settings.h,
        ))
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._crop_settings.x = x
        self._crop_settings.y = y
        self._crop_settings.w = w
        self._crop_settings.h = h
        self._update_crop_info()

    def _on_crop_settings_changed(self, settings: CropSettings):
        # Preserve freeform rect
        settings.x = self._crop_settings.x
        settings.y = self._crop_settings.y
        settings.w = self._crop_settings.w
        settings.h = self._crop_settings.h
        self._crop_settings = settings
        self._crop_editor.set_crop_settings(settings)
        self._crop_editor.set_aspect_ratio(settings.aspect_ratio)

    def _on_output_settings_changed(self, settings: OutputSettings):
        self._output_settings = settings

    @pyqtSlot()
    def _apply_crop_to_all(self):
        x, y, w, h = self._crop_editor.get_crop_rect_normalized()
        self._crop_settings.x = x
        self._crop_settings.y = y
        self._crop_settings.w = w
        self._crop_settings.h = h
        n = len(self._thumb_widget.all_items())
        self._status_bar.showMessage(f"Crop applied to all {n} images – ready to process")

    @pyqtSlot()
    def _reset_crop(self):
        if self._preview_item:
            self._crop_settings.x = 0.0
            self._crop_settings.y = 0.0
            self._crop_settings.w = 1.0
            self._crop_settings.h = 1.0
            self._crop_editor.set_crop_settings(self._crop_settings)

    @pyqtSlot()
    def _undo_crop(self):
        if self._undo_stack:
            self._crop_settings = self._undo_stack.pop()
            self._crop_editor.set_crop_settings(self._crop_settings)

    @pyqtSlot()
    def _process_all(self):
        items = self._thumb_widget.all_items()
        self._start_batch(items)

    @pyqtSlot()
    def _process_selected(self):
        items = self._thumb_widget.selected_items()
        if not items:
            QMessageBox.information(self, "No Selection", "Select images to process.")
            return
        self._start_batch(items)

    def _start_batch(self, items: List[ImageItem]):
        if not items:
            QMessageBox.information(self, "Empty Queue", "No images to process.")
            return
        if self._processor.is_running:
            QMessageBox.warning(self, "Already Running", "A batch is already in progress.")
            return
        if not self._output_settings.output_dir:
            reply = QMessageBox.question(
                self, "No Output Folder",
                "No output folder set. Save alongside originals?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Sync crop rect from editor
        x, y, w, h = self._crop_editor.get_crop_rect_normalized()
        self._crop_settings.x, self._crop_settings.y = x, y
        self._crop_settings.w, self._crop_settings.h = w, h

        dlg = ProgressDialog(len(items), self)
        dlg.cancel_requested.connect(self._processor.cancel)
        self._processor.progress.connect(dlg.on_progress)
        self._processor.item_done.connect(dlg.on_item_done)
        self._processor.log_message.connect(dlg.on_log)
        self._processor.finished.connect(dlg.on_finished)

        self._processor.start(items, self._crop_settings, self._output_settings)
        dlg.exec()

    @pyqtSlot(int, int)
    def _on_batch_progress(self, done: int, total: int):
        self._status_bar.showMessage(f"Processing: {done}/{total}")

    @pyqtSlot(str, bool, str)
    def _on_item_done(self, path_str: str, success: bool, message: str):
        status = ImageStatus.DONE if success else ImageStatus.ERROR
        self._thumb_widget.update_item_status(path_str, status, "" if success else message)

    @pyqtSlot(int, int)
    def _on_batch_finished(self, done: int, errors: int):
        msg = f"Done: {done} processed"
        if errors:
            msg += f", {errors} errors"
        self._status_bar.showMessage(msg)
        self._update_counts()

    @pyqtSlot()
    def _reset_statuses(self):
        for item in self._thumb_widget.all_items():
            item.reset()
            self._thumb_widget.update_item_status(str(item.path), ImageStatus.PENDING)

    @pyqtSlot()
    def _save_profile(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Save Profile", "Profile name:")
        if ok and name:
            profile = CropProfile(
                name=name,
                crop=self._crop_settings,
                output=self._output_settings,
            )
            path = profile.save()
            self._status_bar.showMessage(f"Profile saved: {path.name}")

    @pyqtSlot()
    def _load_profile(self):
        paths = CropProfile.list_saved()
        if not paths:
            QMessageBox.information(self, "No Profiles", "No saved profiles found.")
            return
        from PyQt6.QtWidgets import QInputDialog
        names = [p.stem for p in paths]
        choice, ok = QInputDialog.getItem(
            self, "Load Profile", "Choose profile:", names, 0, False
        )
        if ok:
            idx = names.index(choice)
            profile = CropProfile.load(paths[idx])
            self._crop_settings = profile.crop
            self._output_settings = profile.output
            self._crop_settings_panel.set_settings(profile.crop)
            self._output_panel.set_settings(profile.output)
            self._crop_editor.set_crop_settings(profile.crop)
            self._status_bar.showMessage(f"Profile loaded: {profile.name}")

    @pyqtSlot()
    def _show_shortcuts(self):
        QMessageBox.information(
            self, "Keyboard Shortcuts",
            "Ctrl+O         Add files\n"
            "Ctrl+Shift+O   Add folder\n"
            "Ctrl+A         Select all\n"
            "Delete         Remove selected\n"
            "Ctrl+Return    Process all\n"
            "Ctrl+Shift+Return  Process selected\n"
            "Ctrl+Z         Undo crop change\n"
            "Ctrl+Shift+D   Clear all\n"
        )

    @pyqtSlot()
    def _open_log(self):
        import subprocess
        try:
            subprocess.Popen(["xdg-open", str(LOG_FILE)])
        except Exception:
            QMessageBox.information(self, "Log File", str(LOG_FILE))

    @pyqtSlot()
    def _show_about(self):
        QMessageBox.about(
            self, "About BatchCrop Pro",
            "<h2>BatchCrop Pro</h2>"
            "<p>Version 1.0.0</p>"
            "<p>Professional batch image cropping for Linux.</p>"
            "<p>Built with Python, PyQt6, and Pillow.</p>"
        )

    # ──────────────────────────── Helpers ──────────────────────────────── #

    def _update_counts(self):
        n = len(self._thumb_widget.all_items())
        done = sum(1 for i in self._thumb_widget.all_items() if i.status == ImageStatus.DONE)
        err = sum(1 for i in self._thumb_widget.all_items() if i.status == ImageStatus.ERROR)
        parts = [f"{n} images"]
        if done:
            parts.append(f"{done} done")
        if err:
            parts.append(f"{err} errors")
        self._img_count_lbl.setText("  ".join(parts))

    def _update_crop_info(self):
        if not self._preview_item:
            return
        iw, ih = self._preview_item.width, self._preview_item.height
        x, y, w, h = self._crop_editor.get_crop_rect_normalized()
        cw = int(w * iw)
        ch = int(h * ih)
        self._crop_info_lbl.setText(f"Crop: {cw} × {ch} px")

    def closeEvent(self, event):
        if self._processor.is_running:
            reply = QMessageBox.question(
                self, "Quit", "A batch is running. Cancel and quit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._processor.cancel()
        self._cfg.save()
        log.info("BatchCrop Pro closing")
        super().closeEvent(event)
