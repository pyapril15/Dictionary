"""Application configuration, path resolution, and runtime directory setup."""

import os
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict

from src.utils.meta import SingletonMeta
from src.version import __version__


class ConfigurationNotInitializedError(Exception):
    """Raised when a runtime path property is accessed before ensure_structure()."""


class AbstractConfigManager(ABC):
    """Abstract interface for application configuration."""

    @property
    @abstractmethod
    def app_name(self) -> str:
        """Return the application display name."""

    @property
    @abstractmethod
    def app_version(self) -> str:
        """Return the current application version string."""

    @property
    @abstractmethod
    def developer(self) -> str:
        """Return the application author name."""

    @property
    @abstractmethod
    def base_dir(self) -> Path:
        """Return the project root or bundled resource root directory."""

    @property
    @abstractmethod
    def exe_dir(self) -> Path:
        """Return the resolved path of the running script or executable."""

    @property
    @abstractmethod
    def runtime_dir(self) -> Path:
        """Return the root directory for writable runtime data and logs."""

    @property
    @abstractmethod
    def data_dir(self) -> Path:
        """Return the directory holding dictionary cache data."""

    @property
    @abstractmethod
    def logs_dir(self) -> Path:
        """Return the directory holding rotating log files."""

    @property
    @abstractmethod
    def dictionary_file(self) -> Path:
        """Return the path to the local JSON dictionary cache file."""

    @property
    @abstractmethod
    def app_icon_path(self) -> str:
        """Return the path to the application icon file."""

    @property
    @abstractmethod
    def search_icon_path(self) -> str:
        """Return the path to the search button icon file."""

    @property
    @abstractmethod
    def stylesheet(self) -> str:
        """Return the path to the Qt stylesheet file."""

    @property
    @abstractmethod
    def debug_mode(self) -> bool:
        """Return True when running from source instead of a frozen binary."""

    @property
    @abstractmethod
    def default_theme(self) -> str:
        """Return the default UI theme identifier."""

    @property
    @abstractmethod
    def all_log_files(self) -> Dict[str, Path]:
        """Return a copy of the mapping from log category name to file path."""


def resolve_runtime_dir(base_dir: Path, is_frozen: bool) -> Path:
    """Compute the writable runtime directory for dev or frozen execution.

    Falls back to the user's home directory if LOCALAPPDATA is unset or empty
    while running as a frozen executable.
    """
    if not is_frozen:
        return base_dir

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    root_dir = Path(local_app_data) if local_app_data else Path.home()
    return root_dir / "DictionaryApp"


class _ConfigManager(AbstractConfigManager, metaclass=SingletonMeta):
    """Singleton configuration manager for paths, metadata, and runtime setup."""

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return

        self._is_frozen = bool(getattr(sys, "frozen", False))
        self._structure_ready = False

        self._initialize_paths()
        self._initialize_metadata()

        self._initialized = True

    def _initialize_paths(self) -> None:
        self._base_dir = Path(__file__).resolve().parent.parent.parent
        self._exe_dir = Path(sys.executable if self._is_frozen else sys.argv[0]).resolve()
        self._resources_dir = self._base_dir / "resources"
        self._app_icon_path = self._resources_dir / "icons" / "app_icon.ico"
        self._search_icon_path = self._resources_dir / "icons" / "search_icon.svg"
        self._stylesheet_path = self._resources_dir / "styles" / "stylesheet.qss"

        self._runtime_dir = resolve_runtime_dir(self._base_dir, self._is_frozen)
        self._data_dir = self._runtime_dir / "data"
        self._logs_dir = self._runtime_dir / "logs"
        self._dictionary_file = self._data_dir / "dictionary.json"

        self._log_files: Dict[str, Path] = {
            "app": self._logs_dir / "app.log",
            "dictionary": self._logs_dir / "dictionary.log",
            "logic": self._logs_dir / "logic.log",
            "update": self._logs_dir / "update.log",
            "config": self._logs_dir / "config.log",
        }

    def _initialize_metadata(self) -> None:
        self._app_name = "Dictionary"
        self._app_version = __version__
        self._developer = "Praveen Yadav"
        self._debug_mode = not self._is_frozen
        self._default_theme = "light"

    def ensure_structure(self) -> None:
        """Create required runtime directories, default cache file, and log files."""
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._logs_dir.mkdir(parents=True, exist_ok=True)

        if not self._dictionary_file.exists():
            self._dictionary_file.write_text("{}", encoding="utf-8")

        for log_path in self._log_files.values():
            log_path.touch(exist_ok=True)

        self._structure_ready = True

    def _check_initialized(self) -> None:
        if not self._structure_ready:
            raise ConfigurationNotInitializedError(
                "Configuration structure not initialized. Call `ensure_structure()` first."
            )

    @property
    def app_name(self) -> str:
        return self._app_name

    @property
    def app_version(self) -> str:
        return self._app_version

    @property
    def developer(self) -> str:
        return self._developer

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    @property
    def exe_dir(self) -> Path:
        return self._exe_dir

    @property
    def runtime_dir(self) -> Path:
        self._check_initialized()
        return self._runtime_dir

    @property
    def data_dir(self) -> Path:
        self._check_initialized()
        return self._data_dir

    @property
    def logs_dir(self) -> Path:
        self._check_initialized()
        return self._logs_dir

    @property
    def dictionary_file(self) -> Path:
        self._check_initialized()
        return self._dictionary_file

    @property
    def app_icon_path(self) -> str:
        return str(self._app_icon_path)

    @property
    def search_icon_path(self) -> str:
        return str(self._search_icon_path)

    @property
    def stylesheet(self) -> str:
        return str(self._stylesheet_path)

    @property
    def debug_mode(self) -> bool:
        return self._debug_mode

    @property
    def default_theme(self) -> str:
        return self._default_theme

    @property
    def all_log_files(self) -> Dict[str, Path]:
        self._check_initialized()
        return self._log_files.copy()


# Alias directly to _ConfigManager so AppConfig() and _ConfigManager() share
# a single entry in SingletonMeta.__instances.
AppConfig = _ConfigManager
