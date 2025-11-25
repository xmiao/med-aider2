#!/bin/bash

# Med-Aider2 统一启动脚本

echo "=========================================="
echo "Med-Aider2 智能体系统启动"
echo "=========================================="

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3，请先安装Python3"
    exit 1
fi

# 智能选择虚拟环境
if [ -d ".venv" ]; then
    echo "使用 .venv 虚拟环境..."
    VENV_PATH=".venv"
else
    echo "创建虚拟环境..."
    python3 -m venv .venv
    VENV_PATH=".venv"
fi

# 激活虚拟环境
echo "激活虚拟环境..."
source $VENV_PATH/bin/activate

# 设置端口
PORT=8000

uvicorn src.core.aider2_service:app --port 8000 --reload
