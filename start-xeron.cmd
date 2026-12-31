@echo off
cd /d "%~dp0"
start "XERON API" cmd /k npm run start --workspace @xeron/api
timeout /t 5 /nobreak >nul
cd services\voice-engine
python xeron_chat.py
pause