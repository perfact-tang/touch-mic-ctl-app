@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || goto :error
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import serial, sounddevice, win32clipboard, pycaw.utils; assert hasattr(pycaw.utils.AudioUtilities, 'SetDefaultDevice')" 2>nul
if errorlevel 1 (
    "%PY%" -m pip install -r requirements.txt || goto :error
)
"%PY%" touchmic.py --list
set /p "PORT=Incoming Bluetooth COM port number (e.g. 5 for COM5): "
"%PY%" -c "import os,sys;sys.exit(not os.environ.get('PORT','').isascii() or not os.environ.get('PORT','').isdigit())" || goto :error
"%PY%" touchmic.py --port COM%PORT%
pause
exit /b
:error
echo Check Python 3 installation, Bluetooth COM port and virtual audio device.
pause
exit /b 1
