@echo off
echo ============================================
echo     Dictionary Application - Build Script
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed or not in PATH.
    pause
    exit /b 1
)

python --version
echo.

pip --version >nul 2>&1
if errorlevel 1 (
    echo Error: pip is not available.
    pause
    exit /b 1
)

echo Installing dependencies from requirements.txt...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo Warning: requirements.txt install failed; trying core dependencies...
    pip install "PySide6>=6.9.0" "nltk>=3.9.1" "requests>=2.32.3" "packaging>=24.2" "pyinstaller>=6.12.0"
    if errorlevel 1 (
        echo Error: Could not install core dependencies.
        pause
        exit /b 1
    )
)

if not exist "main.py" (
    echo Error: main.py not found. Run this script from the repository root.
    pause
    exit /b 1
)

if not exist "src" (
    echo Error: src directory not found. Run this script from the repository root.
    pause
    exit /b 1
)

echo Downloading required NLTK WordNet corpus...
python -c "import nltk; nltk.download('wordnet', quiet=True); print('WordNet ready.')"
if errorlevel 1 (
    echo Warning: Could not download WordNet now. It will be downloaded on first run if online.
)

echo Running import check on main.py...
python -c "import main; print('Application import test: OK')"
if errorlevel 1 (
    echo Error: Application failed import test.
    pause
    exit /b 1
)

if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "Dictionary.spec" del "Dictionary.spec"

echo Building Dictionary executable via setup.py...
python setup.py
if errorlevel 1 (
    echo Error: setup.py build failed. Trying direct PyInstaller fallback...
    pyinstaller --onefile ^
                --windowed ^
                --name=Dictionary ^
                --icon=resources/icons/app_icon.ico ^
                --distpath=dist ^
                --workpath=build ^
                --clean ^
                --noconfirm ^
                --optimize=2 ^
                --noupx ^
                --hidden-import=PySide6 ^
                --hidden-import=PySide6.QtCore ^
                --hidden-import=PySide6.QtGui ^
                --hidden-import=PySide6.QtWidgets ^
                --hidden-import=shiboken6 ^
                --hidden-import=nltk ^
                --hidden-import=nltk.data ^
                --hidden-import=nltk.corpus ^
                --hidden-import=nltk.corpus.reader.wordnet ^
                --hidden-import=packaging.version ^
                --hidden-import=requests ^
                --hidden-import=src.version ^
                --hidden-import=src.utils.meta ^
                --hidden-import=src.app_logic.app_config ^
                --hidden-import=src.app_logic.dictionary ^
                --hidden-import=src.app_logic.log ^
                --hidden-import=src.app_logic.update_manager ^
                --hidden-import=src.app_services.github_service ^
                --hidden-import=src.app_ui.main_window ^
                --hidden-import=src.app_ui.ui_main_window ^
                --hidden-import=src.app_ui.ui_update_window ^
                --collect-data=PySide6 ^
                --collect-data=nltk ^
                --add-data=resources;resources ^
                --add-data=src;src ^
                --exclude-module=tkinter ^
                --exclude-module=matplotlib ^
                main.py
    if errorlevel 1 (
        echo Error: Build failed.
        pause
        exit /b 1
    )
)

if not exist "dist\Dictionary.exe" (
    echo Error: dist\Dictionary.exe was not created.
    pause
    exit /b 1
)

echo.
echo Build completed: dist\Dictionary.exe
set /p test="Launch dist\Dictionary.exe to test now? (y/n): "
if /i "%test%"=="y" (
    start "" "dist\Dictionary.exe"
)

set /p cleanup="Clean temporary build files? (y/n): "
if /i "%cleanup%"=="y" (
    if exist "build" rmdir /s /q "build"
    if exist "Dictionary.spec" del "Dictionary.spec"
)

echo Done.
pause
