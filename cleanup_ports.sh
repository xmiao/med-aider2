#!/bin/bash

# Med-Aider2 端口清理脚本
# 用于清理可能占用的端口进程

# 默认只清理 Med-Aider2 相关进程
FORCE_CLEAN=false

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        -f|--force)
            FORCE_CLEAN=true
            shift
            ;;
        -h|--help)
            echo "用法: $0 [-f|--force]"
            echo "  -f, --force    强制清理所有占用端口的进程（包括非 Med-Aider2 进程）"
            echo "  -h, --help     显示此帮助信息"
            exit 0
            ;;
        *)
            echo "未知参数: $1"
            echo "使用 -h 查看帮助信息"
            exit 1
            ;;
    esac
done

echo "=========================================="
echo "Med-Aider2 端口清理工具"
echo "=========================================="

# 定义要清理的端口范围
PORTS=(8000 8001 8002 8003 8004 8005 8006 8007 8008 8009 8010)

echo "正在检查并清理占用端口..."

for port in "${PORTS[@]}"; do
    if lsof -i :$port &>/dev/null; then
        echo "端口 $port 被占用，正在清理..."
        
        # 获取占用端口的进程ID
        pids=$(lsof -ti:$port)
        
        for pid in $pids; do
            # 获取进程详细信息
            process_info=$(ps -p $pid -o pid,command= 2>/dev/null)
            
            # 检查是否是当前项目的相关进程
            if echo "$process_info" | grep -q "uvicorn\|python.*src.api\|python.*main.py"; then
                echo "  - 停止进程 PID=$pid (Med-Aider2 相关进程)"
                kill $pid 2>/dev/null
                sleep 1
                
                # 如果进程仍在运行，强制停止
                if ps -p $pid &>/dev/null; then
                    echo "  - 强制停止进程 PID=$pid"
                    kill -9 $pid 2>/dev/null
                fi
            else
                echo "  - 端口 $port 被其他进程占用 (PID=$pid):"
                echo "    $process_info"
                
                if [ "$FORCE_CLEAN" = true ]; then
                    echo "    (强制清理非 Med-Aider2 进程)"
                    kill $pid 2>/dev/null
                    sleep 1
                    
                    # 如果进程仍在运行，强制停止
                    if ps -p $pid &>/dev/null; then
                        echo "    (强制停止进程 PID=$pid)"
                        kill -9 $pid 2>/dev/null
                    fi
                else
                    echo "    (非 Med-Aider2 进程，跳过清理)"
                fi
            fi
        done
        
        # 再次检查端口是否已释放
        if ! lsof -i :$port &>/dev/null; then
            echo "  ✓ 端口 $port 已成功释放"
        else
            echo "  ⚠ 端口 $port 仍然被占用"
        fi
    else
        echo "端口 $port 可用"
    fi
done

echo ""
echo "端口清理完成！"
echo "现在可以运行: bash start_server.sh"
echo "=========================================="
