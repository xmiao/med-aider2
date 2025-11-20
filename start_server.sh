#!/bin/bash

# Med-Aider2 智能体系统启动脚本

echo "=========================================="
echo "Med-Aider2 智能体系统启动"
echo "=========================================="

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
echo "激活虚拟环境..."
source venv/bin/activate

# 安装依赖
echo "安装依赖..."
pip install -r requirements.txt

# 检查环境变量
if [ ! -f ".env" ]; then
    echo "创建环境变量文件..."
    cp .env.example .env
    echo "请编辑 .env 文件并设置您的 OPENAI_API_KEY"
    exit 1
fi

# 检查API密钥
if grep -q "your_openai_api_key_here" .env; then
    echo "警告: 请编辑 .env 文件并设置您的 OPENAI_API_KEY"
    echo "然后重新运行此脚本"
    exit 1
fi

# 启动服务器
echo "启动API服务器..."
echo "服务器将在 http://localhost:8000 运行"
echo "API文档: http://localhost:8000/docs"
echo ""
echo "在另一个终端中运行以下命令测试CLI:"
echo "source venv/bin/activate && python -m src.cli interactive"
echo ""
echo "按 Ctrl+C 停止服务器"

python main.py
