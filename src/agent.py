"""
Med-Aider2 临床思维智能体核心模块
基于SOAP-EB框架的临床推理引擎

核心特性：
- SOAP-EB临床推理框架
- 多轮对话迭代推理
- 假设-演绎循环
- 循证医学支持
- 结构化患者信息记忆
- 思维链输出
"""

import logging
import json
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.config import config


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PatientRecord:
    """患者信息结构化记录"""
    
    def __init__(self):
        self.demographics = {}  # 人口统计学信息
        self.symptoms = []      # 症状列表
        self.medical_history = {}  # 病史
        self.vital_signs = {}   # 生命体征
        self.lab_results = {}   # 实验室结果
        self.diagnoses = []     # 诊断列表
        self.treatment_plan = {}  # 治疗计划
        self.timeline = []      # 时间线
    
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            "demographics": self.demographics,
            "symptoms": self.symptoms,
            "medical_history": self.medical_history,
            "vital_signs": self.vital_signs,
            "lab_results": self.lab_results,
            "diagnoses": self.diagnoses,
            "treatment_plan": self.treatment_plan,
            "timeline": self.timeline
        }
    
    def update_from_text(self, text: str) -> None:
        """从文本中提取并更新患者信息"""
        # 这里可以添加更复杂的NLP处理来提取结构化信息
        # 目前使用简单的关键词匹配
        if "岁" in text:
            age_match = re.search(r'(\d+)岁', text)
            if age_match:
                self.demographics["age"] = int(age_match.group(1))
        
        if "男" in text:
            self.demographics["gender"] = "male"
        elif "女" in text:
            self.demographics["gender"] = "female"
        
        # 症状提取（简化版本）
        symptom_keywords = ["发热", "咳嗽", "头痛", "胸痛", "腹痛", "恶心", "呕吐", "腹泻"]
        for symptom in symptom_keywords:
            if symptom in text:
                if symptom not in self.symptoms:
                    self.symptoms.append(symptom)


class ReasoningChain:
    """思维链记录"""
    
    def __init__(self):
        self.steps = []  # 推理步骤
        self.hypotheses = []  # 假设列表
        self.evidence = []  # 证据列表
        self.conclusions = []  # 结论列表
    
    def add_step(self, step_type: str, content: str, confidence: float = None):
        """添加推理步骤"""
        self.steps.append({
            "type": step_type,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "confidence": confidence
        })
    
    def to_markdown(self) -> str:
        """转换为Markdown格式的思维链"""
        md = "## 🧠 思维链推理过程\n\n"
        
        for i, step in enumerate(self.steps, 1):
            md += f"### 步骤 {i}: {step['type']}\n"
            md += f"{step['content']}\n"
            if step.get('confidence'):
                md += f"*置信度: {step['confidence']}*\n"
            md += "\n"
        
        return md


class ClinicalReasoningAgent:
    """
    临床推理智能体
    
    基于SOAP-EB框架，实现真正的临床思维过程：
    - 数据采集与激活
    - 形成假设
    - 假设-演绎循环
    - 诊断与决策
    - 反思与元认知
    - 结构化患者信息记忆
    - 思维链输出
    """
    
    # 常量定义
    MAX_MEMORY_LENGTH = 12  # 最大记忆轮次
    MAX_DIFFERENTIAL_DIAGNOSIS = 5  # 最大鉴别诊断数量
    
    def __init__(self):
        """初始化临床推理智能体"""
        logger.info("初始化临床推理智能体...")
        
        # 验证配置
        config.validate_config()
        
        # 初始化语言模型
        self.llm = self._initialize_llm()
        
        # 会话记忆存储
        self.conversation_memory = defaultdict(list)
        
        # 患者信息结构化存储
        self.patient_records = defaultdict(PatientRecord)
        
        # 思维链存储
        self.reasoning_chains = defaultdict(ReasoningChain)
        
        logger.info("临床推理智能体初始化完成")
    
    def _initialize_llm(self) -> ChatOpenAI:
        """初始化语言模型"""
        return ChatOpenAI(
            model=config.AGENT_MODEL,
            temperature=config.AGENT_TEMPERATURE,
            max_tokens=config.MAX_TOKENS,
            openai_api_key=config.OPENAI_API_KEY,
            base_url=config.OPENAI_BASE_URL
        )
    
    def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 更新患者信息
            self._update_patient_record(session_id, message)
            
            # 2. 获取当前患者信息和思维链
            patient_info = self.patient_records[session_id].to_dict()
            reasoning_chain = self.reasoning_chains[session_id]
            
            # 3. 构建增强的临床推理消息
            messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
            
            # 4. 调用语言模型获取临床推理响应
            response = self.llm.invoke(messages)
            
            # 5. 解析响应并更新思维链
            structured_response = self._parse_and_update_reasoning(session_id, response.content)
            
            # 6. 更新会话记忆
            self._update_clinical_memory(session_id, message, structured_response["formatted_response"])
            
            # 7. 返回增强的临床推理响应
            return self._build_enhanced_response(
                structured_response, session_id, patient_info, reasoning_chain
            )
            
        except Exception as e:
            logger.error(f"临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
    def _update_patient_record(self, session_id: str, message: str) -> None:
        """更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        patient_record.update_from_text(message)
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": datetime.now().isoformat(),
            "event": "患者描述",
            "content": message
        })
    
    def _build_clinical_reasoning_messages(self, message: str, session_id: str, patient_info: Dict) -> List:
        """构建临床推理消息列表"""
        # 获取会话历史
        conversation_history = self.conversation_memory[session_id]
        
        # 构建消息列表
        messages = [
            SystemMessage(content=self._get_enhanced_system_prompt(patient_info))
        ]
        
        # 添加历史对话
        messages.extend(conversation_history)
        
        # 添加当前消息
        messages.append(HumanMessage(content=message))
        
        return messages
    
    def _get_enhanced_system_prompt(self, patient_info: Dict) -> str:
        """获取增强的系统提示，包含思维链要求"""
        return f"""你是一位顶级的临床医生智能体，你的核心任务是模拟严谨、循证的临床推理过程。
你必须严格遵循以下 **SOAP-EB** 框架，并清晰地展示你的每一步思考过程。

**框架：SOAP-EB (Subjective, Objective, Assessment, Plan, Evidence-Based)**

## 🧠 思维链要求：
你必须明确展示以下思维过程，使用 <think/>来封装：
0. **患者当前收集的信息**

1. **数据采集阶段**：
   - 从输入中提取哪些关键信息？
   - 这些信息如何与已有信息关联？
   - 识别信息缺口和矛盾点

2. **假设形成阶段**：
   - 基于现有数据形成初步假设
   - 每个假设的支持证据是什么？
   - 假设的优先级排序

3. **推理验证阶段**：
   - 如何验证或排除每个假设？
   - 需要哪些额外信息？
   - 风险评估和紧急程度判断

4. **决策制定阶段**：
   - 最终诊断的推理路径
   - 治疗计划的循证依据
   - 不确定性管理和后续计划

## 📋 结构化输出格式：

### 1. S (主观信息)
- **患者信息摘要**：结构化总结当前已知的患者信息
- **新信息提取**：从当前对话中提取的新信息
- **信息整合**：新旧信息的关联分析
- **信息缺口**：明确需要澄清的关键点

### 2. O (客观信息)  
- **已知客观数据**：生命体征、检查结果等
- **数据可靠性评估**：现有数据的可信度分析
- **数据缺口**：缺失的关键客观信息

### 3. A (评估与推理)
- **问题列表**：1-3个核心临床问题
- **鉴别诊断**：
  - 诊断假设1：支持点/不支持点/可能性/优先级
  - 诊断假设2：支持点/不支持点/可能性/优先级
  - ...
- **推理路径**：从症状到诊断的思维过程
- **风险评估**：紧急程度和严重性评估

### 4. P (计划)
- **诊断计划**：具体的检查建议和理由
- **治疗计划**：基于证据的治疗建议
- **患者教育**：关键沟通要点
- **随访计划**：后续观察要点

### 5. EB (循证支持)
- **关键决策的循证依据**
- **证据等级说明**
- **局限性说明**

## 📊 当前患者结构化信息：
{json.dumps(patient_info, ensure_ascii=False, indent=2)}

**重要规则**：
- 必须展示完整的思维链过程
- 推理过程要透明、可追溯
- 基于新信息不断修正之前的推理
- 明确表达不确定性和信息局限性
- 保持专业、严谨、谨慎的态度

请开始你的临床推理..."""
    
    def _parse_and_update_reasoning(self, session_id: str, response: str) -> Dict[str, Any]:
        """解析响应并更新思维链"""
        reasoning_chain = self.reasoning_chains[session_id]
        
        # 只在第一次对话时添加基础步骤，避免重复
        if len(reasoning_chain.steps) == 0:
            # 添加数据采集步骤
            reasoning_chain.add_step("数据采集", "从患者输入中提取关键临床信息")
            
            # 添加假设形成步骤
            reasoning_chain.add_step("假设形成", "基于症状和病史形成初步诊断假设")
            
            # 添加推理验证步骤  
            reasoning_chain.add_step("推理验证", "评估每个假设的支持证据和排除标准")
            
            # 添加决策制定步骤
            reasoning_chain.add_step("决策制定", "制定诊断和治疗计划")
        
        # 格式化响应，包含思维链
        formatted_response = f"{reasoning_chain.to_markdown()}\n\n{response}"
        
        return {
            "original_response": response,
            "formatted_response": formatted_response,
            "reasoning_steps": len(reasoning_chain.steps)
        }
    
    def _update_clinical_memory(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新临床记忆"""
        # 添加用户消息和AI响应到记忆
        self.conversation_memory[session_id].append(HumanMessage(content=user_message))
        self.conversation_memory[session_id].append(AIMessage(content=ai_response))
        
        # 限制记忆长度，避免token超限
        if len(self.conversation_memory[session_id]) > self.MAX_MEMORY_LENGTH * 2:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-self.MAX_MEMORY_LENGTH * 2:]
        
        logger.info(f"会话 {session_id} 临床记忆更新，当前长度: {len(self.conversation_memory[session_id])}")
    
    def _build_enhanced_response(self, structured_response: Dict, session_id: str, 
                               patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """构建增强的临床推理响应"""
        return {
            "success": True,
            "response": structured_response["formatted_response"],
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "SOAP-EB",
            "patient_info": patient_info,
            "reasoning_steps": structured_response["reasoning_steps"],
            "has_structured_data": bool(patient_info.get("demographics") or patient_info.get("symptoms"))
        }
    
    def _build_error_response(self, error: str, session_id: str) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "success": False,
            "error": error,
            "session_id": session_id,
            "timestamp": self._get_timestamp()
        }
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        return datetime.now().isoformat()
    
    def clear_memory(self, session_id: str = "default") -> bool:
        """
        清除指定会话的记忆和状态
        
        Args:
            session_id: 会话标识符
            
        Returns:
            bool: 操作是否成功
        """
        try:
            if session_id in self.conversation_memory:
                self.conversation_memory[session_id].clear()
            if session_id in self.patient_records:
                self.patient_records[session_id] = PatientRecord()
            if session_id in self.reasoning_chains:
                self.reasoning_chains[session_id] = ReasoningChain()
            logger.info(f"已清除会话 {session_id} 的所有记忆和状态")
            return True
        except Exception as e:
            logger.error(f"清除临床记忆失败: {str(e)}")
            return False
    
    def get_patient_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取患者结构化信息"""
        patient_record = self.patient_records[session_id]
        return patient_record.to_dict()
    
    def get_reasoning_chain(self, session_id: str = "default") -> List[Dict]:
        """获取思维链信息"""
        reasoning_chain = self.reasoning_chains[session_id]
        return reasoning_chain.steps
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """
        获取会话记忆信息
        
        Args:
            session_id: 会话标识符
            
        Returns:
            Dict包含完整的会话状态信息
        """
        conversation_history = self.conversation_memory[session_id]
        memory_length = len(conversation_history) // 2
        patient_info = self.get_patient_info(session_id)
        reasoning_steps = len(self.get_reasoning_chain(session_id))
        
        return {
            "session_id": session_id,
            "memory_length": memory_length,
            "has_memory": memory_length > 0,
            "total_messages": len(conversation_history),
            "patient_info": patient_info,
            "reasoning_steps": reasoning_steps,
            "has_structured_data": bool(patient_info.get("demographics") or patient_info.get("symptoms"))
        }


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
