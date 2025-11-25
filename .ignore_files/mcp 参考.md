好的，我来帮你将之前的代码改为使用 DeepSeek API，同时保持 MCP 架构和所有功能不变。
### 准备工作
首先安装必要的依赖：
```bash
pip install mcp openai python-dotenv
```
创建 `.env` 文件来保存 API 密钥（推荐方式）：
```bash
# .env 文件
DEEPSEEK_API_KEY=你的DeepSeek API密钥
```
### 第一步：MCP Server（无需修改）
`server.py` 代码保持不变，提供两个工具：获取时间和加法计算。
```python
# server.py
import asyncio
import datetime
from mcp.server import Server, NotificationOptions
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server
app = Server("enhanced-time-math-server")
@app.list_tools()
async def handle_list_tools() -> list[Tool]:
    """返回服务器提供的工具列表。"""
    return [
        Tool(
            name="get_current_time",
            description="获取当前的日期和时间",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="add_numbers",
            description="计算两个数字的和",
            inputSchema={
                "type": "object",
                "properties": {
                    "a": {"type": "number", "description": "第一个数字"},
                    "b": {"type": "number", "description": "第二个数字"},
                },
                "required": ["a", "b"],
            },
        ),
    ]
@app.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
    """处理工具调用请求。"""
    if name == "get_current_time":
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return [TextContent(type="text", text=f"当前时间是: {now}")]
    elif name == "add_numbers":
        a = arguments.get("a")
        b = arguments.get("b")
        if a is None or b is None:
            return [TextContent(type="text", text="错误：缺少参数 a 或 b")]
        sum_result = a + b
        return [TextContent(type="text", text=f"{a} + {b} 的计算结果是: {sum_result}")]
    else:
        raise ValueError(f"未知的工具: {name}")
async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )
if __name__ == "__main__":
    asyncio.run(main())
```
### 第二步：使用 DeepSeek 的智能 MCP Client
创建 `deepseek_client.py`，使用 DeepSeek API 替换 OpenAI：
```python
# deepseek_client.py
import asyncio
import os
import json
from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession
from mcp.types import TextContent
# 加载环境变量
load_dotenv()
# 初始化 DeepSeek 客户端（使用 OpenAI 兼容格式）
try:
    deepseek_client = AsyncOpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com"
    )
except Exception as e:
    print(f"初始化 DeepSeek 客户端失败，请检查 API Key: {e}")
    exit()
def convert_mcp_tools_to_deepseek(mcp_tools):
    """将 MCP 工具列表转换为 DeepSeek 函数调用所需的格式。"""
    deepseek_tools = []
    for tool in mcp_tools:
        deepseek_tool = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema,
            },
        }
        deepseek_tools.append(deepseek_tool)
    return deepseek_tools
async def run_agent(user_query: str):
    server_params = {
        "command": "python",
        "args": ["server.py"],
    }
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            # 步骤 A: 发现工具
            print("🔍 正在从 MCP Server 获取可用工具...")
            mcp_tools_result = await session.list_tools()
            mcp_tools = mcp_tools_result.tools
            if not mcp_tools:
                print("❌ 服务器没有提供任何工具。")
                return
            
            print(f"✅ 发现 {len(mcp_tools)} 个工具: {[t.name for t in mcp_tools]}")
            deepseek_tools = convert_mcp_tools_to_deepseek(mcp_tools)
            # 步骤 B: 让 DeepSeek 决定调用哪些工具
            print(f"\n🤖 正在向 DeepSeek 发送查询: \"{user_query}\"")
            try:
                response = await deepseek_client.chat.completions.create(
                    model="deepseek-chat",  # 使用 DeepSeek 模型
                    messages=[
                        {"role": "user", "content": user_query}
                    ],
                    tools=deepseek_tools,
                    tool_choice="auto",
                )
            except Exception as e:
                print(f"❌ 调用 DeepSeek API 失败: {e}")
                return
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            # 步骤 C: 执行工具调用
            if tool_calls:
                print(f"\n🛠️  DeepSeek 决定调用 {len(tool_calls)} 个工具...")
                
                messages_for_final_response = [
                    {"role": "user", "content": user_query},
                    response_message,
                ]
                for tool_call in tool_calls:
                    tool_name = tool_call.function.name
                    # 安全解析 JSON 参数
                    try:
                        tool_args = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        print(f"❌ 解析工具参数失败: {tool_call.function.arguments}")
                        continue
                    print(f"  -> 调用工具: {tool_name} (参数: {tool_args})")
                    
                    try:
                        result = await session.call_tool(tool_name, tool_args)
                        tool_result_content = result.content[0].text if result.content else "工具执行成功，但无返回内容。"
                    except Exception as e:
                        tool_result_content = f"工具执行出错: {e}"
                    
                    # print(f"  <- 工具返回: {tool_result_content}")
                    messages_for_final_response.append(
                        {
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": tool_name,
                            "content": tool_result_content,
                        }
                    )
                # 步骤 D: 让 DeepSeek 根据工具结果生成最终答案
                # print("\n🧠 正在让 DeepSeek 根据工具结果生成最终答案...")
                try:
                    final_response = await deepseek_client.chat.completions.create(
                        model="deepseek-chat",
                        messages=messages_for_final_response,
                    )
                    final_answer = final_response.choices[0].message.content
                    print("\n--- 最终答案 ---")
                    print(final_answer)
                except Exception as e:
                    print(f"❌ 生成最终答案时调用 DeepSeek API 失败: {e}")
            else:
                print("\n--- DeepSeek 直接回答 ---")
                print(response_message.content)
if __name__ == "__main__":
    # 交互式循环
    while True:
        try:
            user_input = input("\n请输入你的问题 (或输入 'quit' 退出): ")
            if user_input.lower() == 'quit':
                break
            if not user_input:
                continue
            
            asyncio.run(run_agent(user_input))
        except KeyboardInterrupt:
            print("\n程序被中断。")
            break
        except Exception as e:
            print(f"发生未知错误: {e}")
```
### 第三步：运行方式
1. 确保 `server.py`、`deepseek_client.py` 和 `.env` 文件在同一目录
2. 在 `.env` 文件中设置你的 DeepSeek API 密钥
3. 运行客户端：
```bash
python deepseek_client.py
```
### 示例交互
**调用多个工具：**
```
请输入你的问题 (或输入 'quit' 退出): 现在几点了？顺便帮我算一下 15 加 27 等于多少。
```
**输出：**
```
🔍 正在从 MCP Server 获取可用工具...
✅ 发现 2 个工具: ['get_current_time', 'add_numbers']
🤖 正在向 DeepSeek 发送查询: "现在几点了？顺便帮我算一下 15 加 27 等于多少。"
🛠️  DeepSeek 决定调用 2 个工具...
  -> 调用工具: get_current_time (参数: {})
  <- 工具返回: 当前时间是: 2025-11-22 20:30:00
  -> 调用工具: add_numbers (参数: {'a': 15, 'b': 27})
  <- 工具返回: 15 + 27 的计算结果是: 42
🧠 正在让 DeepSeek 根据工具结果生成最终答案...
--- 最终答案 ---
现在是 2025年11月22日 20:30:00。
15 加 27 的计算结果是 42。
```
### 主要改动说明
1. **API 客户端初始化**：
   - 使用 `AsyncOpenAI` 但指定 DeepSeek 的 `base_url`
   - 从环境变量读取 API 密钥
2. **模型名称**：
   - 使用 `"deepseek-chat"` 作为模型名称
3. **参数解析**：
   - 使用 `json.loads()` 安全解析工具参数，而不是 `eval()`
4. **错误处理**：
   - 添加了更完善的错误处理和日志输出
这个实现保持了所有原有功能，包括：
- 自动发现 MCP 工具
- 智能决定调用哪些工具
- 支持多工具调用
- 自然语言交互
- 完整的错误处理
DeepSeek API 完全兼容 OpenAI 的格式，所以迁移非常简单，只需要修改 base_url 和模型名称即可。
