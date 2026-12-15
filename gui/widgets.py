"""
USIM Studio - Custom Reusable PyQt6 Widgets
===========================================
Contains the Drag & Drop virtual file queue list, a smooth QGraphicsView 
zoom/pan canvas, 2-image side-by-side zoom comparison, and an output filmstrip.
"""

import os
from PyQt6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsPixmapItem,
    QStackedWidget,
    QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QFileSystemWatcher, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QIcon, QPixmapCache 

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
    """Displays 2 images side-by-side (Left vs Right), each with independent wheel zoom and pan."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._slots = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(8)

        for default_hint in ("Left Image (Select 2 images)", "Right Image (Select 2 images)"):
            box = QFrame()
            box.setObjectName("Panel")
            vbox = QVBoxLayout(box)
            vbox.setContentsMargins(6, 6, 6, 6)

            view = ZoomableImageView()
            caption = QLabel(default_hint)
            caption.setObjectName("MutedText")
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)

            vbox.addWidget(view, stretch=1)
            vbox.addWidget(caption)
            layout.addWidget(box, stretch=1)
            self._slots.append((view, caption, default_hint))

    def set_images(self, file_paths):
        """Loads up to 2 images into the Left and Right zoomable comparison panes."""
        valid = [p for p in file_paths[:2] if p and os.path.exists(p)]
        for idx, (view, caption, default_hint) in enumerate(self._slots):
            if idx < len(valid):
                path = valid[idx]
                pm = QPixmap(path)
                if not pm.isNull():
                    view.set_pixmap(pm)
                    caption.setText(f"{os.path.basename(path)}  ({pm.width()} × {pm.height()} px)")
                else:
                    view.set_pixmap(None)
                    caption.setText(f"{os.path.basename(path)} (Cannot render)")
            else:
                view.set_pixmap(None)
                caption.setText(default_hint)

    def fit_both(self):
        for view, _, _ in self._slots:
            view.fit_to_view()

    def reset_both_100(self):
        for view, _, _ in self._slots:
            view.set_actual_size()

class ImagePreviewWidget(QWidget):
    """Clean 2-mode preview state machine: Single Zoom vs. Before/After (Left/Right Zoom)."""

    DEFAULT_PLACEHOLDER = (
        "Drag & drop images or folders into the queue on the left\n"
        "or click '+ Add' to begin."
    )
    COMPARE_PLACEHOLDER = (
        "Before / After Compare Mode\n"
        "Click an image in the queue (left) or Batch Outputs (bottom) to compare its pair."
    )

    selection_cleared_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = 0  # 0 = Single Zoom, 1 = Before/After Compare
        self._active_single_path = None
        self._active_compare_pair = []
        self._source_files = []
        self._output_dir = None
        self._last_batch_outputs = []
        self._last_dir_snapshot = None

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(2000)
        self._poll_timer.timeout.connect(self._check_output_dir_changes)
        self._poll_timer.start()

        self._init_ui()
        
    def _check_output_dir_changes(self):
        """Lightweight 2s polling check that works reliably even inside OneDrive folders."""
        if not self._output_dir or not os.path.isdir(self._output_dir):
            if self._last_dir_snapshot:
                self._last_dir_snapshot = None
                self.clear_filmstrip()
            return

        current_snapshot = tuple(sorted(os.listdir(self._output_dir)))
        if current_snapshot != self._last_dir_snapshot:
            self._last_dir_snapshot = current_snapshot
            self.refresh_output_gallery()
            if self._active_single_path and not os.path.exists(self._active_single_path):
                self.clear_preview()
            elif self._active_compare_pair and any(not os.path.exists(p) for p in self._active_compare_pair):
                self.clear_preview()
    
    
    def _on_watched_dir_changed(self):
        """Automatically syncs the gallery 150ms after filesystem changes settle."""
        self.refresh_output_gallery()
        if self._active_single_path and not os.path.exists(self._active_single_path):
            self.clear_preview()
        elif self._active_compare_pair and any(not os.path.exists(p) for p in self._active_compare_pair):
            self.clear_preview()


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
        self.btn_mode_single.clicked.connect(lambda: self.switch_mode(0, reset_selection=True))

        self.btn_mode_compare = QPushButton("◫ Before / After")
        self.btn_mode_compare.setCheckable(True)
        self.btn_mode_compare.clicked.connect(lambda: self.switch_mode(1, reset_selection=True))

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
        self.btn_fit.clicked.connect(self._on_fit_clicked)

        self.btn_100 = QPushButton("1:1")
        self.btn_100.clicked.connect(self._on_100_clicked)

        toolbar.addWidget(self.btn_mode_single)
        toolbar.addWidget(self.btn_mode_compare)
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
        self.filmstrip_title = QLabel("Batch Outputs (Click to inspect)")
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
        self.filmstrip.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.filmstrip.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.filmstrip.itemClicked.connect(self._on_filmstrip_item_clicked)

        film_layout.addLayout(film_header)
        film_layout.addWidget(self.filmstrip)
        self.filmstrip_box.setVisible(False)
        layout.addWidget(self.filmstrip_box)

    def set_project_context(self, source_files, output_dir):
        """Updates known source files and output directory, resetting snapshot for live sync."""
        self._source_files = [p for p in source_files if p]
        self._output_dir = output_dir
        self._last_dir_snapshot = None
        self.refresh_output_gallery()

    def _on_fit_clicked(self):
        if self._mode == 1:
            self.compare_view.fit_both()
        else:
            self.zoom_view.fit_to_view()

    def _on_100_clicked(self):
        if self._mode == 1:
            self.compare_view.reset_both_100()
        else:
            self.zoom_view.set_actual_size()

    def switch_mode(self, mode_idx, reset_selection=False):
        """Switches between Single Zoom (0) and Before/After (1), clearing active selections."""
        self._mode = mode_idx
        self.btn_mode_single.setChecked(mode_idx == 0)
        self.btn_mode_compare.setChecked(mode_idx == 1)

        zoom_controls_visible = (mode_idx == 0)
        for w in (self.btn_zoom_out, self.zoom_label, self.btn_zoom_in):
            w.setVisible(zoom_controls_visible)

        if reset_selection:
            self._active_single_path = None
            self._active_compare_pair = []
            self.zoom_view.set_pixmap(None)
            self.compare_view.set_images([])
            self.filmstrip.clearSelection()
            self.info_label.setText("")
            self.selection_cleared_requested.emit()

        if mode_idx == 0:
            if self._active_single_path:
                self.stack.setCurrentWidget(self.zoom_view)
            else:
                self.placeholder_label.setText(self.DEFAULT_PLACEHOLDER)
                self.stack.setCurrentWidget(self.placeholder_label)
        else:
            if len(self._active_compare_pair) == 2:
                self.stack.setCurrentWidget(self.compare_view)
            else:
                self.placeholder_label.setText(self.COMPARE_PLACEHOLDER)
                self.stack.setCurrentWidget(self.placeholder_label)

    def _toggle_filmstrip_visibility(self):
        if not self._last_batch_outputs:
            self.filmstrip_box.setVisible(False)
            self.btn_toggle_gallery.setVisible(False)
            return
        new_vis = not self.filmstrip_box.isVisible()
        self.filmstrip_box.setVisible(new_vis)
        self.btn_toggle_gallery.setVisible(not new_vis)

    def _find_source_for_output(self, output_path):
        """Finds matching original source image for a given output file."""
        out_stem = os.path.splitext(os.path.basename(output_path))[0].lower()
        candidates = sorted(self._source_files, key=lambda p: len(os.path.basename(p)), reverse=True)
        for src_path in candidates:
            if not os.path.exists(src_path):
                continue
            src_stem = os.path.splitext(os.path.basename(src_path))[0].lower()
            if out_stem == src_stem or out_stem.startswith(src_stem + "_"):
                if os.path.normcase(src_path) != os.path.normcase(output_path):
                    return src_path
        return None

    def _find_output_for_source(self, source_path):
        """Finds the newest matching processed output file in output_dir for a source image."""
        if not self._output_dir or not os.path.isdir(self._output_dir):
            return None
        src_stem = os.path.splitext(os.path.basename(source_path))[0].lower()
        matches = []
        for fname in os.listdir(self._output_dir):
            full_p = os.path.join(self._output_dir, fname)
            if not os.path.isfile(full_p):
                continue
            out_stem = os.path.splitext(fname)[0].lower()
            if out_stem == src_stem or out_stem.startswith(src_stem + "_"):
                matches.append(full_p)
        if not matches:
            return None
        # Return most recently modified matching output
        matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return matches[0]

    def handle_image_clicked(self, file_path, is_from_output=False):
        """Central state transition handler when user clicks a file in Queue or Output Gallery.
        Returns True if the selection should remain active, False if toggled off.
        """
        if not file_path or not os.path.exists(file_path):
            return False

        # --- MODE 0: SINGLE ZOOM ---
        if self._mode == 0:
            # Clicking the already active image toggles it OFF back to default view
            if self._active_single_path and os.path.normcase(self._active_single_path) == os.path.normcase(file_path):
                self.clear_preview()
                return False

            pm = QPixmap(file_path)
            if pm.isNull():
                self.clear_preview()
                self.placeholder_label.setText("Cannot render preview for this file.")
                self.info_label.setText(file_path)
                return True

            if not is_from_output:
                self.filmstrip.clearSelection()

            self._active_single_path = file_path
            self.zoom_view.set_pixmap(pm)
            self.stack.setCurrentWidget(self.zoom_view)
            size_kb = os.path.getsize(file_path) / 1024.0
            ext = os.path.splitext(file_path)[1].upper().lstrip(".")
            self.info_label.setText(
                f"{os.path.basename(file_path)}  |  {pm.width()} × {pm.height()} px  |  {ext}  |  {size_kb:.1f} KB"
            )
            return True

        # --- MODE 1: BEFORE / AFTER COMPARE ---
        if is_from_output:
            matched_src = self._find_source_for_output(file_path)
            if not matched_src:
                self.info_label.setText(f"No matching original source image found for '{os.path.basename(file_path)}'.")
                return True
            pair = [matched_src, file_path]
        else:
            self.filmstrip.clearSelection()
            matched_out = self._find_output_for_source(file_path)
            if not matched_out:
                self.info_label.setText(f"No processed output pair found yet for '{os.path.basename(file_path)}'.")
                return True
            pair = [file_path, matched_out]

        self._active_compare_pair = pair
        self.compare_view.set_images(pair)
        self.stack.setCurrentWidget(self.compare_view)
        self.info_label.setText(
            f"Before: {os.path.basename(pair[0])}   ⇄   After: {os.path.basename(pair[1])}  (Scroll wheel to zoom)"
        )
        return True

    def _on_filmstrip_item_clicked(self, item):
        if not item:
            return
        self.selection_cleared_requested.emit()
        path = item.data(Qt.ItemDataRole.UserRole)
        keep_selected = self.handle_image_clicked(path, is_from_output=True)
        if not keep_selected:
            self.filmstrip.clearSelection()

    def clear_preview(self):
        """Resets active image viewport back to current mode's default placeholder."""
        self._active_single_path = None
        self._active_compare_pair = []
        self.zoom_view.set_pixmap(None)
        self.compare_view.set_images([])
        self.info_label.setText("")
        if self._mode == 0:
            self.placeholder_label.setText(self.DEFAULT_PLACEHOLDER)
        else:
            self.placeholder_label.setText(self.COMPARE_PLACEHOLDER)
        self.stack.setCurrentWidget(self.placeholder_label)
        
    def clear_filmstrip(self):
        self._last_batch_outputs = []
        self.filmstrip.clear()
        self.filmstrip_box.setVisible(False)
        self.btn_toggle_gallery.setVisible(False)


    def set_project_context(self, source_files, output_dir):
        """Updates known source files and output directory, refreshing the output gallery."""
        self._source_files = [p for p in source_files if p]
        self._output_dir = output_dir
        self.refresh_output_gallery()

    def refresh_output_gallery(self, highlight_path=None):
        """Scans self._output_dir for all existing, readable output images and populates the filmstrip."""
        valid_exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif", ".gif", ".ico")
        if not self._output_dir or not os.path.isdir(self._output_dir):
            self.clear_filmstrip()
            return

        QPixmapCache.clear()

        found_files = []
        for fname in os.listdir(self._output_dir):
            full_p = os.path.join(self._output_dir, fname)
            if not fname.lower().endswith(valid_exts):
                continue
            try:
                with open(full_p, "rb") as probe:
                    probe.read(1)
                found_files.append(full_p)
            except OSError:
                continue

        found_files.sort(key=lambda p: os.path.getmtime(p))

        if not found_files:
            self.clear_filmstrip()
            return

        self._last_batch_outputs = list(found_files)
        self.filmstrip.clear()
        highlight_row = -1

        for idx, path in enumerate(found_files):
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
            if highlight_path and os.path.normcase(path) == os.path.normcase(highlight_path):
                highlight_row = idx

        self.filmstrip_title.setText(f"Output Gallery ({len(found_files)} image(s) in output/ — Click to inspect)")
        self.filmstrip_box.setVisible(True)
        self.btn_toggle_gallery.setVisible(False)

        if highlight_row >= 0:
            self.filmstrip.setCurrentRow(highlight_row)
            self.handle_image_clicked(highlight_path, is_from_output=True)

 
