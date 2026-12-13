"""
USIM Studio - Project & Virtual File Queue Manager
==================================================
Manages user projects stored in 'projects/<project_name>/project.json' along 
with dedicated 'output/' directories. Tracks virtual source image paths without 
modifying or moving original files on disk.
"""

import os
import re
import json
from datetime import datetime
from scripts.paths import PROJECTS_DIR

SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif", ".gif", ".ico", ".svg", ".pdf")


class ProjectManager:
    """Handles creation, loading, persistence, and virtual file queues for USIM projects."""

    def __init__(self):
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        self.project_name = None
        self.project_dir = None
        self.project_json_path = None
        self.output_dir = None
        self.created_at = None
        self.source_files = []  # List of normalized absolute paths

    @property
    def is_active(self):
        """Returns True if a project is currently loaded."""
        return self.project_name is not None

    def sanitize_project_name(self, raw_name):
        """Converts user input into a clean folder-safe project slug."""
        cleaned = raw_name.strip().lower()
        cleaned = re.sub(r"[\s\-]+", "_", cleaned)
        cleaned = re.sub(r"[^a-z0-9_äöå]", "", cleaned)
        cleaned = re.sub(r"_+", "_", cleaned).strip("_")
        return cleaned

    def list_existing_projects(self):
        """Returns a sorted tuple of existing project folder names inside PROJECTS_DIR."""
        if not os.path.isdir(PROJECTS_DIR):
            return ()
        projects = []
        for entry in os.listdir(PROJECTS_DIR):
            full_p = os.path.join(PROJECTS_DIR, entry)
            json_p = os.path.join(full_p, "project.json")
            if os.path.isdir(full_p) and os.path.exists(json_p):
                projects.append(entry)
        return tuple(sorted(projects))

    def create_project(self, raw_name):
        """Creates a new project folder, output directory, and initial project.json."""
        slug = self.sanitize_project_name(raw_name)
        if not slug:
            raise ValueError("Project name cannot be empty.")

        proj_dir = os.path.join(PROJECTS_DIR, slug)
        out_dir = os.path.join(proj_dir, "output")
        json_path = os.path.join(proj_dir, "project.json")

        if os.path.exists(json_path):
            raise FileExistsError(f"Project '{slug}' already exists. Use 'Open Project' instead.")

        os.makedirs(out_dir, exist_ok=True)

        self.project_name = slug
        self.project_dir = proj_dir
        self.project_json_path = json_path
        self.output_dir = out_dir
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.source_files = []

        self.save_project()
        return slug

    def load_project(self, project_slug):
        """Loads an existing project from 'projects/<project_slug>/project.json'."""
        proj_dir = os.path.join(PROJECTS_DIR, project_slug)
        json_path = os.path.join(proj_dir, "project.json")
        out_dir = os.path.join(proj_dir, "output")

        if not os.path.exists(json_path):
            raise FileNotFoundError(f"Project configuration not found for '{project_slug}'.")

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        os.makedirs(out_dir, exist_ok=True)

        self.project_name = data.get("project_name", project_slug)
        self.project_dir = proj_dir
        self.project_json_path = json_path
        self.output_dir = out_dir
        self.created_at = data.get("created_at", "")

        raw_files = data.get("source_files", [])
        self.source_files = [
            os.path.normpath(p) for p in raw_files if isinstance(p, str) and os.path.exists(p)
        ]
        self.save_project()
        return self.project_name

    def save_project(self):
        """Persists current project metadata and source file queue to project.json."""
        if not self.is_active or not self.project_json_path:
            return

        payload = {
            "project_name": self.project_name,
            "created_at": self.created_at,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "output_dir": self.output_dir,
            "source_files": self.source_files,
        }
        with open(self.project_json_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4)

    def _is_inside_projects_output(self, file_path):
        """Returns True if file_path resides inside any project's output/ directory."""
        norm_file = os.path.normcase(os.path.abspath(file_path))
        norm_projects = os.path.normcase(os.path.abspath(PROJECTS_DIR))
        if not norm_file.startswith(norm_projects + os.sep):
            return False
        rel_parts = os.path.relpath(norm_file, norm_projects).split(os.sep)
        return "output" in rel_parts or "_scratch_output" in rel_parts

    def add_paths(self, paths):
        """Adds supported image files to the virtual queue while blocking project output folders.
        Returns (added_count, blocked_output_count).
        """
        existing_set = {os.path.normcase(p) for p in self.source_files}
        added_count = 0
        blocked_count = 0

        for raw_path in paths:
            norm_p = os.path.normpath(raw_path)
            candidates = []

            if os.path.isdir(norm_p):
                if self._is_inside_projects_output(norm_p):
                    blocked_count += 1
                    continue
                for entry in sorted(os.listdir(norm_p)):
                    child = os.path.join(norm_p, entry)
                    if os.path.isfile(child) and child.lower().endswith(SUPPORTED_IMAGE_EXTS):
                        candidates.append(child)
            elif os.path.isfile(norm_p) and norm_p.lower().endswith(SUPPORTED_IMAGE_EXTS):
                candidates.append(norm_p)

            for cand in candidates:
                if self._is_inside_projects_output(cand):
                    blocked_count += 1
                    continue
                key = os.path.normcase(cand)
                if key not in existing_set:
                    self.source_files.append(cand)
                    existing_set.add(key)
                    added_count += 1

        if added_count > 0 and self.is_active:
            self.save_project()
        return added_count, blocked_count

    def remove_file(self, file_path):
        """Removes a single file path from the virtual queue."""
        norm_target = os.path.normcase(os.path.normpath(file_path))
        before_len = len(self.source_files)
        self.source_files = [
            p for p in self.source_files if os.path.normcase(p) != norm_target
        ]
        if len(self.source_files) != before_len and self.is_active:
            self.save_project()

    def clear_files(self):
        """Clears all files from the virtual queue."""
        self.source_files.clear()
        if self.is_active:
            self.save_project()
