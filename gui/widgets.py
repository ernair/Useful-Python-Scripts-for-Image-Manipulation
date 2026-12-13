"""
USIM Studio - Custom Reusable PyQt6 Widgets
===========================================
Contains the Drag & Drop virtual file queue list, a smooth QGraphicsView 
zoom/pan canvas, side-by-side comparison mode, and an output filmstrip gallery.
"""

import os
from PyQt6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsPixmapItem,
    QStackedWidget,
    QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QPixmap, QPainter, QIcon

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

class ZoomableImageView(QGraphicsView):
    """Interactive image canvas supporting mouse-wheel zoom and click-drag panning."""

    zoom_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item = QGraphicsPixmapItem()
        self._scene.addItem(self._pixmap_item)

        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setFrameShape(QFrame.Shape.NoFrame)

        self._zoom_factor = 1.0
        self._fit_mode = True
        self._has_image = False

    def set_pixmap(self, pixmap):
        if pixmap is None or pixmap.isNull():
            self._pixmap_item.setPixmap(QPixmap())
            self._has_image = False
            self._scene.setSceneRect(0, 0, 10, 10)
            return

        self._pixmap_item.setPixmap(pixmap)
        self._scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
        self._has_image = True
        self.fit_to_view()

    def fit_to_view(self):
        if not self._has_image:
            return
        self._fit_mode = True
        self.resetTransform()
        self.fitInView(self._pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
        current_scale = self.transform().m11()
        self._zoom_factor = max(0.05, current_scale)
        self.zoom_changed.emit(int(round(self._zoom_factor * 100)))

    def set_actual_size(self):
        if not self._has_image:
            return
        self._fit_mode = False
        self.resetTransform()
        self._zoom_factor = 1.0
        self.zoom_changed.emit(100)

    def step_zoom(self, multiplier):
        if not self._has_image:
            return
        new_zoom = self._zoom_factor * multiplier
        if new_zoom < 0.05 or new_zoom > 12.0:
            return
        self._fit_mode = False
        self.scale(multiplier, multiplier)
        self._zoom_factor = new_zoom
        self.zoom_changed.emit(int(round(self._zoom_factor * 100)))

    def wheelEvent(self, event):
        if not self._has_image:
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta > 0:
            self.step_zoom(1.18)
        elif delta < 0:
            self.step_zoom(1.0 / 1.18)
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._has_image and self._fit_mode:
            self.fit_to_view()
            
class SideBySideCompareWidget(QWidget):
    """Displays 2 to 4 images side-by-side for visual comparison."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paths = []
        self._pixmaps = []
        self._labels = []

        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(4, 4, 4, 4)
        self.grid.setSpacing(8)

    def set_images(self, file_paths):
        """Loads up to 4 images into a side-by-side comparison grid."""
        while self.grid.count():
            child = self.grid.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        self._paths = list(file_paths[:4])
        self._pixmaps = []
        self._labels = []

        if not self._paths:
            empty = QLabel("Select 2–4 images in the queue (Ctrl+Click) or filmstrip to compare.")
            empty.setObjectName("MutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0)
            return

        cols = 2 if len(self._paths) > 1 else 1
        for idx, path in enumerate(self._paths):
            box = QFrame()
            box.setObjectName("Panel")
            vbox = QVBoxLayout(box)
            vbox.setContentsMargins(6, 6, 6, 6)

            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_lbl.setMinimumSize(120, 120)

            pm = QPixmap(path) if os.path.exists(path) else QPixmap()
            if pm.isNull():
                img_lbl.setText("Cannot preview")

            caption = QLabel(
                f"{os.path.basename(path)} ({pm.width()}×{pm.height()})" if not pm.isNull() else os.path.basename(path)
            )
            caption.setObjectName("MutedText")
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)

            vbox.addWidget(img_lbl, stretch=1)
            vbox.addWidget(caption)

            row, col = divmod(idx, cols)
            self.grid.addWidget(box, row, col)
            self._pixmaps.append(pm)
            self._labels.append(img_lbl)

        self._rescale_all()

    def _rescale_all(self):
        for pm, lbl in zip(self._pixmaps, self._labels):
            if pm and not pm.isNull():
                target = lbl.size()
                if target.width() > 16 and target.height() > 16:
                    lbl.setPixmap(
                        pm.scaled(
                            target,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale_all()

class ImagePreviewWidget(QWidget):
    """Multi-mode image inspection widget: Zoom/Pan, Side-by-Side, Before/After, and Output Filmstrip."""

    DEFAULT_PLACEHOLDER = (
        "Drag & drop images or folders into the queue on the left\n"
        "or click '+ Add' to begin."
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_path = None
        self._compare_paths = []
        self._source_lookup = {}
        self._last_batch_outputs = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # --- VIEWPORT WIDGETS ---
        self.stack = QStackedWidget()

        self.placeholder_label = QLabel(self.DEFAULT_PLACEHOLDER)
        self.placeholder_label.setObjectName("MutedText")
        self.placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.zoom_view = ZoomableImageView()
        self.compare_view = SideBySideCompareWidget()

        self.stack.addWidget(self.placeholder_label)
        self.stack.addWidget(self.zoom_view)
        self.stack.addWidget(self.compare_view)

        # --- TOOLBAR ---
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self.btn_mode_single = QPushButton("🔍 Single Zoom")
        self.btn_mode_single.setCheckable(True)
        self.btn_mode_single.setChecked(True)
        self.btn_mode_single.clicked.connect(lambda: self._switch_mode(0))

        self.btn_mode_compare = QPushButton("◫ Compare (2–4)")
        self.btn_mode_compare.setCheckable(True)
        self.btn_mode_compare.clicked.connect(lambda: self._switch_mode(1))

        self.btn_before_after = QPushButton("⇄ Before / After")
        self.btn_before_after.setEnabled(False)
        self.btn_before_after.clicked.connect(self._on_before_after_clicked)

        self.btn_toggle_gallery = QPushButton("🎞 Gallery")
        self.btn_toggle_gallery.setVisible(False)
        self.btn_toggle_gallery.clicked.connect(self._toggle_filmstrip_visibility)

        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_out.setFixedWidth(30)
        self.btn_zoom_out.clicked.connect(lambda: self.zoom_view.step_zoom(1.0 / 1.25))

        self.zoom_label = QLabel("100%")
        self.zoom_label.setObjectName("MutedText")
        self.zoom_label.setFixedWidth(46)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom_view.zoom_changed.connect(lambda pct: self.zoom_label.setText(f"{pct}%"))

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setFixedWidth(30)
        self.btn_zoom_in.clicked.connect(lambda: self.zoom_view.step_zoom(1.25))

        self.btn_fit = QPushButton("Fit")
        self.btn_fit.clicked.connect(self.zoom_view.fit_to_view)

        self.btn_100 = QPushButton("1:1")
        self.btn_100.clicked.connect(self.zoom_view.set_actual_size)

        toolbar.addWidget(self.btn_mode_single)
        toolbar.addWidget(self.btn_mode_compare)
        toolbar.addWidget(self.btn_before_after)
        toolbar.addWidget(self.btn_toggle_gallery)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_zoom_out)
        toolbar.addWidget(self.zoom_label)
        toolbar.addWidget(self.btn_zoom_in)
        toolbar.addWidget(self.btn_fit)
        toolbar.addWidget(self.btn_100)

        layout.addLayout(toolbar)
        layout.addWidget(self.stack, stretch=1)

        # --- METADATA INFO BAR ---
        self.info_label = QLabel("")
        self.info_label.setObjectName("MutedText")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)

        # --- OUTPUT FILMSTRIP GALLERY ---
        self.filmstrip_box = QWidget()
        film_layout = QVBoxLayout(self.filmstrip_box)
        film_layout.setContentsMargins(0, 2, 0, 0)
        film_layout.setSpacing(4)

        film_header = QHBoxLayout()
        self.filmstrip_title = QLabel("Batch Outputs (Click to zoom, Ctrl+Click to compare)")
        self.filmstrip_title.setObjectName("MutedText")
        btn_hide_strip = QPushButton("Hide Gallery")
        btn_hide_strip.clicked.connect(self._toggle_filmstrip_visibility)
        film_header.addWidget(self.filmstrip_title)
        film_header.addStretch()
        film_header.addWidget(btn_hide_strip)

        self.filmstrip = QListWidget()
        self.filmstrip.setViewMode(QListWidget.ViewMode.IconMode)
        self.filmstrip.setFlow(QListWidget.Flow.LeftToRight)
        self.filmstrip.setWrapping(False)
        self.filmstrip.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.filmstrip.setIconSize(QSize(68, 68))
        self.filmstrip.setGridSize(QSize(92, 92))
        self.filmstrip.setFixedHeight(104)
        self.filmstrip.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.filmstrip.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.filmstrip.itemSelectionChanged.connect(self._on_filmstrip_selection_changed)

        film_layout.addLayout(film_header)
        film_layout.addWidget(self.filmstrip)
        self.filmstrip_box.setVisible(False)
        layout.addWidget(self.filmstrip_box)

    def _switch_mode(self, mode_idx):
        self.btn_mode_single.setChecked(mode_idx == 0)
        self.btn_mode_compare.setChecked(mode_idx == 1)
        zoom_controls_visible = (mode_idx == 0)
        for w in (self.btn_zoom_out, self.zoom_label, self.btn_zoom_in, self.btn_fit, self.btn_100):
            w.setVisible(zoom_controls_visible)

        if mode_idx == 1:
            self.compare_view.set_images(self._compare_paths)
            self.stack.setCurrentWidget(self.compare_view)
        else:
            if self._current_path:
                self.stack.setCurrentWidget(self.zoom_view)
            else:
                self.stack.setCurrentWidget(self.placeholder_label)

    def _toggle_filmstrip_visibility(self):
        if not self._last_batch_outputs:
            self.filmstrip_box.setVisible(False)
            self.btn_toggle_gallery.setVisible(False)
            return
        new_vis = not self.filmstrip_box.isVisible()
        self.filmstrip_box.setVisible(new_vis)
        self.btn_toggle_gallery.setVisible(not new_vis)

    def _find_matching_source(self, output_path):
        """Finds the original source image matching an output filename by stem prefix."""
        if not output_path or not self._source_lookup:
            return None
        out_stem = os.path.splitext(os.path.basename(output_path))[0].lower()
        for src_stem in sorted(self._source_lookup.keys(), key=len, reverse=True):
            if out_stem == src_stem or out_stem.startswith(src_stem + "_"):
                src_path = self._source_lookup[src_stem]
                if os.path.exists(src_path) and os.path.normcase(src_path) != os.path.normcase(output_path):
                    return src_path
        return None

    def _on_before_after_clicked(self):
        """Compares the matching original source image (left) against the active output image (right)."""
        if not self._current_path:
            return
        matched_src = self._find_matching_source(self._current_path)
        if matched_src:
            self._compare_paths = [matched_src, self._current_path]
            self._switch_mode(1)

    def clear_preview(self):
        """Resets the preview viewport back to its placeholder text."""
        self._current_path = None
        self._compare_paths = []
        self.btn_before_after.setEnabled(False)
        self.zoom_view.set_pixmap(None)
        self.compare_view.set_images([])
        self.placeholder_label.setText(self.DEFAULT_PLACEHOLDER)
        self.stack.setCurrentWidget(self.placeholder_label)
        self.info_label.setText("")

    def clear_filmstrip(self):
        """Clears and hides the output filmstrip gallery completely."""
        self._last_batch_outputs = []
        self._source_lookup = {}
        self.filmstrip.clear()
        self.filmstrip_box.setVisible(False)
        self.btn_toggle_gallery.setVisible(False)
        self.btn_before_after.setEnabled(False)

    def show_batch_outputs(self, image_paths, source_paths=()):
        """Populates the bottom thumbnail filmstrip with newly generated images and pairs them with sources."""
        valid = [p for p in image_paths if p and os.path.exists(p)]
        if not valid:
            self.clear_filmstrip()
            return

        self._last_batch_outputs = list(valid)
        self._source_lookup = {
            os.path.splitext(os.path.basename(sp))[0].lower(): sp
            for sp in source_paths
            if sp and os.path.exists(sp)
        }

        self.filmstrip.clear()
        for path in valid:
            pm = QPixmap(path)
            icon = (
                QIcon(pm.scaled(68, 68, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                if not pm.isNull()
                else QIcon()
            )
            item = QListWidgetItem(icon, os.path.basename(path))
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(path)
            self.filmstrip.addItem(item)

        self.filmstrip_title.setText(f"Batch Outputs ({len(valid)} image(s) — Click to zoom, Ctrl+Click to compare)")
        self.filmstrip_box.setVisible(True)
        self.btn_toggle_gallery.setVisible(False)
        self.filmstrip.setCurrentRow(0)

    def set_selected_paths(self, paths):
        valid = [p for p in paths if p and os.path.exists(p)]
        if not valid:
            self.clear_preview()
            return
        self._compare_paths = valid[:4]
        self.show_image(valid[0], switch_to_single=(len(valid) == 1))
        if len(valid) >= 2:
            self._switch_mode(1)

    def _on_filmstrip_selection_changed(self):
        selected = self.filmstrip.selectedItems()
        if not selected:
            return
        paths = [item.data(Qt.ItemDataRole.UserRole) for item in selected]
        self.set_selected_paths(paths)

    def show_image(self, file_path, switch_to_single=True):
        """Loads and displays an image file in the zoomable viewport."""
        if not file_path or not os.path.exists(file_path):
            self._current_path = None
            self.btn_before_after.setEnabled(False)
            self.zoom_view.set_pixmap(None)
            self.placeholder_label.setText("File not found on disk.")
            self.stack.setCurrentWidget(self.placeholder_label)
            self.info_label.setText(file_path or "")
            return

        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            self._current_path = None
            self.btn_before_after.setEnabled(False)
            self.zoom_view.set_pixmap(None)
            self.placeholder_label.setText("Cannot render preview for this file.")
            self.stack.setCurrentWidget(self.placeholder_label)
            self.info_label.setText(file_path)
            return

        self._current_path = file_path
        self.btn_before_after.setEnabled(self._find_matching_source(file_path) is not None)
        if not self._compare_paths:
            self._compare_paths = [file_path]
        self.zoom_view.set_pixmap(pixmap)
        if switch_to_single:
            self._switch_mode(0)

        size_kb = os.path.getsize(file_path) / 1024.0
        ext = os.path.splitext(file_path)[1].upper().lstrip(".")
        self.info_label.setText(
            f"{os.path.basename(file_path)}  |  {pixmap.width()} × {pixmap.height()} px  |  {ext}  |  {size_kb:.1f} KB"
        )
