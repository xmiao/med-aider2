"""
统一LLM策略 - 精简版
完全基于LLM的策略处理，移除所有硬编码逻辑
"""
import json
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from src.agents.llm_instance import call_llm_with_response
from src.core.config import config

logger = logging.getLogger(__name__)


@dataclass
class LLMAnalysisResult:
    """LLM分析结果"""
    strategy_type: str
    confidence: float
    reasoning: str
    complexity_score: int
    requires_recursion: bool


class UnifiedLLMStrategy:
    """统一LLM策略处理器 - 精简版"""

    def __init__(self, emr_client=None, patient_workspace=None):
        self.emr_client = emr_client
        self.patient_workspace = patient_workspace
        self.logger = logging.getLogger(__name__)

    async def analyze_and_plan(self, query: str, context: Dict = None) -> LLMAnalysisResult:
        """使用LLM分析查询并生成执行计划"""
        try:
            self.logger.info(f"🤖 LLM分析查询: {query[:50]}...")
            
            # 获取患者上下文
            patient_context = self._get_patient_context()
            
            # 构建分析提示
            prompt = f"""分析用户查询并选择最适合的处理策略。

用户查询: {query}

患者上下文: {json.dumps(patient_context, ensure_ascii=False) if patient_context else "无"}

可用策略:
- simple_command: 简单系统指令(清除记忆、帮助、退出等)
- tool_call: 需要调用EMR工具的查询(打开患者、查看记录等)
- recursive: 复杂医疗推理(多症状分析、复杂诊断等)
- consultation: 会诊申请相关
- standard: 一般医疗咨询和健康指导
- workspace_operation: 患者工作空间操作

复杂度评分标准(1-10分):
- 1-3分: 极简单命令
- 4-6分: 简单查询和一般咨询
- 7-8分: 高复杂度分析
- 9-10分: 极高复杂度场景

输出格式(JSON):
{{
    "strategy_type": "策略名称",
    "confidence": 0.0-1.0,
    "reasoning": "选择理由",
    "complexity_score": 1-10,
    "requires_recursion": true/false
}}"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=500
            )
            
            response_content = response.choices[0].message.content.strip()
            json_content = self._extract_json(response_content)
            
            if json_content:
                result = json.loads(json_content)
                return self._validate_result(result)
            else:
                return self._fallback_analysis(query)
                
        except Exception as e:
            self.logger.error(f"LLM分析失败: {e}")
            return self._fallback_analysis(query, str(e))

    def _extract_json(self, content: str) -> Optional[str]:
        """从响应中提取JSON"""
        try:
            if '```json' in content:
                start = content.find('```json') + 7
                end = content.find('```', start)
                if end != -1:
                    return content[start:end].strip()
            
            if '{' in content and '}' in content:
                start = content.find('{')
                end = content.rfind('}') + 1
                return content[start:end].strip()
            
            return None
        except Exception as e:
            self.logger.error(f"JSON提取失败: {e}")
            return None

    def _validate_result(self, result: Dict) -> LLMAnalysisResult:
        """验证和标准化结果"""
        valid_strategies = ["simple_command", "tool_call", "recursive", "consultation", "standard", "workspace_operation"]
        
        strategy_type = result.get("strategy_type", "standard")
        if strategy_type not in valid_strategies:
            strategy_type = "standard"
        
        confidence = max(0.0, min(1.0, float(result.get("confidence", 0.5))))
        complexity_score = max(1, min(10, int(result.get("complexity_score", 5))))
        requires_recursion = bool(result.get("requires_recursion", False))
        
        return LLMAnalysisResult(
            strategy_type=strategy_type,
            confidence=confidence,
            reasoning=result.get("reasoning", f"LLM分析选择 {strategy_type} 策略"),
            complexity_score=complexity_score,
            requires_recursion=requires_recursion
        )

    def _fallback_analysis(self, query: str, error: str = "") -> LLMAnalysisResult:
        """回退分析"""
        self.logger.warning(f"使用回退分析: {error}")
        
        # 简单的规则回退
        query_lower = query.lower().strip()
        
        if any(cmd in query_lower for cmd in ["清除", "重置", "帮助", "退出", "clear", "help", "exit"]):
            strategy_type = "simple_command"
        elif any(cmd in query_lower for cmd in ["打开", "查看", "获取", "open", "get", "view"]):
            strategy_type = "tool_call"
        elif any(cmd in query_lower for cmd in ["会诊", "转诊", "consultation"]):
            strategy_type = "consultation"
        elif len(query.strip()) > 20 and any(sym in query_lower for sym in ["症状", "诊断", "治疗", "原因"]):
            strategy_type = "recursive"
        else:
            strategy_type = "standard"
        
        return LLMAnalysisResult(
            strategy_type=strategy_type,
            confidence=0.4,
            reasoning=f"回退分析选择 {strategy_type} 策略",
            complexity_score=5,
            requires_recursion=strategy_type == "recursive"
        )

    async def execute_with_llm(self, analysis_result: LLMAnalysisResult, 
                             query: str, session_id: str, 
                             context_messages: List[Dict] = None) -> Dict[str, Any]:
        """基于LLM分析结果执行操作"""
        try:
            self.logger.info(f"🎯 执行策略: {analysis_result.strategy_type}")
            
            # 获取患者上下文
            patient_context = await self._get_patient_context_for_session(session_id)
            
            # 构建执行提示
            prompt = self._build_execution_prompt(analysis_result, query, patient_context)
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.2,
                max_tokens=2000
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # 执行特殊操作
            await self._execute_special_operations(analysis_result.strategy_type, query, session_id)
            
            return {
                "success": True,
                "response": result_text,
                "strategy_used": analysis_result.strategy_type,
                "session_id": session_id,
                "data": {
                    "complexity_score": analysis_result.complexity_score,
                    "requires_recursion": analysis_result.requires_recursion,
                    "confidence": analysis_result.confidence
                }
            }
            
        except Exception as e:
            self.logger.error(f"策略执行失败: {e}")
            return {
                "success": False,
                "error": f"策略执行失败: {e}",
                "strategy_used": analysis_result.strategy_type,
                "session_id": session_id,
                "fallback_response": "抱歉，处理您的请求时遇到了问题。请稍后重试。"
            }

    def _build_execution_prompt(self, analysis: LLMAnalysisResult, query: str, patient_context: Dict) -> str:
        """构建执行提示"""
        base_prompt = f"""处理用户查询。

策略类型: {analysis.strategy_type}
复杂度评分: {analysis.complexity_score}/10
用户查询: {query}
患者上下文: {json.dumps(patient_context, ensure_ascii=False) if patient_context else "无"}

"""
        
        strategy_prompts = {
            "simple_command": """请处理简单系统命令，如清除记忆、帮助、退出、查看状态等。""",
            "tool_call": """请分析是否需要调用EMR工具，如打开患者、查看记录等。如果需要工具调用，请说明需要调用什么工具和参数。""",
            "recursive": """请进行深度递归分析，从多个维度分析医疗问题，包括诊断、治疗、检查建议等。""",
            "consultation": """请处理会诊申请，分析会诊需求，识别目标科室，生成会诊申请单。""",
            "standard": """请提供专业的医疗建议和健康指导。""",
            "workspace_operation": """请处理患者工作空间相关操作。"""
        }
        
        strategy_prompt = strategy_prompts.get(analysis.strategy_type, "请提供专业的医疗建议。")
        
        return base_prompt + strategy_prompt + "\n\n请提供详细的响应。"

    async def _execute_special_operations(self, strategy_type: str, query: str, session_id: str):
        """执行特殊操作"""
        try:
            # 清除记忆操作
            if strategy_type == "simple_command" and any(cmd in query.lower() for cmd in ["清除", "重置", "clear", "reset"]):
                if self.patient_workspace and hasattr(self.patient_workspace, 'session_contexts'):
                    if session_id in self.patient_workspace.session_contexts:
                        current_patient = self.patient_workspace.session_contexts[session_id].get('current_patient')
                        self.patient_workspace.session_contexts[session_id] = {
                            'current_patient': current_patient,
                            'current_patient_id': current_patient.patient_id if current_patient else None,
                            'last_accessed': None,
                            'data_updates': []
                        }
            
            # 工具调用操作
            elif strategy_type == "tool_call" and self.emr_client:
                # 这里可以添加自动工具调用逻辑
                pass
                
        except Exception as e:
            self.logger.error(f"特殊操作执行失败: {e}")

    def _get_patient_context(self) -> Dict[str, Any]:
        """获取患者上下文"""
        try:
            if self.patient_workspace:
                session_data = self.patient_workspace.get_session_data_source()
                if session_data.get("success"):
                    return session_data["data_source"]
        except Exception as e:
            self.logger.warning(f"获取患者上下文失败: {e}")
        
        return {"patient_id": None, "patient_name": "无当前患者"}

    async def _get_patient_context_for_session(self, session_id: str) -> Dict[str, Any]:
        """获取会话的患者上下文"""
        try:
            if self.patient_workspace:
                session_data = self.patient_workspace.get_session_data_source(session_id)
                if session_data.get("success"):
                    return session_data["data_source"]
        except Exception as e:
            self.logger.warning(f"获取会话患者上下文失败: {e}")
        
        return {"patient_id": None, "patient_name": "无当前患者"}


# 全局实例
unified_llm_strategy_instance = None


def get_unified_llm_strategy(emr_client=None, patient_workspace=None) -> UnifiedLLMStrategy:
    """获取统一LLM策略实例"""
    global unified_llm_strategy_instance
    
    if unified_llm_strategy_instance is None:
        unified_llm_strategy_instance = UnifiedLLMStrategy(emr_client, patient_workspace)
    
    return unified_llm_strategy_instance
