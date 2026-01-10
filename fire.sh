#!/bin/bash

# ==========================================
# 核心修复：切换到脚本所在的目录 (防止找不到文件的错误)
# ==========================================
cd "$(dirname "$0")"

echo "========================================================"
echo "        🚗 智能停车系统启动脚本 "
echo "========================================================"
echo ""

# 1. 检查 Python3
echo "[1/4] 正在检查 Python 环境..."
if ! command -v python3 &> /dev/null; then
    echo -e "\033[31m[错误] 未找到 Python3！请先安装 Python。\033[0m"
    exit 1
fi
echo "[OK] Python 环境正常。"
echo ""

# 2. 注入防崩溃补丁 (解决一些库的冲突报错)
echo "[2/4] 正在应用环境补丁..."
export KMP_DUPLICATE_LIB_OK=TRUE
export OMP_NUM_THREADS=1
echo "[OK] 补丁已应用。"
echo ""

# 3. 智能安装流程
echo "[3/4] 正在验证依赖库..."

# 检查 torch 是否能正常导入
python3 -c "import torch" > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "[OK] Torch 运行正常，跳过安装。"
else
    echo -e "\033[33m[提示] Torch 缺失或损坏，开始自动修复...\033[0m"
    
    # 步骤 A: 安装逻辑库
    echo "    步骤 A: 正在安装业务逻辑库..."
    pip3 install ultralytics flask pillow opencv-python-headless hyperlpr3 rapidocr_onnxruntime -i https://pypi.tuna.tsinghua.edu.cn/simple

    # 步骤 B: 卸载可能存在的 GPU 版 Torch (防止环境冲突)
    echo "    步骤 B: 正在清理不兼容组件..."
    pip3 uninstall -y torch torchvision torchaudio

    # 步骤 C: 安装 CPU 版 Torch (服务器专用)
    echo "    步骤 C: 正在安装 CPU 核心引擎 (最后一步)..."
    pip3 install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

    echo "[OK] 修复完成！"
fi

# ========================================================
# 启动程序
# ========================================================
echo ""
echo "[4/4] 正在启动后端服务..."
echo "--------------------------------------------------------"
# 注意：在服务器上，必须监听 0.0.0.0 才能被外网访问
echo "服务正在启动..."
echo "启动成功后，请访问: https://175.178.165.140:5000"
echo "--------------------------------------------------------"
echo ""

# 启动 Python 应用
python3 app.py