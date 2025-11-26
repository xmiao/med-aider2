"""
工具调用策略
处理需要调用EMR工具的查询，如打开患者、查看记录等
"""

import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class ToolCallStrategy(BaseStrategy):
    """
    工具调用策略类
    
    处理需要调用EMR工具的查询，优先级较高
    """

    def __init__(self, name: str = "tool_call", emr_client=None, patient_workspace=None):
        """初始化工具调用策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 移除硬编码关键词，改为LLM动态分析
        self.tool_categories = {
            "patient_operations": ["打开患者", "查看患者", "获取患者信息"],
            "data_retrieval": ["查看记录", "获取数据", "搜索信息"],
            "medical_records": ["病历", "检查报告", "检验结果"],
            "system_tools": ["工具调用", "API调用", "系统操作"]
        }

    def get_priority(self) -> int:
        """获取优先级，工具调用优先级较高"""
        return 20

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理需要调用EMR工具的查询，如打开患者、查看记录、获取检查报告等"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return [
            "打开", "查看", "搜索", "获取", "调用", "工具",
            "患者", "病历", "记录", "检查", "报告", "数据"
        ]

    async def can_handle(self, query: str) -> bool:
        """
        使用LLM分析判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 使用LLM分析是否为工具调用查询
            analysis_prompt = f"""
你是一个医疗AI系统的工具调用分析专家。请分析以下用户查询是否需要调用EMR工具。

**用户查询**: {query}

**工具调用类型**:
1. **患者操作**: 打开患者、查看患者信息、获取患者数据等
2. **数据检索**: 查看记录、获取数据、搜索信息等
3. **医疗记录**: 病历、检查报告、检验结果等
4. **系统工具**: 工具调用、API调用、系统操作等

**判断标准**:
- 需要获取或操作患者数据
- 需要查看医疗记录或报告
- 需要调用EMR系统功能
- 包含明确的患者ID或医疗数据请求
- 不涉及复杂的医疗诊断或推理

**输出格式**:
请直接返回 "true" 或 "false"，不要添加任何解释。

请分析该查询是否需要工具调用：
            """
            
            # 调用LLM进行分析
            response = await call_llm_with_response(
                user_prompt=analysis_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=10
            )
            
            result = response.choices[0].message.content.strip().lower()
            can_handle = result == "true"
            
            self.logger.info(f"🤖 LLM分析工具调用 '{query[:30]}...': {can_handle}")
            
            return can_handle
            
        except Exception as e:
            self.logger.error(f"❌ LLM分析工具调用失败: {e}")
            # 如果LLM分析失败，使用简单的关键词匹配作为后备
            query_lower = query.lower().strip()
            
            # 检查是否包含工具调用相关词汇
            tool_keywords = ["打开", "查看", "搜索", "获取", "调用", "工具", "患者", "病历", "记录", "检查", "报告", "数据"]
            has_tool_keyword = any(keyword in query_lower for keyword in tool_keywords)
            
            # 检查是否是患者ID
            is_patient_id = (
                len(query.strip()) <= 10 and 
                any(char in query for char in ['P', 'p']) and 
                any(char.isdigit() for char in query)
            )
            
            # 检查是否是不需要复杂推理的医疗查询
            is_simple_medical_query = (
                len(query.strip()) <= 20 and
                not any(keyword in query_lower for keyword in ['症状', '诊断', '治疗', '原因', '可能'])
            )
            
            return has_tool_keyword or is_patient_id or is_simple_medical_query

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行工具调用策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        try:
            self.logger.info(f"🔧 执行工具调用策略: {query}")
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 执行工具调用
            result = await self._execute_tool_call(query, session_id, patient_context, context_messages)
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 工具调用策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="工具调用执行失败",
                session_id=session_id,
                error=f"工具调用失败: {e}"
            )

    def _is_patient_id(self, query: str) -> bool:
        """
        检查是否是患者ID
        
        Args:
            query: 查询字符串
            
        Returns:
            是否是患者ID
        """
        import re
        
        query_stripped = query.strip()
        
        # 检查是否是纯患者ID（如 P001）
        if re.match(r"^[Pp]\d+$", query_stripped):
            return True
            
        return False

    async def _execute_tool_call(self, query: str, session_id: str, 
                                patient_context: Dict[str, Any], 
                                context_messages: List[Dict]) -> StrategyResult:
        """
        执行具体的工具调用
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            
        Returns:
            执行结果
        """
        if not self.emr_client:
            return self._create_result(
                success=False,
                response="❌ EMR客户端未初始化",
                session_id=session_id,
                error="EMR客户端未初始化"
            )
        
        try:
            # 步骤1: 从EMR API获取可用工具
            self.logger.info("🔍 正在从EMR API获取可用工具...")
            
            emr_tools = await self.emr_client.get_available_tools()
            if not emr_tools:
                self.logger.warning("❌ EMR API没有提供任何工具")
                return self._create_result(
                    success=False,
                    response="❌ EMR API没有提供任何工具",
                    session_id=session_id,
                    error="EMR API没有提供任何工具"
                )
            
            self.logger.info(f"✅ 发现 {len(emr_tools)} 个工具: {[t['name'] for t in emr_tools]}")
            
            # 步骤2: 使用LLM决定调用哪些工具
            tool_result = await self._call_llm_for_tool_selection(
                query, session_id, patient_context, context_messages, emr_tools
            )
            
            return tool_result
            
        except Exception as e:
            self.logger.error(f"❌ 工具调用执行失败: {e}")
            return self._create_result(
                success=False,
                response="工具调用执行失败",
                session_id=session_id,
                error=f"工具调用执行失败: {e}"
            )

    async def _call_llm_for_tool_selection(self, query: str, session_id: str,
                                          patient_context: Dict[str, Any],
                                          context_messages: List[Dict],
                                          emr_tools: List[Dict]) -> StrategyResult:
        """
        使用LLM选择和调用工具
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            emr_tools: EMR工具列表
            
        Returns:
            执行结果
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 将EMR工具转换为LLM函数调用格式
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
            
            messages_with_context.append({"role": "user", "content": query})
            
            # 调用LLM进行工具选择
            response = await call_llm_with_response(
                user_prompt=query,
                model=config.AGENT_MODEL,
                messages=messages_with_context,
                tools=http_tools,
                tool_choice="auto"
            )
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            # 步骤3: 执行工具调用
            if tool_calls:
                return await self._execute_tool_calls(
                    tool_calls, query, session_id, messages_with_context, response_message
                )
            else:
                # 没有工具调用，直接返回LLM的回答
                self.logger.info("📝 LLM直接回答，无需工具调用")
                return self._create_result(
                    success=True,
                    response=response_message.content,
                    session_id=session_id,
                    data={
                        "tools_used": [],
                        "direct_response": True,
                        "mode": "direct"
                    }
                )
                
        except Exception as e:
            self.logger.error(f"❌ LLM工具选择失败: {e}")
            return self._create_result(
                success=False,
                response="LLM工具选择失败",
                session_id=session_id,
                error=f"LLM工具选择失败: {e}"
            )

    async def _execute_tool_calls(self, tool_calls: List, query: str, session_id: str,
                                  messages_with_context: List[Dict], response_message) -> StrategyResult:
        """
        执行具体的工具调用
        
        Args:
            tool_calls: 工具调用列表
            query: 原始查询
            session_id: 会话ID
            messages_with_context: 包含上下文的消息列表
            response_message: LLM响应消息
            
        Returns:
            执行结果
        """
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            self.logger.info(f"🛠️ LLM决定调用 {len(tool_calls)} 个工具...")
            
            messages_for_final_response = [
                {"role": "user", "content": query},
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
            
            patient_opened = False
            patient_id = None
            
            for tool_call in tool_calls:
                tool_name = tool_call.function.name
                
                try:
                    if tool_call.function.arguments and tool_call.function.arguments.strip():
                        tool_args = json.loads(tool_call.function.arguments)
                    else:
                        self.logger.warning(f"⚠️ 工具 {tool_name} 参数为空，使用默认参数")
                        tool_args = {}
                except json.JSONDecodeError:
                    self.logger.error(f"❌ 解析工具参数失败: {tool_call.function.arguments}")
                    tool_args = {}
                
                self.logger.info(f"  -> 调用工具: {tool_name} (参数: {tool_args})")
                
                try:
                    result = await self.emr_client.call_tool(tool_name, tool_args)
                    tool_result_content = json.dumps(result, ensure_ascii=False, indent=2)
                    
                    # 如果是打开患者的工具，需要更新患者工作空间
                    if tool_name in ["get_patient_record", "open_patient_record"] and self.patient_workspace:
                        try:
                            result_data = json.loads(tool_result_content)
                            if result_data.get("success"):
                                if tool_name == "get_patient_record":
                                    patient_id = tool_args.get("patient_id")
                                else:  # open_patient_record
                                    patient_id = result_data.get("patient_record", {}).get("record", {}).get("patient_id")
                                
                                if patient_id:
                                    # 打开患者并更新工作空间
                                    workspace_result = await self.patient_workspace.open_patient(patient_id, session_id)
                                    if workspace_result["success"]:
                                        patient_opened = True
                                        self.logger.info(f"✅ 已在工作空间中打开患者: {patient_id}")
                                    else:
                                        self.logger.warning(f"⚠️ 工作空间打开患者失败: {workspace_result.get('error')}")
                        except Exception as workspace_error:
                            self.logger.error(f"❌ 更新患者工作空间失败: {workspace_error}")
                    
                except Exception as e:
                    tool_result_content = f"工具执行出错: {e}"
                
                self.logger.info(f"  <- 工具返回: {tool_result_content}")
                messages_for_final_response.append(
                    {
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": tool_name,
                        "content": tool_result_content,
                    }
                )
            
            # 步骤4: 让LLM根据工具结果生成最终答案
            final_messages = []
            
            # 添加原始用户消息
            final_messages.append({"role": "user", "content": query})
            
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
            
            # 添加所有tool响应消息
            for tool_call in tool_calls:
                tool_response = None
                for msg in messages_for_final_response:
                    if msg.get("role") == "tool" and msg.get("tool_call_id") == tool_call.id:
                        tool_response = msg
                        break
                
                if tool_response:
                    final_messages.append(tool_response)
                else:
                    final_messages.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": tool_call.function.name,
                        "content": "工具执行完成，但没有返回结果"
                    })
            
            # 构建增强的提示，包含患者工作空间信息
            enhanced_prompt = "请基于工具调用结果回答用户的问题"
            if patient_opened and self.patient_workspace:
                try:
                    patient_context = await self._get_patient_context(session_id)
                    if patient_context and patient_context.get("success"):
                        enhanced_prompt += f"\n\n当前患者上下文：\n{json.dumps(patient_context['data_source'], ensure_ascii=False, indent=2)}"
                except Exception as e:
                    self.logger.warning(f"⚠️ 获取患者上下文失败: {e}")
            
            final_response = await call_llm_with_response(
                user_prompt=enhanced_prompt,
                model=config.AGENT_MODEL,
                messages=final_messages
            )
            final_answer = final_response.choices[0].message.content
            
            # 如果成功打开了患者，在响应中添加提示
            if patient_opened:
                final_answer = f"✅ **患者已成功打开，工作空间已更新**\n\n{final_answer}"
            
            return self._create_result(
                success=True,
                response=final_answer,
                session_id=session_id,
                data={
                    "tools_used": [tc.function.name for tc in tool_calls],
                    "raw_tool_results": [msg["content"] for msg in messages_for_final_response if msg.get("role") == "tool"],
                    "patient_opened": patient_opened,
                    "patient_id": patient_id,
                    "mode": "emr_api"
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ 工具调用执行失败: {e}")
            return self._create_result(
                success=False,
                response="工具调用执行失败",
                session_id=session_id,
                error=f"工具调用执行失败: {e}"
            )
