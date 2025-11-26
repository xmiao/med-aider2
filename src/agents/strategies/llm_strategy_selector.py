"""
基于LLM的智能策略选择器
使用大语言模型分析查询内容，智能选择最适合的处理策略
"""

import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from ...agents.llm_instance import call_llm_with_response
from ...core.config import config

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
        
        # 临床场景关键词映射
        self.clinical_keywords = {
            "emergency": ["紧急", "急诊", "危重", "抢救", "急救", "urgent", "emergency"],
            "diagnosis": ["诊断", "鉴别诊断", "确诊", "分析", "判断", "diagnosis", "differential"],
            "treatment": ["治疗", "用药", "手术", "干预", "处理", "treatment", "therapy"],
            "examination": ["检查", "化验", "影像", "检验", "exam", "test", "imaging"],
            "consultation": ["会诊", "转诊", "专家", "多学科", "consultation", "referral"],
            "follow_up": ["随访", "复查", "随诊", "跟踪", "follow", "review"],
            "prognosis": ["预后", "预测", "评估", "outcome", "prognosis"],
            "prevention": ["预防", "筛查", "保健", "prevention", "screening"],
            "medication": ["药物", "用药", "处方", "medication", "drug", "prescription"],
            "surgery": ["手术", "外科", "操作", "surgery", "surgical", "operation"],
            "laboratory": ["化验", "检验", "血液", "尿液", "laboratory", "lab", "blood"],
            "imaging": ["影像", "X光", "CT", "MRI", "超声", "imaging", "radiology"],
            "symptoms": ["症状", "不适", "疼痛", "发热", "symptom", "complaint", "pain"],
            "chronic": ["慢性", "长期", "持续", "chronic", "long-term"],
            "acute": ["急性", "突发", "突然", "acute", "sudden"]
        }
        
        # 复杂度评估因子
        self.complexity_factors = {
            "multi_symptom": 3,      # 多症状
            "multi_disease": 3,       # 多疾病
            "medication_interaction": 2,  # 药物相互作用
            "comorbidity": 2,         # 合并症
            "emergency": 4,           # 急诊情况
            "diagnostic_uncertainty": 3,  # 诊断不确定性
            "treatment_complexity": 3,     # 治疗复杂性
            "multi_department": 2,         # 多科室
            "rare_condition": 3,          # 罕见疾病
            "special_consideration": 2     # 特殊考虑
        }
        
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
    
    def _analyze_clinical_context(self, query: str) -> Dict[str, Any]:
        """
        分析查询的临床上下文
        
        Args:
            query: 用户查询
            
        Returns:
            临床上下文分析结果
        """
        query_lower = query.lower()
        clinical_context = {
            "detected_scenarios": [],
            "complexity_factors": [],
            "base_complexity": 1
        }
        
        # 检测临床场景
        for scenario, keywords in self.clinical_keywords.items():
            if any(keyword in query_lower for keyword in keywords):
                clinical_context["detected_scenarios"].append(scenario)
        
        # 评估复杂度因子
        if len(clinical_context["detected_scenarios"]) >= 3:
            clinical_context["complexity_factors"].append("multi_symptom")
            clinical_context["base_complexity"] += self.complexity_factors["multi_symptom"]
        
        if "emergency" in clinical_context["detected_scenarios"]:
            clinical_context["complexity_factors"].append("emergency")
            clinical_context["base_complexity"] += self.complexity_factors["emergency"]
        
        if "diagnosis" in clinical_context["detected_scenarios"] and "treatment" in clinical_context["detected_scenarios"]:
            clinical_context["complexity_factors"].append("treatment_complexity")
            clinical_context["base_complexity"] += self.complexity_factors["treatment_complexity"]
        
        if "consultation" in clinical_context["detected_scenarios"]:
            clinical_context["complexity_factors"].append("multi_department")
            clinical_context["base_complexity"] += self.complexity_factors["multi_department"]
        
        # 限制复杂度评分在1-10范围内
        clinical_context["base_complexity"] = min(10, max(1, clinical_context["base_complexity"]))
        
        return clinical_context
    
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
            
            # 分析临床上下文
            clinical_context = self._analyze_clinical_context(query)
            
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
            return self._get_default_selection(query, str(e))
    
    def _get_default_selection(self, query: str, error: str) -> StrategySelection:
        """获取默认策略选择（LLM失败时的回退方案）"""
        # 分析临床上下文
        clinical_context = self._analyze_clinical_context(query)
        
        # 基于临床场景的关键词匹配
        query_lower = query.lower()
        
        # 优先采用递归策略的回退逻辑 - 特别针对会诊申请场景
        if any(keyword in query_lower for keyword in ["会诊", "申请", "协作"]):
            # 会诊申请优先使用递归策略进行深度分析
            strategy = "recursive"
            reasoning = "会诊申请需要深度分析，优先选择递归策略"
        elif clinical_context["base_complexity"] >= 5:  # 进一步降低递归阈值
            strategy = "recursive"
            reasoning = f"基于临床复杂度评分({clinical_context['base_complexity']})优先选择递归策略"
        elif any(keyword in query_lower for keyword in ["打开", "显示", "查看", "获取"]) and len(query.split()) <= 4:
            strategy = "simple_command"
            reasoning = "基于关键词匹配选择简单命令策略（短命令）"
        elif any(keyword in query_lower for keyword in ["检查", "化验", "影像", "CT", "MRI", "X光"]):
            strategy = "tool_call"
            reasoning = "基于关键词匹配选择工具调用策略"
        elif len(clinical_context["detected_scenarios"]) >= 2:
            strategy = "recursive"
            reasoning = f"基于多临床场景({', '.join(clinical_context['detected_scenarios'])})选择递归策略"
        else:
            # 默认使用递归策略进行深度分析
            strategy = "recursive"
            reasoning = "默认使用递归策略进行深度医疗分析"
        
        return StrategySelection(
            strategy=strategy,
            confidence=0.5,  # 低置信度，因为是回退方案
            reasoning=f"{reasoning} (LLM选择失败: {error})",
            query_analysis=QueryAnalysis(
                complexity_score=clinical_context["base_complexity"],
                requires_recursion=strategy == "recursive",
                query_type="未知",
                key_features=clinical_context["detected_scenarios"] or ["关键词匹配"],
                intent="未知"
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
