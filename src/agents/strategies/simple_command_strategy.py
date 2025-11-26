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
        
        # 简单指令映射
        self.command_mappings = {
            "清除记忆": "clear_memory",
            "重置会话": "clear_memory", 
            "清空记忆": "clear_memory",
            "清理记忆": "clear_memory",
            "reset": "clear_memory",
            "clear": "clear_memory",
            "查看患者信息": "get_patient_info",
            "查看信息": "get_patient_info",
            "患者信息": "get_patient_info",
            "查看推理链": "get_reasoning_chain",
            "推理链": "get_reasoning_chain",
            "帮助": "help",
            "help": "help",
            "?": "help",
            "退出": "exit",
            "exit": "exit",
            "quit": "exit"
        }

    def get_priority(self) -> int:
        """获取优先级，简单命令优先级最高"""
        return 10

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理简单系统指令，如清除记忆、重置会话、查看信息等"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return list(self.command_mappings.keys())

    def can_handle(self, query: str) -> bool:
        """
        判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        query_lower = query.lower().strip()
        
        # 检查是否包含简单指令关键词
        for cmd_key in self.command_mappings.keys():
            if cmd_key in query_lower:
                return True
        
        # 检查是否是患者操作命令
        patient_commands = ["打开", "open", "查看", "view", "获取", "get", "搜索", "search"]
        for cmd in patient_commands:
            if query_lower.startswith(cmd) or f" {cmd} " in query_lower:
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
            command = self._parse_command(query)
            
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

    def _parse_command(self, query: str) -> str:
        """
        解析命令
        
        Args:
            query: 用户查询
            
        Returns:
            解析后的命令
        """
        query_lower = query.lower().strip()
        
        # 精确匹配
        if query_lower in self.command_mappings:
            return self.command_mappings[query_lower]
        
        # 模糊匹配
        for cmd_key, cmd_action in self.command_mappings.items():
            if cmd_key in query_lower:
                return cmd_action
        
        # 检查患者操作命令
        if query_lower.startswith("打开") or query_lower.startswith("open"):
            return "patient_open"
        elif query_lower.startswith("查看") or query_lower.startswith("获取") or query_lower.startswith("搜索"):
            return "patient_info"
                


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

        )
