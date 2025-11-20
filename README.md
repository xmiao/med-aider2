# Med-Aider2 智能体系统

基于 LangChain 构建的医疗助手智能体系统，提供 RESTful API 和命令行界面。

## 功能特性

- 🤖 基于 LangChain 的智能对话代理
- 🌐 RESTful API 接口，支持外部调用
- 💻 美观的命令行交互界面
- 🧠 对话记忆管理
- 🛠️ 可扩展的工具系统
- ⚡ 基于 FastAPI 的高性能服务

## 系统架构

```
Med-Aider2/
├── src/
│   ├── config.py      # 配置管理
│   ├── agent.py       # 智能体核心
│   ├── api.py         # RESTful API
│   └── cli.py         # 命令行界面
├── main.py            # 主启动脚本
├── requirements.txt   # 依赖包
└── README.md         # 说明文档
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制环境变量模板并配置您的 OpenAI API 密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
OPENAI_API_KEY=your_openai_api_key_here
HOST=0.0.0.0
PORT=8000
AGENT_MODEL=gpt-3.5-turbo
AGENT_TEMPERATURE=0.7
MAX_TOKENS=1000
```

### 3. 启动 API 服务器

```bash
python main.py
```

服务器将在 http://localhost:8000 启动，API 文档可在 http://localhost:8000/docs 查看。

### 4. 使用命令行界面

在另一个终端中，使用 CLI 与智能体交互：

```bash
# 进入交互模式
python -m src.cli interactive

# 发送单条消息
python -m src.cli chat "你好，我最近有点头疼"

# 检查系统状态
python -m src.cli status

# 清除对话记忆
python -m src.cli clear
```

## API 接口

### 健康检查
```http
GET /health
```

### 与智能体对话
```http
POST /chat
Content-Type: application/json

{
  "message": "你好，我最近有点头疼",
  "session_id": "user123"
}
```

### 清除对话记忆
```http
POST /memory/clear
Content-Type: application/json

{
  "session_id": "user123"
}
```

### 获取配置信息
```http
GET /config
```

## 命令行使用

### 交互模式
```bash
python -m src.cli interactive
```

在交互模式中可以使用以下命令：
- `quit` / `exit` / `退出` - 退出程序
- `clear` / `清除` - 清除对话记忆
- `help` / `帮助` - 显示帮助信息

### 单次对话
```bash
python -m src.cli chat "计算我的BMI，体重70kg，身高175cm"
```

### 系统状态
```bash
python -m src.cli status
```

### 自定义 API 地址
```bash
python -m src.cli --api-url http://your-server:8000 interactive
```

## 智能体工具

系统内置以下工具：

1. **search_medical_info** - 搜索医疗信息
2. **calculate_bmi** - 计算 BMI 指数
3. **get_drug_info** - 获取药物信息

## 开发指南

### 添加新工具

在 `src/agent.py` 中的 `_initialize_tools` 方法中添加新工具：

```python
def my_new_tool(param: str) -> str:
    """工具描述"""
    return f"处理结果: {param}"

tools.append(
    Tool(
        name="my_new_tool",
        func=my_new_tool,
        description="新工具的描述"
    )
)
```

### 修改系统提示

在 `src/config.py` 中修改 `SYSTEM_PROMPT` 来改变智能体的行为。

## 部署说明

### 生产环境部署

1. 设置适当的环境变量
2. 使用生产级 WSGI 服务器（如 Gunicorn）
3. 配置反向代理（如 Nginx）
4. 设置 SSL 证书

### Docker 部署

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD ["python", "main.py"]
```

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！
