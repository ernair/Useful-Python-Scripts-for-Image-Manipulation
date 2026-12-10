"""
USIM Studio - Dynamic Theme & Font Manager
==========================================
Manages built-in themes (Dark, Ultraviolet Neon, Light), custom user color 
profiles, and global font sizing persisted in 'config/gui_settings.json'.
"""

import os
import json
from scripts.paths import CONFIG_DIR, GUI_SETTINGS_JSON_PATH

BUILTIN_THEMES = {
    "Ultraviolet Neon (Dark)": {
        "bg_main": "#120D1D",
        "bg_panel": "#1C142E",
        "bg_input": "#150F24",
        "border": "#362559",
        "accent": "#A855F7",
        "accent_hover": "#9333EA",
        "text_main": "#D8B4FE",
        "text_muted": "#9F7AEA",
        "is_builtin": True,
    },
    "Midnight Cyber (Dark)": {
        "bg_main": "#14161F",
        "bg_panel": "#1C1F2B",
        "bg_input": "#101219",
        "border": "#2D3348",
        "accent": "#0284C7",
        "accent_hover": "#0369A1",
        "text_main": "#E2E8F0",
        "text_muted": "#94A3B8",
        "is_builtin": True,
    },
    "Studio Daylight (Light)": {
        "bg_main": "#F1F5F9",
        "bg_panel": "#FFFFFF",
        "bg_input": "#F8FAFC",
        "border": "#CBD5E1",
        "accent": "#7C3AED",
        "accent_hover": "#6D28D9",
        "text_main": "#0F172A",
        "text_muted": "#475569",
        "is_builtin": True,
    },
}


class ThemeManager:
    """Loads, saves, and applies UI color themes and font sizes."""

    def __init__(self):
        self.active_theme_name = "Ultraviolet Neon (Dark)"
        self.font_size = 13
        self.custom_themes = {}
        self.load_settings()

    def load_settings(self):
        """Reads saved theme and font preferences from config/gui_settings.json."""
        if not os.path.exists(GUI_SETTINGS_JSON_PATH):
            self.save_settings()
            return

        try:
            with open(GUI_SETTINGS_JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.active_theme_name = data.get("active_theme", "Ultraviolet Neon (Dark)")
            self.font_size = int(data.get("font_size", 13))
            raw_custom = data.get("custom_themes", {})
            if isinstance(raw_custom, dict):
                self.custom_themes = raw_custom
        except Exception:
            pass

    def save_settings(self):
        """Persists current theme, font size, and custom profiles to disk."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        payload = {
            "active_theme": self.active_theme_name,
            "font_size": self.font_size,
            "custom_themes": self.custom_themes,
        }
        with open(GUI_SETTINGS_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4)

    def get_all_theme_names(self):
        """Returns a tuple of all built-in and user-created theme names."""
        return tuple(BUILTIN_THEMES.keys()) + tuple(self.custom_themes.keys())

    def get_theme_colors(self, theme_name=None):
        """Returns the color dictionary for the requested or active theme."""
        target = theme_name or self.active_theme_name
        if target in BUILTIN_THEMES:
            return BUILTIN_THEMES[target]
        if target in self.custom_themes:
            return self.custom_themes[target]
        return BUILTIN_THEMES["Ultraviolet Neon (Dark)"]

    def save_custom_theme(self, name, colors_dict):
        """Saves or updates a user-created color profile."""
        clean_name = name.strip()
        if not clean_name or clean_name in BUILTIN_THEMES:
            raise ValueError("Choose a unique name that does not overwrite a built-in theme.")
        entry = dict(colors_dict)
        entry["is_builtin"] = False
        self.custom_themes[clean_name] = entry
        self.active_theme_name = clean_name
        self.save_settings()

    def delete_custom_theme(self, name):
        """Deletes a user-created custom theme."""
        if name in self.custom_themes:
            del self.custom_themes[name]
            if self.active_theme_name == name:
                self.active_theme_name = "Ultraviolet Neon (Dark)"
            self.save_settings()

    def build_stylesheet(self, theme_name=None, font_size=None):
        """Generates a complete Qt Style Sheet (QSS) from theme colors and font size."""
        c = self.get_theme_colors(theme_name)
        f_size = font_size or self.font_size
        title_size = f_size + 2
        header_size = f_size + 5

        return f"""
        QMainWindow, QDialog, QWidget {{
            background-color: {c['bg_main']};
            color: {c['text_main']};
            font-family: "Segoe UI", Arial, sans-serif;
            font-size: {f_size}px;
        }}
        QFrame#Panel {{
            background-color: {c['bg_panel']};
            border: 1px solid {c['border']};
            border-radius: 8px;
        }}
        QLabel#AppTitle {{
            color: {c['accent']};
            font-weight: bold;
            font-size: {header_size}px;
        }}
        QLabel#SectionTitle {{
            color: {c['accent']};
            font-weight: bold;
            font-size: {title_size}px;
            padding-bottom: 4px;
        }}
        QLabel#MutedText {{
            color: {c['text_muted']};
        }}
        QPushButton {{
            background-color: {c['bg_panel']};
            color: {c['text_main']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 7px 14px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            border-color: {c['accent']};
            background-color: {c['bg_input']};
        }}
        QPushButton#PrimaryButton {{
            background-color: {c['accent']};
            border-color: {c['accent']};
            color: #FFFFFF;
        }}
        QPushButton#PrimaryButton:hover {{
            background-color: {c['accent_hover']};
        }}
        QListWidget, QLineEdit, QComboBox, QSpinBox {{
            background-color: {c['bg_input']};
            color: {c['text_main']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 5px 8px;
        }}
        QListWidget::item:selected {{
            background-color: {c['accent']};
            color: #FFFFFF;
        }}
        QScrollBar:vertical {{
            background-color: {c['bg_input']};
            width: 12px;
            margin: 0px;
            border-radius: 6px;
        }}
        QScrollBar::handle:vertical {{
            background-color: {c['border']};
            min-height: 28px;
            border-radius: 6px;
        }}
        QScrollBar::handle:vertical:hover {{
            background-color: {c['accent']};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
        }}
        QScrollBar:horizontal {{
            background-color: {c['bg_input']};
            height: 12px;
            margin: 0px;
            border-radius: 6px;
        }}
        QScrollBar::handle:horizontal {{
            background-color: {c['border']};
            min-width: 28px;
            border-radius: 6px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background-color: {c['accent']};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background: none;
        }}
        QStatusBar {{
            background-color: {c['bg_input']};
            color: {c['text_muted']};
            border-top: 1px solid {c['border']};
        }}
        """
