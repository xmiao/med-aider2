"""
简单命令策略 - 精简版
完全基于LLM的简单命令处理，移除所有硬编码逻辑
"""
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class SimpleCommandStrategy(BaseStrategy):
    """简单命令策略 - 纯LLM驱动"""

    def __init__(self, name: str = "simple_command", emr_client=None, patient_workspace=None):
        super().__init__(name, emr_client, patient_workspace)

    def get_priority(self) -> int:
        return 10

    def get_description(self) -> str:
        return "处理简单系统指令"

    async def can_handle(self, query: str) -> bool:
        """使用LLM判断是否能处理该查询"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            prompt = f"""判断查询是否为简单系统命令。

查询: {query}

简单命令类型: 清除记忆、重置会话、帮助、退出、查看状态、患者操作等

直接返回 true 或 false:"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=10
            )
            
            result = response.choices[0].message.content.strip().lower()
            return result == "true"
            
        except Exception as e:
            self.logger.error(f"LLM分析失败: {e}")
            return False

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """执行简单命令策略"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 使用LLM处理命令
            prompt = f"""处理简单系统命令。

用户查询: {query}

患者上下文: {patient_context.get("success", False) if patient_context else False}

请识别命令类型并执行相应操作:
- 清除记忆/重置会话
- 帮助信息
- 退出命令
- 查看状态
- 患者操作(打开、查看等)

请提供命令执行结果。"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=1000
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 如果是清除记忆命令，执行清除操作
            if "清除" in query or "重置" in query or "clear" in query.lower():
                await self._clear_memory(session_id)
            
            return self._create_result(
                success=True,
                response=result_text,
                session_id=session_id,
                data={"command_type": "simple_command"}
            )
            
        except Exception as e:
            self.logger.error(f"简单命令执行失败: {e}")
            return self._create_result(
                success=False,
                response="简单命令执行失败",
                session_id=session_id,
                error=str(e)
            )

    async def _clear_memory(self, session_id: str):
        """清除会话记忆"""
        try:
            if self.patient_workspace and hasattr(self.patient_workspace, 'session_contexts'):
                if session_id in self.patient_workspace.session_contexts:
                    current_patient = self.patient_workspace.session_contexts[session_id].get('current_patient')
                    self.patient_workspace.session_contexts[session_id] = {
                        'current_patient': current_patient,
                        'current_patient_id': current_patient.patient_id if current_patient else None,
                        'last_accessed': None,
                        'data_updates': []
                    }
        except Exception as e:
            self.logger.error(f"清除记忆失败: {e}")
