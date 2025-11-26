"""
简单命令策略
处理简单的系统指令，如清除记忆、重置会话等
"""

import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class SimpleCommandStrategy(BaseStrategy):
    """
    简单命令策略类
    
    处理简单的系统指令，优先级最高
    """

    def __init__(self, name: str = "simple_command", emr_client=None, patient_workspace=None):
        """初始化简单命令策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 移除硬编码映射，改为LLM动态分析
        self.command_categories = {
            "memory_management": ["清除记忆", "重置会话", "清空记忆", "清理记忆", "reset", "clear"],
            "patient_info": ["查看患者信息", "查看信息", "患者信息", "info"],
            "system_info": ["查看推理链", "推理链", "status", "状态"],
            "help_commands": ["帮助", "help", "?"],
            "exit_commands": ["退出", "exit", "quit"],
            "patient_operations": ["打开", "open", "查看", "view", "获取", "get", "搜索", "search"]
        }

    def get_priority(self) -> int:
        """获取优先级，简单命令优先级最高"""
        return 10

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理简单系统指令，如清除记忆、重置会话、查看信息等"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        all_commands = []
        for category_commands in self.command_categories.values():
            all_commands.extend(category_commands)
        return list(set(all_commands))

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
            
            # 使用LLM分析是否为简单命令
            analysis_prompt = f"""
你是一个医疗AI系统的命令分析专家。请分析以下用户查询是否为简单系统命令。

**用户查询**: {query}

**简单命令类型**:
1. **记忆管理**: 清除记忆、重置会话、清空记忆等
2. **患者信息**: 查看患者信息、患者信息、info等
3. **系统信息**: 查看推理链、状态、status等
4. **帮助命令**: 帮助、help、?等
5. **退出命令**: 退出、exit、quit等
6. **患者操作**: 打开患者、查看数据、搜索信息等

**判断标准**:
- 简单命令通常是短小、明确的指令
- 不涉及复杂的医疗推理或诊断
- 主要是系统操作或信息获取
- 长度一般较短（通常不超过20个字符）

**输出格式**:
请直接返回 "true" 或 "false"，不要添加任何解释。

请分析该查询是否为简单命令：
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
            
            self.logger.info(f"🤖 LLM分析简单命令 '{query[:30]}...': {can_handle}")
            
            return can_handle
            
        except Exception as e:
            self.logger.error(f"❌ LLM分析简单命令失败: {e}")
            # 如果LLM分析失败，使用简单的关键词匹配作为后备
            query_lower = query.lower().strip()
            
            # 检查是否包含简单指令关键词
            for category_commands in self.command_categories.values():
                for cmd in category_commands:
                    if cmd in query_lower:
                        return True
            
            # 检查是否是极短的命令（可能是缩写）
            if len(query.strip()) <= 3:
                return True
                
            return False

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行简单命令策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        start_time = None  # 这里可以添加时间统计
        
        try:
            self.logger.info(f"🎯 执行简单命令: {query}")
            
            # 解析命令
            command = await self._parse_command(query)
            
            if not command:
                return self._create_result(
                    success=False,
                    response="无法识别的简单命令",
                    session_id=session_id,
                    error=f"无法解析命令: {query}"
                )
            
            # 执行对应的命令处理
            result = await self._execute_command(command, query, session_id)
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 简单命令策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="简单命令执行失败",
                session_id=session_id,
                error=f"执行失败: {e}"
            )

    async def _parse_command(self, query: str) -> str:
        """
        使用LLM解析命令
        
        Args:
            query: 用户查询
            
        Returns:
            解析后的命令
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 使用LLM解析命令
            parse_prompt = f"""
你是一个医疗AI系统的命令解析专家。请分析以下用户查询，将其归类到合适的命令类型。

**用户查询**: {query}

**命令类型**:
1. **clear_memory**: 清除记忆、重置会话、清空记忆等
2. **get_patient_info**: 查看患者信息、患者信息、info等
3. **get_reasoning_chain**: 查看推理链、状态、status等
4. **help**: 帮助、help、?等
5. **exit**: 退出、exit、quit等
6. **patient_open**: 打开患者、open患者等
7. **patient_info**: 查看数据、搜索信息、获取信息等
8. **unknown**: 无法识别的命令

**解析规则**:
- 优先匹配明确的命令类型
- 如果是患者操作，区分是打开患者还是查看信息
- 如果无法归类，返回unknown

**输出格式**:
请直接返回命令类型（如：clear_memory、get_patient_info等），不要添加任何解释。

请解析该查询的命令类型：
            """
            
            # 调用LLM进行解析
            response = await call_llm_with_response(
                user_prompt=parse_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=50
            )
            
            command = response.choices[0].message.content.strip().lower()
            
            # 验证返回的命令是否有效
            valid_commands = [
                "clear_memory", "get_patient_info", "get_reasoning_chain", 
                "help", "exit", "patient_open", "patient_info", "unknown"
            ]
            
            if command not in valid_commands:
                command = "unknown"
            
            self.logger.info(f"🤖 LLM解析命令 '{query[:30]}...' -> {command}")
            
            return command
            
        except Exception as e:
            self.logger.error(f"❌ LLM解析命令失败: {e}")
            # 如果LLM解析失败，使用简单的规则作为后备
            query_lower = query.lower().strip()
            
            # 检查记忆管理命令
            if any(cmd in query_lower for cmd in ["清除记忆", "重置会话", "清空记忆", "reset", "clear"]):
                return "clear_memory"
            
            # 检查帮助命令
            if any(cmd in query_lower for cmd in ["帮助", "help", "?"]):
                return "help"
            
            # 检查退出命令
            if any(cmd in query_lower for cmd in ["退出", "exit", "quit"]):
                return "exit"
            
            # 检查患者操作命令
            if query_lower.startswith("打开") or query_lower.startswith("open"):
                return "patient_open"
            elif query_lower.startswith("查看") or query_lower.startswith("获取") or query_lower.startswith("搜索"):
                return "patient_info"
            
            # 检查系统信息命令
            if any(cmd in query_lower for cmd in ["查看推理链", "推理链", "status", "状态"]):
                return "get_reasoning_chain"
            
            # 检查患者信息命令
            if any(cmd in query_lower for cmd in ["查看患者信息", "患者信息", "info"]):
                return "get_patient_info"
            
            return "unknown"

    async def _execute_command(self, command: str, original_query: str, session_id: str) -> StrategyResult:
        """
        执行具体命令
        
        Args:
            command: 解析后的命令
            original_query: 原始查询
            session_id: 会话ID
            
        Returns:
            执行结果
        """
        if command == "clear_memory":
            return await self._handle_clear_memory(session_id)
        elif command == "get_patient_info":
            return await self._handle_get_patient_info(session_id)
        elif command == "get_reasoning_chain":
            return await self._handle_get_reasoning_chain(session_id)
        elif command == "help":
            return await self._handle_help(session_id)
        elif command == "exit":
            return await self._handle_exit(session_id)
        else:
            # 处理患者操作命令
            return await self._handle_patient_operation(original_query, session_id)

    async def _handle_patient_operation(self, query: str, session_id: str) -> StrategyResult:
        """处理患者操作命令"""
        try:
            query_lower = query.lower().strip()
            
            # 打开患者
            if query_lower.startswith("打开") or query_lower.startswith("open"):
                # 提取患者ID
                parts = query.split()
                if len(parts) >= 2:
                    patient_id = parts[1]
                    if self.patient_workspace:
                        result = await self.patient_workspace.open_patient(patient_id, session_id)
                        if result['success']:
                            return self._create_result(
                                success=True,
                                response=f"✅ {result['message']}",
                                session_id=session_id,
                                data=result
                            )
                        else:
                            return self._create_result(
                                success=False,
                                response=f"❌ {result['error']}",
                                session_id=session_id,
                                error=result['error']
                            )
                    else:
                        return self._create_result(
                            success=False,
                            response="❌ 患者工作空间未初始化",
                            session_id=session_id,
                            error="患者工作空间未初始化"
                        )
                else:
                    return self._create_result(
                        success=False,
                        response="❌ 请指定患者ID，例如：打开 P001",
                        session_id=session_id,
                        error="缺少患者ID参数"
                    )
            
            # 查看信息
            elif query_lower.startswith("查看") or query_lower.startswith("获取") or query_lower.startswith("搜索"):
                return self._create_result(
                    success=True,
                    response="🔍 信息查询功能正在开发中，请稍后再试",
                    session_id=session_id,
                    data={"action": "info_query", "query": query}
                )
            
            else:
                return self._create_result(
                    success=False,
                    response=f"❌ 无法识别的患者操作命令: {query}",
                    session_id=session_id,
                    error=f"未知命令: {query}"
                )
                
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 患者操作执行失败",
                session_id=session_id,
                error=f"执行失败: {e}"
            )

    async def _handle_clear_memory(self, session_id: str) -> StrategyResult:
        """处理清除记忆命令"""
        try:
            # 这里可以添加清除会话记忆的逻辑
            # 例如清除上下文消息、重置患者工作空间等
            
            # 清除患者工作空间的会话数据
            if self.patient_workspace and hasattr(self.patient_workspace, 'session_contexts'):
                if session_id in self.patient_workspace.session_contexts:
                    # 保留当前患者信息，只清除对话历史
                    current_patient = self.patient_workspace.session_contexts[session_id].get('current_patient')
                    self.patient_workspace.session_contexts[session_id] = {
                        'current_patient': current_patient,
                        'current_patient_id': current_patient.patient_id if current_patient else None,
                        'last_accessed': None,
                        'data_updates': []
                    }
            
            return self._create_result(
                success=True,
                response="✅ 会话记忆已清除，患者信息保留",
                session_id=session_id,
                data={"action": "clear_memory", "session_id": session_id}
            )
            
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 清除记忆失败",
                session_id=session_id,
                error=f"清除记忆失败: {e}"
            )

    async def _handle_get_patient_info(self, session_id: str) -> StrategyResult:
        """处理查看患者信息命令"""
        try:
            if not self.patient_workspace:
                return self._create_result(
                    success=False,
                    response="❌ 患者工作空间未初始化",
                    session_id=session_id,
                    error="患者工作空间未初始化"
                )
            
            # 获取当前患者信息
            if self.patient_workspace.current_patient:
                patient = self.patient_workspace.current_patient
                info = f"""
📋 当前患者信息:
- 患者ID: {patient.patient_id}
- 姓名: {patient.name}
- 年龄: {patient.age}
- 性别: {patient.gender}
- 最后更新: {patient.last_updated}
- 数据源: {', '.join(patient.data_sources)}

💡 使用 'info' 命令查看详细信息，或使用 'open <患者ID>' 打开其他患者
                """.strip()
                
                return self._create_result(
                    success=True,
                    response=info,
                    session_id=session_id,
                    data={
                        "patient_id": patient.patient_id,
                        "patient_name": patient.name,
                        "data_sources": patient.data_sources
                    }
                )
            else:
                return self._create_result(
                    success=True,
                    response="📭 当前没有打开的患者\n💡 使用 'open <患者ID>' 命令打开患者",
                    session_id=session_id,
                    data={"current_patient": None}
                )
                
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 获取患者信息失败",
                session_id=session_id,
                error=f"获取患者信息失败: {e}"
            )

    async def _handle_get_reasoning_chain(self, session_id: str) -> StrategyResult:
        """处理查看推理链命令"""
        try:
            info = """
🔗 推理链状态:
- 策略模式: 已启用
- 已注册策略: simple_command, tool_call, recursive, standard, consultation, workspace_operation
- 当前会话: 活跃
- 患者工作空间: 已集成

💡 可用命令:
- 简单命令: 清除记忆, 帮助, 退出
- 患者操作: open <ID>, info, close
- 工具调用: 查看, 搜索, 获取
- 临床推理: 直接描述症状或问题
            """.strip()
            
            return self._create_result(
                success=True,
                response=info,
                session_id=session_id,
                data={"reasoning_chain_status": "active"}
            )
            
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 获取推理链状态失败",
                session_id=session_id,
                error=f"获取推理链状态失败: {e}"
            )

    async def _handle_help(self, session_id: str) -> StrategyResult:
        """处理帮助命令"""
        help_text = """
🏥 医疗助手使用指南

📋 基本命令:
- 清除记忆/重置会话 - 清除对话历史
- 查看患者信息 - 显示当前患者基本信息
- 查看推理链 - 显示系统状态
- 帮助/? - 显示此帮助信息
- 退出/quit - 退出会话

👥 患者操作:
- open <患者ID> - 打开患者 (如: open P001)
- info - 查看当前患者详细信息
- close - 关闭当前患者

🔧 工具调用:
- 查看/搜索/获取 <内容> - 获取医疗数据
- 打开 <患者ID> - 打开患者记录

🧠 临床推理:
- 直接描述症状、问题或咨询
- 系统会自动选择合适的推理策略

📋 会诊申请:
- "向<科室>申请会诊" - 启动会诊申请流程

💡 示例:
- open P001
- 查看最近的血常规
- 患者头痛，可能是什么原因？
- 向心内科申请会诊
        """.strip()
        
        return self._create_result(
            success=True,
            response=help_text,
            session_id=session_id,
            data={"help": "basic_commands"}
        )

    async def _handle_exit(self, session_id: str) -> StrategyResult:
        """处理退出命令"""
        return self._create_result(
            success=True,
            response="👋 感谢使用医疗助手，再见！",
            session_id=session_id,
            data={"action": "exit"}
        )
