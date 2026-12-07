"""
USIM Studio - Dynamic Batch Engine Implementation (Facade Pattern)
==================================================================
Concrete implementation of ImageEngineInterface. Dynamically imports all 
'batch_*.py' modules from the 'scripts/' folder in a loop, extracts their 
Click CLI options, and provides unified execution methods for the GUI.
"""

import os
import sys
import subprocess
import importlib.util
import click

from scripts.paths import SCRIPTS_DIR
from gui.engine_interface import ImageEngineInterface


class DynamicBatchEngine(ImageEngineInterface):
    """Concrete Facade engine managing all dynamically loaded batch scripts."""

    def __init__(self):
        self.tools = {}
        # Ensure scripts/ is on sys.path so internal imports (like 'from paths import ...') work cleanly
        if SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, SCRIPTS_DIR)
        self.discover_tools()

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
            try:
                spec = importlib.util.spec_from_file_location(tool_key, file_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)

                    # Locate the @click.command() object inside the loaded module
                    click_cmd = None
                    for attr_val in vars(module).values():
                        if isinstance(attr_val, click.Command):
                            click_cmd = attr_val
                            break

                    self.tools[tool_key] = {
                        "name": tool_key,
                        "filename": filename,
                        "path": file_path,
                        "module": module,
                        "command": click_cmd,
                        "help": (click_cmd.help or "").strip() if click_cmd else "",
                    }
            except Exception as e:
                print(f"[Engine Warning] Could not load '{filename}': {e}")

    def get_tool_names(self):
        """Returns a sorted tuple of all discovered batch tool names."""
        return tuple(sorted(self.tools.keys()))

    def get_tool_metadata(self, tool_name):
        """Returns structured metadata and Click parameter definitions for a tool."""
        entry = self.tools.get(tool_name)
        if not entry:
            return None

        params_info = ()
        cmd = entry.get("command")
        if cmd:
            for param in cmd.params:
                params_info = params_info + ({
                    "name": param.name,
                    "param_type": "argument" if isinstance(param, click.Argument) else "option",
                    "opts": tuple(param.opts),
                    "default": param.default,
                    "is_flag": getattr(param, "is_flag", False),
                    "help": getattr(param, "help", "") or "",
                },)

        return {
            "name": entry["name"],
            "filename": entry["filename"],
            "path": entry["path"],
            "help": entry["help"],
            "params": params_info,
        }

    def execute_tool(self, tool_name, working_dir, cli_args, progress_callback=None):
        """Executes the target batch script inside working_dir and streams log lines."""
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
                    clean_line = line.rstrip()
                    output_lines = output_lines + (clean_line,)
                    if progress_callback:
                        progress_callback(clean_line)

            process.wait()
            success = process.returncode == 0
            return success, "\n".join(output_lines)
        except Exception as e:
            return False, f"Execution error: {e}"
