@echo off
cd /d %~dp0
chcp 65001 >nul
title Car Parking System - Auto Fix & Run
color 0A

echo ========================================================
echo        全能修复启动脚本 (自动修环境 + 启动)
echo ========================================================
echo.

:: ========================================================
:: 第一步：修复 C++ 运行库 (解决 WinError 1114 / c10.dll 报错)
:: ========================================================
echo [1/3] 正在检查系统组件...

:: 使用 PowerShell 下载 (比 curl 更稳定，不会乱码)
echo        正在从微软官网下载修复包...
powershell -Command "try { Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile 'vc_redist.x64.exe' -ErrorAction Stop } catch { exit 1 }"

if not exist vc_redist.x64.exe (
    color 0E
    echo [警告] 下载失败，可能是网络问题。
    echo        尝试跳过此步，直接进入环境配置...
) else (
    echo        下载成功！正在静默安装...
    echo        (如果弹出窗口请点击“是”，安装过程不会显示界面)
    start /wait vc_redist.x64.exe /install /passive /norestart
    del vc_redist.x64.exe
    echo [完成] 系统组件修复完毕。
)
echo.

:: ========================================================
:: 第二步：Python 环境修复 (强制 CPU 模式，最稳定)
:: ========================================================
echo [2/3] 正在配置 Python 环境...

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python！
    pause
    exit
)

:: 注入防崩溃补丁
set KMP_DUPLICATE_LIB_OK=TRUE
set OMP_NUM_THREADS=1

:: 既然之前的环境可能有问题，直接覆盖安装最稳的 CPU 版
echo        正在安装依赖库 (CPU 纯净版)...
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install ultralytics flask pillow opencv-python hyperlpr3 rapidocr_onnxruntime --no-deps

echo.

:: ========================================================
:: 第三步：启动程序
:: ========================================================
echo [3/3] 正在启动系统...
echo --------------------------------------------------------
echo 服务地址: http://127.0.0.1:5000
echo --------------------------------------------------------
echo.

python app.py

:: 如果依然报错，暂停查看
if %errorlevel% neq 0 (
    color 0C
    echo.
    echo ========================================================
    echo [严重错误] 程序无法启动！
    echo 1. 请尝试【重启电脑】(因为刚才安装了 C++ 组件)
    echo 2. 重启后再次运行此脚本
    echo ========================================================
    pause
)
pause