"""
USIM Studio - Abstract Image Engine Interface (OOP Design Pattern)
==================================================================
Defines the abstract contract (Interface) between the PyQt6 GUI and the 
underlying image manipulation tools.
"""

from abc import ABC, abstractmethod


class ImageEngineInterface(ABC):
    """Abstract base class defining the contract for USIM tool execution engines."""

    @abstractmethod
    def discover_tools(self):
        """Dynamically scans and registers available batch tools."""
        pass

    @abstractmethod
    def get_tool_names(self):
        """Returns a sorted tuple of registered tool identifiers."""
        pass

    @abstractmethod
    def get_tool_metadata(self, tool_name):
        """Returns metadata (title, description, click parameters) for a tool."""
        pass

    @abstractmethod
    def execute_tool(self, tool_name, working_dir, cli_args, progress_callback=None, cancel_event=None):
        """Executes a specific tool inside working_dir with the provided CLI arguments."""
        pass
