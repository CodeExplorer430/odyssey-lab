@echo off
setlocal
cd /d "%~dp0..\.."
if exist ".venv\Scripts\odyssey-lab.exe" (
    ".venv\Scripts\odyssey-lab.exe" %*
    goto :eof
)
where odyssey-lab >nul 2>nul
if %ERRORLEVEL%==0 (
    odyssey-lab %*
    goto :eof
)
where uv >nul 2>nul
if %ERRORLEVEL%==0 (
    uv run --extra gui --extra documents odyssey-lab %*
) else (
    python -m odyssey %*
)
endlocal
