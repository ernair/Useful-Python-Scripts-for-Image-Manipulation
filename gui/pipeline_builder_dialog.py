"""
USIM Studio - Visual Workflow Pipeline Builder (PyQt6)
======================================================
Allows users to visually assemble, reorder, edit, and delete multi-step 
image processing workflows saved in 'config/pipelines.json' without manually 
writing CLI flags or JSON syntax.
"""

import os
import re
import json
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QFrame,
    QMessageBox,
)
from PyQt6.QtCore import Qt

from scripts.paths import CONFIG_DIR, PIPELINES_JSON_PATH
from gui.tool_options_dialog import ToolOptionsDialog

EXCLUDED_PIPELINE_TOOLS = ("batch_pipeline", "batch_database_recovery")

class PipelineBuilderDialog(QDialog):
    """Modal dialog for creating and editing multi-step pipelines in pipelines.json."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.pipelines_data = self._load_pipelines()

        self.setWindowTitle("USIM Studio — Visual Pipeline Builder")
        self.resize(780, 560)
        self._init_ui()
        self._refresh_existing_combo()

    def _load_pipelines(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(PIPELINES_JSON_PATH):
            return {}
        try:
            with open(PIPELINES_JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_pipelines(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(PIPELINES_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(self.pipelines_data, f, indent=4)

    def _sanitize_pipeline_name(self, raw_name):
        cleaned = raw_name.strip().lower()
        cleaned = re.sub(r"[\s\-]+", "_", cleaned)
        cleaned = re.sub(r"[^a-z0-9_äöå]", "", cleaned)
        return re.sub(r"_+", "_", cleaned).strip("_")

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)

        # --- TOP BAR: LOAD OR DELETE EXISTING PIPELINE ---
        top_frame = QFrame()
        top_frame.setObjectName("Panel")
        top_layout = QHBoxLayout(top_frame)

        top_layout.addWidget(QLabel("Load Existing:"))
        self.existing_combo = QComboBox()
        self.existing_combo.currentTextChanged.connect(self._on_existing_selected)
        top_layout.addWidget(self.existing_combo, stretch=1)

        self.btn_delete_pipeline = QPushButton("Delete Workflow")
        self.btn_delete_pipeline.clicked.connect(self._on_delete_pipeline)
        top_layout.addWidget(self.btn_delete_pipeline)
        root.addWidget(top_frame)

        # --- MIDDLE AREA: AVAILABLE TOOLS (LEFT) + PIPELINE STEPS (RIGHT) ---
        mid_row = QHBoxLayout()

        # Left: Available Tools
        left_box = QFrame()
        left_box.setObjectName("Panel")
        left_layout = QVBoxLayout(left_box)
        left_lbl = QLabel("1. Choose Tool to Add")
        left_lbl.setObjectName("SectionTitle")

        self.avail_tools_list = QListWidget()
        for tool_key, alias in self.engine.get_tools_by_category("All Tools"):
            if tool_key in EXCLUDED_PIPELINE_TOOLS:
                continue
            item = QListWidgetItem(alias)
            item.setData(Qt.ItemDataRole.UserRole, tool_key)
            self.avail_tools_list.addItem(item)

        self.btn_add_step = QPushButton("+ Configure & Add Step ➔")
        self.btn_add_step.setObjectName("PrimaryButton")
        self.btn_add_step.clicked.connect(self._on_add_step_clicked)

        left_layout.addWidget(left_lbl)
        left_layout.addWidget(self.avail_tools_list)
        left_layout.addWidget(self.btn_add_step)

        # Right: Ordered Pipeline Steps
        right_box = QFrame()
        right_box.setObjectName("Panel")
        right_layout = QVBoxLayout(right_box)
        right_lbl = QLabel("2. Pipeline Execution Steps")
        right_lbl.setObjectName("SectionTitle")

        self.steps_list = QListWidget()

        step_controls = QHBoxLayout()
        btn_up = QPushButton("▲ Move Up")
        btn_up.clicked.connect(lambda: self._move_step(-1))
        btn_down = QPushButton("▼ Move Down")
        btn_down.clicked.connect(lambda: self._move_step(1))
        btn_remove = QPushButton("Remove Step")
        btn_remove.clicked.connect(self._remove_step)
        step_controls.addWidget(btn_up)
        step_controls.addWidget(btn_down)
        step_controls.addWidget(btn_remove)

        right_layout.addWidget(right_lbl)
        right_layout.addWidget(self.steps_list)
        right_layout.addLayout(step_controls)

        mid_row.addWidget(left_box, stretch=1)
        mid_row.addWidget(right_box, stretch=1)
        root.addLayout(mid_row, stretch=1)

        # --- BOTTOM BAR: METADATA & SAVE ---
        save_frame = QFrame()
        save_frame.setObjectName("Panel")
        save_layout = QVBoxLayout(save_frame)

        meta_row = QHBoxLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Pipeline name (e.g., web_neon_icon)")
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Short description of what this workflow does...")
        meta_row.addWidget(QLabel("Name:"))
        meta_row.addWidget(self.name_input, stretch=1)
        meta_row.addWidget(QLabel("Description:"))
        meta_row.addWidget(self.desc_input, stretch=2)
        save_layout.addLayout(meta_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btn_save = QPushButton("💾 Save Pipeline")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._on_save_pipeline)
        btn_row.addWidget(btn_close)
        btn_row.addWidget(btn_save)
        save_layout.addLayout(btn_row)

        root.addWidget(save_frame)
    def _refresh_existing_combo(self, select_name=None):
        self.existing_combo.blockSignals(True)
        self.existing_combo.clear()
        self.existing_combo.addItem("+ New Custom Workflow", None)
        for name in sorted(self.pipelines_data.keys()):
            self.existing_combo.addItem(name, name)
        if select_name:
            idx = self.existing_combo.findData(select_name)
            if idx >= 0:
                self.existing_combo.setCurrentIndex(idx)
        self.existing_combo.blockSignals(False)
        self._on_existing_selected(self.existing_combo.currentText())

    def _on_existing_selected(self, _text):
        key = self.existing_combo.currentData()
        self.steps_list.clear()
        if not key or key not in self.pipelines_data:
            self.name_input.clear()
            self.desc_input.clear()
            self.btn_delete_pipeline.setEnabled(False)
            return

        info = self.pipelines_data[key]
        self.name_input.setText(key)
        self.desc_input.setText(info.get("description", ""))
        for step_cmd in info.get("steps", ()):
            self._append_step_item(step_cmd)
        self.btn_delete_pipeline.setEnabled(True)

    def _append_step_item(self, step_cmd):
        step_num = self.steps_list.count() + 1
        item = QListWidgetItem(f"{step_num}.  {step_cmd}")
        item.setData(Qt.ItemDataRole.UserRole, step_cmd)
        self.steps_list.addItem(item)

    def _renumber_steps(self):
        for idx in range(self.steps_list.count()):
            item = self.steps_list.item(idx)
            raw_cmd = item.data(Qt.ItemDataRole.UserRole)
            item.setText(f"{idx + 1}.  {raw_cmd}")

    def _on_add_step_clicked(self):
        current = self.avail_tools_list.currentItem()
        if not current:
            QMessageBox.information(self, "Select Tool", "Choose a tool from the left list first.")
            return

        tool_key = current.data(Qt.ItemDataRole.UserRole)
        meta = self.engine.get_tool_metadata(tool_key)
        if not meta:
            return

        # Pass queued_file_count=1 so 'target_input' becomes '{file}' placeholder
        dialog = ToolOptionsDialog(meta, queued_file_count=1, confirm_button_text="✔ Add Step to Pipeline", parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        raw_args = dialog.build_cli_args()
        formatted_args = []
        for arg in raw_args:
            if arg == "all":
                formatted_args.append("{file}")
            elif arg in ("--force", "-f"):
                continue
            elif " " in arg:
                formatted_args.append(f'"{arg}"')
            else:
                formatted_args.append(arg)

        step_cmd = f"{meta['filename']} {' '.join(formatted_args)}".strip()
        self._append_step_item(step_cmd)

    def _move_step(self, direction):
        row = self.steps_list.currentRow()
        if row < 0:
            return
        target_row = row + direction
        if target_row < 0 or target_row >= self.steps_list.count():
            return
        item = self.steps_list.takeItem(row)
        self.steps_list.insertItem(target_row, item)
        self.steps_list.setCurrentRow(target_row)
        self._renumber_steps()

    def _remove_step(self):
        row = self.steps_list.currentRow()
        if row >= 0:
            self.steps_list.takeItem(row)
            self._renumber_steps()

    def _on_save_pipeline(self):
        slug = self._sanitize_pipeline_name(self.name_input.text())
        if not slug:
            QMessageBox.warning(self, "Invalid Name", "Please enter a valid pipeline name.")
            return
        if self.steps_list.count() == 0:
            QMessageBox.warning(self, "Empty Pipeline", "Add at least one step before saving.")
            return

        steps = [
            self.steps_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.steps_list.count())
        ]
        desc = self.desc_input.text().strip() or "Custom user workflow"

        self.pipelines_data[slug] = {
            "description": desc,
            "steps": steps,
        }
        self._write_pipelines()
        self._refresh_existing_combo(select_name=slug)
        QMessageBox.information(
            self,
            "Pipeline Saved",
            f"Saved workflow '{slug}' ({len(steps)} step(s)) to config/pipelines.json!\n\n"
            "You can run it anytime using 'Workflow Pipeline Runner' in the main window.",
        )

    def _on_delete_pipeline(self):
        key = self.existing_combo.currentData()
        if not key or key not in self.pipelines_data:
            return
        reply = QMessageBox.question(
            self,
            "Delete Workflow",
            f"Are you sure you want to delete workflow '{key}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            del self.pipelines_data[key]
            self._write_pipelines()
            self._refresh_existing_combo()
