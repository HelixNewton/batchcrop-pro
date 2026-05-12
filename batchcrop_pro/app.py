"""Application entry point – creates QApplication and shows main window."""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt

from .ui.styles import DARK_QSS
from .ui.main_window import MainWindow


def run(argv=None) -> int:
    if argv is None:
        argv = sys.argv

    app = QApplication(argv)
    app.setApplicationName("BatchCrop Pro")
    app.setOrganizationName("BatchCropPro")
    app.setApplicationVersion("1.0.0")

    # Dark palette + QSS
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_QSS)

    font = QFont("Ubuntu", 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    window = MainWindow()
    window.show()

    return app.exec()
