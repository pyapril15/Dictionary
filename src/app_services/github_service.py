"""GitHub Releases update checker with offline safety and semver comparison."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Final, List, Optional, Set, Tuple

import requests
from packaging.version import InvalidVersion
from packaging.version import parse as parse_version

from src.app_logic.app_config import AppConfig
from src.app_logic.log import Log

UpdateCallback = Callable[[Dict[str, Any], str, Tuple[str, str]], None]


def is_newer_version(candidate_version: str, current_version: str) -> bool:
    """Return True when ``candidate_version`` is strictly newer than ``current_version``."""
    try:
        return parse_version(candidate_version.lstrip("v")) > parse_version(
            current_version.lstrip("v")
        )
    except InvalidVersion:
        return False


class AbstractGitHubService(ABC):
    """Abstract interface for querying GitHub release metadata."""

    @abstractmethod
    def get_latest_release(self) -> Optional[Dict[str, Any]]:
        """Return the most recent release payload, or None if unavailable."""

    @abstractmethod
    def get_all_versions(self) -> Optional[Set[str]]:
        """Return all published version tags (without 'v' prefix), or None on API error."""

    @abstractmethod
    def get_update_info(
        self,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
        """Return ``(release_json, exe_download_url, version_string)``."""


class GitHubUpdateService(AbstractGitHubService):
    """GitHub Releases client with single-request session caching and timeout guards."""

    _DEFAULT_TIMEOUT: Final[int] = 8
    _HEADERS: Final[Dict[str, str]] = {"Accept": "application/vnd.github.v3+json"}

    def __init__(
        self,
        log: Log,
        owner: str = "pyapril15",
        repo: str = "Dictionary",
        timeout: int = _DEFAULT_TIMEOUT,
    ) -> None:
        self._log = log.update
        self._owner = owner
        self._repo = repo
        self._timeout = timeout
        self._releases_url = f"https://api.github.com/repos/{owner}/{repo}/releases"
        self._cached_releases: Optional[List[Dict[str, Any]]] = None
        self._cache_populated = False
        self._last_error: Optional[str] = None
        self._log.debug("GitHubUpdateService initialized for %s/%s.", owner, repo)

    @property
    def last_error(self) -> Optional[str]:
        """Return the error message from the most recent failed request, if any."""
        return self._last_error

    def clear_cache(self) -> None:
        """Clear the in-memory releases cache so the next call hits GitHub."""
        self._cached_releases = None
        self._cache_populated = False
        self._last_error = None

    def _fetch_releases(self, force_refresh: bool = False) -> Optional[List[Dict[str, Any]]]:
        """Fetch releases once per session; return None on network/HTTP/parse failure."""
        if self._cache_populated and not force_refresh:
            return self._cached_releases

        self._last_error = None
        try:
            self._log.debug("Requesting release data from: %s", self._releases_url)
            response = requests.get(
                self._releases_url,
                headers=self._HEADERS,
                timeout=self._timeout,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                self._last_error = "Unexpected GitHub API payload (expected a list)."
                self._log.error("%s", self._last_error)
                self._cached_releases = None
                self._cache_populated = True
                return None

            self._cached_releases = payload
            self._cache_populated = True
            self._log.debug("Retrieved %d releases from GitHub.", len(payload))
            return payload
        except requests.Timeout as exc:
            self._last_error = f"GitHub API request timed out: {exc}"
            self._log.warning("%s", self._last_error)
        except requests.RequestException as exc:
            self._last_error = f"GitHub API request failed: {exc}"
            self._log.warning("%s", self._last_error)
        except ValueError as exc:
            self._last_error = f"Invalid JSON from GitHub API: {exc}"
            self._log.error("%s", self._last_error)

        self._cached_releases = None
        self._cache_populated = True
        return None

    def get_latest_release(self) -> Optional[Dict[str, Any]]:
        """Return the latest release object, or None if unreachable or no releases exist."""
        self._log.info("Fetching latest GitHub release.")
        releases = self._fetch_releases()
        if not releases:
            return None
        return releases[0]

    def get_all_versions(self) -> Optional[Set[str]]:
        """Return version tags stripped of leading 'v', or None when the API request failed."""
        self._log.info("Fetching all GitHub release versions.")
        releases = self._fetch_releases()
        if releases is None:
            return None

        versions = {
            release.get("tag_name", "").lstrip("v")
            for release in releases
            if release.get("tag_name")
        }
        self._log.debug("Available versions: %s", versions)
        return versions

    def get_update_info(
        self,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[str]]:
        """Return release metadata, first ``.exe`` download URL, and version string."""
        self._log.info("Retrieving update information.")
        release = self.get_latest_release()
        if not release:
            self._log.warning("No release data available.")
            return None, None, None

        version = release.get("tag_name", "").lstrip("v") or None
        self._log.debug("Latest version tag: %s", version)

        for asset in release.get("assets", []):
            asset_name = asset.get("name", "")
            if asset_name.endswith(".exe"):
                download_url = asset.get("browser_download_url")
                if download_url:
                    self._log.info("Executable asset found: %s", download_url)
                    return release, download_url, version

        self._log.warning("No .exe asset found in latest release.")
        return release, None, version


class UpdateUtility:
    """High-level update coordinator using semantic versioning and offline guards."""

    def __init__(
        self,
        config: AppConfig,
        log: Log,
        github_service: Optional[GitHubUpdateService] = None,
    ) -> None:
        self._config = config
        self._log = log.update
        self._github_service = github_service or GitHubUpdateService(log)
        self._log.debug("UpdateUtility initialized.")

    def check_for_updates(self, callback: UpdateCallback) -> Dict[str, Any]:
        """Check for a newer release and invoke ``callback`` if one is available.

        Returns a structured status dictionary describing the outcome.
        """
        current_version = self._config.app_version
        result: Dict[str, Any] = {
            "status": "unknown",
            "update_available": False,
            "current_version": current_version,
            "latest_version": None,
            "download_url": None,
            "release": None,
            "error": None,
        }

        try:
            self._log.info("Checking for updates (current version: %s).", current_version)
            release, download_url, latest_version = self._github_service.get_update_info()
            result["release"] = release
            result["download_url"] = download_url
            result["latest_version"] = latest_version

            if release is None:
                result["status"] = (
                    "error" if self._github_service.last_error else "no_releases"
                )
                result["error"] = self._github_service.last_error
                return result

            if not latest_version:
                result["status"] = "invalid_release"
                result["error"] = "Latest release is missing a valid tag_name."
                self._log.warning("%s", result["error"])
                return result

            if not is_newer_version(latest_version, current_version):
                result["status"] = "up_to_date"
                self._log.info("Application is up to date (%s).", current_version)
                return result

            if not download_url:
                result["status"] = "missing_asset"
                result["error"] = f"Release {latest_version} does not contain a .exe asset."
                self._log.warning("%s", result["error"])
                return result

            result["status"] = "update_available"
            result["update_available"] = True
            self._log.info("Update available: %s -> %s", current_version, latest_version)
            callback(release, download_url, (current_version, latest_version))
            return result
        except Exception as exc:
            self._log.exception("Update check failed: %s", exc)
            result["status"] = "error"
            result["error"] = str(exc)
            return result

    def is_version_discontinued(self) -> bool:
        """Return True only when GitHub responds with releases that exclude current version.

        Returns False on network/HTTP failures or empty release lists so the app
        still opens normally when offline.
        """
        try:
            current_version = self._config.app_version
            self._log.info("Checking whether version %s is discontinued.", current_version)

            available_versions = self._github_service.get_all_versions()
            if available_versions is None:
                self._log.warning(
                    "Skipping discontinued check because GitHub API could not be reached."
                )
                return False

            if not available_versions:
                self._log.info("No published releases found; treating version as active.")
                return False

            discontinued = current_version.lstrip("v") not in available_versions
            if discontinued:
                self._log.warning("Version %s is discontinued.", current_version)
            else:
                self._log.info("Version %s is still supported.", current_version)
            return discontinued
        except Exception as exc:
            self._log.exception("Discontinued version check failed: %s", exc)
            return False

    def update_for_discontinued(self, callback: UpdateCallback) -> bool:
        """Trigger ``callback`` for a discontinued version.

        Returns True if the update dialog callback was invoked, or False if no
        downloadable update could be retrieved.
        """
        try:
            current_version = self._config.app_version
            self._log.info("Resolving forced update for version %s.", current_version)

            release, download_url, latest_version = self._github_service.get_update_info()
            if not release or not download_url or not latest_version:
                self._log.critical("No downloadable update found for discontinued version.")
                return False

            callback(release, download_url, (current_version, latest_version))
            return True
        except Exception as exc:
            self._log.exception("Failed to initiate forced update: %s", exc)
            return False
