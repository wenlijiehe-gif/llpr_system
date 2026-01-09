#!/bin/bash

# ==========================================
# 核心修复：切换到脚本所在的目录 (对应 Windows 的 cd /d %~dp0)
# ==========================================
cd "$(dirname "$0")"

echo "========================================================"
echo "        🚗 停车系统 "
echo "========================================================"
echo ""

# 1. 检查 Python3
echo "[1/4] Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo -e "\033[31m[ERROR] Python3 not found!\033[0m"
    exit 1
fi
echo "[OK] Python is ready."
echo ""

# 2. 注入防崩溃补丁 (对应 set KMP_DUPLICATE_LIB_OK=TRUE)
echo "[2/4] Applying Environment Patches..."
export KMP_DUPLICATE_LIB_OK=TRUE
export OMP_NUM_THREADS=1
echo "[OK] Patches applied."
echo ""

# 3. 智能安装流程
echo "[3/4] Verifying Dependencies..."

# 检查 torch 是否能正常导入
python3 -c "import torch" > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "[OK] Torch works fine. Skipping installation."
else
    echo -e "\033[33m[INFO] Torch is broken or missing. Starting repair...\033[0m"
    
    # 步骤 A: 安装逻辑库
    echo "    Step A: Installing logic libraries..."
    pip3 install ultralytics flask pillow opencv-python-headless hyperlpr3 rapidocr_onnxruntime -i https://pypi.tuna.tsinghua.edu.cn/simple

    # 步骤 B: 卸载可能存在的 GPU 版 Torch (Linux下也要清理，防止冲突)
    echo "    Step B: Removing incompatible components..."
    pip3 uninstall -y torch torchvision torchaudio

    # 步骤 C: 安装 CPU 版 Torch (Linux服务器通常没有显卡，必须用这个)
    echo "    Step C: Installing CPU Engine (Final)..."
    pip3 install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

    echo "[OK] Repair complete!"
fi

# ========================================================
# 启动程序
# ========================================================
echo ""
echo "[4/4] Starting Backend Service..."
echo "--------------------------------------------------------"
# 注意：在服务器上，必须监听 0.0.0.0 才能被外网访问
echo "Service is starting..."
echo "If successful, access via: http://175.178.165.140:5000"
echo "--------------------------------------------------------"
echo ""

# 启动 Python 应用
python3 app.py