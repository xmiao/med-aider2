import asyncio
import json
import logging
import os
import sys
from typing import Any, List, Dict, Optional

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import PatientWorkspace

from src.core.config import config
from src.utils.helpers import *
from src.agents.llm_instance import call_llm_with_response, deepseek_client

# LangChain 集成
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI
LANGCHAIN_AVAILABLE = True

logger = logging.getLogger(__name__)


class ReasoningChain:
    """推理链管理"""

    def __init__(self, deepseek_client=None, emr_client=None):
        self.steps = []
        self.current_step = 0
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client
        self.patient_workspace = PatientWorkspace(emr_client)

        # 初始化 LangChain 组件
        self.langchain_available = LANGCHAIN_AVAILABLE
        self.langchain_chain = None
        self._initialize_langchain()

        # 简单指令映射
        self.simple_commands = {
            "清除记忆": "clear_memory",
            "重置会话": "clear_memory",
            "查看患者信息": "get_patient_info",
            "查看推理链": "get_reasoning_chain",
            "打开患者": "open_patient"
        }

        # 工具调用关键词
        self.tool_keywords = ["打开", "查看", "搜索", "获取", "调用", "工具", "患者", "病历", "记录"]

        # 递归分析关键词
        self.recursive_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]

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

    def _initialize_langchain(self):
        """初始化 LangChain 组件"""
        if not self.langchain_available:
            logger.info("⚠️ LangChain 不可用，使用基础推理功能")
            return

        try:
            # 创建 LangChain 提示模板
            clinical_prompt_template = ChatPromptTemplate.from_messages([
                ("system", """你是一个专业的临床医生，具有丰富的医学知识和临床经验。
                请基于患者数据和临床推理，提供准确、专业的医学建议。

                患者数据上下文:
                {patient_context}

                请按照以下步骤进行推理：
                1. 分析症状和体征
                2. 考虑鉴别诊断
                3. 评估风险因素
                4. 提供诊断建议
                5. 制定治疗计划"""),
                ("human", "{user_query}")
            ])

            # 创建 LangChain 链
            if hasattr(config, 'AGENT_MODEL'):
                # 使用配置中的模型
                llm = ChatOpenAI(
                    model=config.AGENT_MODEL,
                    temperature=0.1,
                    max_tokens=2000
                )
            else:
                # 默认模型
                llm = ChatOpenAI(
                    model="gpt-3.5-turbo",
                    temperature=0.1,
                    max_tokens=2000
                )

            # 构建 LangChain
            self.langchain_chain = clinical_prompt_template | llm | StrOutputParser()
            
            logger.info("✅ LangChain 初始化成功")

        except Exception as e:
            logger.error(f"❌ LangChain 初始化失败: {e}")
            self.langchain_available = False

    async def execute_with_langchain(self, user_query: str, session_id: str = "default", 
                                   patient_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """使用 LangChain 执行临床推理"""
        if not self.langchain_available or not self.langchain_chain:
            return {
                "success": False,
                "error": "LangChain 不可用",
                "session_id": session_id
            }

        try:
            self.add_step("LangChain推理", f"使用LangChain处理查询: {user_query}")

            # 准备患者上下文
            context_data = patient_context or {}
            if not context_data:
                # 尝试从患者工作空间获取上下文
                data_source_result = self.patient_workspace.get_session_data_source(session_id)
                if data_source_result["success"]:
                    context_data = data_source_result["data_source"]

            # 构建上下文字符串
            context_str = self._format_patient_context_for_langchain(context_data)

            # 执行 LangChain
            response = await self.langchain_chain.ainvoke({
                "user_query": user_query,
                "patient_context": context_str
            })

            self.add_step("LangChain响应", f"获得LangChain响应: {response[:100]}...")

            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "mode": "langchain",
                "reasoning_chain": self.get_current_chain()
            }

        except Exception as e:
            logger.error(f"❌ LangChain 执行失败: {e}")
            self.add_step("LangChain错误", f"LangChain执行失败: {e}")
            return {
                "success": False,
                "error": f"LangChain 执行失败: {e}",
                "session_id": session_id,
                "reasoning_chain": self.get_current_chain()
            }

    def _format_patient_context_for_langchain(self, patient_data: Dict[str, Any]) -> str:
        """格式化患者数据为 LangChain 可用的上下文"""
        if not patient_data:
            return "无患者数据"

        context_parts = []

        # 基本信息
        basic_info = patient_data.get("basic_info", {})
        if basic_info:
            context_parts.append(f"基本信息:")
            context_parts.append(f"- 姓名: {basic_info.get('name', '未知')}")
            context_parts.append(f"- 年龄: {basic_info.get('age', '未知')}")
            context_parts.append(f"- 性别: {basic_info.get('gender', '未知')}")

        # 临床数据
        clinical_data = patient_data.get("clinical_data", {})
        if clinical_data:
            context_parts.append(f"临床数据:")
            
            medical_history = clinical_data.get("medical_history", {})
            if medical_history:
                context_parts.append(f"- 慢性病: {', '.join(medical_history.get('chronic_conditions', []))}")
                context_parts.append(f"- 过敏史: {', '.join(medical_history.get('allergies', []))}")
                context_parts.append(f"- 用药: {', '.join(medical_history.get('medications', []))}")

            assessment = clinical_data.get("assessment", {})
            if assessment:
                context_parts.append(f"- 主要诊断: {assessment.get('primary_diagnosis', '未知')}")
                context_parts.append(f"- 严重程度: {assessment.get('severity', '未知')}")

        # 当前状态
        current_status = patient_data.get("current_status", {})
        if current_status:
            context_parts.append(f"当前状态:")
            
            current_visit = current_status.get("current_visit", {})
            if current_visit:
                context_parts.append(f"- 主诉: {current_visit.get('chief_complaint', '无')}")
                context_parts.append(f"- 症状: {', '.join(current_visit.get('symptoms', []))}")
                
                vital_signs = current_visit.get("vital_signs", {})
                if vital_signs:
                    context_parts.append(f"- 生命体征: 体温 {vital_signs.get('temperature', '未知')}, "
                                       f"血压 {vital_signs.get('blood_pressure', '未知')}")

        return "\n".join(context_parts) if context_parts else "无有效的患者数据"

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

        # 2. 检查是否需要工具调用（优先于递归分析）
        # 工具调用关键词：包含患者姓名、打开、查看等操作
        is_tool_call = (
                any(keyword in message_lower for keyword in self.tool_keywords) or
                # 检查是否包含患者姓名模式（中文姓名通常2-3个字符）
                (len(message.strip()) <= 10 and any(char in message for char in ['打开', '查看', '搜索'])) or
                # 检查是否直接是患者姓名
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
        # 复杂临床场景：包含多个症状、体征、检查建议等
        is_complex_clinical = (
                len(message) > 80 or  # 长文本
                any(keyword in message_lower for keyword in self.recursive_keywords) or  # 复杂关键词
                ("患者" in message and "症状" in message) or  # 患者症状描述
                ("建议" in message and "检查" in message) or  # 检查建议
                ("诊断" in message and "治疗" in message) or  # 诊断治疗
                ("心电图" in message and "分析" in message) or  # 心电图分析
                ("影像学" in message and "检查" in message)  # 影像学检查
        )

        if is_complex_clinical:
            return {
                "success": True,
                "response": "🔄 检测到复杂临床查询，启动递归分析",
                "instruction": "recursive_analysis",
                "session_id": session_id,
                "strategy": "recursive"
            }

        # 4. 默认使用标准临床推理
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

        # 创建推理链来统一管理步骤
        reasoning_chain = ReasoningChain(self.deepseek_client, self.emr_client)
        reasoning_chain.add_step("策略分析", f"确定处理策略: {strategy}")

        if strategy == "simple_command":
            instruction = strategy_data.get('instruction')
            reasoning_chain.add_step("执行指令", f"执行简单指令: {instruction}")
            
            # 处理患者工作空间相关指令
            if instruction == "open_patient":
                return await self._handle_open_patient(user_query, session_id, reasoning_chain)
            elif instruction == "get_patient_info":
                return await self._handle_get_patient_info(user_query, session_id, reasoning_chain)
            else:
                return {
                    "success": True,
                    "response": f"执行指令: {instruction}",
                    "session_id": session_id,
                    "mode": "command",
                    "reasoning_chain": reasoning_chain.get_current_chain()
                }

        elif strategy == "tool_call":
            reasoning_chain.add_step("工具调用", "启动工具调用流程")
            return await self.call_tool_with_llm(user_query, session_id, reasoning_chain, context_messages)

        elif strategy == "recursive":
            reasoning_chain.add_step("递归分析", "启动递归分析流程")
            return await self.handle_recursive_analysis(user_query, session_id, reasoning_chain, context_messages)

        elif strategy == "standard":
            reasoning_chain.add_step("标准推理", "启动标准临床推理流程")
            return await self.handle_standard_reasoning(user_query, session_id, reasoning_chain, context_messages)

        else:
            reasoning_chain.add_step("错误处理", f"未知策略: {strategy}")
            return {
                "success": False,
                "error": f"未知策略: {strategy}",
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

    async def call_tool_with_llm(self, user_query: str, session_id: str = "default",
                                 reasoning_chain: Optional['ReasoningChain'] = None,
                                 context_messages: List[Dict] = None) -> Dict[str, Any]:
        try:
            # 步骤 A: 从 EMR API 获取可用工具
            logger.info("🔍 正在从 EMR API 获取可用工具...")
            reasoning_chain.add_step("工具发现", "从EMR API获取可用工具列表")

            emr_tools = await self.emr_client.get_available_tools()
            if not emr_tools:
                logger.warning("❌ EMR API 没有提供任何工具。")
                reasoning_chain.add_step("工具发现失败", "EMR API没有提供任何工具")
                return {"success": False, "error": "EMR API 没有提供任何工具"}

            logger.info(f"✅ 发现 {len(emr_tools)} 个工具: {[t['name'] for t in emr_tools]}")
            reasoning_chain.add_step("工具发现成功", f"发现 {len(emr_tools)} 个可用工具")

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
            reasoning_chain.add_step("LLM分析", "使用DeepSeek分析用户查询并决定工具调用")

            # 构建包含上下文的消息列表
            messages_with_context = context_messages.copy() if context_messages else []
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
                reasoning_chain.add_step("LLM调用失败", f"DeepSeek API调用失败: {e}")
                return {"success": False, "error": f"DeepSeek API 调用失败: {e}"}

            # 使用ReasoningChain维护步骤，代替response_message
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            reasoning_chain.add_step("LLM分析完成", f"DeepSeek决定调用 {len(tool_calls) if tool_calls else 0} 个工具")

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
                # logger.info("🧠 正在让 DeepSeek 根据工具结果生成最终答案...")
                try:
                    final_response = await call_llm_with_response(
                        user_prompt="请基于工具调用结果回答用户的问题",
                        model=config.AGENT_MODEL,
                        messages=messages_for_final_response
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

    async def handle_recursive_analysis(self, message: str, session_id: str,
                                        reasoning_chain: Optional['ReasoningChain'] = None,
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """处理递归分析任务"""
        logger.info(f"🔄 启动递归分析: {message}...")

        if reasoning_chain is None:
            reasoning_chain = ReasoningChain(self.deepseek_client, self.emr_client)

        try:
            reasoning_chain.add_step("启动递归分析", f"分析复杂查询: {message}")
            # 第一步：任务拆解
            decomposition_prompt = f"""
            请将以下任务符合临床思维地拆解成合理、且简要的步骤（最多三步）：

            任务：{message}

            请返回一个JSON数组，每个元素包含：
            - task_id: 任务标识
            - description: 任务描述
            - tool_required: 是否需要调用工具
            - tool_name: 如果需要工具，指定工具名称
            - tool_parameters: 工具参数

            只返回JSON格式，不要其他内容。
            """

            decomposition_response = await call_llm_with_response(
                user_prompt=decomposition_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            print(f"""decomposition_response: {decomposition_response.choices[0].message.content}""")

            # 解析任务拆解结果
            try:
                decomposition_content = decomposition_response.choices[0].message.content
                tasks_data = json.loads(decomposition_content)

                # 检查返回的数据结构
                if isinstance(tasks_data, dict) and "steps" in tasks_data:
                    tasks = tasks_data["steps"]
                elif isinstance(tasks_data, list):
                    tasks = tasks_data
                else:
                    tasks = [
                        {
                            "task_id": "task_1",
                            "description": "数据收集和分析",
                            "tool_required": False
                        },
                        {
                            "task_id": "task_2",
                            "description": "临床推理和诊断",
                            "tool_required": False
                        }
                    ]
            except (json.JSONDecodeError, KeyError, AttributeError) as e:
                print(f"⚠️ 解析任务拆解结果失败: {e}")
                tasks = [
                    {
                        "task_id": "task_1",
                        "description": "数据收集和分析",
                        "tool_required": False
                    },
                    {
                        "task_id": "task_2",
                        "description": "临床推理和诊断",
                        "tool_required": False
                    }
                ]

            # 创建任务清单
            todo_list = []
            for task in tasks:
                if isinstance(task, dict):
                    todo_item = {
                        "task_id": task.get("task_id"),
                        "description": task.get("description"),
                        "tool_required": task.get("tool_required", False),
                        "tool_name": task.get("tool_name"),
                        "tool_parameters": task.get("tool_parameters", {}),
                        "status": "pending"
                    }
                    todo_list.append(todo_item)
                else:
                    print(f"⚠️ 跳过无效任务数据: {task}")

            logger.info(f"📋 任务拆解完成，共 {len(todo_list)} 个任务")

            # 第二步：执行任务
            execution_results = []
            for task in todo_list:
                logger.info(f"🔄 执行任务: {task['description']}")
                task_result = {
                    "task_id": task.get("task_id"),
                    "description": task.get("description"),
                    "tool_used": task.get("tool_required", False),
                    "result": {}
                }

                if task.get("tool_required"):
                    # 调用工具
                    tool_name = task.get("tool_name")
                    tool_params = task.get("tool_parameters", {})

                    try:
                        # 检查工具是否可用
                        available_tools = await self.emr_client.get_available_tools()
                        tool_names = [tool["name"] for tool in available_tools]

                        if tool_name not in tool_names:
                            # 工具不存在，使用LLM推理
                            reasoning_prompt = f"""
                            执行临床推理任务：

                            任务描述：{task.get('description')}
                            原始查询：{message}

                            请提供专业的临床推理结果。
                            """

                            reasoning_response = await call_llm_with_response(
                                user_prompt=reasoning_prompt,
                                model=config.AGENT_MODEL
                            )

                            task_result["result"] = {
                                "success": True,
                                "response": reasoning_response.choices[0].message.content,
                                "tool_unavailable": True
                            }
                            task["status"] = "completed"
                        else:
                            # 工具存在，正常调用
                            tool_result = await self.emr_client.call_tool(tool_name, tool_params)
                            task_result["result"] = {
                                "success": True,
                                "tool": tool_name,
                                "result": tool_result
                            }
                            task["status"] = "completed"
                    except Exception as e:
                        task_result["result"] = {
                            "success": False,
                            "error": f"工具调用失败: {e}"
                        }
                        task["status"] = "failed"
                else:
                    # 使用LLM进行推理
                    reasoning_prompt = f"""
                    执行临床推理任务：

                    任务描述：{task.get('description')}
                    原始查询：{message}

                    请提供专业的临床推理结果。
                    """

                    try:
                        reasoning_response = await call_llm_with_response(
                            user_prompt=reasoning_prompt,
                            model=config.AGENT_MODEL
                        )

                        task_result["result"] = {
                            "success": True,
                            "response": reasoning_response.choices[0].message.content
                        }
                        task["status"] = "completed"
                    except Exception as e:
                        task_result["result"] = {
                            "success": False,
                            "error": f"推理失败: {e}"
                        }
                        task["status"] = "failed"

                execution_results.append(task_result)

            # 第三步：结果整合
            integration_prompt = f"""
            基于以下任务执行结果，进行综合临床分析：

            原始问题：
            {message}

            任务执行结果：
            {json.dumps(execution_results, ensure_ascii=False, indent=2)}
            
            请基于任务执行的结果，简明扼要回答原始问题。
            """

            integration_response = await call_llm_with_response(
                user_prompt=integration_prompt,
                model=config.AGENT_MODEL,
                system_prompt="你是一个临床推理专家，能够整合多个任务结果进行综合诊断。"
            )

            final_response = integration_response.choices[0].message.content

            return {
                "success": True,
                "response": final_response,
                "session_id": session_id,
                "recursive_analysis": True,
                "execution_results": execution_results,
                "mode": "recursive"
            }

        except Exception as e:
            logger.error(f"❌ 递归分析执行失败: {e}")
            return {
                "success": False,
                "error": f"递归分析执行失败: {e}",
                "session_id": session_id
            }

    async def handle_standard_reasoning(self, message: str, session_id: str,
                                        reasoning_chain: Optional['ReasoningChain'] = None,
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """处理标准临床推理"""
        logger.info(f"🧠 使用标准临床推理: {message[:50]}...")

        if reasoning_chain is None:
            reasoning_chain = ReasoningChain(self.deepseek_client, self.emr_client)

        try:
            reasoning_chain.add_step("启动标准推理", f"分析用户查询: {message}")

            # 优先尝试使用 LangChain
            if reasoning_chain.langchain_available:
                reasoning_chain.add_step("LangChain集成", "尝试使用LangChain进行临床推理")
                
                # 获取患者上下文数据
                data_source_result = reasoning_chain.patient_workspace.get_session_data_source(session_id)
                patient_context = data_source_result.get("data_source") if data_source_result["success"] else None
                
                # 使用 LangChain 执行推理
                langchain_result = await reasoning_chain.execute_with_langchain(
                    message, session_id, patient_context
                )
                
                if langchain_result["success"]:
                    reasoning_chain.add_step("LangChain成功", "LangChain推理完成")
                    return {
                        "success": True,
                        "response": langchain_result["response"],
                        "session_id": session_id,
                        "reasoning_chain": reasoning_chain.get_current_chain(),
                        "mode": "langchain_standard"
                    }
                else:
                    reasoning_chain.add_step("LangChain回退", f"LangChain失败，回退到基础推理: {langchain_result.get('error')}")

            # 如果 LangChain 不可用或失败，使用基础推理
            reasoning_chain.add_step("基础推理", "使用基础临床推理流程")

            # 第一步：问题分析
            reasoning_chain.add_step("问题分析", f"分析用户查询: {message}")

            # 第二步：临床思维链推理
            thinking_prompt = f"""
            <think>
            请对以下临床问题进行思维链推理：

            问题：{message}

            请按照以下步骤进行推理：
            1. 识别关键症状和体征
            2. 分析可能的病理生理机制
            3. 考虑鉴别诊断
            4. 评估风险因素
            5. 制定初步诊断和治疗计划

            请详细描述你的推理过程。
            </think>
            """

            # 构建包含上下文的消息列表
            messages_with_context = context_messages.copy() if context_messages else []
            messages_with_context.append({"role": "user", "content": thinking_prompt})

            # 使用 DeepSeek 进行思维链推理
            thinking_response = await call_llm_with_response(
                user_prompt=thinking_prompt,
                model=config.AGENT_MODEL,
                messages=messages_with_context,
                system_prompt="你是一个专业的临床医生，能够进行准确的临床推理和诊断。"
            )

            thinking_content = thinking_response.choices[0].message.content
            reasoning_chain.add_step("思维链推理", thinking_content)

            # 第三步：生成最终答案
            final_prompt = f"""
            基于以下思维链推理，请给出直接的问题答案和依据：

            原始问题：{message}

            思维链推理：
            {thinking_content}

            请提供：
            1. 直接的问题答案
            2. 推理依据
            3. 临床建议
            """

            final_response = await call_llm_with_response(
                user_prompt=final_prompt,
                model=config.AGENT_MODEL,
                system_prompt="你是一个专业的临床医生，能够提供准确的诊断和建议。"
            )

            final_answer = final_response.choices[0].message.content
            reasoning_chain.add_step("最终答案", final_answer)

            return {
                "success": True,
                "response": final_answer,
                "session_id": session_id,
                "reasoning_chain": reasoning_chain.get_current_chain(),
                "mode": "standard_reasoning"
            }

        except Exception as e:
            logger.error(f"❌ 标准临床推理失败: {e}")
            return {
                "success": False,
                "error": f"标准临床推理失败: {e}",
                "session_id": session_id
            }

    async def _handle_open_patient(self, user_query: str, session_id: str, 
                                  reasoning_chain: 'ReasoningChain') -> Dict[str, Any]:
        """处理打开患者指令"""
        try:
            # 从查询中提取患者ID
            patient_id = self._extract_patient_id(user_query)
            if not patient_id:
                return {
                    "success": False,
                    "error": "无法从查询中识别患者ID，请使用格式：打开 P001 或 打开患者 P001",
                    "session_id": session_id
                }

            reasoning_chain.add_step("打开患者", f"尝试打开患者: {patient_id}")
            
            # 使用患者工作空间打开患者
            result = await self.patient_workspace.open_patient(patient_id, session_id)
            
            if result["success"]:
                reasoning_chain.add_step("患者打开成功", 
                                       f"成功打开患者 {result['patient_name']}，加载 {len(result['data_sources'])} 个数据源")
                
                # 获取患者数据源用于后续推理
                data_source = self.patient_workspace.get_session_data_source(session_id)
                
                return {
                    "success": True,
                    "response": result["message"],
                    "session_id": session_id,
                    "patient_id": patient_id,
                    "patient_name": result["patient_name"],
                    "data_sources": result["data_sources"],
                    "data_source": data_source.get("data_source") if data_source["success"] else None,
                    "mode": "patient_workspace",
                    "reasoning_chain": reasoning_chain.get_current_chain()
                }
            else:
                reasoning_chain.add_step("患者打开失败", f"打开患者失败: {result.get('error', '未知错误')}")
                return {
                    "success": False,
                    "error": result.get("error", "打开患者失败"),
                    "session_id": session_id,
                    "reasoning_chain": reasoning_chain.get_current_chain()
                }

        except Exception as e:
            logger.error(f"❌ 处理打开患者指令失败: {e}")
            reasoning_chain.add_step("指令处理失败", f"处理打开患者指令失败: {e}")
            return {
                "success": False,
                "error": f"处理打开患者指令失败: {e}",
                "session_id": session_id,
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

    async def _handle_get_patient_info(self, user_query: str, session_id: str,
                                      reasoning_chain: 'ReasoningChain') -> Dict[str, Any]:
        """处理获取患者信息指令"""
        try:
            reasoning_chain.add_step("获取患者信息", "从患者工作空间获取当前患者信息")
            
            # 获取会话数据源
            data_source_result = self.patient_workspace.get_session_data_source(session_id)
            
            if not data_source_result["success"]:
                reasoning_chain.add_step("获取患者信息失败", "当前会话没有打开的患者")
                return {
                    "success": False,
                    "error": "当前会话没有打开的患者，请先使用'打开患者'指令",
                    "session_id": session_id,
                    "reasoning_chain": reasoning_chain.get_current_chain()
                }

            data_source = data_source_result["data_source"]
            reasoning_chain.add_step("患者信息获取成功", 
                                   f"获取到患者 {data_source['patient_name']} 的信息")
            
            # 构建患者信息摘要
            patient_info = self._format_patient_info(data_source)
            
            return {
                "success": True,
                "response": patient_info,
                "session_id": session_id,
                "patient_id": data_source["patient_id"],
                "patient_name": data_source["patient_name"],
                "data_source": data_source,
                "mode": "patient_info",
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

        except Exception as e:
            logger.error(f"❌ 处理获取患者信息指令失败: {e}")
            reasoning_chain.add_step("指令处理失败", f"处理获取患者信息指令失败: {e}")
            return {
                "success": False,
                "error": f"处理获取患者信息指令失败: {e}",
                "session_id": session_id,
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

    def _extract_patient_id(self, user_query: str) -> Optional[str]:
        """从用户查询中提取患者ID"""
        # 支持多种格式：打开 P001、打开患者P001、查看P001等
        import re
        
        # 匹配患者ID模式：P后跟数字
        patterns = [
            r'打开\s*患者?\s*([Pp]\d+)',
            r'查看\s*患者?\s*([Pp]\d+)',
            r'搜索\s*患者?\s*([Pp]\d+)',
            r'([Pp]\d+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, user_query, re.IGNORECASE)
            if match:
                patient_id = match.group(1).upper()  # 统一转为大写
                return patient_id
        
        return None

    def _format_patient_info(self, data_source: Dict[str, Any]) -> str:
        """格式化患者信息为可读文本"""
        basic_info = data_source.get("basic_info", {})
        clinical_data = data_source.get("clinical_data", {})
        current_status = data_source.get("current_status", {})
        
        info_lines = [
            f"👤 患者基本信息:",
            f"   - 姓名: {basic_info.get('name', '未知')}",
            f"   - 年龄: {basic_info.get('age', '未知')}",
            f"   - 性别: {basic_info.get('gender', '未知')}",
            f"   - 患者ID: {basic_info.get('patient_id', '未知')}",
            "",
            f"🏥 当前就诊情况:"
        ]
        
        # 添加当前就诊信息
        current_visit = current_status.get("current_visit", {})
        if current_visit:
            info_lines.extend([
                f"   - 主诉: {current_visit.get('chief_complaint', '无')}",
                f"   - 症状: {', '.join(current_visit.get('symptoms', []))}",
                f"   - 严重程度: {current_visit.get('severity', '未知')}"
            ])
        
        # 添加医疗史摘要
        medical_history = clinical_data.get("medical_history", {})
        if medical_history:
            info_lines.extend([
                "",
                f"📋 医疗史摘要:",
                f"   - 慢性病: {', '.join(medical_history.get('chronic_conditions', []))}",
                f"   - 过敏史: {', '.join(medical_history.get('allergies', []))}",
                f"   - 用药: {', '.join(medical_history.get('medications', []))}"
            ])
        
        # 添加诊断信息
        assessment = clinical_data.get("assessment", {})
        if assessment:
            info_lines.extend([
                "",
                f"🔍 诊断信息:",
                f"   - 主要诊断: {assessment.get('primary_diagnosis', '未知')}",
                f"   - 严重程度: {assessment.get('severity', '未知')}"
            ])
        
        return "\n".join(info_lines)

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


async def test_reasoning_chain():
    """测试推理链功能"""
    print("🧪 开始测试 ReasoningChain...")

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

    # 创建推理链实例
    reasoning_chain = ReasoningChain(mock_deepseek, emr_client_instance)

    # 扩展测试用例
    test_cases = [
        # {
        #     "name": "简单指令测试 - 清除记忆",
        #     "query": "清除记忆",
        #     "expected_strategy": "simple_command"
        # },
        # {
        #     "name": "简单指令测试 - 重置会话",
        #     "query": "重置会话",
        #     "expected_strategy": "simple_command"
        # },
        # {
        #     "name": "工具调用测试 - 查看患者信息",
        #     "query": "查看患者 P001 的信息",
        #     "expected_strategy": "tool_call"
        # },
        # {
        #     "name": "工具调用测试 - 搜索病历",
        #     "query": "搜索黎明的病历记录",
        #     "expected_strategy": "tool_call"
        # },
        # {
        #     "name": "复杂查询测试 - 肺癌风险评估",
        #     "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
        #     "expected_strategy": "recursive"
        # },
        # {
        #     "name": "复杂查询测试 - 心电图分析",
        #     "query": "患者男性，55岁，有高血压病史，近期出现胸痛症状，心电图显示窦性心动过速，ST段压低，T波倒置，请分析心电图结果并建议进一步检查",
        #     "expected_strategy": "recursive"
        # },
        # {
        #     "name": "复杂查询测试 - 多症状分析",
        #     "query": "患者女性，45岁，出现发热、咳嗽、乏力、食欲不振等症状，请进行全面的临床分析",
        #     "expected_strategy": "recursive"
        # },
        {
            "name": "标准推理测试 - 头痛",
            "query": "头痛应该怎么办",
            "expected_strategy": "standard"
        },
        # {
        #     "name": "标准推理测试 - 发热",
        #     "query": "发热38.5度需要怎么处理",
        #     "expected_strategy": "standard"
        # },
        # {
        #     "name": "标准推理测试 - 腹痛",
        #     "query": "右下腹疼痛可能是什么原因",
        #     "expected_strategy": "standard"
        # },
        # {
        #     "name": "边界测试 - 空查询",
        #     "query": "",
        #     "expected_strategy": "standard"
        # },
        # {
        #     "name": "边界测试 - 长文本",
        #     "query": "这是一个非常长的文本" * 20,
        #     "expected_strategy": "recursive"
        # }
    ]

    strategy_analysis_results = []
    execution_results = []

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

        strategy_analysis_results.append({
            "test_name": test_case["name"],
            "query": test_case["query"],
            "detected_strategy": strategy_result['strategy'],
            "expected_strategy": test_case['expected_strategy'],
            "is_correct": is_correct
        })

        # 测试策略执行（使用模拟客户端）
        strategy_data = {
            "strategy": strategy_result['strategy'],
            "user_query": test_case['query'],
            "session_id": "test_session"
        }

        try:
            execution_result = await reasoning_chain.execute_strategy(strategy_data)
            execution_success = execution_result.get('success', False)

            print(f"   执行结果：")
            print(execution_result)

            if execution_success:
                print(f"   ✅ 策略执行成功")
                print(f"   响应模式: {execution_result.get('mode', 'unknown')}")
            else:
                print(f"   ❌ 策略执行失败: {execution_result.get('error', '未知错误')}")

            execution_results.append({
                "test_name": test_case["name"],
                "success": execution_success,
                "mode": execution_result.get('mode', 'unknown'),
                "error": execution_result.get('error', None)
            })

            # 插入 execute_strategy 执行并输出结果
            print(f"   🔍 执行策略详细结果:")
            if execution_success:
                response = execution_result.get('response', '')
                if response:
                    print(f"      响应内容: {response}")

                tools_used = execution_result.get('tools_used', [])
                if tools_used:
                    print(f"      使用的工具: {tools_used}")

                mode = execution_result.get('mode', 'unknown')
                print(f"      执行模式: {mode}")

                # 输出推理链信息
                reasoning_chain_steps = execution_result.get('reasoning_chain', [])
                if reasoning_chain_steps:
                    print(f"      推理链步骤数: {len(reasoning_chain_steps)}")
                    for step in reasoning_chain_steps:
                        print(f"        步骤 {step['step']}: {step['type']} - {step['content'][:50]}...")
            else:
                print(f"      执行失败: {execution_result.get('error', '未知错误')}")

            print("   " + "=" * 50)

        except Exception as e:
            print(f"   ❌ 策略执行异常: {e}")
            execution_results.append({
                "test_name": test_case["name"],
                "success": False,
                "mode": "error",
                "error": str(e)
            })

    # 生成测试报告
    print(f"\n📊 测试报告:")
    print(f"   总测试用例数: {len(test_cases)}")

    strategy_correct_count = sum(1 for r in strategy_analysis_results if r["is_correct"])
    print(
        f"   策略分析正确率: {strategy_correct_count}/{len(test_cases)} ({strategy_correct_count / len(test_cases) * 100:.1f}%)")

    execution_success_count = sum(1 for r in execution_results if r["success"])
    print(
        f"   策略执行成功率: {execution_success_count}/{len(test_cases)} ({execution_success_count / len(test_cases) * 100:.1f}%)")

    print(f"\n📊 推理链步骤统计:")
    chain_steps = reasoning_chain.get_current_chain()
    for step in chain_steps:
        print(f"   步骤 {step['step']}: {step['type']} - {step['content'][:50]}...")

    print(f"\n🎉 测试完成! 共执行 {len(test_cases)} 个测试用例")


def main():
    """主函数 - 运行测试"""
    print("🚀 启动 ReasoningChain 测试...")

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 运行异步测试
    asyncio.run(test_reasoning_chain())


if __name__ == "__main__":
    main()
