"""
USIM Studio - Main Application Window (PyQt6)
=============================================
Primary desktop interface for Useful Scripts for Image Manipulation.
"""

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
    QComboBox,
    QFrame,
    QSplitter,
    QStatusBar,
)
from PyQt6.QtCore import Qt
from gui.theme_manager import ThemeManager
from gui.setup_dialog import SetupDialog
from gui.batch_engine import DynamicBatchEngine
from PyQt6.QtWidgets import QAbstractItemView


class USIMMainWindow(QMainWindow):
    """Main desktop window for USIM Studio."""

    def __init__(self):
        super().__init__()
        self.theme_manager = ThemeManager()
        self.engine = DynamicBatchEngine()

        self.setWindowTitle("USIM Studio — Image Manipulation Suite")
        self.resize(1280, 800)
        self.setMinimumSize(960, 620)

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

    def _populate_tool_list(self, category="All Tools"):
        """Refreshes the right-hand tool list with human-readable aliases for the chosen category."""
        self.tool_list.clear()
        for tool_key, alias_name in self.engine.get_tools_by_category(category):
            item = QListWidgetItem(alias_name)
            item.setData(Qt.ItemDataRole.UserRole, tool_key)
            self.tool_list.addItem(item)

    def _on_tool_selected(self, current_item, previous_item):
        """Displays the selected tool's alias, category, script filename, and docs."""
        if not current_item:
            return
        tool_key = current_item.data(Qt.ItemDataRole.UserRole)
        meta = self.engine.get_tool_metadata(tool_key)
        if meta:
            self.preview_placeholder.setText(
                f"{meta['alias']}\n"
                f"Category: {meta['category']}  |  Script: {meta['filename']}\n\n"
                f"{meta['help']}"
            )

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

        self.project_badge = QLabel("Project: None")
        self.project_badge.setObjectName("MutedText")
        self.project_badge.setStyleSheet("padding: 5px 12px;")

        self.btn_new_project = QPushButton("+ New Project")
        self.btn_open_project = QPushButton("Open Project")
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

        # Left Panel: Virtual File Queue
        left_panel = QFrame()
        left_panel.setObjectName("Panel")
        left_layout = QVBoxLayout(left_panel)

        left_title = QLabel("Virtual Image Queue")
        left_title.setObjectName("SectionTitle")

        self.file_list = QListWidget()
        self.file_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.btn_add_files = QPushButton("+ Add Images")
        self.btn_clear_files = QPushButton("Clear List")

        file_btn_row = QHBoxLayout()
        file_btn_row.addWidget(self.btn_add_files)
        file_btn_row.addWidget(self.btn_clear_files)

        left_layout.addWidget(left_title)
        left_layout.addWidget(self.file_list)
        left_layout.addLayout(file_btn_row)

        # Center Panel: Preview Area
        center_panel = QFrame()
        center_panel.setObjectName("Panel")
        center_layout = QVBoxLayout(center_panel)

        center_title = QLabel("Preview & Output Log")
        center_title.setObjectName("SectionTitle")

        self.preview_placeholder = QLabel(
            "Select or drop images into the queue on the left\nto preview and process them."
        )
        self.preview_placeholder.setObjectName("MutedText")
        self.preview_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)

        center_layout.addWidget(center_title)
        center_layout.addWidget(self.preview_placeholder, stretch=1)

        # Right Panel: Tools & Workflows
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
        self.tool_list.currentItemChanged.connect(self._on_tool_selected)
        self._populate_tool_list("All Tools")

        self.btn_run_action = QPushButton("Run Selected Tool")
        self.btn_run_action.setObjectName("PrimaryButton")

        right_layout.addWidget(right_title)
        right_layout.addWidget(self.category_combo)
        right_layout.addWidget(self.tool_list)
        right_layout.addWidget(self.btn_run_action)

        splitter.addWidget(left_panel)
        splitter.addWidget(center_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([300, 640, 340])

        root_layout.addWidget(splitter, stretch=1)

        # --- STATUS BAR ---
        status_bar = QStatusBar()
        status_bar.showMessage(f"USIM Studio ready — {len(self.engine.get_tool_names())} tools loaded.")
        self.setStatusBar(status_bar)
