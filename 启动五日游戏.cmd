@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -B "%~dp0neomory_five.py" %*
    goto done
)
where python >nul 2>nul
if not errorlevel 1 (
    python -B "%~dp0neomory_five.py" %*
    goto done
)
echo Python 3.10+ is required. Install Python and enable py or python on PATH.
:done
pause
endlocal
