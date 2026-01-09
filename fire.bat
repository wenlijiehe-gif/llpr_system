@echo off
:: ==========================================
:: 核心修复：切换到脚本所在的目录
:: ==========================================
cd /d %~dp0

:: 设置编码
chcp 65001 >nul
title 🚗 停车系统
color 0A

echo ========================================================
echo        🚗 停车系统
echo ========================================================
echo.

:: 1. 检查 Python
echo [1/4] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Python not found!
    pause
    exit
)
echo [OK] Python is ready.
echo.

:: 2. 注入防崩溃补丁 (专门解决 WinError 1114)
echo [2/4] Applying Environment Patches...
set KMP_DUPLICATE_LIB_OK=TRUE
set OMP_NUM_THREADS=1
echo [OK] Patches applied.
echo.

:: 3. 智能安装流程 (倒序修复法)
echo [3/4] Verifying Dependencies...

:: 先测试 torch 能不能用
python -c "import torch" >nul 2>&1
if %errorlevel% equ 0 (
    echo [OK] Torch works fine. Skipping installation.
    goto START_APP
)

echo [INFO] Torch is broken or missing. Starting repair...
color 0E

:: =======================================================
:: 步骤 A: 先安装 ultralytics (让它把该装的都装了)
:: =======================================================
echo.
echo     Step A: Installing logic libraries...
pip install ultralytics flask pillow opencv-python hyperlpr3 rapidocr_onnxruntime -i https://pypi.tuna.tsinghua.edu.cn/simple

:: =======================================================
:: 步骤 B: 外科手术 - 剔除可能混入的 GPU 版 Torch
:: =======================================================
echo.
echo     Step B: Removing incompatible components...
pip uninstall -y torch torchvision torchaudio

:: =======================================================
:: 步骤 C: 植入稳如泰山的 CPU 版 Torch
:: =======================================================
echo.
echo     Step C: Installing CPU Engine (Final)...
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

color 0A
echo.
echo [OK] Repair complete!
goto START_APP

:: ========================================================
:: 启动程序
:: ========================================================
:START_APP
echo.
echo [4/4] Starting Backend Service...
echo.
echo --------------------------------------------------------
echo Service URL: http://127.0.0.1:5000
echo DO NOT CLOSE THIS WINDOW!
echo --------------------------------------------------------
echo.

python app.py

:: 报错暂停
color 0C
echo.
echo ========================================================
echo [ERROR] Program stopped!
echo ========================================================
pause