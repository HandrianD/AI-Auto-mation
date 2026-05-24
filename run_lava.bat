@echo off
title L.A.V.A. Server Setup ^& Launcher
color 0B
echo =====================================================================
echo           L.A.V.A. - Local AI Video Automation Suite
echo           Optimized for Ryzen 3700X ^& GTX 1070 Ti (8GB)
echo =====================================================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo ERROR: Python is not installed or not added to your Windows PATH.
    echo Please install Python 3.10+ from python.org and check "Add to PATH".
    pause
    exit /b
)

:: Ensure we are in the correct workspace directory (dynamically detects location)
cd /d "%~dp0"

:: Create local virtual environment if it doesn't exist
if not exist .venv (
    echo [1/4] Creating local virtual environment .venv...
    python -m venv .venv
    if %errorlevel% neq 0 (
        color 0C
        echo ERROR: Failed to create Python virtual environment.
        pause
        exit /b
    )
)

:: Activate the virtual environment
echo [2/4] Activating virtual environment...
call .venv\Scripts\activate.bat

:: Install python requirements
echo [3/4] Checking and installing Python dependencies (this might take a few minutes on first run)...
python -m pip install --upgrade pip

:: Only install Torch with CUDA if not already present or if CUDA is not available in current install
python -c "import torch; assert torch.cuda.is_available()" >nul 2>&1
if %errorlevel% neq 0 (
    echo PyTorch with CUDA not detected or needs reinstall. Installing...
    pip uninstall -y torch torchvision
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
) else (
    echo PyTorch with CUDA is already installed. Skipping reinstall!
)

:: Prevent onnxruntime conflicts (onnxruntime-gpu is needed, standard onnxruntime causes issues)
python -c "import onnxruntime; import os; assert 'gpu' in onnxruntime.get_device().lower()" >nul 2>&1
if %errorlevel% neq 0 (
    pip show onnxruntime >nul 2>&1
    if %errorlevel% == 0 (
        echo Uninstalling CPU-only onnxruntime to prevent conflicts...
        pip uninstall -y onnxruntime
    )
)

pip install -r requirements.txt
if %errorlevel% neq 0 (
    color 0C
    echo WARNING: Some packages failed to install. We will attempt to run anyway.
)

:: Install playwright chromium binary
echo [4/4] Activating Playwright browser uploader framework...
playwright install chromium
if %errorlevel% neq 0 (
    echo WARNING: Playwright driver installation failed. Posting might not work.
)

:: Run local LLM auto-diagnostics and installer
echo [5/5] Checking local LLM (Ollama) setup...
python core\setup_check.py
if %errorlevel% neq 0 (
    color 0E
    echo WARNING: Local LLM setup encountered an issue. 
    echo Ensure Ollama is running manually if the automation cannot build scripts.
    pause
)

echo.
echo =====================================================================
echo SUCCESS: Environment setup complete!
echo =====================================================================
echo.
echo Launching local FastAPI Web Server...
echo Launching your web browser to the L.A.V.A. Control Dashboard...
echo.

:: Start server (blocks terminal window so they can watch live CPU/GPU offload logs)
python main.py

pause
