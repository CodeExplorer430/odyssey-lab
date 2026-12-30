@echo off
setlocal
cd /d "%~dp0..\.."
if exist "%~dp0..\..\.venv\Scripts\odyssey-lab.exe" (
    "%~dp0..\..\.venv\Scripts\odyssey-lab.exe" %*
    goto :eof
)
where uv >nul 2>nul
if %ERRORLEVEL%==0 (
    uv run --no-sync odyssey-lab %*
) else (
    python -m odyssey %*
)
endlocal
