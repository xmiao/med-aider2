from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI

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


