#!/bin/bash

# Med-Aider2 智能体系统启动脚本

echo "=========================================="
echo "Med-Aider2 智能体系统启动"
echo "=========================================="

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

# 检查依赖是否已安装
if ! python -c "import langchain_openai" &> /dev/null; then
    echo "安装依赖..."
    pip install -r requirements.txt
else
    echo "依赖已安装"
fi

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

# 检查端口是否可用，如果被占用则停止占用进程
find_available_port() {
    local port=8000
    if lsof -i :$port &>/dev/null; then
        echo "端口 $port 被占用，停止占用进程..." >&2
        pkill -f "uvicorn.*$port" || true
        sleep 1
        # 再次检查是否仍然被占用
        if lsof -i :$port &>/dev/null; then
            echo "无法停止占用进程，尝试端口 $((port+1))" >&2
            port=$((port+1))
        else
            echo "端口 $port 已释放" >&2
        fi
    fi
    echo $port
}

AVAILABLE_PORT=$(find_available_port)

# 启动服务器
echo "启动API服务器..."
echo "服务器将在 http://localhost:$AVAILABLE_PORT 运行"
echo "API文档: http://localhost:$AVAILABLE_PORT/docs"
echo ""
echo "在另一个终端中运行以下命令测试CLI:"
echo "source $VENV_PATH/bin/activate && python -m src.cli --api-url http://localhost:$AVAILABLE_PORT interactive"
echo ""
echo "按 Ctrl+C 停止服务器"

python -c "import uvicorn; uvicorn.run('src.api:app', host='0.0.0.0', port=$AVAILABLE_PORT, reload=True)"
