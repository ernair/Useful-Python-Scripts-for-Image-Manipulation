"""
Centralized Path Configuration for Image Manipulation Suite
===========================================================
Provides absolute paths to project directories (scripts, config, models, 
and user projects) regardless of the current working directory.
"""

import os

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)

CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
MODELS_DIR = os.path.join(PROJECT_ROOT, "models")
PROJECTS_DIR = os.path.join(PROJECT_ROOT, "projects")
DOCS_DIR = os.path.join(PROJECT_ROOT, "docs")

COLORS_JSON_PATH = os.path.join(CONFIG_DIR, "colors.json")
PIPELINES_JSON_PATH = os.path.join(CONFIG_DIR, "pipelines.json")
YUNET_MODEL_PATH = os.path.join(MODELS_DIR, "face_detection_yunet_2023mar.onnx")

DATABASE_DIR = os.path.join(PROJECT_ROOT, "database")
BACKUP_DB_PATH = os.path.join(DATABASE_DIR, "scripts_backup.db")
MANIFEST_JSON_PATH = os.path.join(CONFIG_DIR, "scripts_manifest.json")
GUI_SETTINGS_JSON_PATH = os.path.join(CONFIG_DIR, "gui_settings.json")
TOOLS_CATALOG_JSON_PATH = os.path.join(CONFIG_DIR, "tools_catalog.json")
TOOL_PRESETS_JSON_PATH = os.path.join(CONFIG_DIR, "tool_presets.json")


def ensure_base_dirs():
    """Ensures core project folders exist."""
    for folder in (CONFIG_DIR, MODELS_DIR, PROJECTS_DIR, DATABASE_DIR):
        os.makedirs(folder, exist_ok=True)
