"""
标准推理策略
处理一般的医疗推理查询，作为默认的推理策略
"""

import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class StandardReasoningStrategy(BaseStrategy):
    """
    标准推理策略类
    
    处理一般的医疗推理查询，作为默认的推理策略，优先级最低
    """

    def __init__(self, name: str = "standard", emr_client=None, patient_workspace=None):
        """初始化标准推理策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 标准推理关键词
        self.reasoning_keywords = [
            "症状", "诊断", "治疗", "药物", "检查", "化验",
            "病因", "预防", "护理", "康复", "预后",
            "可能", "建议", "分析", "评估", "解释"
        ]
        
        # 排除的关键词（这些查询应该由其他策略处理）
        self.exclude_keywords = [
            "会诊", "转诊", "申请", "consultation",
            "清除记忆", "重置会话", "帮助", "退出",
            "ps", "workspace", "status", "打开", "查看", "搜索"
        ]

    def get_priority(self) -> int:
        """获取优先级，标准推理优先级最低"""
        return 100

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理一般的医疗推理查询，作为默认的推理策略"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return [
            "症状", "诊断", "治疗", "药物", "检查", "化验",
            "病因", "预防", "护理", "康复", "预后",
            "可能", "建议", "分析", "评估", "解释"
        ]

    def can_handle(self, query: str) -> bool:
        """
        判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        query_lower = query.lower().strip()
        
        # 检查是否包含排除关键词
        has_exclude_keyword = any(keyword in query_lower for keyword in self.exclude_keywords)
        if has_exclude_keyword:
            return False
        
        # 检查是否包含推理关键词
        has_reasoning_keyword = any(keyword in query_lower for keyword in self.reasoning_keywords)
        
        # 检查是否是医疗相关查询
        is_medical_query = any(keyword in query_lower for keyword in [
            "患者", "病人", "疾病", "症状", "治疗", "药物", "检查", "诊断"
        ])
        
        # 检查是否是问句或陈述性查询
        is_question = (
            query_lower.endswith("?") or 
            query_lower.endswith("？") or
            any(keyword in query_lower for keyword in ["什么", "如何", "为什么", "怎样", "是否"])
        )
        
        # 检查是否是陈述性医疗查询（如"可能的诊断"、"症状分析"等）
        is_statement_query = (
            any(keyword in query_lower for keyword in ["可能的", "分析", "评估", "建议"]) and
            any(keyword in query_lower for keyword in ["诊断", "症状", "治疗", "检查"])
        )
        
        # 检查查询长度（避免太短的查询）
        is_reasonable_length = len(query.strip()) >= 3
        
        return (
            (has_reasoning_keyword or is_medical_query) and 
            (is_question or is_statement_query) and 
            is_reasonable_length
        )

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行标准推理策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        try:
            self.logger.info(f"🧠 执行标准推理策略: {query}")
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 执行标准推理
            result = await self._execute_standard_reasoning(
                query, session_id, patient_context, context_messages
            )
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 标准推理策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="标准推理执行失败",
                session_id=session_id,
                error=f"标准推理执行失败: {e}"
            )

    async def _execute_standard_reasoning(self, query: str, session_id: str,
                                        patient_context: Dict[str, Any],
                                        context_messages: List[Dict]) -> StrategyResult:
        """
        执行标准推理
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            
        Returns:
            执行结果
        """
        try:
            # 步骤1: 分析查询类型
            query_analysis = self._analyze_query_type(query)
            
            # 步骤2: 构建推理上下文
            reasoning_context = self._build_reasoning_context(
                query, patient_context, context_messages, query_analysis
            )
            
            # 步骤3: 执行医疗推理
            reasoning_result = await self._perform_medical_reasoning(
                query, reasoning_context, query_analysis
            )
            
            # 步骤4: 生成结构化响应
            final_response = await self._generate_structured_response(
                reasoning_result, query, patient_context, query_analysis
            )
            
            return self._create_result(
                success=True,
                response=final_response,
                session_id=session_id,
                data={
                    "query_analysis": query_analysis,
                    "reasoning_context": reasoning_context,
                    "reasoning_result": reasoning_result,
                    "strategy": "standard_reasoning"
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ 标准推理执行失败: {e}")
            return self._create_result(
                success=False,
                response="标准推理执行失败",
                session_id=session_id,
                error=f"标准推理执行失败: {e}"
            )

    def _analyze_query_type(self, query: str) -> Dict[str, Any]:
        """
        分析查询类型
        
        Args:
            query: 用户查询
            
        Returns:
            查询类型分析结果
        """
        query_lower = query.lower()
        
        # 查询类型分类
        query_types = {
            "symptom_inquiry": any(keyword in query_lower for keyword in ["症状", "不舒服", "疼痛", "发热", "咳嗽"]),
            "diagnosis_question": any(keyword in query_lower for keyword in ["诊断", "什么病", "可能是什么", "是什么疾病"]),
            "treatment_advice": any(keyword in query_lower for keyword in ["治疗", "怎么办", "如何治疗", "治疗方法"]),
            "medication_question": any(keyword in query_lower for keyword in ["药物", "吃药", "用药", "药品"]),
            "examination_advice": any(keyword in query_lower for keyword in ["检查", "化验", "影像", "做什么检查"]),
            "prevention_guidance": any(keyword in query_lower for keyword in ["预防", "避免", "防止"]),
            "prognosis_inquiry": any(keyword in query_lower for keyword in ["预后", "恢复", "会好吗"]),
            "general_medical": True  # 默认类型
        }
        
        # 确定主要类型
        primary_type = "general_medical"
        for query_type, is_match in query_types.items():
            if is_match and query_type != "general_medical":
                primary_type = query_type
                break
        
        # 分析紧急程度
        urgency_indicators = ["紧急", "急", "严重", "危险", "立即", "马上"]
        urgency_level = "normal"
        if any(indicator in query_lower for indicator in urgency_indicators):
            urgency_level = "high"
        
        # 分析复杂程度
        complexity_indicators = ["复杂", "多种", "长期", "慢性", "反复"]
        complexity_level = "simple"
        if any(indicator in query_lower for indicator in complexity_indicators):
            complexity_level = "complex"
        
        return {
            "primary_type": primary_type,
            "all_types": [k for k, v in query_types.items() if v],
            "urgency_level": urgency_level,
            "complexity_level": complexity_level,
            "query_length": len(query),
            "has_patient_context": "患者" in query_lower or "病人" in query_lower
        }

    def _build_reasoning_context(self, query: str, patient_context: Dict[str, Any],
                                context_messages: List[Dict], query_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建推理上下文
        
        Args:
            query: 用户查询
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            query_analysis: 查询分析结果
            
        Returns:
            推理上下文
        """
        context = {
            "original_query": query,
            "query_analysis": query_analysis,
            "conversation_history": context_messages[-3:] if context_messages else []  # 最近3条消息
        }
        
        # 添加患者上下文
        if patient_context and patient_context.get("success"):
            data_source = patient_context["data_source"]
            context["patient_summary"] = {
                "patient_id": data_source.get("patient_id"),
                "patient_name": data_source.get("patient_name"),
                "age": data_source.get("basic_info", {}).get("age"),
                "gender": data_source.get("basic_info", {}).get("gender"),
                "key_conditions": list(data_source.get("clinical_data", {}).keys()),
                "recent_data": data_source.get("current_status", {})
            }
        else:
            context["patient_summary"] = None
        
        # 添加推理指导原则
        context["reasoning_guidelines"] = self._get_reasoning_guidelines(query_analysis)
        
        return context

    def _get_reasoning_guidelines(self, query_analysis: Dict[str, Any]) -> List[str]:
        """
        获取推理指导原则
        
        Args:
            query_analysis: 查询分析结果
            
        Returns:
            推理指导原则列表
        """
        guidelines = [
            "基于循证医学原则进行分析",
            "考虑多种可能性，避免过早下结论",
            "注意个体差异和特殊情况",
            "强调专业医疗建议的重要性"
        ]
        
        # 根据查询类型添加特定指导
        primary_type = query_analysis["primary_type"]
        
        if primary_type == "symptom_inquiry":
            guidelines.extend([
                "分析症状的可能原因",
                "建议必要的检查项目",
                "提供自我护理建议"
            ])
        elif primary_type == "diagnosis_question":
            guidelines.extend([
                "提供鉴别诊断思路",
                "强调确诊需要专业检查",
                "避免给出明确诊断"
            ])
        elif primary_type == "treatment_advice":
            guidelines.extend([
                "提供一般性治疗原则",
                "强调个体化治疗方案",
                "建议咨询专业医生"
            ])
        elif primary_type == "medication_question":
            guidelines.extend([
                "提供药物作用机制信息",
                "强调用药安全注意事项",
                "建议遵医嘱用药"
            ])
        
        # 根据紧急程度调整
        if query_analysis["urgency_level"] == "high":
            guidelines.insert(0, "优先考虑紧急情况处理")
            guidelines.insert(1, "建议立即就医")
        
        return guidelines

    async def _perform_medical_reasoning(self, query: str, reasoning_context: Dict[str, Any],
                                      query_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行医疗推理
        
        Args:
            query: 用户查询
            reasoning_context: 推理上下文
            query_analysis: 查询分析结果
            
        Returns:
            推理结果
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 构建推理提示
            reasoning_prompt = self._build_reasoning_prompt(query, reasoning_context, query_analysis)
            
            # 调用LLM进行推理
            response = await call_llm_with_response(
                user_prompt=reasoning_prompt,
                model=config.AGENT_MODEL,
                temperature=0.3
            )
            
            reasoning_content = response.choices[0].message.content
            
            # 解析推理结果
            parsed_result = self._parse_reasoning_result(reasoning_content, query_analysis)
            
            return {
                "raw_reasoning": reasoning_content,
                "parsed_result": parsed_result,
                "model_used": config.AGENT_MODEL,
                "timestamp": None  # 可以添加时间戳
            }
            
        except Exception as e:
            self.logger.error(f"❌ 医疗推理执行失败: {e}")
            return {
                "error": f"医疗推理执行失败: {e}",
                "raw_reasoning": None,
                "parsed_result": None
            }

    def _build_reasoning_prompt(self, query: str, reasoning_context: Dict[str, Any],
                               query_analysis: Dict[str, Any]) -> str:
        """
        构建推理提示
        
        Args:
            query: 用户查询
            reasoning_context: 推理上下文
            query_analysis: 查询分析结果
            
        Returns:
            推理提示
        """
        prompt = f"""你是一名专业的医疗AI助手，请对以下医疗查询进行标准推理分析。

**用户查询**: {query}

**查询分析**:
- 主要类型: {query_analysis['primary_type']}"""
        
        if query_analysis.get('all_types'):
            prompt += f"- 相关类型: {', '.join(query_analysis['all_types'])}\n"
        
        prompt += f"""
- 紧急程度: {query_analysis['urgency_level']}
- 复杂程度: {query_analysis['complexity_level']}"""
        
        # 添加患者上下文
        if reasoning_context.get("patient_summary"):
            patient_info = reasoning_context["patient_summary"]
            prompt += f"""

**患者上下文**:
- 患者ID: {patient_info.get('patient_id', '未知')}
- 姓名: {patient_info.get('patient_name', '未知')}
- 年龄: {patient_info.get('age', '未知')}
- 性别: {patient_info.get('gender', '未知')}
- 关键状况: {', '.join(patient_info.get('key_conditions', []))}"""
        
        # 添加推理指导原则
        guidelines = reasoning_context.get("reasoning_guidelines", [])
        if guidelines:
            prompt += f"""

**推理指导原则**:
{chr(10).join(f'{i+1}. {guideline}' for i, guideline in enumerate(guidelines))}"""
        
        # 添加对话历史
        if reasoning_context.get("conversation_history"):
            prompt += """

**对话历史**:"""
            for i, msg in enumerate(reasoning_context["conversation_history"]):
                role = msg.get("role", "unknown")
                content = msg.get("content", "")[:100]  # 限制长度
                prompt += f"- {role}: {content}...\n"
        
        prompt += f"""

**推理要求**:
1. 请基于提供的上下文和指导原则进行专业分析
2. 根据查询类型提供针对性的回答
3. 回答要结构化、逻辑清晰
4. 强调专业医疗建议的重要性
5. 如有患者上下文，请结合患者具体情况进行个性化分析

**输出格式**:
请按照以下结构组织你的回答：

## 📋 查询分析
[简要分析用户查询的类型和重点]

## 🧠 医疗推理
[基于医学知识进行专业推理分析]

## 💡 建议与指导
[提供具体的建议和指导]

## ⚠️ 重要提醒
[提供必要的注意事项和就医建议]

请开始你的推理分析："""
        
        return prompt

    def _parse_reasoning_result(self, reasoning_content: str, query_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析推理结果
        
        Args:
            reasoning_content: 推理内容
            query_analysis: 查询分析结果
            
        Returns:
            解析后的推理结果
        """
        # 这里可以添加更复杂的内容解析逻辑
        # 目前返回基本的解析结果
        
        parsed = {
            "has_query_analysis": "📋 查询分析" in reasoning_content,
            "has_medical_reasoning": "🧠 医疗推理" in reasoning_content,
            "has_suggestions": "💡 建议与指导" in reasoning_content,
            "has_warnings": "⚠️ 重要提醒" in reasoning_content,
            "content_length": len(reasoning_content),
            "query_type_matched": query_analysis["primary_type"]
        }
        
        # 提取关键信息
        lines = reasoning_content.split('\n')
        key_points = []
        for line in lines:
            if any(keyword in line for keyword in ["可能", "建议", "注意", "应该", "需要"]):
                key_points.append(line.strip())
        
        parsed["key_points"] = key_points[:5]  # 最多5个关键点
        
        return parsed

    async def _generate_structured_response(self, reasoning_result: Dict[str, Any],
                                         query: str, patient_context: Dict[str, Any],
                                         query_analysis: Dict[str, Any]) -> str:
        """
        生成结构化响应
        
        Args:
            reasoning_result: 推理结果
            query: 原始查询
            patient_context: 患者上下文
            query_analysis: 查询分析结果
            
        Returns:
            结构化响应
        """
        try:
            # 如果推理成功，直接返回推理内容
            if reasoning_result.get("raw_reasoning"):
                response = reasoning_result["raw_reasoning"]
                
                # 添加响应头部
                header = f"""🧠 **标准医疗推理分析**

📝 **查询类型**: {query_analysis['primary_type']}
🎯 **紧急程度**: {query_analysis['urgency_level']}
📊 **复杂程度**: {query_analysis['complexity_level']}

---

{response}

---

*本分析基于AI标准推理生成，仅供参考，具体诊疗请咨询专业医生。*"""
                
                return header
            else:
                # 如果推理失败，返回错误信息
                return f"""🧠 **标准医疗推理分析**

⚠️ 推理分析执行失败

错误信息: {reasoning_result.get('error', '未知错误')}

请重新描述您的问题，或咨询专业医生获取帮助。"""
                
        except Exception as e:
            self.logger.error(f"❌ 生成结构化响应失败: {e}")
            return f"""🧠 **标准医疗推理分析**

⚠️ 响应生成失败: {e}

原始查询: {query}

请重新描述您的问题，或咨询专业医生获取帮助。"""
