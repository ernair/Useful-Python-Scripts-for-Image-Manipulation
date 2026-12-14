"""
USIM Studio - Dynamic Tool Options Dialog (PyQt6)
=================================================
Automatically builds a tailored parameter form from any tool's Click CLI 
metadata, persists user preferences across sessions in 'config/tool_presets.json', 
and compiles the exact CLI argument list for background execution.
"""

import os
import json
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QScrollArea,
    QWidget,
    QFrame,
    QFileDialog,
)
from PyQt6.QtCore import Qt
from scripts.paths import CONFIG_DIR, TOOL_PRESETS_JSON_PATH

INFO_ONLY_FLAGS = ("list_colors", "inspect", "list_mode", "dry_run")
HIDDEN_INTERNAL_PARAMS = ("force", "extra_steps")

class ToolOptionsDialog(QDialog):
    """Dynamic parameter configuration dialog with cross-session preset memory."""

    def __init__(self, tool_meta, queued_file_count, confirm_button_text="▶ Run Tool Now", parent=None):
        super().__init__(parent)
        self.meta = tool_meta
        self.tool_key = tool_meta["name"]
        self.queued_file_count = queued_file_count
        self.confirm_button_text = confirm_button_text
        self.field_widgets = []  # List of (param_dict, widget_or_str)
        self.has_force_flag = False
        self.saved_values = self._load_saved_tool_preset()

        self.setWindowTitle(f"Configure Tool — {self.meta['alias']}")
        self.resize(570, 560)
        self._init_ui()
        self._update_command_preview()

    def _load_saved_tool_preset(self):
        """Loads previously saved parameter values for this tool from tool_presets.json."""
        if not os.path.exists(TOOL_PRESETS_JSON_PATH):
            return {}
        try:
            with open(TOOL_PRESETS_JSON_PATH, "r", encoding="utf-8") as f:
                all_presets = json.load(f)
            if isinstance(all_presets, dict):
                return all_presets.get(self.tool_key, {})
        except Exception:
            pass
        return {}
        
    def _is_remember_enabled(self):
        """Returns whether 'Remember settings' was previously enabled for this tool (default False)."""
        return bool(self.saved_values.get("_remember_enabled", False))


    def _save_current_tool_preset(self):
        """Persists current widget values to config/tool_presets.json."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        all_presets = {}
        if os.path.exists(TOOL_PRESETS_JSON_PATH):
            try:
                with open(TOOL_PRESETS_JSON_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    all_presets = data
            except Exception:
                pass

        tool_state = {"_remember_enabled": self.chk_remember.isChecked()}
        for param, widget in self.field_widgets:
            p_name = param["name"]
            if widget == "all" or p_name in INFO_ONLY_FLAGS:
                continue
            if isinstance(widget, QCheckBox):
                tool_state[p_name] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                tool_state[p_name] = widget.currentData()
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                tool_state[p_name] = widget.value()
            elif isinstance(widget, QLineEdit):
                tool_state[p_name] = widget.text().strip()

        all_presets[self.tool_key] = tool_state
        with open(TOOL_PRESETS_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(all_presets, f, indent=4)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setSpacing(10)

        # Header summary
        header_box = QFrame()
        header_box.setObjectName("Panel")
        header_layout = QVBoxLayout(header_box)
        title_lbl = QLabel(f"{self.meta['alias']} ({self.meta['filename']})")
        title_lbl.setObjectName("SectionTitle")
        desc_lbl = QLabel(self.meta["help"])
        desc_lbl.setObjectName("MutedText")
        desc_lbl.setWordWrap(True)
        header_layout.addWidget(title_lbl)
        header_layout.addWidget(desc_lbl)
        root_layout.addWidget(header_box)

        # Scrollable parameter form
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_container = QWidget()
        form_layout = QFormLayout(form_container)
        form_layout.setSpacing(10)

        for param in self.meta.get("params", ()):
            p_name = param["name"]
            if p_name == "force":
                self.has_force_flag = True
                continue
            if p_name in HIDDEN_INTERNAL_PARAMS:
                continue

            if p_name == "target_input" and self.queued_file_count > 0:
                info_lbl = QLabel(f"all  ({self.queued_file_count} queued image(s) in workspace)")
                info_lbl.setObjectName("MutedText")
                form_layout.addRow("Target Input:", info_lbl)
                self.field_widgets.append((param, "all"))
                continue

            label_text = p_name.replace("_", " ").title()
            if param["param_type"] == "argument" and param["required"]:
                label_text += " *"

            widget = self._create_widget_for_param(param)
            if isinstance(widget, QWidget) and param["help"]:
                widget.setToolTip(param["help"])

            row_widget = self._wrap_with_browse_if_needed(param, widget)
            form_layout.addRow(f"{label_text}:", row_widget)
            self.field_widgets.append((param, widget))

        scroll.setWidget(form_container)
        root_layout.addWidget(scroll, stretch=1)

        # Memory & Reset bar
        mem_row = QHBoxLayout()
        self.chk_remember = QCheckBox("Remember settings for future sessions")
        self.chk_remember.setChecked(self._is_remember_enabled())
        btn_reset = QPushButton("Reset Defaults")
        btn_reset.clicked.connect(self._on_reset_defaults)
        mem_row.addWidget(self.chk_remember)
        mem_row.addStretch()
        mem_row.addWidget(btn_reset)
        root_layout.addLayout(mem_row)

        # Live CLI preview
        self.preview_label = QLabel()
        self.preview_label.setObjectName("MutedText")
        self.preview_label.setWordWrap(True)
        self.preview_label.setStyleSheet("padding: 6px;")
        root_layout.addWidget(self.preview_label)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_run = QPushButton(self.confirm_button_text)
        btn_run.setObjectName("PrimaryButton")
        btn_run.clicked.connect(self._on_accept_clicked)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_run)
        root_layout.addLayout(btn_row)
    def _clean_default(self, raw_val):
        """Sanitizes Click Sentinel.UNSET objects into clean None values."""
        if raw_val is None or "Sentinel" in type(raw_val).__name__:
            return None
        return raw_val

    def _on_accept_clicked(self):
        if self.chk_remember.isChecked():
            self._save_current_tool_preset()
        elif self._is_remember_enabled():
            self._save_current_tool_preset()
        self.accept()


    def _on_reset_defaults(self):
        """Resets all widgets back to their original Click default values."""
        for param, widget in self.field_widgets:
            if widget == "all":
                continue
            default_val = self._clean_default(param["default"])
            if isinstance(widget, QCheckBox):
                widget.setChecked(False if param["name"] in INFO_ONLY_FLAGS else bool(default_val))
            elif isinstance(widget, QComboBox):
                idx = widget.findData(str(default_val)) if default_val is not None else 0
                widget.setCurrentIndex(max(0, idx))
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                widget.setValue(default_val if default_val is not None else (0 if isinstance(widget, QSpinBox) else 1.0))
            elif isinstance(widget, QLineEdit):
                if isinstance(default_val, (list, tuple)):
                    widget.setText(" ".join(str(x) for x in default_val))
                else:
                    widget.setText(str(default_val) if default_val is not None else "")
        self._update_command_preview()

    def _create_widget_for_param(self, param):
        """Creates an appropriate PyQt6 input widget pre-populated with saved preset or default."""
        p_name = param["name"]
        clean_def = self._clean_default(param["default"])
        has_saved = p_name in self.saved_values and p_name not in INFO_ONLY_FLAGS
        init_val = self.saved_values[p_name] if has_saved else clean_def

        if param["is_flag"]:
            cb = QCheckBox(param["help"] or "Enable")
            cb.setChecked(False if p_name in INFO_ONLY_FLAGS else bool(init_val))
            cb.stateChanged.connect(self._update_command_preview)
            return cb

        if param["val_kind"] == "choice":
            combo = QComboBox()
            if not param["required"] and param["param_type"] == "option":
                combo.addItem("(None / Default)", None)
            for ch in param["choices"]:
                combo.addItem(str(ch), str(ch))
            if init_val is not None:
                idx = combo.findData(str(init_val))
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            combo.currentIndexChanged.connect(self._update_command_preview)
            return combo

        if param["val_kind"] == "int" and param["nargs"] == 1:
            spin = QSpinBox()
            spin.setRange(
                param["min"] if param["min"] is not None else -99999,
                param["max"] if param["max"] is not None else 99999,
            )
            spin.setValue(int(init_val) if init_val is not None else 0)
            spin.valueChanged.connect(self._update_command_preview)
            return spin

        if param["val_kind"] == "float" and param["nargs"] == 1:
            dspin = QDoubleSpinBox()
            dspin.setDecimals(2)
            dspin.setSingleStep(0.1)
            dspin.setRange(
                float(param["min"]) if param["min"] is not None else -99999.0,
                float(param["max"]) if param["max"] is not None else 99999.0,
            )
            dspin.setValue(float(init_val) if init_val is not None else 1.0)
            dspin.valueChanged.connect(self._update_command_preview)
            return dspin

        line = QLineEdit()
        if init_val is not None:
            if isinstance(init_val, (list, tuple)):
                line.setText(" ".join(str(x) for x in init_val))
            else:
                line.setText(str(init_val))
        elif param["help"]:
            line.setPlaceholderText(param["help"][:65])
        line.textChanged.connect(self._update_command_preview)
        return line

    def _wrap_with_browse_if_needed(self, param, widget):
        if param["name"] in ("logo",) and isinstance(widget, QLineEdit):
            container = QWidget()
            h = QHBoxLayout(container)
            h.setContentsMargins(0, 0, 0, 0)
            btn = QPushButton("Browse...")
            btn.clicked.connect(lambda: self._browse_file(widget))
            h.addWidget(widget, stretch=1)
            h.addWidget(btn)
            return container
        return widget

    def _browse_file(self, line_edit):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select File", "", "Images (*.png *.jpg *.jpeg *.webp);;All Files (*.*)"
        )
        if path:
            line_edit.setText(path)

    def build_cli_args(self):
        """Compiles all widget values into a clean tuple of CLI arguments."""
        args = []
        for param, widget in self.field_widgets:
            p_type = param["param_type"]
            opt_flag = param["opts"][0] if param["opts"] else f"--{param['name']}"
            clean_def = self._clean_default(param["default"])

            if widget == "all":
                args.append("all")
                continue

            if isinstance(widget, QCheckBox):
                if widget.isChecked():
                    args.append(opt_flag)
            elif isinstance(widget, QComboBox):
                val = widget.currentData()
                if val is not None:
                    if p_type == "argument":
                        args.append(str(val))
                    elif str(val) != str(clean_def):
                        args.extend([opt_flag, str(val)])
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                val = widget.value()
                if p_type == "argument":
                    args.append(str(val))
                elif clean_def is None or val != clean_def:
                    args.extend([opt_flag, str(val)])
            elif isinstance(widget, QLineEdit):
                txt = widget.text().strip()
                if not txt:
                    continue
                if param["nargs"] > 1:
                    parts = txt.split()
                    if p_type == "option":
                        args.append(opt_flag)
                    args.extend(parts)
                else:
                    if p_type == "argument":
                        args.append(txt)
                    elif str(clean_def or "") != txt:
                        args.extend([opt_flag, txt])

        if self.has_force_flag and "--force" not in args and "-f" not in args:
            args.append("--force")

        return tuple(args)

    def _update_command_preview(self):
        args_str = " ".join(self.build_cli_args())
        self.preview_label.setText(f"Command: python {self.meta['filename']} {args_str}")
