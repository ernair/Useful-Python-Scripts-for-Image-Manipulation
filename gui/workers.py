"""
USIM Studio - Background Worker Threads (PyQt6 QThread)
=======================================================
Executes batch image tools asynchronously in an isolated staging workspace so 
previous files in the project's output directory are never re-processed.
"""

import os
import uuid
import shutil
import threading
from PyQt6.QtCore import QThread, pyqtSignal

class ToolExecutionWorker(QThread):
    """Background worker thread for running a USIM batch tool on selected images."""

    log_message = pyqtSignal(str)
    # Emits: (success: bool, cancelled: bool, summary: str, created_file_paths: list)
    job_finished = pyqtSignal(bool, bool, str, list)

    def __init__(self, engine, tool_name, source_files, output_dir, cli_args, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.tool_name = tool_name
        self.source_files = tuple(source_files)
        self.output_dir = output_dir
        self.cli_args = tuple(cli_args)
        self.cancel_event = threading.Event()

    def cancel(self):
        """Requests immediate cancellation of the running background job."""
        self.cancel_event.set()
        self.log_message.emit("\n[Cancelling] Stopping active process...")

    def run(self):
        os.makedirs(self.output_dir, exist_ok=True)
        staging_dir = os.path.join(self.output_dir, f"_staging_{uuid.uuid4().hex[:8]}")
        os.makedirs(staging_dir, exist_ok=True)

        staged_names = set()
        created_outputs = []

        try:
            self.log_message.emit(f"Preparing {len(self.source_files)} file(s) in isolated workspace...")
            for src_path in self.source_files:
                if self.cancel_event.is_set():
                    break
                if not os.path.exists(src_path):
                    self.log_message.emit(f"  [Warning] Missing source file skipped: {src_path}")
                    continue

                base_name = os.path.basename(src_path)
                dest_path = os.path.join(staging_dir, base_name)
                if not os.path.exists(dest_path):
                    shutil.copy2(src_path, dest_path)
                    staged_names.add(base_name)

            if self.cancel_event.is_set():
                self.job_finished.emit(False, True, "Job cancelled before execution.", [])
                return

            success, summary = self.engine.execute_tool(
                tool_name=self.tool_name,
                working_dir=staging_dir,
                cli_args=self.cli_args,
                progress_callback=self.log_message.emit,
                cancel_event=self.cancel_event,
            )

            # Move generated outputs into final output_dir
            for fname in sorted(os.listdir(staging_dir)):
                if fname in staged_names and self.tool_name != "batch_rename":
                    continue
                src_out = os.path.join(staging_dir, fname)
                if os.path.isfile(src_out):
                    final_dest = os.path.join(self.output_dir, fname)
                    if os.path.exists(final_dest):
                        os.remove(final_dest)
                    shutil.move(src_out, final_dest)
                    created_outputs.append(final_dest)

        except Exception as e:
            success = False
            summary = f"Unexpected worker error: {e}"
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)

        cancelled = self.cancel_event.is_set()
        self.job_finished.emit(success and not cancelled, cancelled, summary, created_outputs)
