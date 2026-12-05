@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :error
call .venv\Scripts\activate.bat || goto :error
python -m pip install -r requirements.txt || goto :error
python run.py
goto :eof
:error
echo Setup failed. See the messages above.
pause
