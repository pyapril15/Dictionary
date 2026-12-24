"""PyInstaller build script for packaging the Dictionary Windows executable."""

import argparse
import datetime
import os
import shutil
import subprocess
import sys

from src.version import __version__

APP_NAME = "Dictionary"
APP_VERSION = __version__
APP_AUTHOR = "Praveen Yadav"
REPO_URL = "https://github.com/pyapril15/Dictionary"


def _build_pyinstaller_args() -> list[str]:
    args = [
        "--onefile",
        "--windowed",
        f"--name={APP_NAME}",
        "--distpath=dist",
        "--workpath=build",
        "--specpath=.",
        "--clean",
        "--noconfirm",
        "--optimize=2",
        "--noupx",
        "--hidden-import=PySide6",
        "--hidden-import=PySide6.QtCore",
        "--hidden-import=PySide6.QtGui",
        "--hidden-import=PySide6.QtWidgets",
        "--hidden-import=shiboken6",
        "--hidden-import=nltk",
        "--hidden-import=nltk.data",
        "--hidden-import=nltk.downloader",
        "--hidden-import=nltk.corpus",
        "--hidden-import=nltk.corpus.reader.api",
        "--hidden-import=nltk.corpus.reader.wordnet",
        "--hidden-import=packaging.version",
        "--hidden-import=requests",
        "--hidden-import=src.version",
        "--hidden-import=src.utils.meta",
        "--hidden-import=src.app_logic.app_config",
        "--hidden-import=src.app_logic.dictionary",
        "--hidden-import=src.app_logic.log",
        "--hidden-import=src.app_logic.update_manager",
        "--hidden-import=src.app_services.github_service",
        "--hidden-import=src.app_ui.main_window",
        "--hidden-import=src.app_ui.ui_main_window",
        "--hidden-import=src.app_ui.ui_update_window",
        "--collect-data=PySide6",
        "--collect-data=nltk",
        "--add-data=resources;resources",
        "--add-data=src;src",
        "--exclude-module=tkinter",
        "--exclude-module=_tkinter",
        "--exclude-module=matplotlib",
        "main.py",
    ]

    icon_path = os.path.join("resources", "icons", "app_icon.ico")
    if os.path.exists(icon_path):
        args.insert(10, f"--icon={icon_path}")
        print(f"Using icon: {icon_path}")
    else:
        print("Warning: Icon file not found. Building without custom icon.")

    return args


def build_executable() -> None:
    """Build the standalone executable using PyInstaller."""
    import PyInstaller.__main__

    print("=" * 60)
    print(f"Building {APP_NAME} v{APP_VERSION}")
    print("=" * 60)
    print(f"Platform: {sys.platform}")
    print(f"Python version: {sys.version}\n")

    for required_dir in ("src", "resources"):
        if not os.path.exists(required_dir):
            print(f"Warning: Required directory '{required_dir}' not found.")

    try:
        PyInstaller.__main__.run(_build_pyinstaller_args())
        exe_path = os.path.abspath(os.path.join("dist", f"{APP_NAME}.exe"))
        print("\n" + "=" * 60)
        print("Build completed successfully!")
        print(f"Executable location: {exe_path}")
        print("=" * 60)
        create_distribution_files(APP_NAME, APP_VERSION, APP_AUTHOR)
    except Exception as exc:
        print(f"Build failed: {exc}")
        sys.exit(1)


def create_distribution_files(app_name: str, app_version: str, app_author: str) -> None:
    """Write distribution README, copy license/docs, and generate install.bat."""
    os.makedirs("dist", exist_ok=True)
    build_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    dist_readme = f"""Dictionary Application - Distribution Package

Application: {app_name}
Version: {app_version}
Author: {app_author}
Build Date: {build_timestamp}

FEATURES:
- English word definitions and usage examples via NLTK WordNet
- Case-insensitive local JSON cache with autocomplete suggestions
- PySide6 desktop GUI
- Rotating file logging under %LOCALAPPDATA%\\DictionaryApp\\logs
- GitHub Releases update checker (offline-safe startup)

CONTENTS:
- {app_name}.exe         : Main application executable
- README_DIST.txt        : This file
- LICENSE.txt            : MIT License
- install.bat            : Optional Windows installer script

SYSTEM REQUIREMENTS:
- Windows 10/11 (64-bit recommended)
- Internet connection only needed for initial WordNet download (if unbundled) and update checks

USAGE:
1. Run {app_name}.exe directly for portable use, or run install.bat to install into Program Files.
2. Runtime cache and logs are stored in %LOCALAPPDATA%\\DictionaryApp.

SOURCE & SUPPORT:
- GitHub: {REPO_URL}
- Issues: {REPO_URL}/issues

LICENSE:
Licensed under the MIT License. See LICENSE.txt for details.
"""

    try:
        with open("dist/README_DIST.txt", "w", encoding="utf-8") as readme_file:
            readme_file.write(dist_readme)
    except OSError as exc:
        print(f"Warning: Could not create dist/README_DIST.txt: {exc}")

    for src_path, dst_name in (
        ("LICENSE", "LICENSE.txt"),
        ("README.md", "README.md"),
        ("latest_version.md", "latest_version.md"),
    ):
        try:
            if os.path.exists(src_path):
                shutil.copy2(src_path, os.path.join("dist", dst_name))
        except OSError as exc:
            print(f"Warning: Could not copy {src_path}: {exc}")

    installer_content = f"""@echo off
echo ============================================
echo     Dictionary Application Installer
echo ============================================
echo.

set INSTALL_DIR=%PROGRAMFILES%\\Dictionary Application

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

copy "{app_name}.exe" "%INSTALL_DIR%\\"
copy "README_DIST.txt" "%INSTALL_DIR%\\"
copy "LICENSE.txt" "%INSTALL_DIR%\\"

echo Set oWS = WScript.CreateObject("WScript.Shell") > CreateShortcut.vbs
echo sLinkFile = "%USERPROFILE%\\Desktop\\Dictionary Application.lnk" >> CreateShortcut.vbs
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> CreateShortcut.vbs
echo oLink.TargetPath = "%INSTALL_DIR%\\{app_name}.exe" >> CreateShortcut.vbs
echo oLink.WorkingDirectory = "%INSTALL_DIR%" >> CreateShortcut.vbs
echo oLink.Description = "Dictionary Application" >> CreateShortcut.vbs
echo oLink.Save >> CreateShortcut.vbs
cscript CreateShortcut.vbs
del CreateShortcut.vbs

set START_MENU=%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs
set START_MENU_DIR=%START_MENU%\\Dictionary Application
if not exist "%START_MENU_DIR%" mkdir "%START_MENU_DIR%"

echo Set oWS = WScript.CreateObject("WScript.Shell") > CreateStartMenu.vbs
echo sLinkFile = "%START_MENU_DIR%\\Dictionary Application.lnk" >> CreateStartMenu.vbs
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> CreateStartMenu.vbs
echo oLink.TargetPath = "%INSTALL_DIR%\\{app_name}.exe" >> CreateStartMenu.vbs
echo oLink.WorkingDirectory = "%INSTALL_DIR%" >> CreateStartMenu.vbs
echo oLink.Description = "Dictionary Application" >> CreateStartMenu.vbs
echo oLink.Save >> CreateStartMenu.vbs
cscript CreateStartMenu.vbs
del CreateStartMenu.vbs

echo Installation completed: %INSTALL_DIR%
set /p launch="Launch Dictionary Application now? (y/n): "
if /i "%launch%"=="y" start "" "%INSTALL_DIR%\\{app_name}.exe"
pause
"""

    try:
        with open("dist/install.bat", "w", encoding="utf-8") as installer_file:
            installer_file.write(installer_content)
        print("Installer script created: dist/install.bat")
    except OSError as exc:
        print(f"Warning: Could not create dist/install.bat: {exc}")


def clean_build_files() -> None:
    """Remove temporary PyInstaller build artifacts (keeps dist/)."""
    for dir_name in ("build", "__pycache__"):
        if os.path.exists(dir_name):
            try:
                shutil.rmtree(dir_name)
                print(f"Cleaned up: {dir_name}")
            except OSError as exc:
                print(f"Warning: Could not remove {dir_name}: {exc}")

    spec_file = f"{APP_NAME}.spec"
    if os.path.exists(spec_file):
        try:
            os.remove(spec_file)
            print(f"Cleaned up: {spec_file}")
        except OSError as exc:
            print(f"Warning: Could not remove {spec_file}: {exc}")


def download_nltk_data() -> None:
    """Download the WordNet corpus required by the dictionary backend."""
    print("\nDownloading NLTK WordNet corpus...")
    try:
        import nltk

        nltk.download("wordnet", quiet=True)
        print("NLTK WordNet corpus downloaded successfully.")
    except Exception as exc:
        print(f"Warning: Could not download WordNet corpus: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Dictionary Application executable")
    parser.add_argument("--clean", action="store_true", help="Clean temporary build files")
    parser.add_argument("--test", action="store_true", help="Launch the built executable")
    parser.add_argument("--nltk", action="store_true", help="Download WordNet corpus first")
    args = parser.parse_args()

    if not os.path.exists("main.py") or not os.path.exists("src"):
        print("Error: Run setup.py from the Dictionary repository root.")
        sys.exit(1)

    if args.nltk:
        download_nltk_data()

    build_executable()

    if args.test:
        exe_path = os.path.join("dist", f"{APP_NAME}.exe")
        if os.path.exists(exe_path):
            print(f"Launching {exe_path} for smoke test...")
            subprocess.Popen([exe_path])
        else:
            print("Error: Built executable not found.")

    if args.clean:
        clean_build_files()


if __name__ == "__main__":
    main()
