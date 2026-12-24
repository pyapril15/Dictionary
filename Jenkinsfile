pipeline {
    agent any

    environment {
        PROJECT_NAME = "Dictionary"
        REPO = "pyapril15/${PROJECT_NAME}"

        BUILD_DIR = "dist"
        EXE_NAME = "${PROJECT_NAME}.exe"
        BUILD_PATH = "${BUILD_DIR}/${EXE_NAME}"

        RELEASE_FILENAME = "release.json"
        RESPONSE_FILENAME = "response.json"
        RELEASE_NOTES_MD = "latest_version.md"

        GITHUB_API_URL = "https://api.github.com/repos/${REPO}/releases"
        VENV_DIR = ".venv"
    }

    stages {
        stage('Checkout') {
            steps {
                echo "Checking out repository..."
                checkout scm
            }
        }

        stage('Read Version') {
            steps {
                script {
                    def rawVersion = bat(
                        returnStdout: true,
                        script: '@python -c "from src.version import __version__; print(__version__)"'
                    ).trim()
                    if (!rawVersion) {
                        error "Failed to read __version__ from src/version.py"
                    }
                    env.APP_VERSION = rawVersion
                    env.VERSION = "v${rawVersion}"
                    env.RELEASE_NAME = "${env.PROJECT_NAME} ${env.VERSION}"
                    echo "Resolved version: ${env.VERSION}"
                }
            }
        }

        stage('Setup Virtual Env') {
            steps {
                echo "Setting up virtual environment..."
                bat '''
                    python -m venv %VENV_DIR%
                    call %VENV_DIR%\\Scripts\\activate.bat
                    python -m pip install --upgrade pip
                '''
            }
        }

        stage('Install Dependencies') {
            steps {
                echo "Installing requirements..."
                bat '''
                    call %VENV_DIR%\\Scripts\\activate.bat
                    pip install -r requirements-dev.txt
                '''
            }
        }

        stage('Test & Lint') {
            steps {
                echo "Running ruff and pytest..."
                bat '''
                    call %VENV_DIR%\\Scripts\\activate.bat
                    ruff check .
                    pytest
                '''
            }
        }

        stage('Build EXE') {
            steps {
                echo "Building executable via setup.py..."
                bat '''
                    call %VENV_DIR%\\Scripts\\activate.bat
                    python setup.py --nltk --clean
                    if not exist "%BUILD_PATH%" (
                        echo ERROR: Executable not found at %BUILD_PATH%
                        exit /b 1
                    )
                '''
            }
        }

        stage('Git Tag & Push') {
            steps {
                echo "Tagging ${env.VERSION}..."
                withCredentials([string(credentialsId: 'GITHUB_TOKEN', variable: 'github-token')]) {
                    bat '''
                        git config user.name "pyapril15"
                        git config user.email "praveen885127@gmail.com"
                        git remote set-url origin https://%github-token%@github.com/%REPO%.git
                        git fetch --tags
                        git tag -d %VERSION% 2>NUL
                        git tag %VERSION%
                        git push origin %VERSION% --force
                    '''
                }
            }
        }

        stage('GitHub Release') {
            steps {
                echo "Creating GitHub release using ${env.RELEASE_NOTES_MD}..."
                withCredentials([string(credentialsId: 'GITHUB_TOKEN', variable: 'github-token')]) {
                    bat '''
                        powershell -NoProfile -Command ^
                            "$notes = Get-Content -Raw -Encoding UTF8 '%RELEASE_NOTES_MD%'; " ^
                            "$payload = @{ tag_name = '%VERSION%'; name = '%RELEASE_NAME%'; body = $notes; draft = $false; prerelease = $false } | ConvertTo-Json -Depth 5; " ^
                            "Set-Content -Path '%RELEASE_FILENAME%' -Value $payload -Encoding UTF8"

                        for /F %%S in ('curl -s -o "%RESPONSE_FILENAME%" -w "%%{http_code}" -X POST "%GITHUB_API_URL%" -H "Authorization: token %github-token%" -H "Accept: application/vnd.github.v3+json" -H "Content-Type: application/json" --data-binary "@%RELEASE_FILENAME%"') do set HTTP_STATUS=%%S

                        echo GitHub Release HTTP status: %HTTP_STATUS%
                        if not "%HTTP_STATUS%"=="201" (
                            echo ERROR: Failed to create GitHub release (HTTP %HTTP_STATUS%)
                            type "%RESPONSE_FILENAME%"
                            exit /b 1
                        )
                    '''
                }
            }
        }

        stage('Upload .exe') {
            steps {
                echo "Uploading ${env.EXE_NAME} to GitHub release..."
                withCredentials([string(credentialsId: 'GITHUB_TOKEN', variable: 'github-token')]) {
                    bat '''
                        if not exist "%BUILD_PATH%" (
                            echo ERROR: Executable not found!
                            exit /b 1
                        )

                        for /F "tokens=* delims=" %%A in ('powershell -NoProfile -Command "(Get-Content -Raw '%RESPONSE_FILENAME%' | ConvertFrom-Json).upload_url"') do set UPLOAD_URL=%%A
                        setlocal enabledelayedexpansion
                        set "UPLOAD_URL=!UPLOAD_URL:{?name,label}=!"

                        if "!UPLOAD_URL!"=="" (
                            echo ERROR: upload_url missing from %RESPONSE_FILENAME%
                            exit /b 1
                        )

                        for /F %%S in ('curl -s -o NUL -w "%%{http_code}" -X POST "!UPLOAD_URL!?name=%EXE_NAME%" -H "Authorization: token %github-token%" -H "Content-Type: application/octet-stream" --data-binary "@%BUILD_PATH%"') do set UPLOAD_STATUS=%%S

                        echo Asset upload HTTP status: !UPLOAD_STATUS!
                        if not "!UPLOAD_STATUS!"=="201" (
                            echo ERROR: Failed to upload executable (HTTP !UPLOAD_STATUS!)
                            exit /b 1
                        )
                    '''
                }
            }
        }

        stage('Merge to main & Cleanup') {
            steps {
                echo "Merging build -> main and deleting build branch..."
                withCredentials([string(credentialsId: 'GITHUB_TOKEN', variable: 'github-token')]) {
                    bat '''
                        git fetch origin main
                        git fetch origin build

                        git checkout main
                        git pull origin main

                        git merge origin/build --no-ff -m "Auto-merged build -> main (Jenkins)"
                        git push origin main

                        git push origin --delete build || echo "Could not delete build branch"
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "Build and release succeeded for ${env.VERSION}."
        }
        failure {
            echo "Build or release failed. Check stage logs above."
        }
        always {
            echo "Cleaning up temporary files and virtual environment..."
            bat '''
                if exist "%RELEASE_FILENAME%" del /f /q "%RELEASE_FILENAME%"
                if exist "%RESPONSE_FILENAME%" del /f /q "%RESPONSE_FILENAME%"
                if exist "%VENV_DIR%" rmdir /s /q "%VENV_DIR%"
            '''
        }
    }
}
