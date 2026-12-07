"""
USIM Studio Entry Point
=======================
Launches the PyQt6 desktop interface for Useful Scripts for Image Manipulation.
"""

import sys
from PyQt6.QtWidgets import QApplication
from gui.main_window import USIMMainWindow


def main():
    app = QApplication(sys.argv)
    window = USIMMainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
