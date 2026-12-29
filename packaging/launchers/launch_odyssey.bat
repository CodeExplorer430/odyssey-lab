@echo off
setlocal
cd /d "%~dp0..\.."
where uv >nul 2>nul
if %ERRORLEVEL%==0 (
    uv run odyssey-lab %*
) else (
    python -m odyssey %*
)
endlocal
