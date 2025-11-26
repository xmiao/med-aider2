"""
会诊申请策略 - 精简版
完全基于LLM的会诊申请处理，移除所有硬编码逻辑
"""
import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class ConsultationStrategy(BaseStrategy):
    """会诊申请策略 - 纯LLM驱动"""

    def __init__(self, name: str = "consultation", emr_client=None, patient_workspace=None):
        super().__init__(name, emr_client, patient_workspace)

    def get_priority(self) -> int:
        return 40

    def get_description(self) -> str:
        return "处理会诊申请相关查询"

    async def can_handle(self, query: str) -> bool:
        """使用LLM判断是否能处理该查询"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            prompt = f"""判断查询是否与会诊申请相关。

查询: {query}

相关类型: 会诊申请、转诊、专家咨询、多科室协作、第二诊疗意见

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
        """执行会诊申请策略"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 获取会诊模板
            template = await self._get_template()
            
            # 使用LLM处理整个会诊申请流程
            prompt = f"""处理会诊申请请求。

用户查询: {query}

患者上下文: {json.dumps(patient_context.get("data_source", {}), ensure_ascii=False) if patient_context.get("success") else "无"}

会诊模板: {template}

请完成以下任务:
1. 分析会诊需求
2. 识别目标科室和紧急程度
3. 基于患者信息填写模板
4. 生成完整的会诊申请单

请提供详细的会诊申请响应。"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=2000
            )
            
            result_text = response.choices[0].message.content.strip()
            
            return self._create_result(
                success=True,
                response=result_text,
                session_id=session_id,
                data={"template_used": template is not None}
            )
            
        except Exception as e:
            self.logger.error(f"会诊申请执行失败: {e}")
            return self._create_result(
                success=False,
                response="会诊申请执行失败",
                session_id=session_id,
                error=str(e)
            )

    async def _get_template(self) -> str:
        """获取会诊模板"""
        try:
            import os
            
            template_path = "emr_sys/data/templates/会诊申请单模版.md"
            if os.path.exists(template_path):
                with open(template_path, 'r', encoding='utf-8') as f:
                    return f.read()
            return None
        except Exception as e:
            self.logger.error(f"获取模板失败: {e}")

