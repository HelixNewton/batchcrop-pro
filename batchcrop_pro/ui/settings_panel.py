"""Crop settings and output settings panels."""

import json
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QComboBox, QSpinBox, QDoubleSpinBox,
    QSlider, QCheckBox, QLineEdit, QGroupBox, QRadioButton,
    QButtonGroup, QFileDialog, QScrollArea, QFrame, QSizePolicy,
    QToolButton,
)

from ..models.crop_profile import (
    CropSettings, CropType, OutputSettings, CropProfile, ASPECT_RATIOS,
)
from ..utils.config import get_config, PROFILES_DIR
from ..utils.logger import get_logger

log = get_logger(__name__)


class _Section(QGroupBox):
    def __init__(self, title: str, parent=None):
        super().__init__(title, parent)
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(8, 14, 8, 8)
        self.layout().setSpacing(6)


class CropSettingsPanel(QWidget):
    """Left-side panel for selecting crop mode and parameters."""

    settings_changed = pyqtSignal(CropSettings)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._updating = False
        self._build_ui()
        self._connect()

    # ── UI construction ──────────────────────────────────────────────── #

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # ── Crop type group ──────────────────────────────────────────── #
        type_group = _Section("Crop Mode")
        self._type_group = QButtonGroup(self)
        for i, ct in enumerate(CropType):
            rb = QRadioButton(ct.label)
            rb.setProperty("croptype", ct.value)
            type_group.layout().addWidget(rb)
            self._type_group.addButton(rb, i)
        root.addWidget(type_group)
        self._type_group.button(0).setChecked(True)

        # ── Aspect ratio (shown for ASPECT_RATIO mode) ───────────────── #
        self._ratio_group = _Section("Aspect Ratio")
        self._ratio_combo = QComboBox()
        for key in ASPECT_RATIOS:
            self._ratio_combo.addItem(key)
        self._ratio_group.layout().addWidget(self._ratio_combo)
        root.addWidget(self._ratio_group)
        self._ratio_group.setVisible(False)

        # ── Fixed size (shown for FIXED_SIZE mode) ───────────────────── #
        self._fixed_group = _Section("Fixed Size (px)")
        fl = QFormLayout()
        fl.setSpacing(4)
        self._fixed_w = QSpinBox()
        self._fixed_w.setRange(1, 99999)
        self._fixed_w.setValue(800)
        self._fixed_h = QSpinBox()
        self._fixed_h.setRange(1, 99999)
        self._fixed_h.setValue(600)
        fl.addRow("Width:", self._fixed_w)
        fl.addRow("Height:", self._fixed_h)
        self._fixed_group.layout().addLayout(fl)
        root.addWidget(self._fixed_group)
        self._fixed_group.setVisible(False)

        # ── Percentage trim ──────────────────────────────────────────── #
        self._pct_group = _Section("Trim (% from each edge)")
        pl = QFormLayout()
        pl.setSpacing(4)
        self._pct_left   = QDoubleSpinBox(); self._pct_left.setRange(0, 49); self._pct_left.setSuffix("%")
        self._pct_top    = QDoubleSpinBox(); self._pct_top.setRange(0, 49); self._pct_top.setSuffix("%")
        self._pct_right  = QDoubleSpinBox(); self._pct_right.setRange(0, 49); self._pct_right.setSuffix("%")
        self._pct_bottom = QDoubleSpinBox(); self._pct_bottom.setRange(0, 49); self._pct_bottom.setSuffix("%")
        pl.addRow("Left:",   self._pct_left)
        pl.addRow("Top:",    self._pct_top)
        pl.addRow("Right:",  self._pct_right)
        pl.addRow("Bottom:", self._pct_bottom)
        self._pct_group.layout().addLayout(pl)
        root.addWidget(self._pct_group)
        self._pct_group.setVisible(False)

        # ── Center crop size ──────────────────────────────────────────── #
        self._center_group = _Section("Center Crop Size (px)")
        cl = QFormLayout()
        cl.setSpacing(4)
        self._center_w = QSpinBox(); self._center_w.setRange(1, 99999); self._center_w.setValue(512)
        self._center_h = QSpinBox(); self._center_h.setRange(1, 99999); self._center_h.setValue(512)
        cl.addRow("Width:",  self._center_w)
        cl.addRow("Height:", self._center_h)
        self._center_group.layout().addLayout(cl)
        root.addWidget(self._center_group)
        self._center_group.setVisible(False)

        # ── Smart crop notice ─────────────────────────────────────────── #
        self._smart_group = _Section("Smart Auto-Crop")
        smart_lbl = QLabel("Uses face detection (OpenCV) to\ncentre crop on detected subjects.\nFalls back to centre crop if unavailable.")
        smart_lbl.setWordWrap(True)
        smart_lbl.setStyleSheet("color:#888;font-size:12px;")
        self._smart_group.layout().addWidget(smart_lbl)
        root.addWidget(self._smart_group)
        self._smart_group.setVisible(False)

        # ── Grid option ───────────────────────────────────────────────── #
        self._show_grid = QCheckBox("Show rule-of-thirds grid")
        self._show_grid.setChecked(True)
        root.addWidget(self._show_grid)

        root.addStretch()

        # ── Profile buttons ───────────────────────────────────────────── #
        profile_row = QHBoxLayout()
        self._save_profile_btn = QPushButton("Save Preset")
        self._load_profile_btn = QPushButton("Load Preset")
        profile_row.addWidget(self._save_profile_btn)
        profile_row.addWidget(self._load_profile_btn)
        root.addLayout(profile_row)

    def _connect(self):
        self._type_group.buttonClicked.connect(self._on_type_changed)
        self._ratio_combo.currentTextChanged.connect(self._emit)
        for w in (self._fixed_w, self._fixed_h, self._center_w, self._center_h):
            w.valueChanged.connect(self._emit)
        for w in (self._pct_left, self._pct_top, self._pct_right, self._pct_bottom):
            w.valueChanged.connect(self._emit)
        self._save_profile_btn.clicked.connect(self._save_profile)
        self._load_profile_btn.clicked.connect(self._load_profile)

    # ── Slots ─────────────────────────────────────────────────────────── #

    def _on_type_changed(self, btn):
        ct_val = btn.property("croptype")
        ct = CropType(ct_val)
        self._ratio_group.setVisible(ct == CropType.ASPECT_RATIO)
        self._fixed_group.setVisible(ct == CropType.FIXED_SIZE)
        self._pct_group.setVisible(ct == CropType.PERCENTAGE)
        self._center_group.setVisible(ct == CropType.CENTER)
        self._smart_group.setVisible(ct == CropType.SMART)
        self._emit()

    def _emit(self, *_):
        if not self._updating:
            self.settings_changed.emit(self.get_settings())

    def _save_profile(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Save Preset", "Preset name:")
        if ok and name:
            profile = CropProfile(name=name, crop=self.get_settings())
            path = profile.save()
            log.info("Profile saved: %s", path)

    def _load_profile(self):
        paths = CropProfile.list_saved()
        if not paths:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(self, "No Presets", "No saved presets found.")
            return
        from PyQt6.QtWidgets import QInputDialog
        names = [p.stem for p in paths]
        choice, ok = QInputDialog.getItem(self, "Load Preset", "Choose preset:", names, 0, False)
        if ok:
            idx = names.index(choice)
            profile = CropProfile.load(paths[idx])
            self.set_settings(profile.crop)

    # ── Public ────────────────────────────────────────────────────────── #

    def get_settings(self) -> CropSettings:
        checked = self._type_group.checkedButton()
        ct = CropType(checked.property("croptype")) if checked else CropType.FREEFORM
        s = CropSettings(
            crop_type=ct,
            aspect_ratio_key=self._ratio_combo.currentText(),
            fixed_width=self._fixed_w.value(),
            fixed_height=self._fixed_h.value(),
            percent_left=self._pct_left.value(),
            percent_top=self._pct_top.value(),
            percent_right=self._pct_right.value(),
            percent_bottom=self._pct_bottom.value(),
            center_width=self._center_w.value(),
            center_height=self._center_h.value(),
        )
        return s

    def set_settings(self, s: CropSettings):
        self._updating = True
        # Select radio button
        for btn in self._type_group.buttons():
            if btn.property("croptype") == s.crop_type.value:
                btn.setChecked(True)
                break
        idx = self._ratio_combo.findText(s.aspect_ratio_key)
        if idx >= 0:
            self._ratio_combo.setCurrentIndex(idx)
        self._fixed_w.setValue(s.fixed_width)
        self._fixed_h.setValue(s.fixed_height)
        self._pct_left.setValue(s.percent_left)
        self._pct_top.setValue(s.percent_top)
        self._pct_right.setValue(s.percent_right)
        self._pct_bottom.setValue(s.percent_bottom)
        self._center_w.setValue(s.center_width)
        self._center_h.setValue(s.center_height)
        self._updating = False
        self._on_type_changed(self._type_group.checkedButton())

    @property
    def show_grid(self) -> bool:
        return self._show_grid.isChecked()

    def connect_show_grid(self, slot):
        self._show_grid.stateChanged.connect(lambda _: slot(self._show_grid.isChecked()))


class OutputSettingsPanel(QWidget):
    """Bottom panel for output folder, format, quality, rename settings."""

    settings_changed = pyqtSignal(OutputSettings)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._connect()
        self._load_from_config()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(8, 4, 8, 4)
        root.setSpacing(12)

        # Output directory
        root.addWidget(QLabel("Output:"))
        self._output_dir = QLineEdit()
        self._output_dir.setPlaceholderText("Same folder as source images")
        root.addWidget(self._output_dir, 2)
        browse_btn = QPushButton("Browse…")
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._browse_output)
        root.addWidget(browse_btn)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.VLine); sep.setObjectName("separator")
        root.addWidget(sep)

        # Format
        root.addWidget(QLabel("Format:"))
        self._format_combo = QComboBox()
        for fmt in ["same", "jpg", "png", "webp", "bmp", "tiff"]:
            self._format_combo.addItem(fmt)
        self._format_combo.setFixedWidth(70)
        root.addWidget(self._format_combo)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.VLine); sep2.setObjectName("separator")
        root.addWidget(sep2)

        # Quality
        root.addWidget(QLabel("Quality:"))
        self._quality_slider = QSlider(Qt.Orientation.Horizontal)
        self._quality_slider.setRange(1, 100)
        self._quality_slider.setValue(90)
        self._quality_slider.setFixedWidth(100)
        root.addWidget(self._quality_slider)
        self._quality_label = QLabel("90%")
        self._quality_label.setFixedWidth(36)
        root.addWidget(self._quality_label)

        sep3 = QFrame(); sep3.setFrameShape(QFrame.Shape.VLine); sep3.setObjectName("separator")
        root.addWidget(sep3)

        # Options
        self._preserve_exif = QCheckBox("Preserve EXIF")
        self._preserve_exif.setChecked(True)
        root.addWidget(self._preserve_exif)

        self._auto_rename = QCheckBox("Auto-rename")
        root.addWidget(self._auto_rename)

        self._rename_pattern = QLineEdit("{stem}_cropped{suffix}")
        self._rename_pattern.setFixedWidth(160)
        self._rename_pattern.setEnabled(False)
        root.addWidget(self._rename_pattern)

    def _connect(self):
        self._quality_slider.valueChanged.connect(
            lambda v: (self._quality_label.setText(f"{v}%"), self._emit())
        )
        self._format_combo.currentTextChanged.connect(self._emit)
        self._preserve_exif.stateChanged.connect(self._emit)
        self._auto_rename.stateChanged.connect(
            lambda s: (self._rename_pattern.setEnabled(bool(s)), self._emit())
        )
        self._rename_pattern.textChanged.connect(self._emit)
        self._output_dir.textChanged.connect(self._emit)

    def _browse_output(self):
        cfg = get_config()
        d = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", cfg.get("last_output_dir", "")
        )
        if d:
            self._output_dir.setText(d)
            cfg.set("last_output_dir", d)
            cfg.save()

    def _load_from_config(self):
        cfg = get_config()
        self._output_dir.setText(cfg.get("output_dir", ""))
        self._quality_slider.setValue(cfg.get("output_quality", 90))
        fmt = cfg.get("output_format", "same")
        idx = self._format_combo.findText(fmt)
        if idx >= 0:
            self._format_combo.setCurrentIndex(idx)
        self._preserve_exif.setChecked(cfg.get("preserve_exif", True))
        self._auto_rename.setChecked(cfg.get("auto_rename", False))
        pat = cfg.get("rename_pattern", "{stem}_cropped{suffix}")
        self._rename_pattern.setText(pat)

    def _emit(self, *_):
        self.settings_changed.emit(self.get_settings())

    def get_settings(self) -> OutputSettings:
        return OutputSettings(
            output_dir=self._output_dir.text().strip(),
            format=self._format_combo.currentText(),
            quality=self._quality_slider.value(),
            preserve_exif=self._preserve_exif.isChecked(),
            auto_rename=self._auto_rename.isChecked(),
            rename_pattern=self._rename_pattern.text() or "{stem}_cropped{suffix}",
        )

    def set_settings(self, s: OutputSettings):
        self._output_dir.setText(s.output_dir)
        idx = self._format_combo.findText(s.format)
        if idx >= 0:
            self._format_combo.setCurrentIndex(idx)
        self._quality_slider.setValue(s.quality)
        self._preserve_exif.setChecked(s.preserve_exif)
        self._auto_rename.setChecked(s.auto_rename)
        self._rename_pattern.setText(s.rename_pattern)
