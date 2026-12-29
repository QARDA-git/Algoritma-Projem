@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 launcher.py --web %*
) else (
    where python >nul 2>&1
    if %errorlevel%==0 (
        python launcher.py --web %*
    ) else (
        echo [HATA] Python bulunamadi. Lutfen Python 3 kurun ve PATH'e ekleyin.
        pause
        exit /b 1
    )
)

if not %errorlevel%==0 (
    echo.
    echo [HATA] Uygulama hata kodu ile kapandi: %errorlevel%
    pause
)
endlocal
