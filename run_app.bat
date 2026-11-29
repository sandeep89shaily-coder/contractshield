@echo off
title ContractShield
echo Starting ContractShield...

:: 1. Navigate to the folder where this bat file is located
cd /d "%~dp0"

:: 2. Activate the virtual environment if one exists
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else (
    echo [INFO] No virtual environment found. Using global Python.
)

:: 3. Run the Streamlit app.
::    The Word add-in's local service starts inside the app itself
::    on 127.0.0.1:8733, so keep this window open while using Word.
streamlit run app.py

pause
