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
    local max_port=8010
    
    while [ $port -le $max_port ]; do
        if lsof -i :$port &>/dev/null; then
            echo "端口 $port 被占用，尝试释放进程..." >&2
            
            # 获取占用端口的进程信息
            local pid=$(lsof -ti:$port)
            if [ ! -z "$pid" ]; then
                echo "找到占用端口 $port 的进程: PID=$pid" >&2
                
                # 检查是否是当前项目的进程
                local process_info=$(ps -p $pid -o command= 2>/dev/null)
                if echo "$process_info" | grep -q "uvicorn\|python.*src.api\|python.*main.py"; then
                    echo "停止当前项目的进程 (PID=$pid)..." >&2
                    kill $pid 2>/dev/null
                    sleep 2
                    
                    # 检查进程是否已停止
                    if ps -p $pid &>/dev/null; then
                        echo "进程仍在运行，强制停止..." >&2
                        kill -9 $pid 2>/dev/null
                        sleep 1
                    fi
                    
                    # 再次检查端口是否可用
                    if ! lsof -i :$port &>/dev/null; then
                        echo "端口 $port 已成功释放" >&2
                        break
                    else
                        echo "无法释放端口 $port，尝试下一个端口" >&2
                        port=$((port+1))
                    fi
                else
                    echo "端口 $port 被其他进程占用，尝试下一个端口" >&2
                    port=$((port+1))
                fi
            else
                echo "无法获取占用端口的进程信息，尝试下一个端口" >&2
                port=$((port+1))
            fi
        else
            echo "端口 $port 可用" >&2
            break
        fi
    done
    
    if [ $port -gt $max_port ]; then
        echo "错误: 在端口范围 8000-$max_port 内找不到可用端口" >&2
        exit 1
    fi
    
    echo $port
}

AVAILABLE_PORT=$(find_available_port)

# 特别处理端口8001的情况
if [ "$AVAILABLE_PORT" = "8001" ]; then
    echo "注意: 使用端口 8001，如果之前有进程占用，请确保已完全停止"
fi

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
