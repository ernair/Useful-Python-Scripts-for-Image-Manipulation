"""
USIM Studio - Appearance & Font Setup Dialog (PyQt6)
====================================================
Allows switching between Dark, Ultraviolet Neon, Light, and custom user 
color profiles, as well as adjusting the global UI font size live.
"""

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QComboBox,
    QSpinBox,
    QPushButton,
    QLineEdit,
    QColorDialog,
    QFrame,
    QMessageBox,
)
from PyQt6.QtGui import QColor


COLOR_FIELDS = (
    ("bg_main", "Window Background"),
    ("bg_panel", "Panel Background"),
    ("bg_input", "Input / List Background"),
    ("border", "Border Color"),
    ("accent", "Accent Color (Buttons & Titles)"),
    ("text_main", "Primary Text Color"),
    ("text_muted", "Secondary / Muted Text"),
)


class SetupDialog(QDialog):
    """Modal setup window for theme, custom color profiles, and font sizing."""

    def __init__(self, theme_manager, apply_callback, parent=None):
        super().__init__(parent)
        self.tm = theme_manager
        self.apply_callback = apply_callback
        self.working_colors = dict(self.tm.get_theme_colors())
        self.color_buttons = {}

        self.setWindowTitle("USIM Studio — Setup & Appearance")
        self.resize(480, 520)
        self._init_ui()
        self._refresh_color_buttons()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # --- SECTION 1: ACTIVE THEME & FONT SIZE ---
        top_frame = QFrame()
        top_frame.setObjectName("Panel")
        top_form = QFormLayout(top_frame)
        top_form.setContentsMargins(14, 14, 14, 14)

        sec1_title = QLabel("General Appearance")
        sec1_title.setObjectName("SectionTitle")
        top_form.addRow(sec1_title)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(self.tm.get_all_theme_names())
        self.theme_combo.setCurrentText(self.tm.active_theme_name)
        self.theme_combo.currentTextChanged.connect(self._on_theme_changed)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(10, 20)
        self.font_spin.setSuffix(" pt")
        self.font_spin.setValue(self.tm.font_size)
        self.font_spin.valueChanged.connect(self._on_font_changed)

        top_form.addRow("Active Theme:", self.theme_combo)
        top_form.addRow("UI Font Size:", self.font_spin)

        self.btn_delete_theme = QPushButton("Delete Selected Custom Theme")
        self.btn_delete_theme.clicked.connect(self._on_delete_theme)
        top_form.addRow("", self.btn_delete_theme)

        layout.addWidget(top_frame)

        # --- SECTION 2: CUSTOM COLOR PROFILE CREATOR ---
        custom_frame = QFrame()
        custom_frame.setObjectName("Panel")
        custom_layout = QVBoxLayout(custom_frame)
        custom_layout.setContentsMargins(14, 14, 14, 14)

        sec2_title = QLabel("Create Custom Color Profile")
        sec2_title.setObjectName("SectionTitle")
        custom_layout.addWidget(sec2_title)

        palette_form = QFormLayout()
        for key, label_text in COLOR_FIELDS:
            btn = QPushButton()
            btn.setFixedWidth(130)
            btn.clicked.connect(lambda checked, k=key: self._pick_color(k))
            self.color_buttons[key] = btn
            palette_form.addRow(f"{label_text}:", btn)

        custom_layout.addLayout(palette_form)

        save_row = QHBoxLayout()
        self.custom_name_input = QLineEdit()
        self.custom_name_input.setPlaceholderText("New profile name (e.g., Royal Violet)")
        self.btn_save_custom = QPushButton("Save Profile")
        self.btn_save_custom.setObjectName("PrimaryButton")
        self.btn_save_custom.clicked.connect(self._on_save_custom_profile)

        save_row.addWidget(self.custom_name_input)
        save_row.addWidget(self.btn_save_custom)
        custom_layout.addLayout(save_row)

        layout.addWidget(custom_frame)

        # --- BOTTOM CLOSE BUTTON ---
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()
        btn_close = QPushButton("Done")
        btn_close.setObjectName("PrimaryButton")
        btn_close.clicked.connect(self.accept)
        bottom_row.addWidget(btn_close)
        layout.addLayout(bottom_row)

        self._update_delete_button_state()

    def _refresh_color_buttons(self):
        for key, btn in self.color_buttons.items():
            hex_val = self.working_colors.get(key, "#000000")
            qc = QColor(hex_val)
            # Standard perceived brightness formula (ITU-R BT.601)
            luminance = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
            text_color = "#0F172A" if luminance > 150 else "#FFFFFF"

            btn.setText(hex_val.upper())
            btn.setStyleSheet(
                f"background-color: {hex_val}; color: {text_color}; "
                f"border: 1px solid #888888; font-weight: bold;"
            )


    def _update_delete_button_state(self):
        current = self.theme_combo.currentText()
        is_custom = current in self.tm.custom_themes
        self.btn_delete_theme.setEnabled(is_custom)

    def _on_theme_changed(self, theme_name):
        if not theme_name:
            return
        self.tm.active_theme_name = theme_name
        self.tm.save_settings()
        self.working_colors = dict(self.tm.get_theme_colors(theme_name))
        self._refresh_color_buttons()
        self._update_delete_button_state()
        self.apply_callback()

    def _on_font_changed(self, new_size):
        self.tm.font_size = new_size
        self.tm.save_settings()
        self.apply_callback()

    def _pick_color(self, key):
        current_hex = self.working_colors.get(key, "#A855F7")
        chosen = QColorDialog.getColor(QColor(current_hex), self, f"Select Color for {key}")
        if chosen.isValid():
            self.working_colors[key] = chosen.name().upper()
            if key == "accent":
                self.working_colors["accent_hover"] = chosen.darker(118).name().upper()
            self._refresh_color_buttons()

    def _on_save_custom_profile(self):
        name = self.custom_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Please enter a name for your custom color profile.")
            return
        try:
            self.tm.save_custom_theme(name, self.working_colors)
            self.theme_combo.blockSignals(True)
            self.theme_combo.clear()
            self.theme_combo.addItems(self.tm.get_all_theme_names())
            self.theme_combo.setCurrentText(name)
            self.theme_combo.blockSignals(False)
            self.custom_name_input.clear()
            self._update_delete_button_state()
            self.apply_callback()
            QMessageBox.information(self, "Saved", f"Custom theme '{name}' saved and applied!")
        except ValueError as e:
            QMessageBox.warning(self, "Invalid Name", str(e))

    def _on_delete_theme(self):
        current = self.theme_combo.currentText()
        if current in self.tm.custom_themes:
            self.tm.delete_custom_theme(current)
            self.theme_combo.blockSignals(True)
            self.theme_combo.clear()
            self.theme_combo.addItems(self.tm.get_all_theme_names())
            self.theme_combo.setCurrentText(self.tm.active_theme_name)
            self.theme_combo.blockSignals(False)
            self.working_colors = dict(self.tm.get_theme_colors())
            self._refresh_color_buttons()
            self._update_delete_button_state()
            self.apply_callback()
