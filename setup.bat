@echo off
cd /d "%~dp0"
echo === ELVox AI setup (needs internet) ===
py -3.11 -m venv .venv || goto :fail
call .venv\Scripts\activate.bat || goto :fail
python -m pip install --upgrade pip || goto :fail
pip install -r requirements-optional.txt || goto :fail
python scripts\download_models.py --languages en hi kn || goto :fail
echo.
echo Setup finished. Double-click run.bat to start.
pause
exit /b 0
:fail
echo.
echo Setup FAILED. Read the message above. See README.md, "Problems".
pause
exit /b 1
