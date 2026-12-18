"""
USIM Studio - Dynamic Batch Engine Implementation (Facade Pattern)
==================================================================
Dynamically imports all 'batch_*.py' modules from 'scripts/', maps them to 
human-readable aliases and categories via 'config/tools_catalog.json', and 
exposes metadata and execution methods to the GUI.
"""

import os
import sys
import json
import subprocess
import importlib.util
import click

from scripts.paths import SCRIPTS_DIR, CONFIG_DIR, TOOLS_CATALOG_JSON_PATH
from gui.engine_interface import ImageEngineInterface

DEFAULT_CATALOG = {
    "batch_remove_bg": {"alias": "Background Remover (Color to Alpha)", "category": "Background & Transparency"},
    "batch_trim": {"alias": "Smart Object Trimmer", "category": "Background & Transparency"},
    "batch_crop_resize": {"alias": "Center-Crop Square Resizer", "category": "Resize & Crop"},
    "batch_pad_resize": {"alias": "Aspect-Ratio Padded Resizer", "category": "Resize & Crop"},
    "batch_color_filter": {"alias": "Color Grading & Duotone Filter", "category": "Color & Effects"},
    "batch_enhance": {"alias": "Sharpness & Quality Enhancer", "category": "Color & Effects"},
    "batch_faceblur": {"alias": "AI Face Blur & Pixelate", "category": "Color & Effects"},
    "batch_watermark": {"alias": "Text & Logo Watermarker", "category": "Color & Effects"},
    "batch_overlay": {"alias": "Two-Way Image Compositor", "category": "Color & Effects"},
    "batch_grid": {"alias": "Grid & Contact Sheet Builder", "category": "Color & Effects"},
    "batch_convert": {"alias": "Raster Format Exporter", "category": "Format & Packaging"},
    "batch_compress": {"alias": "WebP Size Optimizer", "category": "Format & Packaging"},
    "batch_ico": {"alias": "Windows Icon (.ico) Generator", "category": "Format & Packaging"},
    "batch_cursor": {"alias": "Windows Cursor (.cur) & Theme Builder", "category": "Format & Packaging"},
    "batch_strip_exif": {"alias": "EXIF & GPS Privacy Stripper", "category": "Automation & System"},
    "batch_rename": {"alias": "Smart Batch File Renamer", "category": "Automation & System"},
    "batch_pipeline": {"alias": "Workflow Pipeline Runner", "category": "Automation & System"},
    "batch_database_recovery": {"alias": "SQLite Script Vault & Recovery", "category": "Automation & System"},
    "batch_rotate": {"alias": "Image Rotator (90° & Free Angle)", "category": "Resize & Crop"},
    "batch_flip": { "alias": "Horizontal & Vertical Flipper", "category": "Resize & Crop"},
    "batch_vector_export": {"alias": "SVG & PDF to Raster Exporter", "category": "Format & Packaging"},
    "batch_perspective": { "alias": "Perspective & Screen Rectifier", "category": "Resize & Crop"},
}

class DynamicBatchEngine(ImageEngineInterface):
    """Concrete Facade engine managing all dynamically loaded batch scripts."""

    def __init__(self):
        self.tools = {}
        self.catalog = {}
        if SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, SCRIPTS_DIR)
        self._load_or_init_catalog()
        self.discover_tools()

    def _load_or_init_catalog(self):
        """Loads alias and category mappings from config/tools_catalog.json."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(TOOLS_CATALOG_JSON_PATH):
            with open(TOOLS_CATALOG_JSON_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CATALOG, f, indent=4)
            self.catalog = dict(DEFAULT_CATALOG)
            return

        try:
            with open(TOOLS_CATALOG_JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.catalog = data if isinstance(data, dict) else dict(DEFAULT_CATALOG)
        except Exception:
            self.catalog = dict(DEFAULT_CATALOG)

    def _format_fallback_alias(self, tool_key):
        """Converts 'batch_some_tool' into 'Some Tool' if not listed in JSON."""
        clean = tool_key[6:] if tool_key.startswith("batch_") else tool_key
        return clean.replace("_", " ").title()

    def discover_tools(self):
        """Scans SCRIPTS_DIR in a loop and dynamically imports every batch_*.py module."""
        self.tools.clear()
        if not os.path.isdir(SCRIPTS_DIR):
            return

        script_files = tuple(
            sorted(
                f for f in os.listdir(SCRIPTS_DIR)
                if f.startswith("batch_") and f.endswith(".py")
            )
        )

        for filename in script_files:
            tool_key = os.path.splitext(filename)[0]
            file_path = os.path.join(SCRIPTS_DIR, filename)
            cat_info = self.catalog.get(tool_key, {})
            alias = cat_info.get("alias") or self._format_fallback_alias(tool_key)
            category = cat_info.get("category") or "Other Tools"

            try:
                spec = importlib.util.spec_from_file_location(tool_key, file_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)

                    click_cmd = None
                    for attr_val in vars(module).values():
                        if isinstance(attr_val, click.Command):
                            click_cmd = attr_val
                            break

                    self.tools[tool_key] = {
                        "name": tool_key,
                        "alias": alias,
                        "category": category,
                        "filename": filename,
                        "path": file_path,
                        "module": module,
                        "command": click_cmd,
                        "help": (click_cmd.help or "").strip() if click_cmd else "",
                    }
            except Exception as e:
                print(f"[Engine Warning] Could not load '{filename}': {e}")

    def get_tool_names(self):
        """Returns a sorted tuple of all discovered batch tool keys."""
        return tuple(sorted(self.tools.keys()))

    def get_categories(self):
        """Returns a tuple of unique categories starting with 'All Tools'."""
        preferred_order = (
            "Background & Transparency",
            "Resize & Crop",
            "Color & Effects",
            "Format & Packaging",
            "Automation & System",
        )
        found = {t["category"] for t in self.tools.values()}
        ordered = tuple(c for c in preferred_order if c in found)
        extras = tuple(sorted(c for c in found if c not in preferred_order))
        return ("All Tools",) + ordered + extras

    def get_tools_by_category(self, category="All Tools"):
        """Returns tuples of (tool_key, alias_name) filtered by category, sorted by alias."""
        items = tuple(
            (key, info["alias"])
            for key, info in self.tools.items()
            if category == "All Tools" or info["category"] == category
        )
        return tuple(sorted(items, key=lambda pair: pair[1].lower()))

    def get_tool_metadata(self, tool_name):
        """Returns structured metadata and rich Click parameter definitions for a tool."""
        entry = self.tools.get(tool_name)
        if not entry:
            return None

        params_info = ()
        cmd = entry.get("command")
        if cmd:
            for param in cmd.params:
                p_type = param.type
                choices = tuple(p_type.choices) if isinstance(p_type, click.Choice) else ()
                min_val = getattr(p_type, "min", None)
                max_val = getattr(p_type, "max", None)

                if isinstance(p_type, click.IntRange) or p_type is click.INT:
                    val_kind = "int"
                elif isinstance(p_type, click.FloatRange) or p_type is click.FLOAT:
                    val_kind = "float"
                elif choices:
                    val_kind = "choice"
                else:
                    val_kind = "str"

                params_info = params_info + ({
                    "name": param.name,
                    "param_type": "argument" if isinstance(param, click.Argument) else "option",
                    "opts": tuple(param.opts),
                    "default": param.default,
                    "required": getattr(param, "required", False),
                    "is_flag": getattr(param, "is_flag", False),
                    "nargs": getattr(param, "nargs", 1),
                    "val_kind": val_kind,
                    "choices": choices,
                    "min": min_val,
                    "max": max_val,
                    "help": getattr(param, "help", "") or "",
                },)

        return {
            "name": entry["name"],
            "alias": entry["alias"],
            "category": entry["category"],
            "filename": entry["filename"],
            "path": entry["path"],
            "help": entry["help"],
            "params": params_info,
        }

    def execute_tool(self, tool_name, working_dir, cli_args, progress_callback=None, cancel_event=None):
        """Executes the target batch script inside working_dir, streaming output and supporting cancellation."""
        entry = self.tools.get(tool_name)
        if not entry:
            return False, f"Tool '{tool_name}' is not registered in the engine."

        os.makedirs(working_dir, exist_ok=True)
        cmd = (sys.executable, entry["path"]) + tuple(str(a) for a in cli_args)

        output_lines = ()
        try:
            process = subprocess.Popen(
                cmd,
                cwd=working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if process.stdout:
                for line in process.stdout:
                    if cancel_event and cancel_event.is_set():
                        process.terminate()
                        try:
                            process.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            process.kill()
                        return False, "Operation cancelled by user."

                    clean_line = line.rstrip()
                    output_lines = output_lines + (clean_line,)
                    if progress_callback:
                        progress_callback(clean_line)

            process.wait()
            if cancel_event and cancel_event.is_set():
                return False, "Operation cancelled by user."

            success = process.returncode == 0
            return success, "\n".join(output_lines)
        except Exception as e:
            return False, f"Execution error: {e}"

