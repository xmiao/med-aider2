#!/bin/bash

# Med-Aider2 快速启动脚本
# 使用端口: 8001

echo "=========================================="
echo "Med-Aider2 快速启动"
echo "=========================================="
echo "服务器将在端口 8001 启动"
echo "访问地址: http://localhost:8001"
echo "API文档: http://localhost:8001/docs"
echo "=========================================="

# 设置环境变量
export PORT=8001

# 启动服务器
python3 main.py
