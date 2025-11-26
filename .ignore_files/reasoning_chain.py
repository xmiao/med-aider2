"""
基于 LangChain 的推理链管理模块
使用 LangChain 框架实现临床推理、分析和思维链功能
支持完整的、深入的临床对话，包括简单命令、推理命令和复杂临床场景
"""

import asyncio
import json
import logging
import os
import sys
from typing import Any

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import PatientWorkspace
from src.core.config import config
from src.utils.helpers import *
from src.agents.llm_instance import call_llm_with_response, deepseek_client

# LangChain 导入
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser, BaseOutputParser

logger = logging.getLogger(__name__)


class ClinicalReasoningOutputParser(BaseOutputParser):
    """临床推理输出解析器"""

    def parse(self, text: str) -> Dict[str, Any]:
        """解析临床推理输出"""
        try:
            # 尝试解析 JSON
            if text.strip().startswith('{'):
                return json.loads(text)

            # 如果不是 JSON，构建结构化输出
            return {
                "reasoning": text,
                "diagnosis_suggestions": [],
                "recommendations": [],
                "urgency_level": "medium"
            }
        except Exception as e:
            logger.error(f"解析临床推理输出失败: {e}")
            return {
                "reasoning": text,
                "error": str(e),
                "diagnosis_suggestions": [],
                "recommendations": [],
                "urgency_level": "medium"
            }


class LangChainReasoningChain:
    """
    基于 LangChain 的推理链管理类
    
    功能：
    - 使用 LangChain 框架实现临床推理
    - 支持多种推理策略（简单命令、工具调用、递归分析、标准推理）
    - 集成患者工作空间作为数据源
    - 支持思维链和复杂临床场景处理
    """

    def __init__(self, deepseek_client=None, emr_client=None):
        """初始化 LangChain 推理链"""
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client
        self.patient_workspace = PatientWorkspace(emr_client)

        # 初始化 LangChain 组件
        self._init_langchain_components()

        # 简单指令映射
        self.simple_commands = {
            "清除记忆": "clear_memory",
            "重置会话": "clear_memory",
            "查看患者信息": "get_patient_info",
            "查看推理链": "get_reasoning_chain"
        }

        # 工具调用关键词
        self.tool_keywords = ["打开", "查看", "搜索", "获取", "调用", "工具", "患者", "病历", "记录"]

        # 患者工作空间操作关键词
        self.workspace_operation_keywords = [
            "ps",
        ]

        # 递归分析关键词
        self.recursive_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]

        # 会诊申请关键词
        self.consultation_keywords = ["会诊", "转诊", "申请", "consultation", "referral"]


    def _init_langchain_components(self):
        """初始化 LangChain 组件 - 使用最佳实践"""

        # 使用更简洁的链定义，避免不必要的复杂性
        # 1. 策略分析链 - 使用更精确的模板
        self.strategy_chain = self._create_strategy_chain()

        # 2. 简单命令处理链 - 保持简单
        self.simple_command_chain = self._create_simple_command_chain()

        # 3. 标准推理链 - 优化为主要的临床推理引擎
        self.standard_reasoning_chain = self._create_standard_reasoning_chain()

        # 4. 任务拆解链 - 用于复杂场景
        self.task_decomposition_chain = self._create_task_decomposition_chain()

        # 5. 结果整合链 - 用于多步骤推理
        self.integration_chain = self._create_integration_chain()




    def _create_strategy_chain(self):
        """创建策略分析链"""
        template = """
        分析以下用户查询，确定最适合的处理策略：

        用户查询：{query}

        可用策略：
        1. simple_command - 简单指令（如清除记忆、重置会话等）
        2. tool_call - 需要调用工具的查询（如打开患者、查看记录等）
        3. recursive - 复杂临床场景（多症状、多步骤分析）
        4. standard - 标准临床推理（一般性医疗问题）

        判断标准：
        - 包含指令关键词 → simple_command
        - 包含操作关键词且涉及患者数据 → tool_call
        - 复杂多症状场景或明确要求详细分析 → recursive
        - 一般性医疗问题 → standard

        请返回JSON格式：
        {{
            "strategy": "策略名称",
            "reasoning": "选择该策略的原因",
            "confidence": 0.9
        }}
        """

        prompt = PromptTemplate(
            input_variables=["query"],
            template=template
        )

        # 使用自定义的 LLM 包装器
        def llm_wrapper(input_text):
            # 这里需要适配现有的 call_llm_with_response 函数
            # 暂时返回模拟结果，后续需要完善
            return self._call_llm_sync(input_text)

        chain = prompt | llm_wrapper | JsonOutputParser()
        return chain

    def _create_simple_command_chain(self):
        """创建简单命令处理链"""

        def simple_command_handler(input_dict):
            """简单命令处理器"""
            command = input_dict.get("command", "")
            session_id = input_dict.get("session_id", "default")

            # 直接执行简单命令
            if command in ["clear_memory", "重置会话"]:
                return {"success": True, "response": "会话记忆已清除", "session_id": session_id}
            elif command in ["get_patient_info", "查看患者信息"]:
                return {"success": True, "response": "请指定患者ID", "session_id": session_id}
            else:
                return {"success": True, "response": f"执行指令: {command}", "session_id": session_id}

        return simple_command_handler

    def _create_tool_calling_chain(self):
        """创建工具调用链"""
        template = """
        分析用户查询并决定需要调用的工具：

        用户查询：{query}
        会话ID：{session_id}
        
        可用工具将通过 EMR API 动态获取。
        
        请分析用户意图，确定需要：
        1. 哪些工具
        2. 工具参数
        3. 调用顺序
        
        返回分析结果。
        """

        prompt = PromptTemplate(
            input_variables=["query", "session_id"],
            template=template
        )

        def llm_wrapper(input_dict):
            # 这里将集成实际的工具调用逻辑
            return {"analysis": "工具调用分析", "tools_needed": []}

        chain = prompt | llm_wrapper
        return chain

    def _create_recursive_analysis_chain(self):
        """创建递归分析链"""
        template = """
        对复杂临床场景进行递归分析：

        原始问题：{query}
        会话ID：{session_id}
        
        请按照以下步骤进行：
        1. 任务拆解
        2. 逐步执行
        3. 结果整合
        
        返回分析结果。
        """

        prompt = PromptTemplate(
            input_variables=["query", "session_id"],
            template=template
        )

        def llm_wrapper(input_dict):
            return {"recursive_analysis": "递归分析结果"}

        chain = prompt | llm_wrapper
        return chain

    def _create_standard_reasoning_chain(self):
        """创建标准推理链"""
        template = """
        进行标准临床推理：

        问题：{query}
        会话ID：{session_id}
        
        请按照临床思维流程：
        1. 症状识别
        2. 鉴别诊断
        3. 风险评估
        4. 建议提供
        
        返回推理结果。
        """

        prompt = PromptTemplate(
            input_variables=["query", "session_id"],
            template=template
        )

        def llm_wrapper(input_data):
            # 处理LangChain传递的数据
            if hasattr(input_data, 'to_string'):
                # 如果是PromptValue对象，转换为字符串
                input_text = input_data.to_string()
            elif isinstance(input_data, dict):
                query = input_data.get("query", "")
                session_id = input_data.get("session_id", "")
                input_text = f"""
                请进行临床推理分析：
                
                问题：{query}
                会话ID：{session_id}
                
                请按照临床思维流程：
                1. 症状识别
                2. 鉴别诊断  
                3. 风险评估
                4. 建议提供
                
                请提供详细的临床推理结果。
                """
            else:
                input_text = str(input_data)

            # 调用同步LLM方法
            reasoning_result = self._call_llm_sync(input_text)

            return {"reasoning": reasoning_result}

        chain = prompt | llm_wrapper
        return chain

    def _create_task_decomposition_chain(self):
        """创建任务拆解链"""
        template = """
        将复杂任务拆解为子任务：

        任务：{task}
        
        重要：如果任务涉及会诊申请、转诊、多科室协作等需要填写会诊申请单的场景，
        请首先获取会诊申请单模版，然后按照模版要求填写相关信息。
        
        请返回JSON格式的任务拆解：
        {{
            "steps": [
                {{
                    "task_id": "step_1",
                    "description": "任务描述",
                    "tool_required": false,
                    "tool_name": null,
                    "tool_parameters": {{}}
                }}
            ]
        }}
        """

        prompt = PromptTemplate(
            input_variables=["task"],
            template=template
        )

        def llm_wrapper(input_text):
            return self._call_llm_sync(input_text)

        chain = prompt | llm_wrapper | JsonOutputParser()




    def _create_integration_chain(self):
        """创建结果整合链"""
        template = """
        整合多个任务执行结果：

        原始问题：{original_query}
        执行结果：{execution_results}
        
        请基于执行结果，提供综合性的答案和建议。
        """

        prompt = PromptTemplate(
            input_variables=["original_query", "execution_results"],
            template=template
        )

        def llm_wrapper(input_dict):
            return {"integrated_result": "整合结果"}

        chain = prompt | llm_wrapper
        return chain

    def _call_llm_sync(self, input_text: str) -> str:
        """同步调用 LLM（适配现有异步函数）"""
        try:
            # 检查是否已经有事件循环在运行
            try:
                loop = asyncio.get_running_loop()
                # 如果有运行中的循环，使用run_in_executor
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(
                        lambda: asyncio.run(
                            call_llm_with_response(
                                user_prompt=input_text,
                                model=config.AGENT_MODEL,
                                temperature=0.1
                            )
                        )
                    )
                    response = future.result()
            except RuntimeError:
                # 没有运行中的循环，创建新的
                response = asyncio.run(
                    call_llm_with_response(
                        user_prompt=input_text,
                        model=config.AGENT_MODEL,
                        temperature=0.1
                    )
                )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            return f"LLM 调用失败: {e}"

    def analyze_user_query_for_strategy(self, message: str, session_id: str) -> Dict[str, Any]:
        """分析用户查询，决定处理策略"""
        message_lower = message.lower().strip()

        # 1. 检查简单指令
        for cmd_key, cmd_action in self.simple_commands.items():
            if cmd_key in message_lower:
                return {
                    "success": True,
                    "response": f"✅ 执行指令: {cmd_key}",
                    "instruction": cmd_action,
                    "session_id": session_id,
                    "strategy": "simple_command"
                }

        # 2. 检查是否是患者工作空间操作
        is_workspace_operation = any(keyword in message for keyword in self.workspace_operation_keywords)

        if is_workspace_operation:
            return {
                "success": True,
                "response": "🛠️ 检测到患者工作空间操作",
                "instruction": "workspace_operation",
                "session_id": session_id,
                "strategy": "workspace_operation"
            }

        # 3. 检查是否需要工具调用
        is_tool_call = (
                any(keyword in message_lower for keyword in self.tool_keywords) or
                '打开' in message_lower or
                '查看' in message_lower or
                '搜索' in message_lower or
                '获取' in message_lower or
                (len(message.strip()) <= 10 and any(char in message for char in ['P', 'p']) and any(
                    char.isdigit() for char in message)) or
                (len(message.strip()) <= 5 and not any(
                    keyword in message_lower for keyword in ['症状', '诊断', '治疗', '检查']))
        )

        if is_tool_call:
            return {
                "success": True,
                "response": "🔧 检测到需要工具调用的查询",
                "instruction": "use_tools",
                "session_id": session_id,
                "strategy": "tool_call"
            }

        # 3. 检查是否需要递归分析
        is_complex_clinical = (
                len(message) > 80 or
                any(keyword in message_lower for keyword in self.recursive_keywords) or
                ("患者" in message and "症状" in message) or
                ("建议" in message and "检查" in message) or
                ("诊断" in message and "治疗" in message) or
                ("心电图" in message and "分析" in message) or
                ("影像学" in message and "检查" in message)
        )

        if is_complex_clinical:
            return {
                "success": True,
                "response": "🔄 检测到复杂临床查询，启动递归分析",
                "instruction": "recursive_analysis",
                "session_id": session_id,
                "strategy": "recursive"
            }

        # 4. 检查是否是会诊申请相关查询
        is_consultation_request = any(keyword in message_lower for keyword in self.consultation_keywords)
        
        if is_consultation_request:
            return {
                "success": True,
                "response": "📋 检测到会诊申请需求，启动会诊申请流程",
                "instruction": "consultation_request",
                "session_id": session_id,
                "strategy": "recursive"  # 会诊申请需要递归分析来获取模版和填写信息
            }

        # 5. 默认使用标准临床推理
        return {
            "success": True,
            "response": "🧠 使用标准临床推理",
            "instruction": "standard_reasoning",
            "session_id": session_id,
            "strategy": "standard"
        }

    async def execute_strategy(self, strategy_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行分析后的策略"""
        strategy = strategy_data.get("strategy")
        user_query = strategy_data.get("user_query", "")
        session_id = strategy_data.get("session_id", "default")
        context_messages = strategy_data.get("context_messages", [])

        if strategy == "simple_command":
            return await self._handle_simple_command(strategy_data, session_id)
        elif strategy == "workspace_operation":
            return await self._handle_workspace_operation(user_query, session_id)
        elif strategy == "tool_call":
            return await self._handle_tool_call(user_query, session_id, context_messages)
        elif strategy == "recursive":
            return await self._handle_recursive_analysis(user_query, session_id, context_messages)
        elif strategy == "standard":
            return await self._handle_standard_reasoning(user_query, session_id, context_messages)
        else:
            return {
                "success": False,
                "error": f"未知策略: {strategy}",
                "session_id": session_id
            }

    async def _handle_workspace_operation(self, user_query: str, session_id: str) -> Dict[str, Any]:
        """处理患者工作空间操作"""
        try:
            logger.info(f"🛠️ 处理患者工作空间操作: {user_query}")

            # 延迟导入避免循环依赖
            from .patient_workspace_tools import patient_workspace_tools

            # 使用患者工作空间工具执行命令
            result = await patient_workspace_tools.execute_command(user_query, session_id=session_id)

            if result.success:
                return {
                    "success": True,
                    "response": result.message,
                    "data": result.data,
                    "session_id": session_id,
                    "mode": "workspace_operation"
                }
            else:
                return {
                    "success": False,
                    "error": result.error or result.message,
                    "session_id": session_id,
                    "mode": "workspace_operation"
                }

        except Exception as e:
            logger.error(f"患者工作空间操作失败: {e}")
            return {
                "success": False,
                "error": f"患者工作空间操作失败: {e}",
                "session_id": session_id
            }

    async def _handle_simple_command(self, strategy_data: Dict[str, Any], session_id: str) -> Dict[str, Any]:
        """处理简单命令"""
        instruction = strategy_data.get("instruction", "")

        # 直接调用简单命令处理器
        try:
            result = self.simple_command_chain({
                "command": instruction,
                "session_id": session_id
            })

            return {
                "success": True,
                "response": result.get("response", f"执行指令: {instruction}"),
                "session_id": session_id,
                "mode": "command"
            }
        except Exception as e:
            logger.error(f"简单命令处理失败: {e}")
            return {
                "success": False,
                "error": f"简单命令处理失败: {e}",
                "session_id": session_id
            }

    async def _handle_tool_call(self, user_query: str, session_id: str, context_messages: List[Dict]) -> Dict[str, Any]:
        """处理工具调用"""
        try:
            # 获取患者上下文
            patient_context = self._get_patient_context(session_id)

            # 使用现有的工具调用逻辑，但集成 LangChain 的处理方式
            result = await self._call_tool_with_llm_langchain(user_query, session_id, patient_context, context_messages)

            return result

        except Exception as e:
            logger.error(f"工具调用处理失败: {e}")
            return {
                "success": False,
                "error": f"工具调用处理失败: {e}",
                "session_id": session_id
            }

    async def _handle_recursive_analysis(self, user_query: str, session_id: str, context_messages: List[Dict]) -> Dict[
        str, Any]:
        """处理递归分析"""
        try:
            # 使用 LangChain 任务拆解链
            decomposition_result = self.task_decomposition_chain.invoke({
                "task": user_query
            })

            # 执行拆解后的任务
            execution_results = []
            if "steps" in decomposition_result:
                for step in decomposition_result["steps"]:
                    step_result = await self._execute_task_step(step, user_query, session_id)
                    execution_results.append(step_result)

            # 使用 LangChain 整合链
            integration_result = self.integration_chain.invoke({
                "original_query": user_query,
                "execution_results": json.dumps(execution_results, ensure_ascii=False)
            })

            return {
                "success": True,
                "response": integration_result.get("integrated_result", "递归分析完成"),
                "session_id": session_id,
                "recursive_analysis": True,
                "execution_results": execution_results,
                "mode": "recursive"
            }

        except Exception as e:
            logger.error(f"递归分析处理失败: {e}")
            return {
                "success": False,
                "error": f"递归分析处理失败: {e}",
                "session_id": session_id
            }

    async def _handle_standard_reasoning(self, user_query: str, session_id: str, context_messages: List[Dict]) -> Dict[
        str, Any]:
        """处理标准推理"""
        try:
            # 获取患者上下文
            patient_context = self._get_patient_context(session_id)

            # 构建增强的查询，包含患者上下文
            enhanced_query = user_query
            if patient_context and patient_context.get("success"):
                patient_info = patient_context["data_source"]
                enhanced_query = f"""
                患者上下文：
                - 患者ID: {patient_info.get('patient_id', '未知')}
                - 患者姓名: {patient_info.get('patient_name', '未知')}
                - 基础信息: {patient_info.get('basic_info', {})}
                - 临床数据: {patient_info.get('clinical_data', {})}
                - 当前状态: {patient_info.get('current_status', {})}
                
                用户问题：{user_query}
                """

            # 使用 LangChain 标准推理链
            result = self.standard_reasoning_chain.invoke({
                "query": enhanced_query,
                "session_id": session_id
            })

            return {
                "success": True,
                "response": result.get("reasoning", "标准推理完成"),
                "session_id": session_id,
                "mode": "standard_reasoning"
            }

        except Exception as e:
            logger.error(f"标准推理处理失败: {e}")
            return {
                "success": False,
                "error": f"标准推理处理失败: {e}",
                "session_id": session_id
            }

    async def _execute_task_step(self, step: Dict[str, Any], original_query: str, session_id: str) -> Dict[str, Any]:
        """执行任务步骤"""
        task_id = step.get("task_id", "unknown")
        description = step.get("description", "")
        tool_required = step.get("tool_required", False)

        result = {
            "task_id": task_id,
            "description": description,
            "tool_used": tool_required,
            "result": {}
        }

        try:
            if tool_required and self.emr_client:
                tool_name = step.get("tool_name")
                tool_params = step.get("tool_parameters", {})

                if tool_name:
                    tool_result = await self.emr_client.call_tool(tool_name, tool_params)
                    result["result"] = {
                        "success": True,
                        "tool": tool_name,
                        "result": tool_result
                    }
                else:
                    # 使用 LLM 推理
                    reasoning_prompt = f"""
                    执行临床推理任务：
                    
                    任务描述：{description}
                    原始查询：{original_query}
                    
                    请提供专业的临床推理结果。
                    """

                    response = await call_llm_with_response(
                        user_prompt=reasoning_prompt,
                        model=config.AGENT_MODEL
                    )

                    result["result"] = {
                        "success": True,
                        "response": response.choices[0].message.content
                    }
            else:
                # 使用 LLM 推理
                reasoning_prompt = f"""
                执行临床推理任务：
                
                任务描述：{description}
                原始查询：{original_query}
                
                请提供专业的临床推理结果。
                """

                response = await call_llm_with_response(
                    user_prompt=reasoning_prompt,
                    model=config.AGENT_MODEL
                )

                result["result"] = {
                    "success": True,
                    "response": response.choices[0].message.content
                }

        except Exception as e:
            result["result"] = {
                "success": False,
                "error": f"任务执行失败: {e}"
            }

        return result

    async def _call_tool_with_llm_langchain(self, user_query: str, session_id: str,
                                            patient_context: Dict[str, Any],
                                            context_messages: List[Dict]) -> Dict[str, Any]:
        """使用 LangChain 方式调用工具"""
        try:
            # 步骤 A: 从 EMR API 获取可用工具
            logger.info("🔍 正在从 EMR API 获取可用工具...")

            emr_tools = await self.emr_client.get_available_tools()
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

            # 构建包含上下文的消息列表
            messages_with_context = context_messages.copy() if context_messages else []

            # 添加患者上下文
            if patient_context and patient_context.get("success"):
                context_msg = f"""
当前患者上下文：
- 患者ID: {patient_context['data_source'].get('patient_id', '未知')}
- 患者姓名: {patient_context['data_source'].get('patient_name', '未知')}
- 基础信息: {patient_context['data_source'].get('basic_info', {})}
- 临床数据: {patient_context['data_source'].get('clinical_data', {})}
- 当前状态: {patient_context['data_source'].get('current_status', {})}
"""
                messages_with_context.append({"role": "system", "content": context_msg})

            messages_with_context.append({"role": "user", "content": user_query})

            try:
                response = await call_llm_with_response(
                    user_prompt=user_query,
                    model=config.AGENT_MODEL,
                    messages=messages_with_context,
                    tools=http_tools,
                    tool_choice="auto"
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
                    {
                        "role": "assistant",
                        "content": response_message.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            } for tc in tool_calls
                        ] if tool_calls else None
                    },
                ]

                for tool_call in tool_calls:
                    tool_name = tool_call.function.name

                    try:
                        if tool_call.function.arguments and tool_call.function.arguments.strip():
                            tool_args = json.loads(tool_call.function.arguments)
                        else:
                            logger.warning(f"⚠️  工具 {tool_name} 参数为空，使用默认参数")
                            tool_args = {}
                    except json.JSONDecodeError:
                        logger.error(f"❌ 解析工具参数失败: {tool_call.function.arguments}")
                        tool_args = {}

                    logger.info(f"  -> 调用工具: {tool_name} (参数: {tool_args})")

                    try:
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
                try:
                    # 构建正确的消息格式：user -> assistant(with tool_calls) -> tool responses
                    final_messages = []

                    # 添加原始用户消息
                    final_messages.append({"role": "user", "content": user_query})

                    # 添加assistant消息（包含tool_calls）
                    assistant_message = {
                        "role": "assistant",
                        "content": response_message.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            } for tc in tool_calls
                        ]
                    }
                    final_messages.append(assistant_message)

                    # 添加所有tool响应消息，确保每个tool_call都有对应的响应
                    for tool_call in tool_calls:
                        # 在messages_for_final_response中找到对应的tool响应
                        tool_response = None
                        for msg in messages_for_final_response:
                            if msg.get("role") == "tool" and msg.get("tool_call_id") == tool_call.id:
                                tool_response = msg
                                break

                        if tool_response:
                            final_messages.append(tool_response)
                        else:
                            # 如果没有找到对应的响应，添加一个默认响应
                            final_messages.append({
                                "tool_call_id": tool_call.id,
                                "role": "tool",
                                "name": tool_call.function.name,
                                "content": "工具执行完成，但没有返回结果"
                            })

                    final_response = await call_llm_with_response(
                        user_prompt="请基于工具调用结果回答用户的问题",
                        model=config.AGENT_MODEL,
                        messages=final_messages
                    )
                    final_answer = final_response.choices[0].message.content

                    return {
                        "success": True,
                        "response": final_answer,
                        "tools_used": [tc.function.name for tc in tool_calls],
                        "raw_tool_results": [msg["content"] for msg in messages_for_final_response if
                                             msg.get("role") == "tool"],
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

    def _get_patient_context(self, session_id: str) -> Dict[str, Any]:
        """获取患者上下文"""
        try:
            return self.patient_workspace.get_session_data_source(session_id)
        except Exception as e:
            logger.error(f"获取患者上下文失败: {e}")
            return {"success": False, "error": f"获取患者上下文失败: {e}"}

    async def execute_clinical_dialogue(self, message: str, session_id: str = "default",
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """执行临床对话处理"""
        logger.info(f"💬 执行临床对话: {message[:50]}...")

        try:
            # 分析用户查询，决定处理策略
            strategy_data = self.analyze_user_query_for_strategy(message, session_id)
            strategy_data["user_query"] = message
            strategy_data["context_messages"] = context_messages or []

            # 执行策略
            result = await self.execute_strategy(strategy_data)
            return result

        except Exception as e:
            logger.error(f"❌ 临床对话执行失败: {e}")
            return {
                "success": False,
                "error": f"临床对话执行失败: {e}",
                "session_id": session_id
            }


# 为了向后兼容，保留原有的 ReasoningChain 类名
ReasoningChain = LangChainReasoningChain


async def test_langchain_reasoning_chain():
    """测试 LangChain 推理链功能"""
    print("🧪 开始测试 LangChain ReasoningChain...")

    # 创建模拟客户端
    try:
        mock_deepseek = deepseek_client
    except Exception as e:
        print(f"⚠️  DeepSeek 客户端初始化失败: {e}")
        mock_deepseek = None

    try:
        emr_client_instance = EMRHTTPClient(base_url="http://localhost:8001")
    except Exception as e:
        print(f"⚠️  EMR 客户端初始化失败: {e}")
        emr_client_instance = None

    # 创建 LangChain 推理链实例
    reasoning_chain = LangChainReasoningChain(mock_deepseek, emr_client_instance)

    # 测试用例
    test_cases = [
        {
            "name": "简单指令测试 - 清除记忆",
            "query": "清除记忆",
            "expected_strategy": "simple_command"
        },
        {
            "name": "工具调用测试 - 查看患者信息",
            "query": "查看患者 P001 的信息",
            "expected_strategy": "tool_call"
        },
        {
            "name": "复杂查询测试 - 肺癌风险评估",
            "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
            "expected_strategy": "recursive"
        },
        {
            "name": "标准推理测试 - 头痛",
            "query": "头痛应该怎么办",
            "expected_strategy": "standard"
        }
    ]

    results = []

    for test_case in test_cases:
        print(f"\n📋 测试: {test_case['name']}")
        print(f"   查询: {test_case['query'][:50]}{'...' if len(test_case['query']) > 50 else ''}")

        # 测试策略分析
        strategy_result = reasoning_chain.analyze_user_query_for_strategy(
            test_case["query"], "test_session"
        )

        print(f"   检测策略: {strategy_result['strategy']}")
        print(f"   预期策略: {test_case['expected_strategy']}")

        # 验证策略是否正确
        is_correct = strategy_result['strategy'] == test_case['expected_strategy']
        if is_correct:
            print("   ✅ 策略分析正确")
        else:
            print("   ❌ 策略分析错误")

        # 测试策略执行
        strategy_data = {
            "strategy": strategy_result['strategy'],
            "user_query": test_case['query'],
            "session_id": "test_session"
        }

        try:
            execution_result = await reasoning_chain.execute_strategy(strategy_data)
            execution_success = execution_result.get('success', False)

            if execution_success:
                print(f"   ✅ 策略执行成功")
                print(f"   响应模式: {execution_result.get('mode', 'unknown')}")
            else:
                print(f"   ❌ 策略执行失败: {execution_result.get('error', '未知错误')}")

            results.append({
                "test_name": test_case["name"],
                "strategy_correct": is_correct,
                "execution_success": execution_success,
                "mode": execution_result.get('mode', 'unknown')
            })

        except Exception as e:
            print(f"   ❌ 策略执行异常: {e}")
            results.append({
                "test_name": test_case["name"],
                "strategy_correct": is_correct,
                "execution_success": False,
                "error": str(e)
            })

    # 生成测试报告
    print(f"\n📊 测试报告:")
    total_tests = len(test_cases)
    strategy_correct_count = sum(1 for r in results if r["strategy_correct"])
    execution_success_count = sum(1 for r in results if r["execution_success"])

    print(f"   总测试用例数: {total_tests}")
    print(
        f"   策略分析正确率: {strategy_correct_count}/{total_tests} ({strategy_correct_count / total_tests * 100:.1f}%)")
    print(
        f"   策略执行成功率: {execution_success_count}/{total_tests} ({execution_success_count / total_tests * 100:.1f}%)")

    print(f"\n🎉 LangChain ReasoningChain 测试完成!")


def main():
    """主函数 - 运行测试"""
    print("🚀 启动 LangChain ReasoningChain 测试...")

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 运行异步测试
    asyncio.run(test_langchain_reasoning_chain())


if __name__ == "__main__":
    main()
