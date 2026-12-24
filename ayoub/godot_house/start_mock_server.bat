@echo off
cd /d "%~dp0"
python mock_server\mock_central.py %*
pause
