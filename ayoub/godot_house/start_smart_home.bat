@echo off
rem Starts the real smart home (central app + 11 device windows).
rem In the team repo this folder is ayoub\godot_house, so run_all.py is one level up.
cd /d "%~dp0"
if exist "..\run_all.py" (
    cd ..
) else (
    cd iot_app
)
python run_all.py %*
pause
