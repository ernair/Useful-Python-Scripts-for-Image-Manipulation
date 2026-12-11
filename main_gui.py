"""
USIM Studio Entry Point
=======================
Launches the PyQt6 desktop interface for Useful Scripts for Image Manipulation.
Enforces a single application instance using SingleInstanceGuard.
"""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from gui.main_window import USIMMainWindow
from gui.single_instance import SingleInstanceGuard

def bring_window_to_front(window):
    """Restores a minimized window and brings it to the foreground."""
    if window.windowState() & Qt.WindowState.WindowMinimized:
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
    window.show()
    window.raise_()
    window.activateWindow()

def main():
    app = QApplication(sys.argv)

    guard = SingleInstanceGuard("USIM_Studio_SingleInstance_IPC", parent=app)
    if guard.is_another_instance_running():
        sys.exit(0)

    guard.start_listening()
    window = USIMMainWindow()
    guard.activate_requested.connect(lambda: bring_window_to_front(window))

    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
