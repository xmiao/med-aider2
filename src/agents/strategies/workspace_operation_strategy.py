"""
患者工作空间操作策略
处理患者工作空间相关的操作命令
"""

import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class WorkspaceOperationStrategy(BaseStrategy):
    """
    患者工作空间操作策略类
    
    处理患者工作空间相关的操作命令，优先级较高
    """

    def __init__(self, name: str = "workspace_operation", emr_client=None, patient_workspace=None):
        """初始化患者工作空间操作策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 工作空间操作关键词
        self.workspace_keywords = [
            "ps", "workspace", "工作空间", "空间", "状态", "status"
        ]
        
        # 工作空间命令映射
        self.command_mappings = {
            "ps": "list_patients",
            "workspace": "show_workspace",
            "工作空间": "show_workspace",
            "空间": "show_workspace",
            "状态": "show_status",
            "status": "show_status",
            "list": "list_patients",
            "列表": "list_patients"
        }

    def get_priority(self) -> int:
        """获取优先级，工作空间操作优先级较高"""
        return 15

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理患者工作空间操作，如查看工作空间状态、患者列表等"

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
        
        # 检查是否包含工作空间操作关键词
        has_workspace_keyword = any(keyword in query_lower for keyword in self.workspace_keywords)
        
        # 检查是否是工作空间命令
        is_workspace_command = any(cmd in query_lower for cmd in self.command_mappings.keys())
        
        return has_workspace_keyword or is_workspace_command

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行患者工作空间操作策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        try:
            self.logger.info(f"🛠️ 执行患者工作空间操作策略: {query}")
            
            if not self.patient_workspace:
                return self._create_result(
                    success=False,
                    response="❌ 患者工作空间未初始化",
                    session_id=session_id,
                    error="患者工作空间未初始化"
                )
            
            # 解析命令
            command = self._parse_command(query)
            
            if not command:
                return self._create_result(
                    success=False,
                    response="无法识别的工作空间操作命令",
                    session_id=session_id,
                    error=f"无法解析命令: {query}"
                )
            
            # 执行对应的命令处理
            result = await self._execute_command(command, query, session_id)
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 患者工作空间操作策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="患者工作空间操作执行失败",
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
                
        return None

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
        if command == "list_patients":
            return await self._handle_list_patients(session_id)
        elif command == "show_workspace":
            return await self._handle_show_workspace(session_id)
        elif command == "show_status":
            return await self._handle_show_status(session_id)
        else:
            return self._create_result(
                success=False,
                response=f"未知工作空间命令: {command}",
                session_id=session_id,
                error=f"未实现的命令: {command}"
            )

    async def _handle_list_patients(self, session_id: str) -> StrategyResult:
        """处理列出患者命令"""
        try:
            # 获取工作空间状态
            status = self.patient_workspace.get_workspace_status()
            
            cached_patients = status.get("cached_patients", [])
            current_patient = status.get("current_patient")
            
            if not cached_patients:
                return self._create_result(
                    success=True,
                    response="📭 工作空间中没有缓存的患者\n💡 使用 'open <患者ID>' 命令打开患者",
                    session_id=session_id,
                    data={"patients": [], "current_patient": None}
                )
            
            # 构建患者列表
            patient_list = []
            for patient_id in cached_patients:
                try:
                    patient_data = self.patient_workspace.patient_cache.get(patient_id)
                    if patient_data:
                        is_current = patient_id == current_patient
                        patient_info = {
                            "patient_id": patient_data.patient_id,
                            "name": patient_data.name,
                            "age": patient_data.age,
                            "gender": patient_data.gender,
                            "is_current": is_current,
                            "last_updated": patient_data.last_updated,
                            "data_sources": patient_data.data_sources
                        }
                        patient_list.append(patient_info)
                except Exception as e:
                    self.logger.warning(f"⚠️ 获取患者 {patient_id} 信息失败: {e}")
                    continue
            
            # 格式化输出
            if patient_list:
                response_lines = ["👥 工作空间中的患者:"]
                for patient in patient_list:
                    current_marker = "👈 [当前]" if patient["is_current"] else ""
                    response_lines.append(
                        f"  • {patient['patient_id']} - {patient['name']} "
                        f"({patient['age']}岁, {patient['gender']}) {current_marker}"
                    )
                    response_lines.append(f"    数据源: {', '.join(patient['data_sources'])}")
                
                response_lines.append(f"\n💡 共 {len(patient_list)} 个患者，使用 'open <患者ID>' 切换当前患者")
                response = "\n".join(response_lines)
            else:
                response = "📭 工作空间中没有有效的患者数据"
            
            return self._create_result(
                success=True,
                response=response,
                session_id=session_id,
                data={
                    "patients": patient_list,
                    "current_patient": current_patient,
                    "total_count": len(patient_list)
                }
            )
            
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 获取患者列表失败",
                session_id=session_id,
                error=f"获取患者列表失败: {e}"
            )

    async def _handle_show_workspace(self, session_id: str) -> StrategyResult:
        """处理显示工作空间命令"""
        try:
            # 获取工作空间状态
            status = self.patient_workspace.get_workspace_status()
            
            current_patient = status.get("current_patient")
            cached_patients = status.get("cached_patients", [])
            active_sessions = status.get("active_sessions", [])
            total_patients = status.get("total_patients", 0)
            
            # 获取当前患者详细信息
            current_patient_info = None
            if current_patient and self.patient_workspace.current_patient:
                patient = self.patient_workspace.current_patient
                current_patient_info = {
                    "patient_id": patient.patient_id,
                    "name": patient.name,
                    "age": patient.age,
                    "gender": patient.gender,
                    "last_updated": patient.last_updated,
                    "data_sources": patient.data_sources
                }
            
            # 获取会话信息
            session_info = {}
            if session_id in self.patient_workspace.session_contexts:
                session_context = self.patient_workspace.session_contexts[session_id]
                session_info = {
                    "session_id": session_id,
                    "current_patient_id": session_context.get("current_patient_id"),
                    "last_accessed": session_context.get("last_accessed"),
                    "data_updates_count": len(session_context.get("data_updates", []))
                }
            
            # 构建响应
            response_lines = [
                "🏥 患者工作空间状态:",
                f"📊 总患者数: {total_patients}",
                f"👥 缓存患者: {len(cached_patients)}",
                f"🔄 活跃会话: {len(active_sessions)}",
                ""
            ]
            
            if current_patient_info:
                response_lines.extend([
                    "👈 当前患者:",
                    f"  • ID: {current_patient_info['patient_id']}",
                    f"  • 姓名: {current_patient_info['name']}",
                    f"  • 年龄: {current_patient_info['age']}岁",
                    f"  • 性别: {current_patient_info['gender']}",
                    f"  • 数据源: {', '.join(current_patient_info['data_sources'])}",
                    f"  • 最后更新: {current_patient_info['last_updated']}",
                    ""
                ])
            else:
                response_lines.extend([
                    "📭 当前没有打开的患者",
                    ""
                ])
            
            if session_info:
                response_lines.extend([
                    "🔄 当前会话:",
                    f"  • 会话ID: {session_info['session_id']}",
                    f"  • 患者ID: {session_info['current_patient_id'] or '无'}",
                    f"  • 最后访问: {session_info['last_accessed'] or '从未'}",
                    f"  • 数据更新: {session_info['data_updates_count']} 次",
                    ""
                ])
            
            response_lines.extend([
                "💡 可用命令:",
                "  • ps - 列出所有患者",
                "  • status - 显示工作空间状态",
                "  • open <患者ID> - 打开患者",
                "  • close - 关闭当前患者"
            ])
            
            response = "\n".join(response_lines)
            
            return self._create_result(
                success=True,
                response=response,
                session_id=session_id,
                data={
                    "workspace_status": status,
                    "current_patient": current_patient_info,
                    "session_info": session_info
                }
            )
            
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 显示工作空间状态失败",
                session_id=session_id,
                error=f"显示工作空间状态失败: {e}"
            )

    async def _handle_show_status(self, session_id: str) -> StrategyResult:
        """处理显示状态命令"""
        try:
            # 获取简化的状态信息
            status = self.patient_workspace.get_workspace_status()
            
            current_patient = status.get("current_patient")
            cached_patients = status.get("cached_patients", [])
            active_sessions = status.get("active_sessions", [])
            
            # 构建简洁的状态响应
            status_info = f"""
📊 工作空间状态概览:
• 当前患者: {current_patient or '无'}
• 缓存患者数: {len(cached_patients)}
• 活跃会话数: {len(active_sessions)}
• 会话ID: {session_id}

💡 使用 'workspace' 命令查看详细信息
            """.strip()
            
            return self._create_result(
                success=True,
                response=status_info,
                session_id=session_id,
                data={
                    "status_summary": {
                        "current_patient": current_patient,
                        "cached_patients_count": len(cached_patients),
                        "active_sessions_count": len(active_sessions),
                        "session_id": session_id
                    }
                }
            )
            
        except Exception as e:
            return self._create_result(
                success=False,
                response="❌ 获取状态失败",
                session_id=session_id,
                error=f"获取状态失败: {e}"
            )

