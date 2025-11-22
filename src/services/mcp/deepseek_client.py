"""
DeepSeek MCP 客户端
使用 DeepSeek API 替代 OpenAI，同时保持 MCP 架构
"""

import asyncio
import os
import json
import logging
import aiohttp
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession
from mcp.types import TextContent, Tool

from src.core.config import config
from src.agents.clinical_agent import agent_instance

logger = logging.getLogger(__name__)

# 加载环境变量
load_dotenv()

# 延迟初始化 DeepSeek 客户端
deepseek_client = None

# EMR HTTP API 配置
EMR_API_BASE_URL = os.getenv("EMR_API_BASE_URL", "http://localhost:8001")


class EMRHTTPClient:
    """EMR HTTP API 客户端类"""
    
    def __init__(self, base_url: str = EMR_API_BASE_URL):
        """初始化 EMR HTTP 客户端"""
        self.base_url = base_url
        self.session = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """获取或创建 aiohttp 会话"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def call_api(self, endpoint: str, method: str = "GET", params: Dict = None, data: Dict = None) -> Dict[str, Any]:
        """调用 EMR API"""
        try:
            session = await self._get_session()
            url = f"{self.base_url}{endpoint}"
            
            logger.info(f"🌐 调用 EMR API: {method} {url}")
            
            if method.upper() == "GET":
                async with session.get(url, params=params) as response:
                    result = await response.json()
            elif method.upper() == "POST":
                async with session.post(url, json=data) as response:
                    result = await response.json()
            else:
                raise ValueError(f"不支持的 HTTP 方法: {method}")
            
            logger.info(f"✅ EMR API 调用成功: {endpoint}")
            return result
            
        except Exception as e:
            logger.error(f"❌ EMR API 调用失败 {endpoint}: {e}")
            return {"success": False, "error": f"API 调用失败: {e}"}
    
    async def get_available_patients(self) -> List[str]:
        """获取可用患者列表"""
        result = await self.call_api("/patients")
        if result.get("success"):
            return result.get("patients", [])
        return []
    
    async def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者完整病历"""
        return await self.call_api(f"/patients/{patient_id}")
    
    async def get_emr_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
        """获取 EMR 页面上下文"""
        return await self.call_api(f"/patients/{patient_id}/context", params={"page_type": page_type})
    
    async def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """根据症状搜索患者"""
        return await self.call_api("/patients/search", method="POST", data={"symptoms": symptoms})
    
    async def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """获取患者病史"""
        return await self.call_api(f"/patients/{patient_id}/history")
    
    async def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """获取患者治疗计划"""
        return await self.call_api(f"/patients/{patient_id}/treatment")
    
    async def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        return await self.call_api("/health")
    
    async def close(self):
        """关闭连接"""
        if self.session and not self.session.closed:
            await self.session.close()


def get_deepseek_client():
    """获取 DeepSeek 客户端实例（延迟初始化）"""
    global deepseek_client
    if deepseek_client is None:
        try:
            # 验证配置
            config.validate_config()
            
            # 检查必要的配置项
            if not config.DEEPSEEK_API_KEY:
                raise ValueError("DEEPSEEK_API_KEY 未配置，请在 .env 文件中设置")
            
            if not config.DEEPSEEK_BASE_URL:
                raise ValueError("DEEPSEEK_BASE_URL 未配置，请在 .env 文件中设置")
            
            deepseek_client = AsyncOpenAI(
                api_key=config.DEEPSEEK_API_KEY,
                base_url=config.DEEPSEEK_BASE_URL
            )
            logger.info("✅ DeepSeek 客户端初始化成功")
        except Exception as e:
            logger.error(f"❌ 初始化 DeepSeek 客户端失败: {e}")
            raise
    return deepseek_client


def convert_mcp_tools_to_deepseek(mcp_tools: List[Tool]) -> List[Dict[str, Any]]:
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


class DeepSeekMCPClient:
    """DeepSeek MCP 客户端类"""
    
    def __init__(self, server_command: str = None, server_args: List[str] = None, use_http_api: bool = False):
        """初始化 DeepSeek MCP 客户端
        
        Args:
            server_command: MCP 服务器命令
            server_args: MCP 服务器参数
            use_http_api: 是否使用 HTTP API 模式
        """
        self.server_command = server_command or config.MCP_SERVER_COMMAND
        self.server_args = server_args or config.MCP_SERVER_ARGS.split()
        self.use_http_api = use_http_api
        self.session = None
        self.emr_http_client = None
        
        if self.use_http_api:
            self.emr_http_client = EMRHTTPClient()
    
    async def connect_to_server(self) -> bool:
        """连接到 MCP 服务器"""
        try:
            server_params = {
                "command": self.server_command,
                "args": self.server_args,
            }
            
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    self.session = session
                    await session.initialize()
                    logger.info("✅ 成功连接到 MCP 服务器")
                    return True
                    
        except Exception as e:
            logger.error(f"❌ 连接 MCP 服务器失败: {e}")
            return False
    
    async def get_available_tools(self) -> List[Tool]:
        """获取可用的 MCP 工具"""
        if not self.session:
            logger.error("❌ 未连接到 MCP 服务器")
            return []
        
        try:
            tools_result = await self.session.list_tools()
            return tools_result.tools
        except Exception as e:
            logger.error(f"❌ 获取工具列表失败: {e}")
            return []
    
    async def run_agent(self, user_query: str, session_id: str = "default") -> Dict[str, Any]:
        """运行智能体处理用户查询"""
        if not self.session:
            success = await self.connect_to_server()
            if not success:
                return {"success": False, "error": "无法连接到 MCP 服务器"}
        
        try:
            # 步骤 A: 发现工具
            logger.info("🔍 正在从 MCP Server 获取可用工具...")
            mcp_tools = await self.get_available_tools()
            
            if not mcp_tools:
                logger.warning("❌ 服务器没有提供任何工具。")
                return {"success": False, "error": "服务器没有提供任何工具"}
            
            logger.info(f"✅ 发现 {len(mcp_tools)} 个工具: {[t.name for t in mcp_tools]}")
            deepseek_tools = convert_mcp_tools_to_deepseek(mcp_tools)
            
            # 步骤 B: 让 DeepSeek 决定调用哪些工具
            logger.info(f"🤖 正在向 DeepSeek 发送查询: \"{user_query}\"")
            try:
                client = get_deepseek_client()
                response = await client.chat.completions.create(
                    model=config.AGENT_MODEL,
                    messages=[{"role": "user", "content": user_query}],
                    tools=deepseek_tools,
                    tool_choice="auto",
                )
            except Exception as e:
                logger.error(f"❌ 调用 DeepSeek API 失败: {e}")
                return {"success": False, "error": f"DeepSeek API 调用失败: {e}"}
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            # 步骤 C: 执行工具调用
            if tool_calls:
                logger.info(f"🛠️  DeepSeek 决定调用 {len(tool_calls)} 个工具...")
                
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
                        logger.error(f"❌ 解析工具参数失败: {tool_call.function.arguments}")
                        continue
                    
                    logger.info(f"  -> 调用工具: {tool_name} (参数: {tool_args})")
                    
                    try:
                        result = await self.session.call_tool(tool_name, tool_args)
                        tool_result_content = result.content[0].text if result.content else "工具执行成功，但无返回内容。"
                    except Exception as e:
                        tool_result_content = f"工具执行出错: {e}"
                    
                    logger.info(f"  <- 工具返回: {tool_result_content}")
                    messages_for_final_response.append(
                        {
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": tool_name,
                            "content": tool_result_content,
                        }
                    )
                
                # 步骤 D: 让 DeepSeek 根据工具结果生成最终答案
                logger.info("🧠 正在让 DeepSeek 根据工具结果生成最终答案...")
                try:
                    client = get_deepseek_client()
                    final_response = await client.chat.completions.create(
                        model=config.AGENT_MODEL,
                        messages=messages_for_final_response,
                    )
                    final_answer = final_response.choices[0].message.content
                    
                    return {
                        "success": True,
                        "response": final_answer,
                        "tools_used": [tc.function.name for tc in tool_calls],
                        "raw_tool_results": [msg["content"] for msg in messages_for_final_response if msg.get("role") == "tool"],
                        "session_id": session_id
                    }
                    
                except Exception as e:
                    logger.error(f"❌ 生成最终答案时调用 DeepSeek API 失败: {e}")
                    return {"success": False, "error": f"生成最终答案失败: {e}"}
                    
            else:
                # 没有工具调用，直接返回 DeepSeek 的回答
                logger.info("📝 DeepSeek 直接回答，无需工具调用")
                return {
                    "success": True,
                    "response": response_message.content,
                    "tools_used": [],
                    "direct_response": True,
                    "session_id": session_id
                }
                
        except Exception as e:
            logger.error(f"❌ 智能体执行失败: {e}")
            return {"success": False, "error": f"智能体执行失败: {e}"}
    
    async def close(self):
        """关闭连接"""
        if self.session:
            await self.session.close()
            self.session = None
        
        if self.emr_http_client:
            await self.emr_http_client.close()
    
    async def run_agent_with_http_api(self, user_query: str, session_id: str = "default") -> Dict[str, Any]:
        """
        使用 HTTP API 模式运行智能体
        
        Args:
            user_query: 用户查询
            session_id: 会话ID
            
        Returns:
            智能体响应
        """
        if not self.emr_http_client:
            return {"success": False, "error": "HTTP API 客户端未初始化"}
        
        try:
            # 检查 EMR API 健康状态
            health_result = await self.emr_http_client.health_check()
            if not health_result.get("status") == "healthy":
                logger.warning("⚠️  EMR API 健康检查失败，尝试继续处理")
            
            # 定义 HTTP API 工具
            http_tools = [
                {
                    "type": "function",
                    "function": {
                        "name": "get_patient_record",
                        "description": "获取患者完整病历信息",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "patient_id": {
                                    "type": "string",
                                    "description": "患者ID (例如: P001, P002)"
                                }
                            },
                            "required": ["patient_id"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "get_emr_context",
                        "description": "获取EMR页面上下文信息",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "patient_id": {
                                    "type": "string",
                                    "description": "患者ID"
                                },
                                "page_type": {
                                    "type": "string",
                                    "description": "页面类型: overview, labs, medications",
                                    "default": "overview"
                                }
                            },
                            "required": ["patient_id"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "search_patients_by_symptoms",
                        "description": "根据症状搜索匹配的患者",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "symptoms": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "症状列表"
                                }
                            },
                            "required": ["symptoms"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "get_medical_history",
                        "description": "获取患者详细病史信息",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "patient_id": {
                                    "type": "string",
                                    "description": "患者ID"
                                }
                            },
                            "required": ["patient_id"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "get_treatment_plan",
                        "description": "获取患者治疗计划",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "patient_id": {
                                    "type": "string",
                                    "description": "患者ID"
                                }
                            },
                            "required": ["patient_id"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "get_available_patients",
                        "description": "获取可用的患者列表",
                        "parameters": {
                            "type": "object",
                            "properties": {}
                        }
                    }
                }
            ]
            
            # 步骤 B: 让 DeepSeek 决定调用哪些工具
            logger.info(f"🤖 正在向 DeepSeek 发送查询 (HTTP API 模式): \"{user_query}\"")
            try:
                client = get_deepseek_client()
                response = await client.chat.completions.create(
                    model=config.AGENT_MODEL,
                    messages=[{"role": "user", "content": user_query}],
                    tools=http_tools,
                    tool_choice="auto",
                )
            except Exception as e:
                logger.error(f"❌ 调用 DeepSeek API 失败: {e}")
                return {"success": False, "error": f"DeepSeek API 调用失败: {e}"}
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            # 步骤 C: 执行工具调用
            if tool_calls:
                logger.info(f"🛠️  DeepSeek 决定调用 {len(tool_calls)} 个工具 (HTTP API 模式)...")
                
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
                        logger.error(f"❌ 解析工具参数失败: {tool_call.function.arguments}")
                        continue
                    
                    logger.info(f"  -> 调用工具 (HTTP API): {tool_name} (参数: {tool_args})")
                    
                    try:
                        # 调用对应的 HTTP API 方法
                        if tool_name == "get_patient_record":
                            result = await self.emr_http_client.get_patient_record(tool_args["patient_id"])
                        elif tool_name == "get_emr_context":
                            result = await self.emr_http_client.get_emr_context(
                                tool_args["patient_id"], 
                                tool_args.get("page_type", "overview")
                            )
                        elif tool_name == "search_patients_by_symptoms":
                            result = await self.emr_http_client.search_patients_by_symptoms(tool_args["symptoms"])
                        elif tool_name == "get_medical_history":
                            result = await self.emr_http_client.get_medical_history(tool_args["patient_id"])
                        elif tool_name == "get_treatment_plan":
                            result = await self.emr_http_client.get_treatment_plan(tool_args["patient_id"])
                        elif tool_name == "get_available_patients":
                            patients = await self.emr_http_client.get_available_patients()
                            result = {"success": True, "available_patients": patients}
                        else:
                            result = {"success": False, "error": f"未知工具: {tool_name}"}
                        
                        tool_result_content = json.dumps(result, ensure_ascii=False, indent=2)
                    except Exception as e:
                        tool_result_content = f"工具执行出错: {e}"
                    
                    logger.info(f"  <- 工具返回 (HTTP API): {tool_result_content}")
                    messages_for_final_response.append(
                        {
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": tool_name,
                            "content": tool_result_content,
                        }
                    )
                
                # 步骤 D: 让 DeepSeek 根据工具结果生成最终答案
                logger.info("🧠 正在让 DeepSeek 根据工具结果生成最终答案 (HTTP API 模式)...")
                try:
                    client = get_deepseek_client()
                    final_response = await client.chat.completions.create(
                        model=config.AGENT_MODEL,
                        messages=messages_for_final_response,
                    )
                    final_answer = final_response.choices[0].message.content
                    
                    return {
                        "success": True,
                        "response": final_answer,
                        "tools_used": [tc.function.name for tc in tool_calls],
                        "raw_tool_results": [msg["content"] for msg in messages_for_final_response if msg.get("role") == "tool"],
                        "session_id": session_id,
                        "mode": "http_api"
                    }
                    
                except Exception as e:
                    logger.error(f"❌ 生成最终答案时调用 DeepSeek API 失败: {e}")
                    return {"success": False, "error": f"生成最终答案失败: {e}"}
                    
            else:
                # 没有工具调用，直接返回 DeepSeek 的回答
                logger.info("📝 DeepSeek 直接回答，无需工具调用 (HTTP API 模式)")
                return {
                    "success": True,
                    "response": response_message.content,
                    "tools_used": [],
                    "direct_response": True,
                    "session_id": session_id,
                    "mode": "http_api"
                }
                
        except Exception as e:
            logger.error(f"❌ HTTP API 智能体执行失败: {e}")
            return {"success": False, "error": f"HTTP API 智能体执行失败: {e}"}
    
    async def run_hybrid_agent(self, user_query: str, session_id: str = "default", use_clinical_reasoning: bool = True) -> Dict[str, Any]:
        """
        运行混合智能体，结合 MCP 工具和临床推理
        
        Args:
            user_query: 用户查询
            session_id: 会话ID
            use_clinical_reasoning: 是否使用临床推理
            
        Returns:
            智能体响应
        """
        try:
            # 首先检查是否是简单的临床问题，不需要工具调用
            # if use_clinical_reasoning and self._is_pure_clinical_question(user_query):
            #     logger.info("🏥 检测到纯临床问题，使用临床智能体处理...")
            #     return await self._handle_clinical_question(user_query, session_id)
            
            # 根据配置选择使用哪种模式
            if self.use_http_api:
                logger.info("🔧 检测到需要工具调用的查询，使用 HTTP API 模式处理...")
                return await self.run_agent_with_http_api(user_query, session_id)
            else:
                logger.info("🔧 检测到需要工具调用的查询，使用 MCP 智能体处理...")
                return await self.run_agent(user_query, session_id)
            
        except Exception as e:
            logger.error(f"❌ 混合智能体执行失败: {e}")
            return {"success": False, "error": f"混合智能体执行失败: {e}"}
    
    def _is_pure_clinical_question(self, user_query: str) -> bool:
        """判断是否是纯临床问题"""
        clinical_keywords = [
            "症状", "诊断", "治疗", "检查", "影像", "心电图", "血压", "体温",
            "咳嗽", "发热", "头痛", "胸痛", "呼吸困难", "恶心", "呕吐",
            "建议", "分析", "评估", "风险", "预后", "用药", "手术"
        ]
        
        # 检查是否包含临床关键词
        query_lower = user_query.lower()
        for keyword in clinical_keywords:
            if keyword in query_lower:
                return True
        
        # 检查是否包含工具调用相关的关键词
        tool_keywords = ["打开", "查看", "搜索", "获取", "调用", "工具"]
        for keyword in tool_keywords:
            if keyword in query_lower:
                return False
        
        return False
    
    async def _handle_clinical_question(self, user_query: str, session_id: str) -> Dict[str, Any]:
        """处理纯临床问题，使用临床智能体"""
        try:
            # 使用现有的临床智能体处理
            result = agent_instance.chat(user_query, session_id)
            
            if result["success"]:
                return {
                    "success": True,
                    "response": result["response"],
                    "tools_used": ["clinical_reasoning"],
                    "session_id": session_id,
                    "clinical_reasoning": True,
                    "reasoning_framework": result.get("reasoning_framework", "SOAP-EB")
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error", "临床智能体处理失败"),
                    "session_id": session_id
                }
                
        except Exception as e:
            logger.error(f"❌ 临床智能体调用失败: {e}")
            return {"success": False, "error": f"临床智能体调用失败: {e}"}


async def run_interactive_client():
    """运行交互式客户端 (MCP 模式)"""
    client = DeepSeekMCPClient()
    
    print("🚀 DeepSeek MCP 客户端启动 (MCP 模式)")
    print("=" * 50)
    
    # 连接到服务器
    success = await client.connect_to_server()
    if not success:
        print("❌ 无法连接到 MCP 服务器，请检查服务器是否正在运行")
        print("💡 提示: 请确保 EMR MCP 服务器已启动")
        return
    
    # 获取可用工具
    tools = await client.get_available_tools()
    if tools:
        print(f"✅ 发现 {len(tools)} 个可用工具:")
        for tool in tools:
            print(f"  - {tool.name}: {tool.description}")
    else:
        print("⚠️  未发现可用工具")
    
    print("\n💬 现在可以开始对话了 (输入 'quit' 退出)")
    print("💡 支持模式:")
    print("  - 临床问题: 自动使用临床推理")
    print("  - 工具调用: 自动使用 MCP 工具")
    print("-" * 50)
    
    while True:
        try:
            user_input = input("\n请输入你的问题: ").strip()
            if user_input.lower() == 'quit':
                break
            if not user_input:
                continue
            
            print("\n" + "=" * 50)
            
            # 使用混合智能体处理
            result = await client.run_hybrid_agent(user_input)
            
            if result["success"]:
                print(f"\n🤖 智能体回答:")
                print("-" * 30)
                print(result["response"])
                
                # 显示使用的工具或推理框架
                if result.get("clinical_reasoning"):
                    print(f"\n🏥 推理框架: {result.get('reasoning_framework', 'SOAP-EB')}")
                elif result.get("tools_used"):
                    print(f"\n🔧 使用的工具: {', '.join(result['tools_used'])}")
                elif result.get("direct_response"):
                    print(f"\n📝 直接回答，无需工具调用")
                    
            else:
                print(f"\n❌ 错误: {result['error']}")
                
            print("=" * 50)
            
        except KeyboardInterrupt:
            print("\n\n👋 程序被中断，正在退出...")
            break
        except Exception as e:
            print(f"\n❌ 发生未知错误: {e}")
    
    await client.close()
    print("👋 再见!")


async def run_interactive_client_http_api():
    """运行交互式客户端 (HTTP API 模式)"""
    client = DeepSeekMCPClient(use_http_api=True)
    
    print("🚀 DeepSeek MCP 客户端启动 (HTTP API 模式)")
    print("=" * 50)
    
    # 检查 EMR API 健康状态
    health_result = await client.emr_http_client.health_check()
    if health_result.get("status") == "healthy":
        print(f"✅ EMR API 健康检查通过，患者数量: {health_result.get('patient_count', 0)}")
    else:
        print("⚠️  EMR API 健康检查失败，但将继续尝试")
    
    print("\n💬 现在可以开始对话了 (输入 'quit' 退出)")
    print("💡 支持模式:")
    print("  - 临床问题: 自动使用临床推理")
    print("  - 工具调用: 自动使用 HTTP API")
    print("-" * 50)
    
    while True:
        try:
            user_input = input("\n请输入你的问题: ").strip()
            if user_input.lower() == 'quit':
                break
            if not user_input:
                continue
            
            print("\n" + "=" * 50)
            
            # 使用混合智能体处理
            result = await client.run_hybrid_agent(user_input)
            
            if result["success"]:
                print(f"\n🤖 智能体回答:")
                print("-" * 30)
                print(result["response"])
                
                # 显示使用的工具或推理框架
                if result.get("clinical_reasoning"):
                    print(f"\n🏥 推理框架: {result.get('reasoning_framework', 'SOAP-EB')}")
                elif result.get("tools_used"):
                    print(f"\n🔧 使用的工具: {', '.join(result['tools_used'])}")
                    print(f"📡 模式: {result.get('mode', 'http_api')}")
                elif result.get("direct_response"):
                    print(f"\n📝 直接回答，无需工具调用")
                    
            else:
                print(f"\n❌ 错误: {result['error']}")
                
            print("=" * 50)
            
        except KeyboardInterrupt:
            print("\n\n👋 程序被中断，正在退出...")
            break
        except Exception as e:
            print(f"\n❌ 发生未知错误: {e}")
    
    await client.close()
    print("👋 再见!")


async def run_single_query(query: str) -> Dict[str, Any]:
    """运行单次查询"""
    client = DeepSeekMCPClient()
    
    try:
        success = await client.connect_to_server()
        if not success:
            return {"success": False, "error": "无法连接到 MCP 服务器"}
        
        result = await client.run_agent(query)
        return result
        
    finally:
        await client.close()


async def test_http_api_client():
    """测试 HTTP API 客户端功能"""
    print("🧪 测试 HTTP API 客户端...")
    
    client = EMRHTTPClient()
    
    try:
        # 测试健康检查
        health_result = await client.health_check()
        print(f"✅ 健康检查: {health_result}")
        
        # 测试获取患者列表
        patients = await client.get_available_patients()
        print(f"✅ 患者列表: {patients}")
        
        if patients:
            # 测试获取患者记录
            patient_record = await client.get_patient_record(patients[0])
            print(f"✅ 患者记录: {patient_record.get('success', False)}")
            
            # 测试获取 EMR 上下文
            emr_context = await client.get_emr_context(patients[0])
            print(f"✅ EMR 上下文: {emr_context.get('success', False)}")
        
        print("✅ HTTP API 客户端测试通过")
        return True
        
    except Exception as e:
        print(f"❌ HTTP API 客户端测试失败: {e}")
        return False
    finally:
        await client.close()


if __name__ == "__main__":
    import argparse
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    parser = argparse.ArgumentParser(description="DeepSeek MCP 客户端")
    parser.add_argument("--mode", choices=["mcp", "http", "test"], default="mcp", 
                       help="运行模式: mcp (MCP模式), http (HTTP API模式), test (测试模式)")
    
    args = parser.parse_args()
    
    if args.mode == "mcp":
        print("🚀 启动 MCP 模式...")
        asyncio.run(run_interactive_client())
    elif args.mode == "http":
        print("🚀 启动 HTTP API 模式...")
        asyncio.run(run_interactive_client_http_api())
    elif args.mode == "test":
        print("🧪 启动测试模式...")
        success = asyncio.run(test_http_api_client())
        exit(0 if success else 1)
