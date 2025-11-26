"""
基于LLM的智能策略选择器
使用大语言模型分析查询内容，智能选择最适合的处理策略
"""

import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from src.agents.llm_instance import call_llm_with_response
from src.core.config import config


logger = logging.getLogger(__name__)


@dataclass
class QueryAnalysis:
    """查询分析结果"""
    complexity_score: int
    requires_recursion: bool
    query_type: str
    key_features: List[str]
    intent: str


@dataclass
class AlternativeStrategy:
    """备选策略"""
    strategy: str
    reason: str


@dataclass
class StrategySelection:
    """策略选择结果"""
    strategy: str
    confidence: float
    reasoning: str
    query_analysis: QueryAnalysis
    alternatives: List[AlternativeStrategy]


class LLMStrategySelector:
    """基于LLM的智能策略选择器"""
    
    def __init__(self):
        """初始化策略选择器"""
        self.available_strategies = {
            "simple_command": {
                "name": "简单命令策略",
                "description": "处理简单的患者操作命令",
                "characteristics": ["单一操作", "明确指令", "简单查询"],
                "examples": ["打开患者P001", "显示基本信息", "最近的血常规"],
                "clinical_scenarios": ["患者信息查询", "基础数据获取", "简单操作指令"]
            },
            "tool_call": {
                "name": "工具调用策略", 
                "description": "处理需要调用外部工具的查询",
                "characteristics": ["工具操作", "数据获取", "系统交互"],
                "examples": ["获取检查结果", "调用EMR接口", "查询实验室数据"],
                "clinical_scenarios": ["实验室检查查询", "影像学检查获取", "外部系统调用"]
            },
            "recursive": {
                "name": "递归分析策略",
                "description": "处理复杂的医疗推理和分析任务", 
                "characteristics": ["复杂推理", "多因素分析", "深度思考", "综合评估"],
                "examples": ["复杂诊断分析", "多症状综合评估", "治疗方案比较"],
                "clinical_scenarios": [
                    "多症状鉴别诊断",
                    "复杂病例分析",
                    "治疗方案优化",
                    "预后评估",
                    "药物相互作用分析"
                ]
            },
            "consultation": {
                "name": "会诊策略",
                "description": "处理会诊申请和多科室协作",
                "characteristics": ["会诊申请", "多科室", "协作治疗"],
                "examples": ["请心内科会诊", "多学科讨论", "专家会诊申请"],
                "clinical_scenarios": [
                    "专科会诊申请",
                    "多学科协作",
                    "疑难病例会诊",
                    "手术评估会诊",
                    "治疗方案会诊"
                ]
            },
            "standard": {
                "name": "标准推理策略",
                "description": "处理一般性的医疗咨询",
                "characteristics": ["一般咨询", "标准流程", "常规分析"],
                "examples": ["高血压症状", "糖尿病管理", "常规健康建议"],
                "clinical_scenarios": [
                    "常见疾病咨询",
                    "慢性病管理",
                    "健康指导",
                    "症状解释",
                    "常规检查建议"
                ]
            },
            "workspace_operation": {
                "name": "工作空间操作策略",
                "description": "处理患者工作空间相关操作",
                "characteristics": ["工作空间", "数据管理", "患者信息"],
                "examples": ["更新患者信息", "保存分析结果", "工作空间管理"],
                "clinical_scenarios": [
                    "患者数据更新",
                    "病程记录管理",
                    "检查结果保存",
                    "治疗计划调整",
                    "随访计划制定"
                ]
            }
        }
        
        # 使用LLM驱动的临床场景分析，移除硬编码关键词
        self.clinical_keywords = {}  # 将由LLM动态分析
        
        # 使用LLM驱动的复杂度评估，移除硬编码因子
        self.complexity_factors = {}  # 将由LLM动态评估
        
        self.logger = logging.getLogger(__name__)
    
    def _format_strategies_for_llm(self) -> str:
        """格式化策略信息供LLM使用"""
        strategies_text = []
        for key, info in self.available_strategies.items():
            strategies_text.append(f"""
**{key}** ({info['name']}):
- 描述: {info['description']}
- 特征: {', '.join(info['characteristics'])}
- 示例: {', '.join(info['examples'])}
- 临床场景: {', '.join(info['clinical_scenarios'])}
""")
        return '\n'.join(strategies_text)
    
    async def _analyze_clinical_context_with_llm(self, query: str) -> Dict[str, Any]:
        """
        使用LLM分析查询的临床上下文
        
        Args:
            query: 用户查询
            
        Returns:
            临床上下文分析结果
        """
        try:
            context_analysis_prompt = f"""
你是一个专业的医疗临床场景分析专家。请分析以下用户查询的临床上下文。

**用户查询**: {query}

**分析要求**:
请识别查询中涉及的临床场景，并评估复杂度。

**临床场景类型**:
- emergency: 紧急情况
- diagnosis: 诊断相关
- treatment: 治疗相关
- examination: 检查相关
- consultation: 会诊相关
- follow_up: 随访相关
- prognosis: 预后评估
- prevention: 预防相关
- medication: 药物相关
- surgery: 手术相关
- laboratory: 实验室相关
- imaging: 影像学相关
- symptoms: 症状相关
- chronic: 慢性疾病
- acute: 急性疾病

**复杂度评估因子**:
- multi_symptom: 多症状 (3分)
- multi_disease: 多疾病 (3分)
- medication_interaction: 药物相互作用 (2分)
- comorbidity: 合并症 (2分)
- emergency: 急诊情况 (4分)
- diagnostic_uncertainty: 诊断不确定性 (3分)
- treatment_complexity: 治疗复杂性 (3分)
- multi_department: 多科室 (2分)
- rare_condition: 罕见疾病 (3分)
- special_consideration: 特殊考虑 (2分)

**输出格式** (严格按照JSON格式输出):
{{
    "detected_scenarios": ["场景1", "场景2"],
    "complexity_factors": ["因子1", "因子2"],
    "base_complexity": 1-10,
    "clinical_summary": "临床场景摘要"
}}
"""
            
            response = await call_llm_with_response(
                user_prompt=context_analysis_prompt,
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
                
                # 确保复杂度在1-10范围内
                result["base_complexity"] = min(10, max(1, result.get("base_complexity", 1)))
                
                self.logger.info(f"🤖 LLM临床上下文分析: 场景={result.get('detected_scenarios', [])}, 复杂度={result.get('base_complexity', 1)}")
                return result
            
        except Exception as e:
            self.logger.error(f"❌ LLM临床上下文分析失败: {e}")
        
        # 默认结果
        return {
            "detected_scenarios": [],
            "complexity_factors": [],
            "base_complexity": 1,
            "clinical_summary": "分析失败"
        }
    
    async def select_strategy(self, query: str, context: Dict = None) -> StrategySelection:
        """
        使用LLM选择最适合的策略
        
        Args:
            query: 用户查询
            context: 上下文信息
            
        Returns:
            策略选择结果
        """
        try:
            self.logger.info(f"🤖 使用LLM分析查询: {query[:50]}...")
            
            # 使用LLM分析临床上下文
            clinical_context = await self._analyze_clinical_context_with_llm(query)
            
            strategy_prompt = f"""
你是一个医疗AI系统的策略选择专家。请分析以下用户查询，选择最适合的处理策略。

**用户查询**: {query}
**上下文信息**: {context or "无"}

**临床上下文分析**:
- 检测到的临床场景: {', '.join(clinical_context['detected_scenarios'])}
- 复杂度因子: {', '.join(clinical_context['complexity_factors'])}
- 基础复杂度评分: {clinical_context['base_complexity']}/10

**可用策略**:
{self._format_strategies_for_llm()}

**选择标准** (优先采用递归策略):
1. **优先考虑递归分析**: 对于任何复杂的医疗查询，优先考虑使用递归策略进行深度分析
2. 查询的复杂度和深度 (1-10分，10分为最复杂)
3. 是否需要递归分析 (多步骤、多层次的推理) - 复杂度>=6分时强烈推荐
4. 是否涉及工具调用 (需要调用外部系统或API)
5. 是否为简单命令操作 (单一、明确的指令) - 仅在非常简单时使用
6. 是否需要多科室协作 (会诊、多学科讨论)
7. 是否为一般性医疗咨询 (常规健康问题)
8. 是否涉及工作空间操作 (患者数据管理)
9. 临床场景匹配度 (与检测到的临床场景的匹配程度)

**递归策略优先原则**:
- 复杂度评分 >= 6分: 优先选择递归策略
- 涉及多症状/多疾病: 优先选择递归策略
- 需要深度医疗推理: 优先选择递归策略
- 诊断不确定性高: 优先选择递归策略
- 治疗方案复杂: 优先选择递归策略

**分析要求**:
1. 仔细分析查询的主要特征和意图
2. 评估查询的复杂度 (1-10分)
3. 判断是否需要递归分析
4. 识别查询类型和关键特征
5. 选择最适合的策略并详细说明理由
6. 提供1-2个备选策略作为备选
7. 考虑临床上下文分析结果

**输出格式** (严格按照JSON格式输出):
{{
    "selected_strategy": "策略名称",
    "confidence": 0.0-1.0,
    "reasoning": "选择理由的详细说明",
    "query_analysis": {{
        "complexity_score": 1-10,
        "requires_recursion": true/false,
        "query_type": "查询类型",
        "key_features": ["特征1", "特征2"],
        "intent": "用户意图"
    }},
    "alternative_strategies": [
        {{"strategy": "备选策略1", "reason": "备选理由"}},
        {{"strategy": "备选策略2", "reason": "备选理由"}}
    ]
}}
"""
            
            response = await call_llm_with_response(
                user_prompt=strategy_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=1500
            )
            
            # 解析LLM响应
            response_content = response.choices[0].message.content.strip()
            
            # 尝试提取JSON内容
            if '```json' in response_content:
                json_start = response_content.find('```json') + 7
                json_end = response_content.find('```', json_start)
                json_content = response_content[json_start:json_end].strip()
            elif '{' in response_content and '}' in response_content:
                json_start = response_content.find('{')
                json_end = response_content.rfind('}') + 1
                json_content = response_content[json_start:json_end]
            else:
                json_content = response_content
            
            result = json.loads(json_content)
            
            # 创建策略选择结果
            selection = StrategySelection(
                strategy=result['selected_strategy'],
                confidence=float(result['confidence']),
                reasoning=result['reasoning'],
                query_analysis=QueryAnalysis(
                    complexity_score=int(result['query_analysis']['complexity_score']),
                    requires_recursion=bool(result['query_analysis']['requires_recursion']),
                    query_type=result['query_analysis']['query_type'],
                    key_features=result['query_analysis']['key_features'],
                    intent=result['query_analysis']['intent']
                ),
                alternatives=[
                    AlternativeStrategy(alt['strategy'], alt['reason'])
                    for alt in result['alternative_strategies']
                ]
            )
            
            self.logger.info(f"✅ LLM策略选择完成: {selection.strategy} (置信度: {selection.confidence:.2f})")
            self.logger.info(f"📊 复杂度评分: {selection.query_analysis.complexity_score}/10")
            self.logger.info(f"🏥 临床场景: {', '.join(clinical_context['detected_scenarios'])}")
            
            return selection
            
        except Exception as e:
            self.logger.error(f"❌ LLM策略选择失败: {e}")
            # 返回默认策略选择
            return await self._get_default_selection(query, str(e))
    
    async def _get_default_selection(self, query: str, error: str) -> StrategySelection:
        """获取默认策略选择（LLM失败时的回退方案）- 使用简化LLM分析"""
        try:
            # 即使在回退情况下，也使用简化的LLM分析
            from src.agents.llm_instance import call_llm_with_response
            from src.core.config import config
            
            fallback_prompt = f"""
由于主LLM分析失败，请进行简化的策略选择分析。

**用户查询**: {query}
**错误信息**: {error}

**可用策略**:
- recursive: 递归分析策略（复杂医疗推理）
- simple_command: 简单命令策略（基础操作）
- tool_call: 工具调用策略（系统交互）
- consultation: 会诊策略（会诊申请）
- standard: 标准推理策略（一般咨询）
- workspace_operation: 工作空间操作策略（数据管理）

**简化分析要求**:
1. 快速判断查询的主要意图
2. 选择最合适的策略
3. 给出基本理由

**输出格式** (严格按照JSON格式输出):
{{
    "strategy": "策略名称",
    "reasoning": "选择理由",
    "complexity": 1-10,
    "query_type": "查询类型"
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
            
            # 提取JSON内容
            if '{' in response_content and '}' in response_content:
                json_start = response_content.find('{')
                json_end = response_content.rfind('}') + 1
                json_content = response_content[json_start:json_end]
                result = json.loads(json_content)
                
                strategy = result.get('strategy', 'recursive')
                reasoning = result.get('reasoning', '简化LLM分析')
                complexity = int(result.get('complexity', 5))
                query_type = result.get('query_type', '简化分析')
                
                self.logger.info(f"🔄 使用简化LLM回退分析: {strategy} (复杂度: {complexity})")
                
                return StrategySelection(
                    strategy=strategy,
                    confidence=0.4,  # 更低置信度，因为是回退方案
                    reasoning=f"{reasoning} (主LLM失败: {error})",
                    query_analysis=QueryAnalysis(
                        complexity_score=complexity,
                        requires_recursion=strategy == "recursive",
                        query_type=query_type,
                        key_features=["简化LLM分析"],
                        intent="简化分析"
                    ),
                    alternatives=[]
                )
        
        except Exception as fallback_error:
            self.logger.error(f"❌ 简化LLM回退分析也失败: {fallback_error}")
        
        # 最终回退：默认使用递归策略
        self.logger.warning("⚠️ 使用最终回退方案：递归策略")
        return StrategySelection(
            strategy="recursive",
            confidence=0.3,  # 最低置信度
            reasoning=f"最终回退方案：默认使用递归策略进行深度分析 (主LLM失败: {error})",
            query_analysis=QueryAnalysis(
                complexity_score=6,  # 默认中高复杂度
                requires_recursion=True,
                query_type="回退分析",
                key_features=["最终回退"],
                intent="深度分析"
            ),
            alternatives=[]
        )


# 全局策略选择器实例
llm_strategy_selector = LLMStrategySelector()


async def determine_execution_strategy(query: str, context: Dict = None) -> StrategySelection:
    """
    公用的策略判断函数
    
    Args:
        query: 用户查询
        context: 上下文信息
        
    Returns:
        策略选择结果
    """
    return await llm_strategy_selector.select_strategy(query, context)


async def should_use_recursive_strategy(query: str, context: Dict = None) -> bool:
    """
    判断是否应该使用递归策略
    
    Args:
        query: 用户查询
        context: 上下文信息
        
    Returns:
        是否使用递归策略
    """
    selection = await determine_execution_strategy(query, context)
    return selection.strategy == "recursive" and selection.confidence > 0.7


async def get_query_complexity(query: str) -> int:
    """
    获取查询复杂度评分
    
    Args:
        query: 用户查询
        
    Returns:
        复杂度评分 (1-10)
    """
    selection = await determine_execution_strategy(query)
    return selection.query_analysis.complexity_score
