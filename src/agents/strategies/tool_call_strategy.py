"""
工具调用策略 - 精简版
完全基于LLM的工具调用处理，移除所有硬编码逻辑
"""
import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class ToolCallStrategy(BaseStrategy):
    """工具调用策略 - 纯LLM驱动"""

    def __init__(self, name: str = "tool_call", emr_client=None, patient_workspace=None):
        super().__init__(name, emr_client, patient_workspace)

    def get_priority(self) -> int:
        return 20

    def get_description(self) -> str:
        return "处理需要调用EMR工具的查询"

    async def can_handle(self, query: str) -> bool:
        """使用LLM判断是否能处理该查询"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            prompt = f"""判断查询是否需要调用EMR工具。

查询: {query}

工具调用类型: 患者操作、数据检索、医疗记录、系统工具等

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
        """执行工具调用策略"""
        try:
            if not self.emr_client:
                return self._create_result(
                    success=False,
                    response="EMR客户端未初始化",
                    session_id=session_id,
                    error="EMR客户端未初始化"
                )
            
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 获取可用工具
            emr_tools = await self.emr_client.get_available_tools()
            if not emr_tools:
                return self._create_result(
                    success=False,
                    response="EMR API没有提供任何工具",
                    session_id=session_id,
                    error="EMR API没有提供任何工具"
                )
            
            # 构建工具调用提示
            tools_info = json.dumps(emr_tools, ensure_ascii=False, indent=2)
            patient_info = json.dumps(patient_context.get("data_source", {}), ensure_ascii=False) if patient_context.get("success") else "无"
            
            prompt = f"""分析查询并选择合适的EMR工具进行调用。

用户查询: {query}

患者上下文: {patient_info}

可用工具: {tools_info}

请分析用户意图，选择合适的工具并生成调用参数。如果不需要工具调用，请直接回答。

输出格式(JSON):
{{
    "needs_tool_call": true/false,
    "selected_tools": [
        {{
            "tool_name": "工具名称",
            "parameters": {{"参数": "值"}},
            "reason": "选择理由"
        }}
    ],
    "direct_response": "如果不需要工具调用的直接回答"
}}"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=1000
            )
            
            response_content = response.choices[0].message.content.strip()
            
            # 提取JSON
            json_content = self._extract_json(response_content)
            if not json_content:
                return self._create_result(
                    success=False,
                    response="无法解析工具调用响应",
                    session_id=session_id,
                    error="JSON解析失败"
                )
            
            result = json.loads(json_content)
            
            if result.get("needs_tool_call", False):
                # 执行工具调用
                tool_results = await self._execute_tools(result.get("selected_tools", []), session_id)
                
                # 生成最终响应
                final_response = await self._generate_response(query, tool_results)
                
                return self._create_result(
                    success=True,
                    response=final_response,
                    session_id=session_id,
                    data={
                        "tools_used": [t["tool_name"] for t in tool_results],
                        "tool_results": tool_results
                    }
                )
            else:
                # 直接回答
                direct_response = result.get("direct_response", "我理解您的查询，但不需要调用工具。")
                return self._create_result(
                    success=True,
                    response=direct_response,
                    session_id=session_id,
                    data={"mode": "direct_response"}
                )
            
        except Exception as e:
            self.logger.error(f"工具调用执行失败: {e}")
            return self._create_result(
                success=False,
                response="工具调用执行失败",
                session_id=session_id,
                error=str(e)
            )

    def _extract_json(self, content: str) -> str:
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

    async def _execute_tools(self, selected_tools: List[Dict], session_id: str) -> List[Dict]:
        """执行工具调用"""
        tool_results = []
        
        for tool_info in selected_tools:
            tool_name = tool_info.get("tool_name")
            parameters = tool_info.get("parameters", {})
            
            try:
                result = await self.emr_client.call_tool(tool_name, parameters)
                
                # 如果是打开患者的工具，更新工作空间
                if tool_name in ["get_patient_record", "open_patient_record"] and self.patient_workspace:
                    patient_id = parameters.get("patient_id") or result.get("patient_record", {}).get("record", {}).get("patient_id")
                    if patient_id:
                        await self.patient_workspace.open_patient(patient_id, session_id)
                
                tool_results.append({
                    "tool_name": tool_name,
                    "parameters": parameters,
                    "result": result,
                    "success": True
                })
                
            except Exception as e:
                tool_results.append({
                    "tool_name": tool_name,
                    "parameters": parameters,
                    "error": str(e),
                    "success": False
                })
        
        return tool_results

    async def _generate_response(self, query: str, tool_results: List[Dict]) -> str:
        """基于工具调用结果生成响应"""
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            prompt = f"""基于工具调用结果回答用户查询。

原始查询: {query}

工具调用结果: {json.dumps(tool_results, ensure_ascii=False, indent=2)}

请基于工具调用结果提供清晰、有用的回答。"""
            
            response = await call_llm_with_response(
                user_prompt=prompt,
                model=config.AGENT_MODEL,
                temperature=0.2,
                max_tokens=1000
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            self.logger.error(f"生成响应失败: {e}")
            return f"工具调用完成，但生成响应时出错: {e}"
