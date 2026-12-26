@echo off
rem Mo ban tin kem trang tao video: http://localhost:5173/video/
setlocal
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
set "VENV=%~dp0.venv"
rem Cai lai thu vien khi requirements.txt thay doi
fc /b "%VENV%\ok" "%~dp0requirements.txt" >nul 2>&1 || (
    echo Dang cai thu vien Python, chi lan dau...
    if not exist "%VENV%\Scripts\python.exe" py -3 -m venv "%VENV%" || exit /b 1
    "%VENV%\Scripts\python" -m pip install -q --disable-pip-version-check -r "%~dp0requirements.txt" || exit /b 1
    copy /y "%~dp0requirements.txt" "%VENV%\ok" >nul
)
if not exist "%~dp0node_modules\playwright-core" (
    where npm >nul 2>&1 && (pushd "%~dp0" & call npm ci --no-audit --no-fund & popd) || echo CANH BAO: chua co Node.js, chua dung duoc video MC hoat hinh.
)
"%VENV%\Scripts\python" "%~dp0server.py" %*
