"""
统一的临床智能体模块
整合原有的临床推理、分析和链式推理功能
支持通过EMR服务API调用工具完成临床对话
"""

import logging
import asyncio
import httpx
import json
import aiohttp
from typing import Dict, Any, List, Optional, AsyncGenerator
from openai import AsyncOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from src.core.config import config
from src.utils.optimizations import (
    cache_result, time_operation, async_executor, 
    optimize_patient_info_extraction, get_performance_summary
)
from src.models.patient import PatientRecord
from src.services.emr.emr_service import get_emr_service
from src.utils.helpers import *

logger = logging.getLogger(__name__)


class EMRHTTPClient:
    """EMR HTTP API 客户端类"""

    def __init__(self, base_url: str = "http://localhost:8001"):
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

    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用的工具列表"""
        result = await self.call_api("/mcp/tools")
        return result.get("tools", [])

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具"""
        return await self.call_api("/mcp/call_tool", method="POST", data={
            "tool_name": tool_name,
            "arguments": arguments
        })

    async def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者记录"""
        return await self.call_tool("get_patient_record", {"patient_id": patient_id})

    async def get_emr_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
        """获取EMR上下文"""
        return await self.call_tool("get_emr_page_context", {
            "patient_id": patient_id,
            "page_type": page_type
        })

    async def get_available_patients(self) -> List[str]:
        """获取可用患者列表"""
        result = await self.call_tool("get_available_patients", {})
        if result.get("success"):
            return result.get("available_patients", [])
        return []

    async def close(self):
        """关闭连接"""
        if self.session and not self.session.closed:
            await self.session.close()


class ReasoningChain:
    """推理链管理"""
    
    def __init__(self):
        self.steps = []
        self.current_step = 0
    
    def add_step(self, step_type: str, content: str, evidence: List[str] = None):
        """添加推理步骤"""
        self.steps.append({
            "step": self.current_step,
            "type": step_type,
            "content": content,
            "evidence": evidence or [],
            "timestamp": self._get_timestamp()
        })
        self.current_step += 1
    
    def get_current_chain(self) -> List[Dict]:
        """获取当前推理链"""
        return self.steps
    
    def clear(self):
        """清空推理链"""
        self.steps = []
        self.current_step = 0
    
    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()


class RecursiveAnalysisAgent:
    """递归分析智能体"""
    
    def __init__(self, parent_agent):
        self.parent_agent = parent_agent
        self.recursive_plans = {}
    
    async def analyze_and_plan(self, message: str) -> Dict[str, Any]:
        """分析和规划递归任务"""
        logger.info(f"分析递归任务: {message[:50]}...")
        
        # 简化的任务分析
        complexity_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]
        complexity_level = "high" if any(keyword in message for keyword in complexity_keywords) else "medium"
        
        plan = {
            "core_task": message,
            "recursive_strategy": "分步骤执行",
            "complexity_level": complexity_level,
            "estimated_steps": 3 if complexity_level == "high" else 2
        }
        
        return plan
    
    async def execute_recursive_plan(self, session_id: str) -> Dict[str, Any]:
        """执行递归计划"""
        logger.info(f"执行递归计划: {session_id}")
        
        # 简化的执行逻辑
        execution_results = [
            {
                "task_id": "task_1",
                "description": "数据收集和分析",
                "tool_used": False,
                "result": {"success": True, "response": "数据收集完成"}
            },
            {
                "task_id": "task_2", 
                "description": "临床推理和诊断",
                "tool_used": False,
                "result": {"success": True, "response": "临床推理完成"}
            }
        ]

        //todo：输入是拆解完毕的步骤，输出是执行的结果。
        // todo：合并后再分析，作为输出。
        
        return {
            "execution_results": execution_results,
            "success": True
        }

//todo: 将ToolCallManager合并到 InstrunctionManager中，联合分析决定调用哪一个，统一处理返回结果
class ToolCallManager:
    """工具调用管理器"""
    
    def __init__(self):
        self.emr_client = EMRHTTPClient()
        self.deepseek_client = None

    async def _get_deepseek_client(self):
        //todo: 使用 lanchain 的结果，拿到llm的实例，可以支持下面的操作。
        return self.deepseek_client
    
    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用的工具列表"""
        try:
            tools = await self.emr_client.get_available_tools()
            logger.info(f"✅ 获取到 {len(tools)} 个可用工具")
            return tools
        except Exception as e:
            logger.error(f"❌ 获取工具列表失败: {e}")
            return []
    
    async def call_tool_with_llm(self, user_query: str, session_id: str = "default") -> Dict[str, Any]:
        """
        使用LLM调用工具处理用户查询
        
        Args:
            user_query: 用户查询
            session_id: 会话ID
            
        Returns:
            智能体响应
        """
        try:
            # 步骤 A: 从 EMR API 获取可用工具
            logger.info("🔍 正在从 EMR API 获取可用工具...")
            emr_tools = await self.get_available_tools()
            
            if not emr_tools:
                logger.warning("❌ EMR API 没有提供任何工具。")
                return {"success": False, "error": "EMR API 没有提供任何工具"}
            
            logger.info(f"✅ 发现 {len(emr_tools)} 个工具: {[t['name'] for t in emr_tools]}")
            
            # 将 EMR API 工具转换为 DeepSeek 函数调用格式
            http_tools = []
            for tool in emr_tools:
                http_tool = {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": tool["parameters"]
                    }
                }
                http_tools.append(http_tool)
            
            # 步骤 B: 让 DeepSeek 决定调用哪些工具
            logger.info(f"🤖 正在向 DeepSeek 发送查询: \"{user_query}\"")
            try:
                client = await self._get_deepseek_client()
                if not client:
                    return {"success": False, "error": "DeepSeek客户端初始化失败"}
                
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
                        # 调用对应的 EMR API 方法
                        result = await self.emr_client.call_tool(tool_name, tool_args)
                        tool_result_content = json.dumps(result, ensure_ascii=False, indent=2)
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
                    client = await self._get_deepseek_client()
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
                        "mode": "emr_api"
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
                    "session_id": session_id,
                    "mode": "direct"
                }
                
        except Exception as e:
            logger.error(f"❌ 工具调用智能体执行失败: {e}")
            return {"success": False, "error": f"工具调用智能体执行失败: {e}"}
    
    async def close(self):
        """关闭连接"""
        await self.emr_client.close()


//合并到 toolmanager
class InstructionHandler:
    """指令处理器"""

    def __init__(self, llm):
        self.llm = llm
        self.simple_commands = {
            "清除记忆": "clear_memory",
            "重置会话": "clear_memory",
            "查看患者信息": "get_patient_info",
            "查看推理链": "get_reasoning_chain"
        }
        self.emr_service = get_emr_service()
        self.tool_manager = ToolCallManager()

    def detect_and_execute_instruction(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """检测并执行指令"""
        message_lower = message.lower().strip()

        # 检查简单指令
        for cmd_key, cmd_action in self.simple_commands.items():
            if cmd_key in message_lower:
                return {
                    "success": True,
                    "response": f"✅ 执行指令: {cmd_key}",
                    "instruction": cmd_action,
                    "session_id": session_id
                }

        # 检查是否需要工具调用
        tool_keywords = ["打开", "查看", "搜索", "获取", "调用", "工具", "患者", "病历", "记录"]
        if any(keyword in message_lower for keyword in tool_keywords):
            return {
                "success": True,
                "response": "🔧 检测到需要工具调用的查询",
                "instruction": "use_tools",
                "session_id": session_id
            }

        return None

    async def execute_instruction(self, instruction_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行指令"""
        instruction = instruction_data.get("instruction")

        if instruction == "use_tools":
            user_query = instruction_data.get("user_query")
            session_id = instruction_data.get("session_id", "default")

            if not user_query:
                return {
                    "success": False,
                    "error": "未指定用户查询"
                }

            # 使用工具调用管理器处理
            return await self.tool_manager.call_tool_with_llm(user_query, session_id)

        return {
            "success": False,
            "error": f"未知指令: {instruction}"
        }


class ClinicalAgent:
    """
    统一的临床智能体
    
    整合原有的临床推理、分析和链式推理功能
    """
    
    def __init__(self):
        """初始化临床智能体"""
        logger.info("初始化临床智能体...")
        
        # 验证配置
        config.validate_config()
        
        # 初始化语言模型
        self.llm = self._initialize_llm()
        
        # 初始化模块
        self.instruction_handler = InstructionHandler(self.llm) //使用合并后的tool
        self.emr_service = get_emr_service()
        self.recursive_agent = RecursiveAnalysisAgent(self)
        
        logger.info("临床智能体初始化完成")
    
    def _initialize_llm(self) -> ChatOpenAI:
        """初始化语言模型"""
        //todo: 记录一下，全局使用
        return ChatOpenAI(
            model=config.AGENT_MODEL,
            temperature=config.AGENT_TEMPERATURE,
            max_tokens=config.MAX_TOKENS,
            openai_api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL
        )
    
    # 合并到toolmanager
    # def _requires_recursive_analysis(self, message: str) -> bool:
    #     """判断是否需要递归分析"""
    #     # 简化的判断逻辑
    #     complexity_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]
    #     if any(keyword in message for keyword in complexity_keywords):
    #         return True
    #
    #     # 如果消息长度超过阈值，考虑使用递归分析
    #     if len(message) > 200:
    #         return True
    #
    #     return False

    // 启动递归分析。
    async def _handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理递归分析任务"""
        logger.info(f"启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = await self.recursive_agent.analyze_and_plan(message)
        
        # 2. 执行递归计划
        execution_result = await self.recursive_agent.execute_recursive_plan(session_id)
        
        # 3. 整合结果
        //执行完毕即为结果，不需要再合并分析
        //final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self.conversation_manager.update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_manager.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }

    //合并到tool manager中，判断指令如何处理。
    def _handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self.conversation_manager.build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 调用语言模型获取临床推理响应
        response = self.llm.invoke(messages)
        
        # 解析响应并更新思维链
        structured_response = self.conversation_manager.parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self.conversation_manager.update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self.conversation_manager.build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )

    //合并到递归分析中，作为自然结果的一部分，而非独立调用。
    def _integrate_recursive_results(self, analysis_result: Dict, execution_result: Dict, session_id: str) -> str:
        """整合递归分析结果"""
        # 构建综合响应
        response_parts = []
        
        # 1. 分析概览
        response_parts.append("## 🔄 递归分析概览")
        response_parts.append(f"**核心任务**: {analysis_result.get('core_task', '未知')}")
        response_parts.append(f"**执行策略**: {analysis_result.get('recursive_strategy', '未知')}")
        response_parts.append("")
        
        # 2. 任务执行结果
        response_parts.append("## 📋 任务执行详情")
        for task_result in execution_result.get("execution_results", []):
            task_id = task_result.get("task_id")
            description = task_result.get("description")
            tool_used = task_result.get("tool_used", False)
            
            response_parts.append(f"### 任务 {task_id}: {description}")
            if tool_used:
                response_parts.append("🔧 **工具调用结果**:")
                tool_result = task_result.get("result", {})
                response_parts.append(f"   - 工具类型: {tool_result.get('tool', '未知')}")
                response_parts.append(f"   - 查询内容: {tool_result.get('query', '未知')}")
                response_parts.append(f"   - 结果: {tool_result.get('result', '无结果')}")
                if tool_result.get('evidence_level'):
                    response_parts.append(f"   - 证据等级: {tool_result.get('evidence_level')}")
            else:
                base_result = task_result.get("result", {})
                if base_result.get("success"):
                    response_parts.append("✅ **临床推理结果**:")
                    response_parts.append(base_result.get("response", "无响应"))
                else:
                    response_parts.append("❌ **执行失败**:")
                    response_parts.append(base_result.get("error", "未知错误"))
            response_parts.append("")
        
        # 3. 综合临床分析
        response_parts.append("## 🧠 综合临床分析")
        response_parts.append("基于以上任务执行结果，进行综合临床推理...")
        
        # 使用基础智能体进行最终综合
        final_analysis_prompt = f"""
        基于以下递归分析结果，进行综合临床推理：

        分析概览: {analysis_result}
        执行结果: {execution_result}

        请提供：
        1. 综合诊断评估
        2. 基于证据的治疗建议
        3. 风险评估和随访计划
        4. 患者教育要点

        使用SOAP-EB框架组织你的回答。
        """
        
        try:
            final_response = self.llm.invoke([
                SystemMessage(content="你是一个临床推理专家，能够整合多个任务结果进行综合诊断。"),
                HumanMessage(content=final_analysis_prompt)
            ])
            response_parts.append(final_response.content)
        except Exception as e:
            response_parts.append(f"综合分析失败: {str(e)}")
        
        return "\n".join(response_parts)
    
    @time_operation("chat")
    async def chat(self, message: str, session_id: str = "default", use_recursive_analysis: bool = True) -> Dict[str, Any]:
        """
        与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            use_recursive_analysis: 是否使用递归分析
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"异步处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 异步更新患者信息
            await self._async_update_patient_record(session_id, message)
            
            # 2. 获取当前患者信息和思维链
            patient_info = self.conversation_manager.get_patient_info(session_id)
            reasoning_chain = self.conversation_manager.reasoning_chains[session_id]
            
            # 3. 判断是否需要递归分析
            if use_recursive_analysis and await self._async_requires_recursive_analysis(message):
                return await self._async_handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用异步标准临床推理流程
                return await self._async_handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"异步临床推理处理失败: {str(e)}")
            return self.conversation_manager.build_error_response(str(e), session_id)
    
    async def _async_update_patient_record(self, session_id: str, message: str) -> None:
        """异步更新患者信息记录"""
        patient_record = self.conversation_manager.patient_records[session_id]
        
        # 使用优化的患者信息提取
        extracted_info = optimize_patient_info_extraction(patient_record, message)
        
        # 更新患者信息
        if extracted_info.get("demographics"):
            patient_record.demographics.update(extracted_info["demographics"])
        
        if extracted_info.get("symptoms"):
            for symptom in extracted_info["symptoms"]:
                if symptom and symptom not in patient_record.symptoms:
                    patient_record.symptoms.append(symptom)

    //放到 toolmanager 中，联合判断一个指令如何处理，可以是简单的，也可能是需要深入分析，或者递归拆解。
    async def _async_requires_recursive_analysis(self, message: str) -> bool:
        """异步判断是否需要递归分析"""
        # 使用简化的判断逻辑，避免额外的LLM调用
        complexity_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]
        if any(keyword in message for keyword in complexity_keywords):
            return True
        
        # 如果消息长度超过阈值，考虑使用递归分析
        if len(message) > 200:
            return True
        
        return False
    
    //放到 toolmanager 中，联合判断一个指令如何处理，可以是简单的，也可能是需要深入分析，或者递归拆解。
    async def _async_handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理递归分析任务"""
        logger.info(f"异步启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = await self.recursive_agent.analyze_and_plan(message)
        
        # 2. 执行递归计划
        execution_result = await self.recursive_agent.execute_recursive_plan(session_id)
        
        # 3. 整合结果
        final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self.conversation_manager.update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_manager.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    //放到 toolmanager 中，联合判断一个指令如何处理，可以是简单的，也可能是需要深入分析，或者递归拆解。
    async def _async_handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self.conversation_manager.build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 直接使用同步调用，因为LangChain的ChatOpenAI没有原生异步支持
        response = self.llm.invoke(messages)
        
        # 解析响应并更新思维链
        structured_response = self.conversation_manager.parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self.conversation_manager.update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self.conversation_manager.build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )

    async def _stream_llm_response(self, messages: List) -> AsyncGenerator[Dict[str, Any], None]:
        """
        真正的LLM流式响应生成器 - 使用 DeepSeek API
        
        Args:
            messages: 消息列表
            
        Yields:
            流式响应事件
        """
        try:
            # 使用 DeepSeek API 实现流式输出
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"
            }
            
            # 构建请求体
            request_body = {
                "model": config.AGENT_MODEL,
                "messages": [
                    {
                        "role": "system" if isinstance(msg, SystemMessage) else 
                               "user" if isinstance(msg, HumanMessage) else 
                               "assistant",
                        "content": msg.content
                    }
                    for msg in messages
                ],
                "temperature": config.AGENT_TEMPERATURE,
                "max_tokens": config.MAX_TOKENS,
                "stream": True
            }
            
            # 发送流式请求到 DeepSeek API
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{config.DEEPSEEK_BASE_URL}/chat/completions",
                    headers=headers,
                    json=request_body
                ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        yield {"type": "error", "content": f"DeepSeek API请求失败: {response.status_code} - {error_text.decode()}"}
                        return
                    
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if line.startswith("data: "):
                            data = line[6:]  # 移除 'data: ' 前缀
                            
                            if data == "[DONE]":
                                break
                            
                            try:
                                chunk_data = json.loads(data)
                                choices = chunk_data.get("choices", [])
                                if choices:
                                    choice = choices[0]
                                    delta = choice.get("delta", {})
                                    
                                    if "content" in delta:
                                        content = delta["content"]
                                        yield {"type": "chunk", "content": content}
                                    
                                    if choice.get("finish_reason") == "stop":
                                        break
                                        
                            except json.JSONDecodeError:
                                continue
                                
        except Exception as e:
            logger.error(f"DeepSeek API流式请求失败: {str(e)}")
            yield {"type": "error", "content": f"流式请求失败: {str(e)}"}

    def _ensure_session_exists(self, session_id: str):
        """确保会话存在，如果不存在则创建"""
        if session_id not in self.conversation_manager.conversation_memory:
            self.conversation_manager.conversation_memory[session_id] = []
        if session_id not in self.conversation_manager.patient_records:
            self.conversation_manager.patient_records[session_id] = PatientRecord()
        if session_id not in self.conversation_manager.reasoning_chains:
            self.conversation_manager.reasoning_chains[session_id] = ReasoningChain()
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def clear_memory(self, session_id: str = "default") -> bool:
        """清除指定会话的记忆和状态"""
        return self.conversation_manager.clear_memory(session_id)
    
    def get_reasoning_chain(self, session_id: str = "default") -> List[Dict]:
        """获取思维链信息"""
        return self.conversation_manager.get_reasoning_chain(session_id)
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取会话记忆信息"""
        return self.conversation_manager.get_memory_info(session_id)


# 全局智能体实例
agent_instance = ClinicalAgent()
