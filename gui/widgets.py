"""
USIM Studio - Custom Reusable PyQt6 Widgets
===========================================
Contains the Drag & Drop virtual file queue list and the auto-scaling 
image preview panel.
"""

import os
from PyQt6.QtWidgets import (
    QListWidget,
    QAbstractItemView,
    QWidget,
    QVBoxLayout,
    QLabel,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap

class FileQueueListWidget(QListWidget):
    """Custom QListWidget supporting external Drag & Drop of image files and folders."""

    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def supportedDropActions(self):
        return Qt.DropAction.CopyAction | Qt.DropAction.MoveAction | Qt.DropAction.LinkAction

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            local_paths = [
                url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()
            ]
            if local_paths:
                self.files_dropped.emit(local_paths)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

class ImagePreviewWidget(QWidget):
    """Auto-scaling image preview display with file dimension and size metadata."""

    DEFAULT_PLACEHOLDER = (
        "Drag & drop images or folders into the queue on the left\n"
        "or click '+ Add Images' to begin."
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_label = QLabel(self.DEFAULT_PLACEHOLDER)
        self.image_label.setObjectName("MutedText")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(200, 200)

        self.info_label = QLabel("")
        self.info_label.setObjectName("MutedText")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.image_label, stretch=1)
        layout.addWidget(self.info_label)

    def clear_preview(self):
        """Resets the preview area back to its placeholder text."""
        self._pixmap = None
        self.image_label.setPixmap(QPixmap())
        self.image_label.setText(self.DEFAULT_PLACEHOLDER)
        self.info_label.setText("")

    def show_image(self, file_path):
        """Loads and displays an image file with resolution and size details."""
        if not file_path or not os.path.exists(file_path):
            self._pixmap = None
            self.image_label.setPixmap(QPixmap())
            self.image_label.setText("File not found on disk.")
            self.info_label.setText(file_path or "")
            return

        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            self._pixmap = None
            self.image_label.setPixmap(QPixmap())
            self.image_label.setText("Cannot render preview for this file.")
            self.info_label.setText(file_path)
            return

        self._pixmap = pixmap
        self._refresh_scaled_pixmap()

        size_kb = os.path.getsize(file_path) / 1024.0
        ext = os.path.splitext(file_path)[1].upper().lstrip(".")
        self.info_label.setText(
            f"{os.path.basename(file_path)}  |  {pixmap.width()} × {pixmap.height()} px  |  {ext}  |  {size_kb:.1f} KB"
        )

    def _refresh_scaled_pixmap(self):
        if self._pixmap and not self._pixmap.isNull():
            target_size = self.image_label.size()
            if target_size.width() > 20 and target_size.height() > 20:
                scaled = self._pixmap.scaled(
                    target_size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.image_label.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_scaled_pixmap()
