"""
USIM Studio - Dynamic Tool Options Dialog (PyQt6)
=================================================
Automatically builds a tailored parameter form from any tool's Click CLI 
metadata and compiles the exact CLI argument list for background execution.
"""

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

class ToolOptionsDialog(QDialog):
    """Dynamic parameter configuration dialog generated from Click command metadata."""

    def __init__(self, tool_meta, queued_file_count, parent=None):
        super().__init__(parent)
        self.meta = tool_meta
        self.queued_file_count = queued_file_count
        self.field_widgets = []  # List of (param_dict, widget_or_tuple)
        self.has_force_flag = False

        self.setWindowTitle(f"Configure Tool — {self.meta['alias']}")
        self.resize(560, 520)
        self._init_ui()
        self._update_command_preview()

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

            # Auto-fill target_input with 'all' when running on the virtual image queue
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
        btn_run = QPushButton("▶ Run Tool Now")
        btn_run.setObjectName("PrimaryButton")
        btn_run.clicked.connect(self.accept)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_run)
        root_layout.addLayout(btn_row)
    def _create_widget_for_param(self, param):
        """Creates an appropriate PyQt6 input widget based on Click parameter type."""
        if param["is_flag"]:
            cb = QCheckBox(param["help"] or "Enable")
            cb.setChecked(bool(param["default"]))
            cb.stateChanged.connect(self._update_command_preview)
            return cb

        if param["val_kind"] == "choice":
            combo = QComboBox()
            if not param["required"] and param["param_type"] == "option":
                combo.addItem("(None / Default)", None)
            for ch in param["choices"]:
                combo.addItem(str(ch), str(ch))
            if param["default"] is not None:
                combo.setCurrentText(str(param["default"]))
            combo.currentIndexChanged.connect(self._update_command_preview)
            return combo

        if param["val_kind"] == "int" and param["nargs"] == 1:
            spin = QSpinBox()
            spin.setRange(
                param["min"] if param["min"] is not None else -99999,
                param["max"] if param["max"] is not None else 99999,
            )
            spin.setValue(int(param["default"]) if param["default"] is not None else 0)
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
            dspin.setValue(float(param["default"]) if param["default"] is not None else 1.0)
            dspin.valueChanged.connect(self._update_command_preview)
            return dspin

        # Default: text input (supports multi-value nargs > 1 separated by spaces)
        line = QLineEdit()
        if param["default"] is not None:
            if isinstance(param["default"], (list, tuple)):
                line.setText(" ".join(str(x) for x in param["default"]))
            else:
                line.setText(str(param["default"]))
        elif param["help"]:
            line.setPlaceholderText(param["help"][:65])
        line.textChanged.connect(self._update_command_preview)
        return line

    def _wrap_with_browse_if_needed(self, param, widget):
        """Adds a Browse button next to file-path options like --logo."""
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
                    elif str(val) != str(param["default"]):
                        args.extend([opt_flag, str(val)])
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                val = widget.value()
                if p_type == "argument":
                    args.append(str(val))
                elif param["default"] is None or val != param["default"]:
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
                    elif str(param["default"] or "") != txt:
                        args.extend([opt_flag, txt])

        if self.has_force_flag and "--force" not in args and "-f" not in args:
            args.append("--force")

        return tuple(args)

    def _update_command_preview(self):
        args_str = " ".join(self.build_cli_args())
        self.preview_label.setText(f"Command: python {self.meta['filename']} {args_str}")
