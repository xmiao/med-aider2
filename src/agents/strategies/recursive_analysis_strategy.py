"""
递归分析策略
处理需要深度推理和递归分析的复杂医疗查询
使用LLM驱动的三层递归任务拆解机制
"""

import json
import logging
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult
from .llm_strategy_selector import determine_execution_strategy
from ...agents.llm_instance import call_llm_with_response
from ...core.config import config

logger = logging.getLogger(__name__)


class RecursiveAnalysisStrategy(BaseStrategy):
    """
    递归分析策略类
    
    处理需要深度推理和递归分析的复杂医疗查询，使用真正的递归机制
    """

    def __init__(self, name: str = "recursive", emr_client=None, patient_workspace=None):
        """初始化递归分析策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 递归配置
        self.max_recursion_depth = 2  # 最多三层 (0,1,2)
        self.min_confidence_threshold = 0.7
        self.max_subtasks_per_level = 4

    def get_priority(self) -> int:
        """获取优先级，递归分析优先级较低"""
        return 60

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理需要深度推理和递归分析的复杂医疗查询，使用LLM驱动的三层递归任务拆解"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return [
            "分析", "推理", "深入", "详细", "全面", "综合",
            "复杂", "多因素", "系统性", "多层次", "递归"
        ]

    async def can_handle(self, query: str) -> bool:
        """
        使用LLM判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        try:
            selection = await determine_execution_strategy(query)
            return selection.strategy == "recursive" and selection.confidence > 0.6
        except Exception as e:
            self.logger.error(f"❌ LLM策略判断失败，使用传统方法: {e}")
            # 回退到传统的关键词匹配
            return super().can_handle(query)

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
            
            # 执行真正的递归分析
            result = await self._llm_driven_recursive_analysis(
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

    async def _llm_driven_recursive_analysis(self, query: str, session_id: str,
                                           patient_context: Dict[str, Any],
                                           context_messages: List[Dict]) -> StrategyResult:
        """
        基于LLM的真正递归分析
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            context_messages: 上下文消息列表
            
        Returns:
            策略执行结果
        """
        try:
            # 构建分析上下文
            analysis_context = self._build_analysis_context(
                query, patient_context, context_messages
            )
            
            # 执行递归分析
            recursion_result = await self._recursive_analyze(
                task=query,
                depth=0,
                context=analysis_context,
                session_id=session_id
            )
            
            # 生成最终报告
            final_report = await self._generate_final_report(
                query, recursion_result, patient_context
            )
            
            return self._create_result(
                success=True,
                response=final_report,
                session_id=session_id,
                data={
                    "recursion_result": recursion_result,
                    "strategy": "recursive_analysis",
                    "max_depth_reached": recursion_result.get("max_depth", 0),
                    "total_subtasks": recursion_result.get("total_subtasks", 0)
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ LLM递归分析失败: {e}")
            return self._create_result(
                success=False,
                response="LLM递归分析执行失败",
                session_id=session_id,
                error=f"LLM递归分析执行失败: {e}"
            )

    async def _recursive_analyze(self, task: str, depth: int, context: Dict, session_id: str) -> Dict:
        """
        真正的递归分析函数
        
        Args:
            task: 当前任务
            depth: 当前递归深度
            context: 分析上下文
            session_id: 会话ID
            
        Returns:
            分析结果
        """
        self.logger.info(f"🔄 递归分析 - 深度 {depth}: {task[:50]}...")
        
        # 基线条件检查
        if await self._should_stop_recursion(task, depth, context):
            return await self._atomic_task_analysis(task, depth, context, session_id)
        
        # LLM任务拆解
        decomposition_result = await self._llm_task_decomposition(task, depth, context)
        
        if not decomposition_result['should_decompose']:
            return await self._atomic_task_analysis(task, depth, context, session_id)
        
        # 递归处理子任务
        sub_results = []
        for i, sub_task in enumerate(decomposition_result['sub_tasks'][:self.max_subtasks_per_level]):
            try:
                sub_result = await self._recursive_analyze(
                    task=sub_task,
                    depth=depth + 1,
                    context=self._update_context(context, decomposition_result, sub_task),
                    session_id=session_id
                )
                sub_results.append(sub_result)
            except Exception as e:
                self.logger.error(f"❌ 子任务分析失败 {sub_task}: {e}")
                # 继续处理其他子任务
                continue
        
        # 结果汇总
        return await self._synthesize_level_results(
            task, decomposition_result, sub_results, depth, context
        )

    async def _should_stop_recursion(self, task: str, depth: int, context: Dict) -> bool:
        """
        判断是否应该停止递归
        
        Args:
            task: 当前任务
            depth: 当前深度
            context: 上下文
            
        Returns:
            是否停止递归
        """
        # 硬性深度限制
        if depth >= self.max_recursion_depth:
            self.logger.info(f"⏹️ 达到最大递归深度 {self.max_recursion_depth}，停止递归")
            return True
        
        try:
            stop_check_prompt = f"""
判断以下医疗任务是否需要进一步拆解：

**任务**: {task}
**当前深度**: {depth}/{self.max_recursion_depth}

**停止条件**:
- 任务足够具体和简单，可以直接给出专业答案
- 不包含多个独立的医疗问题
- 不需要多系统综合分析
- 可以在单个分析步骤中完成

**输出格式** (严格按照JSON格式输出):
{{
    "should_stop": true/false,
    "reason": "判断理由",
    "confidence": 0.0-1.0
}}
"""
            
            response = await call_llm_with_response(
                user_prompt=stop_check_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=500
            )
            
            response_content = response.choices[0].message.content.strip()
            
            # 提取JSON内容
            if '{' in response_content and '}' in response_content:
                json_start = response_content.find('{')
                json_end = response_content.rfind('}') + 1
                json_content = response_content[json_start:json_end]
                result = json.loads(json_content)
                
                should_stop = result['should_stop'] and result['confidence'] > 0.7
                if should_stop:
                    self.logger.info(f"⏹️ LLM判断停止递归: {result['reason']}")
                return should_stop
            
        except Exception as e:
            self.logger.error(f"❌ 递归停止判断失败: {e}")
        
        # 默认不停止，继续尝试拆解
        return False

    async def _llm_task_decomposition(self, task: str, depth: int, context: Dict) -> Dict:
        """
        使用LLM拆解任务
        
        Args:
            task: 当前任务
            depth: 当前深度
            context: 上下文
            
        Returns:
            拆解结果
        """
        decomposition_prompt = f"""
你是一个医疗任务拆解专家。请将以下医疗任务拆解为更小的子任务。

**当前任务**: {task}
**递归深度**: {depth}/{self.max_recursion_depth}
**上下文信息**: {context}

**拆解要求**:
1. 分析任务复杂度和类型
2. 判断是否需要进一步拆解
3. 如果需要拆解，提供2-4个独立的子任务
4. 每个子任务应该是可独立分析的
5. 明确子任务之间的逻辑关系

**拆解原则**:
- 子任务应该比原任务更简单、更具体
- 子任务之间应该有清晰的边界
- 避免子任务之间的重复
- 确保子任务的完整性

**输出格式** (严格按照JSON格式输出):
{{
    "should_decompose": true/false,
    "decomposition_reason": "拆解原因或不需要拆解的理由",
    "sub_tasks": ["子任务1", "子任务2", "子任务3"],
    "task_type": "症状分析/诊断推理/治疗建议/检查建议/风险评估",
    "context_update": {{"key": "value"}}
}}
"""
        
        response = await call_llm_with_response(
            user_prompt=decomposition_prompt,
            model=config.AGENT_MODEL,
            temperature=0.3,
            max_tokens=1000
        )
        
        response_content = response.choices[0].message.content.strip()
        
        # 提取JSON内容
        if '{' in response_content and '}' in response_content:
            json_start = response_content.find('{')
            json_end = response_content.rfind('}') + 1
            json_content = response_content[json_start:json_end]
            result = json.loads(json_content)
            
            self.logger.info(f"🧩 任务拆解: {result['should_decompose']}, 子任务数: {len(result.get('sub_tasks', []))}")
            return result
        
        # 默认不拆解
        return {
            "should_decompose": False,
            "decomposition_reason": "LLM拆解失败，使用原子分析",
            "sub_tasks": [],
            "task_type": "未知",
            "context_update": {}
        }

    async def _atomic_task_analysis(self, task: str, depth: int, context: Dict, session_id: str) -> Dict:
        """
        执行原子任务分析（递归终点）
        
        Args:
            task: 任务内容
            depth: 当前深度
            context: 上下文
            session_id: 会话ID
            
        Returns:
            分析结果
        """
        self.logger.info(f"⚛️ 原子任务分析 (深度 {depth}): {task[:50]}...")
        
        atomic_analysis_prompt = f"""
请对以下医疗任务进行详细的专业分析：

**任务**: {task}
**递归深度**: {depth}
**上下文信息**: {context}

**分析要求**:
1. 提供专业、准确的医疗分析
2. 基于循证医学原则
3. 考虑多种可能性
4. 给出明确的建议或结论
5. 标注不确定性和局限性

**输出格式** (严格按照JSON格式输出):
{{
    "analysis": "详细分析内容",
    "conclusions": ["结论1", "结论2"],
    "recommendations": ["建议1", "建议2"],
    "uncertainties": ["不确定点1"],
    "confidence": 0.0-1.0,
    "evidence_level": "高/中/低",
    "clinical_relevance": "高/中/低"
}}
"""
        
        response = await call_llm_with_response(
            user_prompt=atomic_analysis_prompt,
            model=config.AGENT_MODEL,
            temperature=0.2,
            max_tokens=1500
        )
        
        response_content = response.choices[0].message.content.strip()
        
        # 提取JSON内容
        if '{' in response_content and '}' in response_content:
            json_start = response_content.find('{')
            json_end = response_content.rfind('}') + 1
            json_content = response_content[json_start:json_end]
            result = json.loads(json_content)
            
            result.update({
                "is_atomic": True,
                "task": task,
                "depth": depth,
                "analysis_type": "atomic"
            })
            
            return result
        
        # 默认原子分析结果
        return {
            "is_atomic": True,
            "task": task,
            "depth": depth,
            "analysis_type": "atomic",
            "analysis": "原子分析执行失败",
            "conclusions": [],
            "recommendations": [],
            "uncertainties": ["分析失败"],
            "confidence": 0.0,
            "evidence_level": "低",
            "clinical_relevance": "低"
        }

    async def _synthesize_level_results(self, task: str, decomposition: Dict, 
                                      sub_results: List[Dict], depth: int, context: Dict) -> Dict:
        """
        汇总当前层级的分析结果
        
        Args:
            task: 当前任务
            decomposition: 拆解结果
            sub_results: 子任务结果列表
            depth: 当前深度
            context: 上下文
            
        Returns:
            汇总结果
        """
        self.logger.info(f"📊 汇总层级结果 (深度 {depth}): {len(sub_results)} 个子任务")
        
        synthesis_prompt = f"""
请汇总以下医疗分析结果：

**当前任务**: {task}
**拆解方案**: {decomposition}
**子任务结果数量**: {len(sub_results)}
**子任务结果**: {sub_results}
**当前深度**: {depth}

**汇总要求**:
1. 整合所有子任务的分析结果
2. 识别结果间的一致性和矛盾
3. 形成当前层级的综合结论
4. 为上层提供有价值的上下文信息
5. 评估整体分析的置信度

**输出格式** (严格按照JSON格式输出):
{{
    "synthesized_analysis": "综合分析内容",
    "key_findings": ["关键发现1", "关键发现2"],
    "consistency_check": "一致性检查结果",
    "conflicts": ["冲突点1", "冲突点2"],
    "overall_conclusions": ["整体结论1", "整体结论2"],
    "context_for_upper": {{"向上层传递的上下文"}},
    "confidence": 0.0-1.0,
    "completeness": "高/中/低"
}}
"""
        
        response = await call_llm_with_response(
            user_prompt=synthesis_prompt,
            model=config.AGENT_MODEL,
            temperature=0.3,
            max_tokens=1500
        )
        
        response_content = response.choices[0].message.content.strip()
        
        # 提取JSON内容
        if '{' in response_content and '}' in response_content:
            json_start = response_content.find('{')
            json_end = response_content.rfind('}') + 1
            json_content = response_content[json_start:json_end]
            result = json.loads(json_content)
            
            # 计算递归统计信息
            max_depth = depth
            total_subtasks = len(sub_results)
            
            for sub_result in sub_results:
                if not sub_result.get("is_atomic", False):
                    max_depth = max(max_depth, sub_result.get("max_depth", depth))
                    total_subtasks += sub_result.get("total_subtasks", 0)
            
            result.update({
                "task": task,
                "depth": depth,
                "is_atomic": False,
                "analysis_type": "synthesized",
                "sub_results": sub_results,
                "max_depth": max_depth,
                "total_subtasks": total_subtasks
            })
            
            return result
        
        # 默认汇总结果
        return {
            "task": task,
            "depth": depth,
            "is_atomic": False,
            "analysis_type": "synthesized",
            "synthesized_analysis": "层级汇总失败",
            "key_findings": [],
            "consistency_check": "汇总失败",
            "conflicts": [],
            "overall_conclusions": [],
            "context_for_upper": {},
            "confidence": 0.0,
            "completeness": "低",
            "sub_results": sub_results,
            "max_depth": depth,
            "total_subtasks": len(sub_results)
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
            "conversation_history": context_messages[-5:] if context_messages else [],  # 最近5条消息
            "analysis_start_time": None  # 可以添加时间戳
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

    def _update_context(self, current_context: Dict, decomposition: Dict, sub_task: str) -> Dict:
        """
        更新分析上下文
        
        Args:
            current_context: 当前上下文
            decomposition: 拆解结果
            sub_task: 子任务
            
        Returns:
            更新后的上下文
        """
        updated_context = current_context.copy()
        updated_context.update(decomposition.get("context_update", {}))
        updated_context["current_task"] = sub_task
        updated_context["parent_task"] = decomposition.get("parent_task", "")
        return updated_context

    async def _generate_final_report(self, query: str, recursion_result: Dict, 
                                   patient_context: Dict) -> str:
        """
        生成最终报告
        
        Args:
            query: 原始查询
            recursion_result: 递归分析结果
            patient_context: 患者上下文
            
        Returns:
            最终报告
        """
        try:
            report_prompt = f"""
基于以下递归分析结果，请生成一份结构化的综合医疗分析报告：

**原始查询**: {query}
**递归分析结果**: {json.dumps(recursion_result, ensure_ascii=False, indent=2)}
**患者上下文**: {json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

**报告要求**:
1. 总结递归分析的主要发现
2. 展示多层次的分析过程
3. 提供综合性的专业建议
4. 标注不确定性和注意事项
5. 报告要专业、准确、易懂

请生成包含以下内容的综合报告：

## 🔬 递归医疗分析报告

### 📋 查询概述
- 原始查询解读
- 分析复杂度评估
- 递归深度统计

### 🧩 递归分析过程
- 任务拆解层次
- 各层级关键发现
- 分析一致性检查

### 📊 综合评估
- 主要发现总结
- 关键结论
- 置信度评估

### 💡 专业建议
- 诊断建议
- 治疗建议
- 进一步检查建议
- 风险评估

### ⚠️ 注意事项
- 不确定性说明
- 局限性说明
- 紧急情况警示

请确保报告专业、准确、易懂，适合医疗专业人员参考。
"""
            
            response = await call_llm_with_response(
                user_prompt=report_prompt,
                model=config.AGENT_MODEL,
                temperature=0.2,
                max_tokens=2000
            )
            
            report = response.choices[0].message.content
            
            # 添加报告头部信息
            header = f"""
🔬 **递归医疗分析报告**

📝 **原始查询**: {query}
🎯 **分析策略**: 递归分析
📊 **最大递归深度**: {recursion_result.get('max_depth', 0)}
🔢 **总子任务数**: {recursion_result.get('total_subtasks', 0)}
⏱️ **分析置信度**: {recursion_result.get('confidence', 0):.2f}

---

{report}

---

*本报告基于AI递归分析生成，仅供参考，具体诊疗请结合临床实际情况。*
"""
            
            return header
            
        except Exception as e:
            self.logger.error(f"❌ 生成最终报告失败: {e}")

