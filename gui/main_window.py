"""
USIM Studio - Main Application Window (PyQt6)
=============================================
Primary desktop interface for Useful Scripts for Image Manipulation.
"""

import os
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QComboBox,
    QFrame,
    QSplitter,
    QStatusBar,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QPlainTextEdit,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut

from scripts.paths import PROJECTS_DIR
from gui.theme_manager import ThemeManager
from gui.setup_dialog import SetupDialog
from gui.batch_engine import DynamicBatchEngine
from gui.project_manager import ProjectManager, SUPPORTED_IMAGE_EXTS
from gui.widgets import FileQueueListWidget, ImagePreviewWidget
from gui.tool_options_dialog import ToolOptionsDialog
from gui.workers import ToolExecutionWorker

class USIMMainWindow(QMainWindow):
    """Main desktop window for USIM Studio."""

    def __init__(self):
        super().__init__()
        self.theme_manager = ThemeManager()
        self.engine = DynamicBatchEngine()
        self.project_mgr = ProjectManager()
        self.active_worker = None
        self.last_run_created_files = []

        self.setWindowTitle("USIM Studio — Image Manipulation Suite")
        self.resize(1320, 820)
        self.setMinimumSize(980, 640)

        self._init_ui()
        self.apply_current_theme()

    def apply_current_theme(self):
        """Applies the active color theme and font size across the entire application."""
        qss = self.theme_manager.build_stylesheet()
        app = QApplication.instance()
        if app:
            app.setStyleSheet(qss)
        else:
            self.setStyleSheet(qss)

    def _open_setup_dialog(self):
        """Opens the Appearance & Font Setup dialog."""
        dialog = SetupDialog(self.theme_manager, self.apply_current_theme, parent=self)
        dialog.exec()
    # --- PROJECT & QUEUE MANAGEMENT HANDLERS ---

    def _on_new_project(self):
        name, ok = QInputDialog.getText(
            self, "New USIM Project", "Enter a name for the new project (e.g., ico_rutiini):"
        )
        if not ok or not name.strip():
            return
        try:
            slug = self.project_mgr.create_project(name)
            self._sync_project_ui()
            self.statusBar().showMessage(f"Created new project '{slug}' -> projects/{slug}/output")
        except (ValueError, FileExistsError) as e:
            QMessageBox.warning(self, "Project Error", str(e))

    def _on_open_project(self):
        existing = self.project_mgr.list_existing_projects()
        if not existing:
            QMessageBox.information(
                self, "No Projects Found", "No saved projects found yet. Click '+ New Project' to create one!"
            )
            return
        chosen, ok = QInputDialog.getItem(
            self, "Open USIM Project", "Select an existing project:", list(existing), 0, False
        )
        if not ok or not chosen:
            return
        try:
            slug = self.project_mgr.load_project(chosen)
            self._sync_project_ui()
            self.statusBar().showMessage(
                f"Loaded project '{slug}' ({len(self.project_mgr.source_files)} queued image(s))."
            )
        except Exception as e:
            QMessageBox.warning(self, "Failed to Open Project", str(e))

    def _sync_project_ui(self):
        if self.project_mgr.is_active:
            self.project_badge.setText(f"Project: {self.project_mgr.project_name}")
        else:
            self.project_badge.setText("Project: None (Scratch Queue)")

        self.file_list.clear()
        for path in self.project_mgr.source_files:
            item = QListWidgetItem(os.path.basename(path))
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(path)
            self.file_list.addItem(item)

        self._update_queue_status_label()
        if self.file_list.count() == 0:
            self.preview_widget.clear_preview()

    def _get_target_source_files(self):
        """Returns selected file paths if any are highlighted, otherwise all queued files."""
        selected = self.file_list.selectedItems()
        if selected:
            return [item.data(Qt.ItemDataRole.UserRole) for item in selected]
        return list(self.project_mgr.source_files)

    def _update_queue_status_label(self):
        total = len(self.project_mgr.source_files)
        selected_count = len(self.file_list.selectedItems())
        if selected_count > 0:
            self.queue_count_label.setText(f"Queued: {total}  |  Selected for run: {selected_count}")
        else:
            self.queue_count_label.setText(f"Queued: {total}  |  Target: All images")

    def _on_add_files_clicked(self):
        ext_filter = "Images (" + " ".join(f"*{ext}" for ext in SUPPORTED_IMAGE_EXTS) + ")"
        paths, _ = QFileDialog.getOpenFileNames(self, "Select Images to Add to Queue", "", ext_filter)
        if paths:
            self._handle_paths_added(paths)

    def _handle_paths_added(self, paths):
        added = self.project_mgr.add_paths(paths)
        self._sync_project_ui()
        if added > 0:
            self.statusBar().showMessage(f"Added {added} image(s) to queue.")
        else:
            self.statusBar().showMessage("No new supported images added (duplicates or unsupported files skipped).")

    def _on_remove_selected_files(self):
        selected_items = self.file_list.selectedItems()
        if not selected_items:
            return
        for item in selected_items:
            self.project_mgr.remove_file(item.data(Qt.ItemDataRole.UserRole))
        self._sync_project_ui()
        self.preview_widget.clear_preview()
        self.statusBar().showMessage(f"Removed {len(selected_items)} item(s) from queue.")

    def _on_clear_files(self):
        if not self.project_mgr.source_files:
            return
        self.project_mgr.clear_files()
        self._sync_project_ui()
        self.preview_widget.clear_preview()
        self.statusBar().showMessage("Cleared virtual image queue.")

    def _on_file_selected(self, current_item, previous_item):
        if not current_item:
            self.preview_widget.clear_preview()
            return
        self.preview_widget.show_image(current_item.data(Qt.ItemDataRole.UserRole))

    # --- TOOL CATALOG & EXECUTION HANDLERS ---

    def _populate_tool_list(self, category="All Tools"):
        self.tool_list.clear()
        for tool_key, alias_name in self.engine.get_tools_by_category(category):
            item = QListWidgetItem(alias_name)
            item.setData(Qt.ItemDataRole.UserRole, tool_key)
            self.tool_list.addItem(item)

    def _on_tool_selected(self, current_item, previous_item):
        if not current_item:
            return
        meta = self.engine.get_tool_metadata(current_item.data(Qt.ItemDataRole.UserRole))
        if meta:
            self.tool_desc_label.setText(
                f"{meta['alias']}  ({meta['filename']} — {meta['category']})\n{meta['help']}"
            )

    def _set_ui_busy_state(self, is_busy):
        """Locks or unlocks controls while a background worker thread is executing."""
        for widget in (
            self.btn_new_project,
            self.btn_open_project,
            self.btn_setup,
            self.btn_add_files,
            self.btn_remove_selected,
            self.btn_clear_files,
            self.btn_deselect,
            self.file_list,
            self.category_combo,
            self.tool_list,
        ):
            widget.setEnabled(not is_busy)

        if is_busy:
            self.btn_undo_run.setEnabled(False)
            self.btn_run_action.setText("⏹ Cancel Job")
            self.btn_run_action.setStyleSheet(
                "background-color: #DC2626; border-color: #EF4444; color: #FFFFFF; font-weight: bold;"
            )
        else:
            self.btn_run_action.setText("▶ Configure & Run Tool")
            self.btn_run_action.setStyleSheet("")
            self.btn_undo_run.setEnabled(len(self.last_run_created_files) > 0)

    def _on_run_or_cancel_clicked(self):
        """Starts tool configuration/execution or cancels an active background worker."""
        if self.active_worker and self.active_worker.isRunning():
            self.active_worker.cancel()
            self.btn_run_action.setEnabled(False)
            self.statusBar().showMessage("Cancelling active job...")
            return

        current_tool = self.tool_list.currentItem()
        if not current_tool:
            QMessageBox.information(self, "Select a Tool", "Please select a tool from the right-hand list first.")
            return

        tool_key = current_tool.data(Qt.ItemDataRole.UserRole)
        meta = self.engine.get_tool_metadata(tool_key)
        if not meta:
            return

        target_files = self._get_target_source_files()
        system_tools = ("batch_database_recovery",)
        if tool_key not in system_tools and not target_files:
            QMessageBox.warning(
                self, "Empty Queue", "Add at least one image to the Virtual Image Queue on the left first."
            )
            return

        dialog = ToolOptionsDialog(meta, len(target_files), parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        cli_args = dialog.build_cli_args()
        out_dir = (
            self.project_mgr.output_dir
            if self.project_mgr.is_active
            else os.path.join(PROJECTS_DIR, "_scratch_output")
        )

        self.log_output.clear()
        self.log_output.appendPlainText(f"=== Starting: {meta['alias']} ({len(target_files)} image(s)) ===")
        self.log_output.appendPlainText(f"Output directory: {out_dir}\n")

        self._set_ui_busy_state(True)
        self.statusBar().showMessage(f"Running {meta['alias']} on {len(target_files)} image(s)...")

        self.active_worker = ToolExecutionWorker(
            engine=self.engine,
            tool_name=tool_key,
            source_files=target_files,
            output_dir=out_dir,
            cli_args=cli_args,
            parent=self,
        )
        self.active_worker.log_message.connect(self.log_output.appendPlainText)
        self.active_worker.job_finished.connect(self._on_job_finished)
        self.active_worker.start()

    def _on_job_finished(self, success, cancelled, summary, created_files):
        """Handles completion or cancellation of the background worker thread."""
        self.active_worker = None
        self.last_run_created_files = list(created_files)
        self.btn_run_action.setEnabled(True)
        self._set_ui_busy_state(False)

        if cancelled:
            self.log_output.appendPlainText("\n[STOPPED] Operation was cancelled by user.")
            self.statusBar().showMessage("Job cancelled.")
            if created_files:
                reply = QMessageBox.question(
                    self,
                    "Clean Up Partial Output?",
                    f"The job was cancelled, but {len(created_files)} output file(s) were already created.\n\n"
                    "Do you want to delete them now?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self._delete_last_run_files()
            return

        if success:
            self.log_output.appendPlainText(f"\n[DONE] Created {len(created_files)} output file(s).")
            self.statusBar().showMessage(f"Completed! {len(created_files)} file(s) saved to output folder.")
            image_outputs = [p for p in created_files if p.lower().endswith(SUPPORTED_IMAGE_EXTS)]
            if image_outputs:
                self.preview_widget.show_image(image_outputs[0])
        else:
            self.log_output.appendPlainText(f"\n[ERROR] {summary}")
            self.statusBar().showMessage("Tool execution finished with errors.")

    def _delete_last_run_files(self):
        """Deletes all files generated during the most recent run (Undo Last Run)."""
        if not self.last_run_created_files:
            return
        deleted = 0
        for path in self.last_run_created_files:
            if os.path.exists(path):
                try:
                    os.remove(path)
                    deleted += 1
                except Exception:
                    pass
        self.last_run_created_files.clear()
        self.btn_undo_run.setEnabled(False)
        self.preview_widget.clear_preview()
        self.log_output.appendPlainText(f"[Undo] Removed {deleted} file(s) from last run.")
        self.statusBar().showMessage(f"Undo complete: deleted {deleted} generated file(s).")

    def _on_undo_last_run_clicked(self):
        if not self.last_run_created_files:
            return
        reply = QMessageBox.question(
            self,
            "Undo Last Run",
            f"Delete {len(self.last_run_created_files)} file(s) generated during the last run?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._delete_last_run_files()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(10)

        # --- TOP HEADER BAR ---
        header_bar = QFrame()
        header_bar.setObjectName("Panel")
        header_layout = QHBoxLayout(header_bar)
        header_layout.setContentsMargins(14, 10, 14, 10)

        title_label = QLabel("USIM Studio")
        title_label.setObjectName("AppTitle")
        subtitle_label = QLabel("Useful Scripts for Image Manipulation")
        subtitle_label.setObjectName("MutedText")
        subtitle_label.setStyleSheet("margin-left: 8px;")

        self.project_badge = QLabel("Project: None (Scratch Queue)")
        self.project_badge.setObjectName("MutedText")
        self.project_badge.setStyleSheet("padding: 5px 12px;")

        self.btn_new_project = QPushButton("+ New Project")
        self.btn_new_project.clicked.connect(self._on_new_project)
        self.btn_open_project = QPushButton("Open Project")
        self.btn_open_project.clicked.connect(self._on_open_project)
        self.btn_setup = QPushButton("⚙ Setup")
        self.btn_setup.clicked.connect(self._open_setup_dialog)

        header_layout.addWidget(title_label)
        header_layout.addWidget(subtitle_label)
        header_layout.addStretch()
        header_layout.addWidget(self.project_badge)
        header_layout.addWidget(self.btn_new_project)
        header_layout.addWidget(self.btn_open_project)
        header_layout.addWidget(self.btn_setup)
        root_layout.addWidget(header_bar)

        # --- MAIN 3-COLUMN SPLITTER ---
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left Panel
        left_panel = QFrame()
        left_panel.setObjectName("Panel")
        left_layout = QVBoxLayout(left_panel)
        left_title = QLabel("Virtual Image Queue")
        left_title.setObjectName("SectionTitle")
        self.queue_count_label = QLabel("Queued: 0  |  Target: All images")
        self.queue_count_label.setObjectName("MutedText")

        self.file_list = FileQueueListWidget()
        self.file_list.files_dropped.connect(self._handle_paths_added)
        self.file_list.currentItemChanged.connect(self._on_file_selected)
        self.file_list.itemSelectionChanged.connect(self._update_queue_status_label)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.file_list).activated.connect(self._on_remove_selected_files)

        self.btn_add_files = QPushButton("+ Add")
        self.btn_add_files.clicked.connect(self._on_add_files_clicked)
        self.btn_remove_selected = QPushButton("Remove")
        self.btn_remove_selected.clicked.connect(self._on_remove_selected_files)
        self.btn_clear_files = QPushButton("Clear")
        self.btn_clear_files.clicked.connect(self._on_clear_files)
        self.btn_deselect = QPushButton("Deselect")
        self.btn_deselect.clicked.connect(self.file_list.clearSelection)

        file_btn_row = QHBoxLayout()
        file_btn_row.addWidget(self.btn_add_files)
        file_btn_row.addWidget(self.btn_remove_selected)
        file_btn_row.addWidget(self.btn_clear_files)
        file_btn_row.addWidget(self.btn_deselect)

        left_layout.addWidget(left_title)
        left_layout.addWidget(self.queue_count_label)
        left_layout.addWidget(self.file_list)
        left_layout.addLayout(file_btn_row)

        # Center Panel (Preview + Live Output Log)
        center_panel = QFrame()
        center_panel.setObjectName("Panel")
        center_layout = QVBoxLayout(center_panel)
        center_title = QLabel("Image Preview & Execution Log")
        center_title.setObjectName("SectionTitle")

        self.preview_widget = ImagePreviewWidget()
        self.tool_desc_label = QLabel("Select a tool on the right to view its details.")
        self.tool_desc_label.setObjectName("MutedText")
        self.tool_desc_label.setWordWrap(True)

        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumHeight(170)
        self.log_output.setPlaceholderText("Live execution log will appear here when you run a tool...")

        center_layout.addWidget(center_title)
        center_layout.addWidget(self.preview_widget, stretch=1)
        center_layout.addWidget(self.tool_desc_label)
        center_layout.addWidget(self.log_output)

        # Right Panel
        right_panel = QFrame()
        right_panel.setObjectName("Panel")
        right_layout = QVBoxLayout(right_panel)
        right_title = QLabel("Tools & Pipelines")
        right_title.setObjectName("SectionTitle")

        self.category_combo = QComboBox()
        self.category_combo.addItems(self.engine.get_categories())
        self.category_combo.currentTextChanged.connect(self._populate_tool_list)

        self.tool_list = QListWidget()
        self.tool_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tool_list.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tool_list.currentItemChanged.connect(self._on_tool_selected)
        self._populate_tool_list("All Tools")

        self.btn_run_action = QPushButton("▶ Configure & Run Tool")
        self.btn_run_action.setObjectName("PrimaryButton")
        self.btn_run_action.clicked.connect(self._on_run_or_cancel_clicked)

        self.btn_undo_run = QPushButton("↩ Undo Last Run (Delete Outputs)")
        self.btn_undo_run.setEnabled(False)
        self.btn_undo_run.clicked.connect(self._on_undo_last_run_clicked)

        right_layout.addWidget(right_title)
        right_layout.addWidget(self.category_combo)
        right_layout.addWidget(self.tool_list)
        right_layout.addWidget(self.btn_run_action)
        right_layout.addWidget(self.btn_undo_run)

        splitter.addWidget(left_panel)
        splitter.addWidget(center_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([310, 630, 340])
        root_layout.addWidget(splitter, stretch=1)

        status_bar = QStatusBar()
        status_bar.showMessage(f"USIM Studio ready — {len(self.engine.get_tool_names())} tools loaded.")
        self.setStatusBar(status_bar)
