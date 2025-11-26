"""
统一LLM驱动的策略处理模块
完全基于LLM的策略选择、命令解析和执行，移除所有硬编码逻辑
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
    intent: str
    key_features: List[str]
    execution_plan: List[str]


class UnifiedLLMStrategy:
    """
    统一LLM驱动的策略处理器
    
    完全基于LLM进行：
    1. 策略选择
    2. 命令解析
    3. 执行计划生成
    4. 结果处理
    
    移除所有硬编码逻辑，充分利用LLM的理解和推理能力
    """

    def __init__(self, emr_client=None, patient_workspace=None):
        """初始化统一LLM策略处理器"""
        self.emr_client = emr_client
        self.patient_workspace = patient_workspace
        self.logger = logging.getLogger(__name__)
        
        # 策略能力描述（仅用于LLM理解，不用于硬编码匹配）
        self.strategy_capabilities = {
            "simple_command": {
                "description": "处理简单的系统指令和基础操作",
                "characteristics": ["明确指令", "单一操作", "系统命令"],
                "examples": ["清除记忆", "帮助", "退出", "查看状态"],
                "complexity_range": "1-3"
            },
            "tool_call": {
                "description": "处理需要调用外部工具或API的查询",
                "characteristics": ["数据获取", "工具操作", "系统交互"],
                "examples": ["打开患者", "查看记录", "获取检查结果"],
                "complexity_range": "2-6"
            },
            "recursive": {
                "description": "处理复杂的医疗推理和深度分析任务",
                "characteristics": ["复杂推理", "多因素分析", "深度思考"],
                "examples": ["复杂诊断分析", "多症状评估", "治疗方案优化"],
                "complexity_range": "6-10"
            },
            "consultation": {
                "description": "处理会诊申请和多科室协作",
                "characteristics": ["会诊申请", "多科室", "协作治疗"],
                "examples": ["向心内科申请会诊", "多学科讨论"],
                "complexity_range": "5-8"
            },
            "standard": {
                "description": "处理一般性的医疗咨询和健康指导",
                "characteristics": ["一般咨询", "健康指导", "症状解释"],
                "examples": ["头痛怎么办", "高血压管理", "常规检查建议"],
                "complexity_range": "3-6"
            },
            "workspace_operation": {
                "description": "处理患者工作空间相关操作",
                "characteristics": ["工作空间", "数据管理", "患者信息"],
                "examples": ["更新患者信息", "保存分析结果"],
                "complexity_range": "2-5"
            }
        }

    async def analyze_and_plan(self, query: str, context: Dict = None) -> LLMAnalysisResult:
        """
        使用LLM分析查询并生成执行计划
        
        Args:
            query: 用户查询
            context: 上下文信息
            
        Returns:
            LLM分析结果
        """
        try:
            self.logger.info(f"🤖 LLM分析查询: {query[:50]}...")
            
            # 构建完整的分析提示
            analysis_prompt = self._build_comprehensive_analysis_prompt(query, context)
            
            # 调用LLM进行分析
            response = await call_llm_with_response(
                user_prompt=analysis_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=2000
            )
            
            # 解析LLM响应
            response_content = response.choices[0].message.content.strip()
            
            # 提取JSON内容
            json_content = self._extract_json_from_response(response_content)
            
            if json_content:
                result = json.loads(json_content)
                
                # 验证和标准化结果
                return self._validate_and_normalize_result(result, query)
            else:
                # 如果无法提取JSON，使用简化分析
                return await self._fallback_analysis(query, context)
                
        except Exception as e:
            self.logger.error(f"❌ LLM分析失败: {e}")
            return await self._fallback_analysis(query, context, str(e))

    def _build_comprehensive_analysis_prompt(self, query: str, context: Dict = None) -> str:
        """构建综合分析提示"""
        
        # 获取患者上下文
        patient_context = ""
        if self.patient_workspace:
            try:
                session_data = self.patient_workspace.get_session_data_source()
                if session_data.get("success"):
                    patient_info = session_data["data_source"]
                    patient_context = f"""
当前患者上下文：
- 患者ID: {patient_info.get('patient_id', '无')}
- 患者姓名: {patient_info.get('patient_name', '无')}
- 基础信息: {patient_info.get('basic_info', {})}
- 临床数据: {patient_info.get('clinical_data', {})}
- 当前状态: {patient_info.get('current_status', {})}
"""
            except Exception as e:
                self.logger.warning(f"⚠️ 获取患者上下文失败: {e}")
        
        # 构建策略能力描述
        strategies_description = ""
        for strategy, info in self.strategy_capabilities.items():
            strategies_description += f"""
**{strategy}**:
- 描述: {info['description']}
- 特征: {', '.join(info['characteristics'])}
- 示例: {', '.join(info['examples'])}
- 复杂度范围: {info['complexity_range']}
"""
        
        prompt = f"""
你是一个专业的医疗AI系统分析专家。请对以下用户查询进行全面分析，并选择最适合的处理策略。

**用户查询**: {query}
**上下文信息**: {context or "无"}

{patient_context}

**可用策略类型**:
{strategies_description}

**分析要求**:
1. **查询理解**: 深入理解用户的真实意图和需求
2. **复杂度评估**: 评估查询的复杂程度 (1-10分，10分为最复杂)
3. **策略选择**: 根据查询特征选择最适合的策略
4. **递归判断**: 判断是否需要递归分析（多步骤、多层次推理）
5. **执行计划**: 生成具体的执行步骤
6. **置信度评估**: 评估分析的置信程度

**复杂度评分标准**:
- 1-2分: 极简单的命令（如"帮助"、"退出"）
- 3-4分: 简单查询（如"打开患者"、"查看信息"）
- 5-6分: 中等复杂度（如一般医疗咨询、简单诊断）
- 7-8分: 高复杂度（如复杂症状分析、会诊申请）
- 9-10分: 极高复杂度（如多系统疾病分析、复杂治疗方案）

**递归分析判断标准**:
- 复杂度评分 >= 6分
- 涉及多症状/多疾病分析
- 需要深度医疗推理
- 诊断不确定性高
- 治疗方案复杂

**输出格式** (严格按照JSON格式输出):
{{
    "strategy_type": "策略名称",
    "confidence": 0.0-1.0,
    "reasoning": "详细的策略选择理由",
    "complexity_score": 1-10,
    "requires_recursion": true/false,
    "intent": "用户意图描述",
    "key_features": ["特征1", "特征2", "特征3"],
    "execution_plan": ["步骤1", "步骤2", "步骤3"]
}}

请进行综合分析：
"""
        
        return prompt

    def _extract_json_from_response(self, response_content: str) -> Optional[str]:
        """从LLM响应中提取JSON内容"""
        try:
            # 尝试多种JSON提取方式
            
            # 方式1: 查找 ```json 代码块
            if '```json' in response_content:
                json_start = response_content.find('```json') + 7
                json_end = response_content.find('```', json_start)
                if json_end != -1:
                    return response_content[json_start:json_end].strip()
            
            # 方式2: 查找第一个 { 和最后一个 }
            if '{' in response_content and '}' in response_content:
                json_start = response_content.find('{')
                json_end = response_content.rfind('}') + 1
                return response_content[json_start:json_end].strip()
            
            # 方式3: 直接返回整个内容（如果本身就是JSON）
            try:
                json.loads(response_content)
                return response_content
            except:
                pass
            
            return None
            
        except Exception as e:
            self.logger.error(f"❌ JSON提取失败: {e}")
            return None

    def _validate_and_normalize_result(self, result: Dict, query: str) -> LLMAnalysisResult:
        """验证和标准化LLM分析结果"""
        
        # 验证策略类型
        valid_strategies = list(self.strategy_capabilities.keys())
        strategy_type = result.get("strategy_type", "standard")
        if strategy_type not in valid_strategies:
            strategy_type = "standard"
            self.logger.warning(f"⚠️ 无效策略类型，使用默认策略: {strategy_type}")
        
        # 验证置信度
        confidence = float(result.get("confidence", 0.5))
        confidence = max(0.0, min(1.0, confidence))
        
        # 验证复杂度评分
        complexity_score = int(result.get("complexity_score", 5))
        complexity_score = max(1, min(10, complexity_score))
        
        # 验证递归需求
        requires_recursion = bool(result.get("requires_recursion", False))
        
        # 构建标准化结果
        return LLMAnalysisResult(
            strategy_type=strategy_type,
            confidence=confidence,
            reasoning=result.get("reasoning", f"LLM分析选择 {strategy_type} 策略"),
            complexity_score=complexity_score,
            requires_recursion=requires_recursion,
            intent=result.get("intent", "用户意图分析"),
            key_features=result.get("key_features", []),
            execution_plan=result.get("execution_plan", [])
        )

    async def _fallback_analysis(self, query: str, context: Dict = None, error: str = "") -> LLMAnalysisResult:
        """回退分析（当主LLM分析失败时）"""
        try:
            self.logger.info(f"🔄 使用回退分析: {error}")
            
            # 简化的回退分析提示
            fallback_prompt = f"""
由于主分析失败，请进行简化的策略分析。

**用户查询**: {query}
**错误信息**: {error}

**可用策略**: simple_command, tool_call, recursive, consultation, standard, workspace_operation

**简化分析要求**:
1. 快速判断查询类型
2. 选择最合适的策略
3. 评估基本复杂度

**输出格式** (JSON):
{{
    "strategy_type": "策略名称",
    "complexity": 1-10,
    "intent": "用户意图"
}}

请进行简化分析：
"""
            
            response = await call_llm_with_response(
                user_prompt=fallback_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=300
            )
            
            response_content = response.choices[0].message.content.strip()
            json_content = self._extract_json_from_response(response_content)
            
            if json_content:
                result = json.loads(json_content)
                
                return LLMAnalysisResult(
                    strategy_type=result.get("strategy_type", "standard"),
                    confidence=0.4,  # 回退分析置信度较低
                    reasoning=f"回退分析选择策略 (原错误: {error})",
                    complexity_score=int(result.get("complexity", 5)),
                    requires_recursion=result.get("strategy_type") == "recursive",
                    intent=result.get("intent", "回退分析"),
                    key_features=["回退分析"],
                    execution_plan=["简化执行"]
                )
            
        except Exception as fallback_error:
            self.logger.error(f"❌ 回退分析也失败: {fallback_error}")
        
        # 最终回退：默认使用递归策略
        self.logger.warning("⚠️ 使用最终回退方案：递归策略")
        return LLMAnalysisResult(
            strategy_type="recursive",
            confidence=0.3,  # 最低置信度
            reasoning=f"最终回退方案：默认使用递归策略 (主分析失败: {error})",
            complexity_score=6,  # 默认中高复杂度
            requires_recursion=True,
            intent="最终回退分析",
            key_features=["最终回退"],
            execution_plan=["递归分析"]
        )

    async def execute_with_llm(self, analysis_result: LLMAnalysisResult, 
                             query: str, session_id: str, 
                             context_messages: List[Dict] = None) -> Dict[str, Any]:
        """
        基于LLM分析结果执行具体操作
        
        Args:
            analysis_result: LLM分析结果
            query: 原始查询
            session_id: 会话ID
            context_messages: 上下文消息
            
        Returns:
            执行结果
        """
        try:
            self.logger.info(f"🎯 执行策略: {analysis_result.strategy_type}")
            
            # 根据策略类型调用相应的执行方法
            if analysis_result.strategy_type == "simple_command":
                return await self._execute_simple_command(analysis_result, query, session_id)
            elif analysis_result.strategy_type == "tool_call":
                return await self._execute_tool_call(analysis_result, query, session_id, context_messages)
            elif analysis_result.strategy_type == "recursive":
                return await self._execute_recursive_analysis(analysis_result, query, session_id, context_messages)
            elif analysis_result.strategy_type == "consultation":
                return await self._execute_consultation(analysis_result, query, session_id, context_messages)
            elif analysis_result.strategy_type == "standard":
                return await self._execute_standard_reasoning(analysis_result, query, session_id, context_messages)
            elif analysis_result.strategy_type == "workspace_operation":
                return await self._execute_workspace_operation(analysis_result, query, session_id)
            else:
                return await self._execute_standard_reasoning(analysis_result, query, session_id, context_messages)
                
        except Exception as e:
            self.logger.error(f"❌ 策略执行失败: {e}")
            return {
                "success": False,
                "error": f"策略执行失败: {e}",
                "strategy_used": analysis_result.strategy_type,
                "session_id": session_id,
                "fallback_response": "抱歉，处理您的请求时遇到了问题。请稍后重试。"
            }

    async def _execute_simple_command(self, analysis: LLMAnalysisResult, 
                                    query: str, session_id: str) -> Dict[str, Any]:
        """执行简单命令"""
        try:
            # 使用LLM解析具体命令
            command_prompt = f"""
请解析以下简单命令并生成响应。

**用户查询**: {query}
**分析结果**: {analysis.reasoning}

**简单命令类型**:
- clear_memory: 清除记忆、重置会话
- help: 帮助信息
- exit: 退出命令
- get_status: 查看状态
- get_patient_info: 查看患者信息

**输出格式** (JSON):
{{
    "command": "命令类型",
    "response": "响应内容",
    "action": "执行动作"
}}

请解析命令：
"""
            
            response = await call_llm_with_response(
                user_prompt=command_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=500
            )
            
            response_content = response.choices[0].message.content.strip()
            json_content = self._extract_json_from_response(response_content)
            
            if json_content:
                result = json.loads(json_content)
                command = result.get("command", "unknown")
                response_text = result.get("response", "命令执行完成")
                
                # 执行具体动作
                if command == "clear_memory" and self.patient_workspace:
                    # 清除会话记忆但保留患者信息
                    if hasattr(self.patient_workspace, 'session_contexts'):
                        if session_id in self.patient_workspace.session_contexts:
                            current_patient = self.patient_workspace.session_contexts[session_id].get('current_patient')
                            self.patient_workspace.session_contexts[session_id] = {
                                'current_patient': current_patient,
                                'current_patient_id': current_patient.patient_id if current_patient else None,
                                'last_accessed': None,
                                'data_updates': []
                            }
                
                return {
                    "success": True,
                    "response": response_text,
                    "strategy_used": "simple_command",
                    "command": command,
                    "session_id": session_id,
                    "data": {"action": result.get("action", "command_executed")}
                }
            
            # 默认响应
            return {
                "success": True,
                "response": "简单命令执行完成",
                "strategy_used": "simple_command",
                "session_id": session_id
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"简单命令执行失败: {e}",
                "strategy_used": "simple_command",
                "session_id": session_id
            }

    async def _execute_tool_call(self, analysis: LLMAnalysisResult, 
                               query: str, session_id: str,
                               context_messages: List[Dict]) -> Dict[str, Any]:
        """执行工具调用"""
        try:
            if not self.emr_client:
                return {
                    "success": False,
                    "error": "EMR客户端未初始化",
                    "strategy_used": "tool_call",
                    "session_id": session_id
                }
            
            # 获取可用工具
            emr_tools = await self.emr_client.get_available_tools()
            if not emr_tools:
                return {
                    "success": False,
                    "error": "EMR API没有提供任何工具",
                    "strategy_used": "tool_call",
                    "session_id": session_id
                }
            
            # 使用LLM选择和调用工具
            tool_execution_prompt = f"""
请分析用户查询并选择合适的EMR工具进行调用。

**用户查询**: {query}
**分析结果**: {analysis.reasoning}

**可用工具**: {json.dumps(emr_tools, ensure_ascii=False, indent=2)}

**患者上下文**: {json.dumps(self._get_patient_context_for_llm(), ensure_ascii=False, indent=2)}

**要求**:
1. 分析用户意图
2. 选择合适的工具
3. 生成工具调用参数
4. 如果不需要工具调用，直接回答

**输出格式** (JSON):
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
}}

请分析并执行：
"""
            
            response = await call_llm_with_response(
                user_prompt=tool_execution_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=1000
            )
            
            response_content = response.choices[0].message.content.strip()
            json_content = self._extract_json_from_response(response_content)
            
            if json_content:
                result = json.loads(json_content)
                
                if result.get("needs_tool_call", False):
                    # 执行工具调用
                    tool_results = []
                    selected_tools = result.get("selected_tools", [])
                    
                    for tool_info in selected_tools:
                        tool_name = tool_info.get("tool_name")
                        parameters = tool_info.get("parameters", {})
                        
                        try:
                            tool_result = await self.emr_client.call_tool(tool_name, parameters)
                            tool_results.append({
                                "tool_name": tool_name,
                                "parameters": parameters,
                                "result": tool_result,
                                "success": True
                            })
                            
                            # 如果是打开患者的工具，更新工作空间
                            if tool_name in ["get_patient_record", "open_patient_record"] and self.patient_workspace:
                                patient_id = parameters.get("patient_id") or tool_result.get("patient_record", {}).get("record", {}).get("patient_id")
                                if patient_id:
                                    await self.patient_workspace.open_patient(patient_id, session_id)
                                    
                        except Exception as e:
                            tool_results.append({
                                "tool_name": tool_name,
                                "parameters": parameters,
                                "error": str(e),
                                "success": False
                            })
                    
                    # 生成最终响应
                    final_response = await self._generate_tool_call_response(
                        query, tool_results, analysis
                    )
                    
                    return {
                        "success": True,
                        "response": final_response,
                        "strategy_used": "tool_call",
                        "session_id": session_id,
                        "data": {
                            "tools_used": [t["tool_name"] for t in tool_results],
                            "tool_results": tool_results,
                            "mode": "emr_api"
                        }
                    }
                else:
                    # 直接回答
                    direct_response = result.get("direct_response", "我理解您的查询，但不需要调用工具。")
                    return {
                        "success": True,
                        "response": direct_response,
                        "strategy_used": "tool_call",
                        "session_id": session_id,
                        "data": {"mode": "direct_response"}
                    }
            
            # 默认响应
            return {
                "success": True,
                "response": "工具调用分析完成",
                "strategy_used": "tool_call",
                "session_id": session_id
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"工具调用执行失败: {e}",
                "strategy_used": "tool_call",
                "session_id": session_id
            }

    async def _execute_recursive_analysis(self, analysis: LLMAnalysisResult,
                                        query: str, session_id: str,
                                        context_messages: List[Dict]) -> Dict[str, Any]:
        """执行递归分析"""
        try:
            # 构建递归分析提示
            recursive_prompt = f"""
请对以下医疗查询进行深度递归分析。

**用户查询**: {query}
**复杂度评分**: {analysis.complexity_score}/10
**分析结果**: {analysis.reasoning}
**执行计划**: {', '.join(analysis.execution_plan)}

**患者上下文**: {json.dumps(self._get_patient_context_for_llm(), ensure_ascii=False, indent=2)}

**递归分析要求**:
1. **深度理解**: 全面理解查询的临床背景和需求
2. **多维度分析**: 从诊断、治疗、检查、预后等多个维度分析
3. **递归推理**: 进行多层次、递进式的推理过程
4. **临床思维**: 运用临床思维模式进行分析
5. **结构化输出**: 提供结构化的分析结果

**分析框架**:
- 步骤1: 问题理解和背景分析
- 步骤2: 关键信息提取和整理
- 步骤3: 鉴别诊断和推理过程
- 步骤4: 检查和治疗建议
- 步骤5: 预后评估和随访计划

**输出格式**:
请提供详细的临床分析，包括：
1. **问题理解**: 对查询的深度理解
2. **关键信息**: 提取的关键临床信息
3. **鉴别诊断**: 可能的诊断和推理过程
4. **检查建议**: 推荐的检查项目
5. **治疗建议**: 治疗方案和建议
6. **预后评估**: 预后分析和随访计划

请进行递归分析：
"""
            
            response = await call_llm_with_response(
                user_prompt=recursive_prompt,
                model=config.AGENT_MODEL,
                temperature=0.2,  # 稍高的温度以支持创造性思维
                max_tokens=3000  # 更大的token限制以支持深度分析
            )
            
            response_content = response.choices[0].message.content.strip()
            
            return {
                "success": True,
                "response": response_content,
                "strategy_used": "recursive",
                "session_id": session_id,
                "data": {
                    "complexity_score": analysis.complexity_score,
                    "requires_recursion": True,
                    "execution_plan": analysis.execution_plan,
                    "mode": "recursive_analysis"
                }
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"递归分析执行失败: {e}",
                "strategy_used": "recursive",
                "session_id": session_id
            }

    async def _execute_consultation(self, analysis: LLMAnalysisResult,
                                  query: str, session_id: str,
                                  context_messages: List[Dict]) -> Dict[str, Any]:
        """执行会诊申请"""
        try:
            # 获取会诊申请单模板
            template_content = ""
            try:
                with open("emr_sys/data/templates/会诊申请单模版.md", "r", encoding="utf-8") as f:
                    template_content = f.read()
            except Exception as e:
                self.logger.warning(f"⚠️ 无法读取会诊申请单模板: {e}")
                template_content = "会诊申请单模板加载失败"
            
            # 构建会诊分析提示
            consultation_prompt = f"""
请分析以下会诊申请查询并生成完整的会诊申请单。

**用户查询**: {query}
**分析结果**: {analysis.reasoning}

**患者上下文**: {json.dumps(self._get_patient_context_for_llm(), ensure_ascii=False, indent=2)}

**会诊申请单模板**:
{template_content}

**要求**:
1. 分析查询中的会诊需求
2. 识别目标科室
3. 提取患者信息
4. 分析会诊理由
5. 生成完整的会诊申请单

**输出格式**:
请提供：
1. **会诊分析**: 对会诊需求的分析
2. **申请单内容**: 按照模板格式填写的完整申请单

请进行会诊分析：
"""
            
            response = await call_llm_with_response(
                user_prompt=consultation_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=2500
            )
            
            response_content = response.choices[0].message.content.strip()
            
            return {
                "success": True,
                "response": response_content,
                "strategy_used": "consultation",
                "session_id": session_id,
                "data": {
                    "template_used": "会诊申请单模版.md",
                    "mode": "consultation_application"
                }
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"会诊申请执行失败: {e}",
                "strategy_used": "consultation",
                "session_id": session_id
            }

    async def _execute_standard_reasoning(self, analysis: LLMAnalysisResult,
                                        query: str, session_id: str,
                                        context_messages: List[Dict]) -> Dict[str, Any]:
        """执行标准推理"""
        try:
            # 构建标准推理提示
            reasoning_prompt = f"""
请对以下医疗查询进行标准推理分析。

**用户查询**: {query}
**分析结果**: {analysis.reasoning}

**患者上下文**: {json.dumps(self._get_patient_context_for_llm(), ensure_ascii=False, indent=2)}

**标准推理要求**:
1. 理解用户的主要关切
2. 提供专业的医疗建议
3. 给出实用的指导方案
4. 注意安全和合理性

**输出格式**:
请提供清晰、专业的医疗建议，包括：
1. **问题理解**: 对用户问题的理解
2. **专业建议**: 基于医学知识的建议
3. **实用指导**: 具体的操作指导
4. **注意事项**: 相关的注意事项

请进行标准推理：
"""
            
            response = await call_llm_with_response(
                user_prompt=reasoning_prompt,
                model=config.AGENT_MODEL,
                temperature=0.3,
                max_tokens=1500
            )
            
            response_content = response.choices[0].message.content.strip()
            
            return {
                "success": True,
                "response": response_content,
                "strategy_used": "standard",
                "session_id": session_id,
                "data": {
                    "complexity_score": analysis.complexity_score,
                    "mode": "standard_reasoning"
                }
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"标准推理执行失败: {e}",
                "strategy_used": "standard",
                "session_id": session_id
            }

    async def _execute_workspace_operation(self, analysis: LLMAnalysisResult,
                                         query: str, session_id: str) -> Dict[str, Any]:
        """执行工作空间操作"""
        try:
            if not self.patient_workspace:
                return {
                    "success": False,
                    "error": "患者工作空间未初始化",
                    "strategy_used": "workspace_operation",
                    "session_id": session_id
                }
            
            # 构建工作空间操作提示
            workspace_prompt = f"""
请分析以下工作空间操作查询。

**用户查询**: {query}
**分析结果**: {analysis.reasoning}

**工作空间状态**: {json.dumps(self.patient_workspace.get_workspace_status(), ensure_ascii=False, indent=2)}

**工作空间操作类型**:
- open_patient: 打开患者
- update_data: 更新患者数据
- get_context: 获取患者上下文
- close_patient: 关闭患者
- get_status: 获取工作空间状态

**输出格式** (JSON):
{{
    "operation": "操作类型",
    "parameters": {{"参数": "值"}},
    "response": "操作响应内容"
}}

请分析工作空间操作：
"""
            
            response = await call_llm_with_response(
                user_prompt=workspace_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=500
            )
            
            response_content = response.choices[0].message.content.strip()
            json_content = self._extract_json_from_response(response_content)
            
            if json_content:
                result = json.loads(json_content)
                operation = result.get("operation", "get_status")
                parameters = result.get("parameters", {})
                response_text = result.get("response", "工作空间操作完成")
                
                # 执行具体操作
                if operation == "open_patient":
                    patient_id = parameters.get("patient_id")
                    if patient_id:
                        workspace_result = await self.patient_workspace.open_patient(patient_id, session_id)
                        response_text = f"患者操作结果: {workspace_result}"
                
                elif operation == "get_status":
                    status = self.patient_workspace.get_workspace_status()
                    response_text = f"工作空间状态: {json.dumps(status, ensure_ascii=False, indent=2)}"
                
                return {
                    "success": True,
                    "response": response_text,
                    "strategy_used": "workspace_operation",
                    "session_id": session_id,
                    "data": {
                        "operation": operation,
                        "parameters": parameters,
                        "mode": "workspace_operation"
                    }
                }
            
            # 默认响应
            return {
                "success": True,
                "response": "工作空间操作完成",
                "strategy_used": "workspace_operation",
                "session_id": session_id
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"工作空间操作失败: {e}",
                "strategy_used": "workspace_operation",
                "session_id": session_id
            }

    def _get_patient_context_for_llm(self) -> Dict[str, Any]:
        """获取患者上下文供LLM使用"""
        try:
            if self.patient_workspace:
                session_data = self.patient_workspace.get_session_data_source()
                if session_data.get("success"):
                    return session_data["data_source"]
        except Exception as e:
            self.logger.warning(f"⚠️ 获取患者上下文失败: {e}")
        
        return {"patient_id": None, "patient_name": "无当前患者"}

    async def _generate_tool_call_response(self, query: str, tool_results: List[Dict], 
                                         analysis: LLMAnalysisResult) -> str:
        """基于工具调用结果生成响应"""
        try:
            # 构建响应生成提示
            response_prompt = f"""
请基于以下工具调用结果，回答用户的原始查询。

**原始查询**: {query}
**分析结果**: {analysis.reasoning}

**工具调用结果**: {json.dumps(tool_results, ensure_ascii=False, indent=2)}

**要求**:
1. 基于工具调用结果回答用户问题
2. 提供清晰、有用的信息
3. 如果工具调用失败，说明原因并提供替代建议

请生成响应：
"""
            
            response = await call_llm_with_response(
                user_prompt=response_prompt,
                model=config.AGENT_MODEL,
                temperature=0.2,
                max_tokens=1000
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            self.logger.error(f"❌ 生成工具调用响应失败: {e}")
            return f"工具调用完成，但生成响应时出错: {e}"


# 全局统一LLM策略实例
unified_llm_strategy_instance = None


def get_unified_llm_strategy(emr_client=None, patient_workspace=None) -> UnifiedLLMStrategy:
    """获取统一LLM策略实例"""
    global unified_llm_strategy_instance
    
    if unified_llm_strategy_instance is None:
        unified_llm_strategy_instance = UnifiedLLMStrategy(emr_client, patient_workspace)
    
    return unified_llm_strategy_instance
