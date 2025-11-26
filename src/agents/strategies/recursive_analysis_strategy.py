"""
递归分析策略
处理需要深度推理和递归分析的复杂医疗查询
"""

import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class RecursiveAnalysisStrategy(BaseStrategy):
    """
    递归分析策略类
    
    处理需要深度推理和递归分析的复杂医疗查询，优先级较低
    """

    def __init__(self, name: str = "recursive", emr_client=None, patient_workspace=None):
        """初始化递归分析策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 递归分析关键词
        self.recursive_keywords = [
            "分析", "推理", "深入", "详细", "全面", "综合",
            "复杂", "多因素", "系统性", "多层次", "递归"
        ]
        
        # 复杂医疗场景关键词
        self.complex_medical_keywords = [
            "鉴别诊断", "治疗方案", "预后评估", "病因分析",
            "病理生理", "药物相互作用", "并发症", "风险评估"
        ]

    def get_priority(self) -> int:
        """获取优先级，递归分析优先级较低"""
        return 60

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理需要深度推理和递归分析的复杂医疗查询，如鉴别诊断、治疗方案制定等"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return [
            "分析", "推理", "深入", "详细", "全面", "综合",
            "复杂", "多因素", "系统性", "多层次", "递归"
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
        
        # 检查是否包含递归分析关键词
        has_recursive_keyword = any(keyword in query_lower for keyword in self.recursive_keywords)
        
        # 检查是否包含复杂医疗场景关键词
        has_complex_medical = any(keyword in query_lower for keyword in self.complex_medical_keywords)
        
        # 检查是否是长查询且包含医疗相关词汇
        is_long_medical_query = (
            len(query) > 100 and
            any(keyword in query_lower for keyword in ["患者", "症状", "检查", "诊断", "治疗"]) and
            any(keyword in query_lower for keyword in ["可能", "原因", "分析", "建议"])
        )
        
        # 检查是否包含多个症状或条件
        has_multiple_conditions = (
            query_lower.count("，") >= 2 or
            query_lower.count("；") >= 1 or
            query_lower.count("和") >= 2 or
            query_lower.count("伴有") >= 1
        )
        
        return (
            has_recursive_keyword or 
            has_complex_medical or 
            (is_long_medical_query and has_multiple_conditions)
        )

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行递归分析策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        try:
            self.logger.info(f"🔍 执行递归分析策略: {query}")
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 执行递归分析
            result = await self._execute_recursive_analysis(
                query, session_id, patient_context, context_messages
            )
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 递归分析策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="递归分析执行失败",
                session_id=session_id,
                error=f"递归分析执行失败: {e}"
            )

    async def _execute_recursive_analysis(self, query: str, session_id: str,
                                         patient_context: Dict[str, Any],
                                         context_messages: List[Dict]) -> StrategyResult:
        """
        执行递归分析
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            
        Returns:
            执行结果
        """
        try:
            # 步骤1: 分析查询复杂度
            complexity_analysis = self._analyze_query_complexity(query)
            
            # 步骤2: 构建递归分析计划
            analysis_plan = self._build_analysis_plan(query, complexity_analysis)
            
            # 步骤3: 执行递归分析
            analysis_result = await self._perform_recursive_analysis(
                query, session_id, patient_context, context_messages, analysis_plan
            )
            
            # 步骤4: 生成综合报告
            final_report = await self._generate_comprehensive_report(
                analysis_result, query, patient_context
            )
            
            return self._create_result(
                success=True,
                response=final_report,
                session_id=session_id,
                data={
                    "complexity_analysis": complexity_analysis,
                    "analysis_plan": analysis_plan,
                    "analysis_result": analysis_result,
                    "strategy": "recursive_analysis"
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ 递归分析执行失败: {e}")
            return self._create_result(
                success=False,
                response="递归分析执行失败",
                session_id=session_id,
                error=f"递归分析执行失败: {e}"
            )

    def _analyze_query_complexity(self, query: str) -> Dict[str, Any]:
        """
        分析查询复杂度
        
        Args:
            query: 用户查询
            
        Returns:
            复杂度分析结果
        """
        query_lower = query.lower()
        
        # 基础复杂度指标
        length_score = min(len(query) / 200, 1.0)  # 基于长度的复杂度
        condition_count = (
            query_lower.count("，") + 
            query_lower.count("；") + 
            query_lower.count("和") + 
            query_lower.count("伴有")
        )
        condition_score = min(condition_count / 5, 1.0)  # 基于条件数量的复杂度
        
        # 医疗复杂度指标
        medical_terms = [
            "症状", "体征", "检查", "化验", "影像", "病理",
            "诊断", "鉴别", "治疗", "药物", "手术", "预后"
        ]
        medical_score = sum(1 for term in medical_terms if term in query_lower) / len(medical_terms)
        
        # 推理复杂度指标
        reasoning_terms = [
            "可能", "原因", "分析", "建议", "评估", "风险",
            "并发症", "相互作用", "机制", "病理生理"
        ]
        reasoning_score = sum(1 for term in reasoning_terms if term in query_lower) / len(reasoning_terms)
        
        # 综合复杂度
        overall_complexity = (
            length_score * 0.2 +
            condition_score * 0.3 +
            medical_score * 0.3 +
            reasoning_score * 0.2
        )
        
        complexity_level = "低"
        if overall_complexity > 0.7:
            complexity_level = "高"
        elif overall_complexity > 0.4:
            complexity_level = "中"
        
        return {
            "overall_complexity": overall_complexity,
            "complexity_level": complexity_level,
            "length_score": length_score,
            "condition_score": condition_score,
            "medical_score": medical_score,
            "reasoning_score": reasoning_score,
            "condition_count": condition_count
        }

    def _build_analysis_plan(self, query: str, complexity_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建递归分析计划
        
        Args:
            query: 用户查询
            complexity_analysis: 复杂度分析结果
            
        Returns:
            分析计划
        """
        complexity_level = complexity_analysis["complexity_level"]
        condition_count = complexity_analysis["condition_count"]
        
        # 基础分析步骤
        base_steps = [
            "症状提取和分类",
            "患者基本信息分析",
            "相关检查结果整合"
        ]
        
        # 根据复杂度添加分析步骤
        if complexity_level in ["中", "高"]:
            base_steps.extend([
                "鉴别诊断分析",
                "病因机制探讨"
            ])
        
        if complexity_level == "高":
            base_steps.extend([
                "多系统影响评估",
                "治疗方案比较",
                "预后风险评估"
            ])
        
        # 根据条件数量调整
        if condition_count > 3:
            base_steps.insert(-1, "症状优先级排序")
            base_steps.insert(-1, "关联性分析")
        
        # 递归深度设置
        recursion_depth = 1
        if complexity_level == "中":
            recursion_depth = 2
        elif complexity_level == "高":
            recursion_depth = 3
        
        return {
            "analysis_steps": base_steps,
            "recursion_depth": recursion_depth,
            "complexity_level": complexity_level,
            "estimated_time": len(base_steps) * recursion_depth * 30,  # 秒
            "requires_iteration": complexity_level == "高"
        }

    async def _perform_recursive_analysis(self, query: str, session_id: str,
                                         patient_context: Dict[str, Any],
                                         context_messages: List[Dict],
                                         analysis_plan: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行递归分析
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            analysis_plan: 分析计划
            
        Returns:
            分析结果
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            analysis_results = {}
            recursion_depth = analysis_plan["recursion_depth"]
            
            # 构建分析上下文
            analysis_context = self._build_analysis_context(
                query, patient_context, context_messages
            )
            
            # 执行每个分析步骤
            for step in analysis_plan["analysis_steps"]:
                step_results = []
                
                # 递归执行当前步骤
                for depth in range(recursion_depth):
                    self.logger.info(f"🔄 执行分析步骤 '{step}' - 深度 {depth + 1}/{recursion_depth}")
                    
                    # 构建步骤提示
                    step_prompt = self._build_step_prompt(
                        step, query, analysis_context, step_results, depth
                    )
                    
                    # 调用LLM执行分析
                    response = await call_llm_with_response(
                        user_prompt=step_prompt,
                        model=config.AGENT_MODEL,
                        temperature=0.3 if depth == 0 else 0.1
                    )
                    
                    step_result = {
                        "depth": depth + 1,
                        "analysis": response.choices[0].message.content,
                        "timestamp": None  # 可以添加时间戳
                    }
                    
                    step_results.append(step_result)
                    
                    # 更新分析上下文
                    analysis_context[f"{step}_depth_{depth + 1}"] = step_result["analysis"]
                
                analysis_results[step] = step_results
            
            # 如果需要迭代分析
            if analysis_plan.get("requires_iteration", False):
                analysis_results["iteration"] = await self._perform_iteration_analysis(
                    query, analysis_results, analysis_context
                )
            
            return {
                "analysis_results": analysis_results,
                "analysis_plan": analysis_plan,
                "context": analysis_context
            }
            
        except Exception as e:
            self.logger.error(f"❌ 递归分析执行失败: {e}")
            return {
                "error": f"递归分析执行失败: {e}",
                "analysis_results": {},
                "analysis_plan": analysis_plan
            }

    def _build_analysis_context(self, query: str, patient_context: Dict[str, Any],
                               context_messages: List[Dict]) -> Dict[str, Any]:
        """
        构建分析上下文
        
        Args:
            query: 用户查询
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            
        Returns:
            分析上下文
        """
        context = {
            "original_query": query,
            "patient_context": patient_context,
            "conversation_history": context_messages[-5:] if context_messages else []  # 最近5条消息
        }
        
        # 添加患者关键信息
        if patient_context and patient_context.get("success"):
            data_source = patient_context["data_source"]
            context["patient_summary"] = {
                "patient_id": data_source.get("patient_id"),
                "patient_name": data_source.get("patient_name"),
                "basic_info": data_source.get("basic_info", {}),
                "key_clinical_data": data_source.get("clinical_data", {})
            }
        
        return context

    def _build_step_prompt(self, step: str, query: str, analysis_context: Dict[str, Any],
                          step_results: List[Dict], depth: int) -> str:
        """
        构建分析步骤提示
        
        Args:
            step: 分析步骤
            query: 原始查询
            analysis_context: 分析上下文
            step_results: 步骤结果历史
            depth: 当前深度
            
        Returns:
            步骤提示
        """
        prompt = f"""
你正在进行递归医疗分析，当前执行第 {depth + 1} 层分析。

**原始查询**: {query}

**当前分析步骤**: {step}

**分析上下文**:
{json.dumps(analysis_context, ensure_ascii=False, indent=2)}

"""
        
        if step_results:
            prompt += f"""
**前序分析结果**:
{json.dumps(step_results, ensure_ascii=False, indent=2)}

请基于前序分析结果进行更深层次的分析。
"""
        else:
            prompt += """
这是该步骤的首次分析，请从基础开始进行深入分析。
"""
        
        prompt += f"""
**分析要求**:
1. 请针对当前步骤进行专业、详细的医疗分析
2. 如果是递归分析（深度 > 1），请基于前序结果进行更深层次的思考
3. 分析要基于循证医学原则，考虑多种可能性
4. 输出要结构化、逻辑清晰
5. 如果涉及诊断，请提供鉴别诊断思路
6. 如果涉及治疗，请提供多种方案比较

请开始你的分析：
"""
        
        return prompt

    async def _perform_iteration_analysis(self, query: str, analysis_results: Dict[str, Any],
                                        analysis_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行迭代分析
        
        Args:
            query: 原始查询
            analysis_results: 分析结果
            analysis_context: 分析上下文
            
        Returns:
            迭代分析结果
        """
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 构建迭代分析提示
            iteration_prompt = f"""
基于以下递归分析结果，请进行综合迭代分析：

**原始查询**: {query}

**各步骤分析结果**:
{json.dumps(analysis_results, ensure_ascii=False, indent=2)}

请进行以下迭代分析：
1. 检查各分析步骤之间的一致性
2. 识别可能的矛盾或遗漏
3. 综合所有分析结果，形成最终结论
4. 提出需要进一步澄清的问题
5. 给出综合性的建议

请提供结构化的迭代分析报告。
"""
            
            response = await call_llm_with_response(
                user_prompt=iteration_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1
            )
            
            return {
                "iteration_analysis": response.choices[0].message.content,
                "consistency_check": "已执行",
                "final_synthesis": "已生成"
            }
            
        except Exception as e:
            self.logger.error(f"❌ 迭代分析失败: {e}")
            return {
                "error": f"迭代分析失败: {e}",
                "iteration_analysis": "迭代分析执行失败"
            }

    async def _generate_comprehensive_report(self, analysis_result: Dict[str, Any],
                                           query: str, patient_context: Dict[str, Any]) -> str:
        """
        生成综合报告
        
        Args:
            analysis_result: 分析结果
            query: 原始查询
            patient_context: 患者上下文
            
        Returns:
            综合报告
        """
        try:
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 构建报告生成提示
            report_prompt = f"""
基于以下递归分析结果，请生成一份结构化的综合医疗分析报告：

**原始查询**: {query}

**分析结果**:
{json.dumps(analysis_result, ensure_ascii=False, indent=2)}

**患者上下文**:
{json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

请生成包含以下内容的综合报告：

## 📋 递归分析报告

### 🔍 查询分析
- 原始查询解读
- 复杂度评估
- 分析范围确定

### 🧩 分步分析结果
[总结各分析步骤的关键发现]

### 🔄 递归深度分析
[展示不同分析深度的演进过程]

### 📊 综合评估
- 主要发现
- 关联性分析
- 一致性检查

### 💡 专业建议
- 诊断建议
- 治疗建议
- 进一步检查建议
- 风险评估

### ⚠️ 注意事项
- 不确定性说明
- 需要澄清的问题
- 局限性说明

请确保报告专业、准确、易懂，适合医疗专业人员参考。
"""
            
            response = await call_llm_with_response(
                user_prompt=report_prompt,
                model=config.AGENT_MODEL,
                temperature=0.2
            )
            
            report = response.choices[0].message.content
            
            # 添加报告头部信息
            header = f"""
🔬 **递归医疗分析报告**

📝 **原始查询**: {query}
🎯 **分析策略**: 递归分析
📊 **复杂度**: {analysis_result.get('analysis_plan', {}).get('complexity_level', '未知')}
🔄 **递归深度**: {analysis_result.get('analysis_plan', {}).get('recursion_depth', 1)}

---

{report}

---

*本报告基于AI递归分析生成，仅供参考，具体诊疗请结合临床实际情况。*
"""
            
            return header
            
        except Exception as e:
            self.logger.error(f"❌ 生成综合报告失败: {e}")
            return f"🔬 **递归医疗分析报告**\n\n⚠️ 报告生成失败: {e}\n\n原始分析结果：\n{json.dumps(analysis_result, ensure_ascii=False, indent=2)}"
