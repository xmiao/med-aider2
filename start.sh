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

# 检查依赖是否已安装
if ! python -c "import langchain_openai" &> /dev/null; then
    echo "安装依赖..."
    pip install -r requirements.txt
else
    echo "依赖已安装"
fi

# 函数：检查并杀死占用端口的进程
kill_port_process() {
    local port=$1
    local service_name=$2
    
    echo "检查 $service_name 端口 $port 是否被占用..."
    
    # 查找占用端口的进程
    local pid=$(lsof -ti:$port 2>/dev/null)
    
    if [ ! -z "$pid" ]; then
        echo "端口 $port 被进程 $pid 占用，正在杀死进程..."
        kill -9 $pid 2>/dev/null
        sleep 2
        
        # 再次检查是否成功杀死
        if lsof -ti:$port &>/dev/null; then
            echo "警告: 无法杀死占用端口 $port 的进程，尝试使用其他端口"
            return 1
        else
            echo "✅ 成功释放端口 $port"
        fi
    else
        echo "✅ 端口 $port 可用"
    fi
    return 0
}

# 函数：检查服务健康状态
check_service_health() {
    local port=$1
    local service_name=$2
    local max_attempts=15
    local attempt=1
    
    echo "检查 $service_name 健康状态..."
    
    while [ $attempt -le $max_attempts ]; do
        if curl -s http://localhost:$port/health > /dev/null; then
            # 额外检查健康响应内容
            health_response=$(curl -s http://localhost:$port/health)
            if echo "$health_response" | grep -q '"status":"healthy"'; then
                echo "✅ $service_name 健康检查通过"
                return 0
            fi
        fi
        
        echo "等待 $service_name 启动... ($attempt/$max_attempts)"
        sleep 2
        attempt=$((attempt + 1))
    done
    
    echo "❌ $service_name 健康检查失败"
    return 1
}

# 设置端口
AIDER2_PORT=8000
EMR_SYS_PORT=8001

# 检查并释放端口
kill_port_process $AIDER2_PORT "Med-Aider2"
kill_port_process $EMR_SYS_PORT "EMR系统"

echo ""
echo "=========================================="
echo "启动 Med-Aider2 系统..."
echo "=========================================="

# 启动 Med-Aider2 系统
echo "启动 Med-Aider2 API 服务器 (端口: $AIDER2_PORT)..."
export PORT=$AIDER2_PORT
python main.py &

# 等待服务器启动
echo "等待 Med-Aider2 服务器启动..."
sleep 3

# 检查 Med-Aider2 服务器是否启动成功
if check_service_health $AIDER2_PORT "Med-Aider2"; then
    echo "✅ Med-Aider2 服务器启动成功: http://localhost:$AIDER2_PORT"
else
    echo "❌ Med-Aider2 服务器启动失败"
    exit 1
fi

echo ""
echo "=========================================="
echo "启动 EMR 系统..."
echo "=========================================="

# 启动 EMR 系统
echo "启动 EMR 系统 (端口: $EMR_SYS_PORT)..."
cd emr_sys
export PORT=$EMR_SYS_PORT
python start_service.py &

# 等待 EMR 系统启动
echo "等待 EMR 系统启动..."
sleep 3

# 检查 EMR 系统是否启动成功
if check_service_health $EMR_SYS_PORT "EMR系统"; then
    echo "✅ EMR 系统启动成功: http://localhost:$EMR_SYS_PORT"
else
    echo "❌ EMR 系统启动失败"
    exit 1
fi

cd ..

echo ""
echo "=========================================="
echo "系统启动完成!"
echo "=========================================="
echo ""
echo "✅ Med-Aider2 智能体系统: http://localhost:$AIDER2_PORT"
echo "✅ EMR 电子病历系统: http://localhost:$EMR_SYS_PORT"
echo ""
echo "API文档:"
echo "- Med-Aider2: http://localhost:$AIDER2_PORT/docs"
echo "- EMR 系统: http://localhost:$EMR_SYS_PORT/docs"
echo ""
echo "测试CLI:"
echo "source $VENV_PATH/bin/activate && python -m src.core.cli interactive"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 等待用户中断
wait
