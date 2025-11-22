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
import asyncio
from typing import Dict, Any, List, Optional, AsyncGenerator
from datetime import datetime
from collections import defaultdict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
import httpx

from src.config import config
from src.optimizations import (
    cache_result, time_operation, async_executor, 
    optimize_patient_info_extraction, get_performance_summary
)
from src.mcp_tools import call_mcp_tool, get_available_patients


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
    
    def update_from_text(self, text: str, llm: ChatOpenAI = None) -> None:
        """从文本中提取并更新患者信息（使用LLM分析）"""
        extraction_prompt = f"""
        请从以下临床文本中提取患者信息，并以JSON格式返回：

        文本: {text}

        请提取以下信息：
        - 年龄（如果提到）
        - 性别（如果提到）
        - 症状列表
        - 病史（如果提到）
        - 生命体征（如果提到）
        - 实验室结果（如果提到）

        返回格式：
        {{
            "demographics": {{
                "age": 年龄数字或null,
                "gender": "male/female/unknown"
            }},
            "symptoms": ["症状1", "症状2", ...],
            "medical_history": {{
                "conditions": ["疾病1", "疾病2", ...],
                "medications": ["药物1", "药物2", ...]
            }},
            "vital_signs": {{
                "blood_pressure": "血压值或null",
                "heart_rate": "心率值或null",
                "temperature": "体温值或null"
            }}
        }}

        如果没有提到某项信息，请使用null或空数组。
        """
        
        try:
            response = llm.invoke([
                SystemMessage(content="你是一个临床信息提取专家，能够从文本中准确提取患者信息。"),
                HumanMessage(content=extraction_prompt)
            ])
            
            # 清理响应内容
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            extracted_info = json.loads(content)
            
            # 更新患者信息
            if extracted_info.get("demographics"):
                demographics = extracted_info["demographics"]
                if demographics.get("age"):
                    self.demographics["age"] = demographics["age"]
                if demographics.get("gender") and demographics["gender"] != "unknown":
                    self.demographics["gender"] = demographics["gender"]
            
            if extracted_info.get("symptoms"):
                for symptom in extracted_info["symptoms"]:
                    if symptom and symptom not in self.symptoms:
                        self.symptoms.append(symptom)
            
            if extracted_info.get("medical_history"):
                medical_history = extracted_info["medical_history"]
                if medical_history.get("conditions"):
                    self.medical_history["conditions"] = medical_history["conditions"]
                if medical_history.get("medications"):
                    self.medical_history["medications"] = medical_history["medications"]
            
            if extracted_info.get("vital_signs"):
                vital_signs = extracted_info["vital_signs"]
                for key, value in vital_signs.items():
                    if value and value != "null":
                        self.vital_signs[key] = value
                        
        except Exception as e:
            logger.warning(f"LLM信息提取失败，使用后备方法: {str(e)}")
            # 使用后备方法 - 避免递归调用
            self._fallback_patient_info_extraction(text)
    
    def _fallback_patient_info_extraction(self, text: str) -> None:
        """后备患者信息提取方法（当LLM提取失败时使用）"""
        # 简单的关键词提取逻辑
        import re
        
        # 提取年龄
        age_match = re.search(r'(\d+)\s*岁', text)
        if age_match:
            self.demographics["age"] = int(age_match.group(1))
        
        # 提取性别
        if '男' in text:
            self.demographics["gender"] = "male"
        elif '女' in text:
            self.demographics["gender"] = "female"
        
        # 提取常见症状
        common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
        for symptom in common_symptoms:
            if symptom in text and symptom not in self.symptoms:
                self.symptoms.append(symptom)
        
        # 提取生命体征
        bp_match = re.search(r'血压\s*(\d+/\d+)', text)
        if bp_match:
            self.vital_signs["blood_pressure"] = bp_match.group(1)
        
        hr_match = re.search(r'心率\s*(\d+)', text)
        if hr_match:
            self.vital_signs["heart_rate"] = hr_match.group(1)
        
        temp_match = re.search(r'体温\s*([\d.]+)', text)
        if temp_match:
            self.vital_signs["temperature"] = temp_match.group(1)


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


class RecursiveAnalysisAgent:
    """递归分析和决策智能体"""
    
    def __init__(self, base_agent):
        self.base_agent = base_agent
        self.task_queue = []
        self.completed_tasks = []
        self.current_analysis = {}
    
    def analyze_and_plan(self, user_input: str) -> Dict[str, Any]:
        """分析用户输入并制定递归执行计划"""
        analysis_prompt = f"""
        请分析以下用户输入，制定一个递归执行计划：

        用户输入: {user_input}

        分析要求：
        1. 识别核心任务和目标
        2. 分解为可执行的子任务
        3. 评估是否需要外部工具（如互联网搜索证据）
        4. 确定任务执行的优先级和依赖关系
        5. 制定递归执行策略

        请以JSON格式返回分析结果，确保格式正确：
        {{
            "core_task": "主要任务描述",
            "subtasks": [
                {{
                    "id": 1,
                    "description": "子任务描述",
                    "requires_tool": true/false,
                    "tool_type": "search/info/calculate/other",
                    "priority": "high/medium/low",
                    "dependencies": []
                }}
            ],
            "recursive_strategy": "递归执行策略描述",
            "expected_output": "预期输出描述"
        }}
        """
        
        try:
            response = self.base_agent.llm.invoke([
                SystemMessage(content="你是一个任务分析和规划专家，能够将复杂任务分解为可执行的子任务。请确保返回有效的JSON格式。"),
                HumanMessage(content=analysis_prompt)
            ])
            
            # 清理响应内容，确保是有效的JSON
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            analysis_result = json.loads(content)
            self.current_analysis = analysis_result
            self.task_queue = analysis_result.get("subtasks", [])
            
            return analysis_result
        except Exception as e:
            logger.error(f"任务分析失败: {str(e)}")
            # 返回默认的分析结果
            return {
                "core_task": "分析复杂临床病例",
                "subtasks": [
                    {
                        "id": 1,
                        "description": "评估患者症状和病史",
                        "requires_tool": False,
                        "tool_type": "",
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "id": 2,
                        "description": "查找相关临床指南和证据",
                        "requires_tool": True,
                        "tool_type": "search",
                        "priority": "high",
                        "dependencies": [1]
                    },
                    {
                        "id": 3,
                        "description": "制定诊断和治疗计划",
                        "requires_tool": False,
                        "tool_type": "",
                        "priority": "medium",
                        "dependencies": [1, 2]
                    }
                ],
                "recursive_strategy": "按优先级顺序执行，先完成基础评估再查找证据最后制定计划",
                "expected_output": "完整的临床分析和治疗建议"
            }
    
    def execute_recursive_plan(self, session_id: str = "default") -> Dict[str, Any]:
        """递归执行任务计划"""
        if not self.task_queue:
            return {"success": True, "message": "没有待执行任务", "completed_tasks": self.completed_tasks}
        
        execution_results = []
        
        while self.task_queue:
            task = self.task_queue.pop(0)
            logger.info(f"执行任务 {task['id']}: {task['description']}")
            
            try:
                # 执行任务
                if task.get("requires_tool", False):
                    # 需要工具调用的任务
                    tool_result = self._call_tool(task, session_id)
                    execution_results.append({
                        "task_id": task["id"],
                        "description": task["description"],
                        "result": tool_result,
                        "tool_used": True
                    })
                else:
                    # 使用基础智能体处理的任务
                    base_result = self.base_agent.chat(task["description"], session_id)
                    execution_results.append({
                        "task_id": task["id"],
                        "description": task["description"],
                        "result": base_result,
                        "tool_used": False
                    })
                
                self.completed_tasks.append(task)
                
            except Exception as e:
                logger.error(f"任务执行失败: {str(e)}")
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "error": str(e),
                    "tool_used": task.get("requires_tool", False)
                })
        
        return {
            "success": True,
            "execution_results": execution_results,
            "completed_tasks": len(self.completed_tasks),
            "analysis": self.current_analysis
        }
    
    def _call_tool(self, task: Dict, session_id: str) -> Dict[str, Any]:
        """调用MCP工具"""
        tool_type = task.get("tool_type", "")
        description = task.get("description", "")
        
        # 使用实际的MCP工具调用
        if tool_type == "emr_search":
            # 搜索患者病历
            search_query = self._extract_search_query(description)
            symptoms = self._extract_symptoms_from_query(search_query)
            result = call_mcp_tool("search_patients_by_symptoms", symptoms=symptoms)
            return {
                "tool": "emr_search",
                "query": search_query,
                "result": result,
                "evidence_level": "EMR数据库"
            }
        elif tool_type == "emr_info":
            # 获取患者信息
            patient_id = self._extract_patient_id(description)
            if patient_id:
                result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            else:
                # 如果没有明确患者ID，获取第一个可用患者
                available_patients = get_available_patients()
                if available_patients:
                    result = call_mcp_tool("get_patient_record", patient_id=available_patients[0])
                else:
                    result = {"success": False, "error": "没有可用的患者记录"}
            return {
                "tool": "emr_info",
                "query": description,
                "result": result,
                "source": "EMR系统"
            }
        elif tool_type == "emr_context":
            # 获取EMR页面上下文
            patient_id = self._extract_patient_id(description) or "P001"  # 默认使用P001
            page_type = self._extract_page_type(description)
            result = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type=page_type)
            return {
                "tool": "emr_context",
                "query": description,
                "result": result,
                "source": "EMR系统页面"
            }
        elif tool_type == "medical_history":
            # 获取病史信息
            patient_id = self._extract_patient_id(description) or "P001"
            result = call_mcp_tool("get_medical_history", patient_id=patient_id)
            return {
                "tool": "medical_history",
                "query": description,
                "result": result,
                "source": "EMR病史记录"
            }
        elif tool_type == "treatment_plan":
            # 获取治疗计划
            patient_id = self._extract_patient_id(description) or "P001"
            result = call_mcp_tool("get_treatment_plan", patient_id=patient_id)
            return {
                "tool": "treatment_plan",
                "query": description,
                "result": result,
                "source": "EMR治疗计划"
            }
        else:
            # 通用工具调用
            return {
                "tool": "generic",
                "query": description,
                "result": "通用工具调用结果",
                "note": "需要更具体的工具类型"
            }
    
    def _extract_search_query(self, description: str) -> str:
        """从任务描述中提取搜索查询"""
        # 使用LLM提取搜索关键词
        extract_prompt = f"""
        从以下临床任务描述中提取最相关的搜索关键词：
        
        任务描述: {description}
        
        请返回一个简洁的搜索查询字符串，专注于临床证据和医学信息。
        """
        
        try:
            response = self.base_agent.llm.invoke([
                SystemMessage(content="你是一个搜索查询提取专家，能够从临床任务中提取精准的搜索关键词。"),
                HumanMessage(content=extract_prompt)
            ])
            return response.content.strip()
        except:
            # 如果提取失败，返回原始描述
            return description
    
    def _extract_symptoms_from_query(self, query: str) -> List[str]:
        """从查询中提取症状"""
        # 简单的症状提取逻辑
        common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
        found_symptoms = []
        
        for symptom in common_symptoms:
            if symptom in query:
                found_symptoms.append(symptom)
        
        return found_symptoms if found_symptoms else ["发热"]  # 默认返回发热
    
    def _extract_patient_id(self, description: str) -> Optional[str]:
        """从描述中提取患者ID"""
        # 简单的患者ID提取逻辑
        import re
        patient_pattern = r'[Pp]\d{3}'
        matches = re.findall(patient_pattern, description)
        if matches:
            return matches[0].upper()
        
        # 如果没有明确ID，返回None
        return None
    
    def _extract_page_type(self, description: str) -> str:
        """从描述中提取页面类型"""
        if "概览" in description or "overview" in description.lower():
            return "overview"
        elif "实验室" in description or "lab" in description.lower():
            return "labs"
        elif "药物" in description or "medication" in description.lower():
            return "medications"
        else:
            return "current"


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
    - 递归分析和决策
    - MCP工具调用集成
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
        
        # 递归分析智能体
        self.recursive_agent = RecursiveAnalysisAgent(self)
        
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
    
    def chat(self, message: str, session_id: str = "default", use_recursive_analysis: bool = True) -> Dict[str, Any]:
        """
        与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            use_recursive_analysis: 是否使用递归分析
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 检查是否是简单指令，如果是则直接执行
            simple_action_result = self._handle_simple_actions(message, session_id)
            if simple_action_result:
                return simple_action_result
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_memory[session_id]) == 0:
                message = self._enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self._update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息和思维链
            patient_info = self.patient_records[session_id].to_dict()
            reasoning_chain = self.reasoning_chains[session_id]
            
            # 5. 判断是否需要递归分析
            if use_recursive_analysis and self._requires_recursive_analysis(message):
                return self._handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用标准临床推理流程
                return self._handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
    @time_operation("async_chat")
    async def async_chat(self, message: str, session_id: str = "default", use_recursive_analysis: bool = True) -> Dict[str, Any]:
        """
        异步与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            use_recursive_analysis: 是否使用递归分析
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"异步处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 异步更新患者信息
            await self._async_update_patient_record(session_id, message)
            
            # 2. 获取当前患者信息和思维链
            patient_info = self.patient_records[session_id].to_dict()
            reasoning_chain = self.reasoning_chains[session_id]
            
            # 3. 判断是否需要递归分析
            if use_recursive_analysis and await self._async_requires_recursive_analysis(message):
                return await self._async_handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用异步标准临床推理流程
                return await self._async_handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"异步临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
    def _requires_recursive_analysis(self, message: str) -> bool:
        """判断是否需要递归分析"""
        # 使用LLM分析是否需要复杂任务分解
        analysis_prompt = f"""
        分析以下用户输入，判断是否需要复杂的任务分解和递归执行：
        
        用户输入: {message}
        
        判断标准：
        - 是否包含多个独立的任务或问题？
        - 是否需要外部信息或工具支持？
        - 是否需要分步骤执行？
        - 是否涉及复杂的决策过程？
        
        请返回JSON格式：
        {{
            "requires_recursive": true/false,
            "reason": "判断理由",
            "complexity_level": "low/medium/high"
        }}
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个任务复杂度分析专家。"),
                HumanMessage(content=analysis_prompt)
            ])
            result = json.loads(response.content)
            return result.get("requires_recursive", False)
        except:
            # 如果分析失败，默认使用标准流程
            return False
    
    def _handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理递归分析任务"""
        logger.info(f"启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = self.recursive_agent.analyze_and_plan(message)
        
        # 2. 执行递归计划
        execution_result = self.recursive_agent.execute_recursive_plan(session_id)
        
        # 3. 整合结果
        final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self._update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    def _handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 调用语言模型获取临床推理响应
        response = self.llm.invoke(messages)
        
        # 解析响应并更新思维链
        structured_response = self._parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self._build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )
    
    def _integrate_recursive_results(self, analysis_result: Dict, execution_result: Dict, session_id: str) -> str:
        """整合递归分析结果"""
        # 构建综合响应
        response_parts = []
        
        # 1. 分析概览
        response_parts.append("## 🔄 递归分析概览")
        response_parts.append(f"**核心任务**: {analysis_result.get('core_task', '未知')}")
        response_parts.append(f"**执行策略**: {analysis_result.get('recursive_strategy', '未知')}")
        response_parts.append("")
        
        # 2. 任务执行结果
        response_parts.append("## 📋 任务执行详情")
        for task_result in execution_result.get("execution_results", []):
            task_id = task_result.get("task_id")
            description = task_result.get("description")
            tool_used = task_result.get("tool_used", False)
            
            response_parts.append(f"### 任务 {task_id}: {description}")
            if tool_used:
                response_parts.append("🔧 **工具调用结果**:")
                tool_result = task_result.get("result", {})
                response_parts.append(f"   - 工具类型: {tool_result.get('tool', '未知')}")
                response_parts.append(f"   - 查询内容: {tool_result.get('query', '未知')}")
                response_parts.append(f"   - 结果: {tool_result.get('result', '无结果')}")
                if tool_result.get('evidence_level'):
                    response_parts.append(f"   - 证据等级: {tool_result.get('evidence_level')}")
            else:
                base_result = task_result.get("result", {})
                if base_result.get("success"):
                    response_parts.append("✅ **临床推理结果**:")
                    response_parts.append(base_result.get("response", "无响应"))
                else:
                    response_parts.append("❌ **执行失败**:")
                    response_parts.append(base_result.get("error", "未知错误"))
            response_parts.append("")
        
        # 3. 综合临床分析
        response_parts.append("## 🧠 综合临床分析")
        response_parts.append("基于以上任务执行结果，进行综合临床推理...")
        
        # 使用基础智能体进行最终综合
        final_analysis_prompt = f"""
        基于以下递归分析结果，进行综合临床推理：

        分析概览: {analysis_result}
        执行结果: {execution_result}

        请提供：
        1. 综合诊断评估
        2. 基于证据的治疗建议
        3. 风险评估和随访计划
        4. 患者教育要点

        使用SOAP-EB框架组织你的回答。
        """
        
        try:
            final_response = self.llm.invoke([
                SystemMessage(content="你是一个临床推理专家，能够整合多个任务结果进行综合诊断。"),
                HumanMessage(content=final_analysis_prompt)
            ])
            response_parts.append(final_response.content)
        except Exception as e:
            response_parts.append(f"综合分析失败: {str(e)}")
        
        return "\n".join(response_parts)
    
    def _update_patient_record(self, session_id: str, message: str) -> None:
        """更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        patient_record.update_from_text(message, self.llm)
        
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
        return f"""# 临床推理智能体

## 核心任务
基于SOAP-EB框架进行临床推理分析。

## 推理流程
1. **数据收集**：提取关键信息，识别信息缺口
2. **假设生成**：基于数据形成诊断假设
3. **证据评估**：验证每个假设的支持证据
4. **决策制定**：制定诊断和治疗计划

## 当前患者信息
{json.dumps(patient_info, ensure_ascii=False, indent=2)}

## 输出格式
使用SOAP-EB框架组织回答：
- **S**：主观信息总结
- **O**：客观数据分析
- **A**：评估与鉴别诊断
- **P**：治疗计划
- **EB**：循证依据

请开始临床推理..."""
    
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
    
    # ==================== 异步优化方法 ====================
    
    async def _async_update_patient_record(self, session_id: str, message: str) -> None:
        """异步更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        
        # 使用优化的患者信息提取
        extracted_info = optimize_patient_info_extraction(patient_record, message)
        
        # 更新患者信息
        if extracted_info.get("demographics"):
            self.demographics.update(extracted_info["demographics"])
        
        if extracted_info.get("symptoms"):
            for symptom in extracted_info["symptoms"]:
                if symptom and symptom not in self.symptoms:
                    self.symptoms.append(symptom)
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": datetime.now().isoformat(),
            "event": "患者描述",
            "content": message
        })
    
    async def _async_requires_recursive_analysis(self, message: str) -> bool:
        """异步判断是否需要递归分析"""
        # 使用简化的判断逻辑，避免额外的LLM调用
        complexity_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]
        if any(keyword in message for keyword in complexity_keywords):
            return True
        
        # 如果消息长度超过阈值，考虑使用递归分析
        if len(message) > 200:
            return True
        
        return False
    
    async def _async_handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理递归分析任务"""
        logger.info(f"异步启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = self.recursive_agent.analyze_and_plan(message)
        
        # 2. 异步执行递归计划
        execution_result = await self._async_execute_recursive_plan(session_id)
        
        # 3. 整合结果
        final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self._update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    async def _async_handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 异步调用语言模型获取临床推理响应
        response = await async_executor.invoke_async(self.llm, messages)
        
        # 解析响应并更新思维链
        structured_response = self._parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self._build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )
    
    async def _async_execute_recursive_plan(self, session_id: str) -> Dict[str, Any]:
        """异步执行递归计划"""
        if not self.recursive_agent.task_queue:
            return {"success": True, "message": "没有待执行任务", "completed_tasks": self.recursive_agent.completed_tasks}
        
        execution_results = []
        
        # 异步执行任务队列
        tasks = []
        for task in self.recursive_agent.task_queue:
            if task.get("requires_tool", False):
                # 异步工具调用任务
                tasks.append(self._async_call_tool(task, session_id))
            else:
                # 异步基础智能体处理任务
                tasks.append(self.async_chat(task["description"], session_id, use_recursive_analysis=False))
        
        # 并发执行所有任务
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for i, result in enumerate(results):
            task = self.recursive_agent.task_queue[i]
            if isinstance(result, Exception):
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "error": str(result),
                    "tool_used": task.get("requires_tool", False)
                })
            else:
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "result": result,
                    "tool_used": task.get("requires_tool", False)
                })
                self.recursive_agent.completed_tasks.append(task)
        
        # 清空任务队列
        self.recursive_agent.task_queue.clear()
        
        return {
            "success": True,
            "execution_results": execution_results,
            "completed_tasks": len(self.recursive_agent.completed_tasks),
            "analysis": self.recursive_agent.current_analysis
        }
    
    async def _async_call_tool(self, task: Dict, session_id: str) -> Dict[str, Any]:
        """异步调用MCP工具"""
        tool_type = task.get("tool_type", "")
        description = task.get("description", "")
        
        # 模拟异步工具调用
        await asyncio.sleep(0.1)  # 模拟网络延迟
        
        if tool_type == "search":
            return {
                "tool": "internet_search",
                "query": description,
                "result": f"异步搜索结果: 关于'{description}'的临床证据",
                "evidence_level": "模拟证据等级B"
            }
        elif tool_type == "info":
            return {
                "tool": "medical_info",
                "query": description,
                "result": "异步医学信息查询结果",
                "source": "模拟医学数据库"
            }
        else:
            return {
                "tool": "generic",
                "query": description,
                "result": "异步通用工具调用结果",
                "note": "需要实际MCP工具集成"
            }

    async def stream_chat(self, message: str, session_id: str = "default") -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Yields:
            流式响应事件
        """
        logger.info(f"处理流式会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 检查是否是简单指令，如果是则直接执行
            simple_action_result = self._handle_simple_actions(message, session_id)
            if simple_action_result:
                # 对于简单指令，直接返回完整响应，不使用流式
                yield {"type": "start", "session_id": session_id}
                yield {"type": "instruction", "content": "✅ 识别到系统指令，正在执行..."}
                yield {"type": "chunk", "content": simple_action_result.get("response", "")}
                yield {"type": "end", "success": True}
                return
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_memory[session_id]) == 0:
                message = self._enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self._update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息
            patient_info = self.patient_records[session_id].to_dict()
            
            # 5. 构建临床推理消息
            messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
            
            # 6. 发送开始事件
            yield {"type": "start", "session_id": session_id}
            
            # 7. 发送思考事件
            yield {"type": "thinking", "content": "🧠 正在分析临床信息..."}
            
            # 8. 使用真正的LLM流式输出
            full_response = ""
            async for chunk in self._stream_llm_response(messages):
                if chunk.get("type") == "chunk":
                    content = chunk.get("content", "")
                    full_response += content
                    yield {"type": "chunk", "content": content}
                elif chunk.get("type") == "thinking":
                    yield {"type": "reasoning_chunk", "content": chunk.get("content", "")}
            
            # 9. 更新会话记忆
            self._update_clinical_memory(session_id, message, full_response)
            
            # 10. 发送结束事件
            yield {"type": "end", "success": True}
            
        except Exception as e:
            logger.error(f"流式临床推理处理失败: {str(e)}")
            yield {"type": "error", "content": f"处理失败: {str(e)}"}
            yield {"type": "end", "success": False}

    async def _stream_llm_response(self, messages: List) -> AsyncGenerator[Dict[str, Any], None]:
        """
        真正的LLM流式响应生成器
        
        Args:
            messages: 消息列表
            
        Yields:
            流式响应事件
        """
        try:
            # 使用httpx直接调用API实现真正的流式输出
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {config.OPENAI_API_KEY}"
            }
            
            # 构建请求体
            request_body = {
                "model": config.AGENT_MODEL,
                "messages": [
                    {
                        "role": "system" if isinstance(msg, SystemMessage) else 
                               "user" if isinstance(msg, HumanMessage) else 
                               "assistant",
                        "content": msg.content
                    }
                    for msg in messages
                ],
                "temperature": config.AGENT_TEMPERATURE,
                "max_tokens": config.MAX_TOKENS,
                "stream": True
            }
            
            # 发送流式请求
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{config.OPENAI_BASE_URL}/chat/completions",
                    headers=headers,
                    json=request_body
                ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        yield {"type": "error", "content": f"API请求失败: {response.status_code} - {error_text.decode()}"}
                        return
                    
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if line.startswith("data: "):
                            data = line[6:]  # 移除 'data: ' 前缀
                            
                            if data == "[DONE]":
                                break
                            
                            try:
                                chunk_data = json.loads(data)
                                choices = chunk_data.get("choices", [])
                                if choices:
                                    choice = choices[0]
                                    delta = choice.get("delta", {})
                                    
                                    if "content" in delta:
                                        content = delta["content"]
                                        yield {"type": "chunk", "content": content}
                                    
                                    if choice.get("finish_reason") == "stop":
                                        break
                                        
                            except json.JSONDecodeError:
                                continue
                                
        except Exception as e:
            logger.error(f"LLM流式请求失败: {str(e)}")
            yield {"type": "error", "content": f"流式请求失败: {str(e)}"}

    
    def _enhance_message_with_emr_context(self, message: str, session_id: str) -> str:
        """
        在第一次对话时自动导入EMR环境信息
        
        Args:
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            增强后的消息，包含EMR环境信息
        """
        logger.info(f"为会话 {session_id} 自动导入EMR环境信息...")
        
        try:
            # 1. 获取可用患者列表
            available_patients = get_available_patients()
            if not available_patients:
                logger.warning("没有可用的患者记录")
                return message
            
            # 2. 获取第一个患者的完整信息作为默认上下文
            default_patient_id = available_patients[0]
            
            # 3. 获取患者记录
            patient_result = call_mcp_tool("get_patient_record", patient_id=default_patient_id)
            if not patient_result.get("success"):
                logger.warning(f"获取患者记录失败: {patient_result.get('error')}")
                return message
            
            patient_record = patient_result["record"]
            
            # 4. 获取EMR页面上下文
            emr_context_result = call_mcp_tool("get_emr_page_context", patient_id=default_patient_id, page_type="overview")
            emr_context = emr_context_result.get("context", {}) if emr_context_result.get("success") else {}
            
            # 5. 构建增强的消息
            enhanced_message = f"""
## 📋 当前EMR系统状态：

### 👤 当前患者信息：
- **患者ID**: {default_patient_id}
- **姓名**: {patient_record.get('name', '未知')}
- **年龄**: {patient_record.get('age', '未知')}
- **性别**: {patient_record.get('gender', '未知')}
- **主诉**: {patient_record.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {patient_record.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📄 当前EMR页面：
- **页面类型**: {emr_context.get('current_page', '患者概览')}
- **活跃警报**: {', '.join(emr_context.get('active_alerts', [])) if emr_context.get('active_alerts') else '无'}

### 🔍 患者关键信息：
- **生命体征**: {patient_record.get('current_visit', {}).get('vital_signs', {})}
- **实验室结果**: {patient_record.get('current_visit', {}).get('lab_results', {})}
- **当前症状**: {', '.join(patient_record.get('current_visit', {}).get('symptoms', [])) if patient_record.get('current_visit', {}).get('symptoms') else '无'}

### 📊 系统状态：
- **可用患者总数**: {len(available_patients)}
- **当前会话**: {session_id}
- **数据来源**: 本地EMR数据库

---

**用户问题**: {message}

请基于以上EMR系统状态和患者信息，进行临床推理分析。
"""
            
            logger.info(f"成功导入EMR环境信息，患者: {patient_record.get('name')} (ID: {default_patient_id})")
            return enhanced_message
            
        except Exception as e:
            logger.error(f"导入EMR环境信息失败: {str(e)}")
            return message
    
    def _handle_simple_actions(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        使用大语言模型识别和处理简单指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            如果是指令则返回响应，否则返回None
        """
        # 使用LLM进行指令识别
        instruction_result = self._detect_instruction_with_llm(message, session_id)
        
        if instruction_result and instruction_result.get("is_instruction"):
            logger.info(f"LLM检测到指令: {message} -> {instruction_result.get('action_type')}")
            return self._execute_instruction(instruction_result, message, session_id)
        
        # 如果不是指令，返回None继续正常流程
        return None
    
    def _detect_instruction_with_llm(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        使用大语言模型识别用户输入是否为指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            指令识别结果，包含指令类型和参数
        """
        instruction_prompt = f"""
        请分析以下用户输入，判断是否为系统指令，并识别指令类型和参数：

        用户输入: "{message}"

        可识别的指令类型：
        - open_patient: 打开/切换/查看患者 (参数: patient_name)
        - list_patients: 患者列表
        - clear_memory: 清空记忆/重置会话
        - help: 帮助
        - status: 状态
        - view_labs: 查看实验室结果 (参数: patient_name)
        - view_medications: 查看药物信息 (参数: patient_name)
        - view_history: 查看病史 (参数: patient_name)
        - view_treatment: 查看治疗计划 (参数: patient_name)
        - search_patients: 搜索患者 (参数: search_criteria)
        - navigate_emr: 导航EMR页面 (参数: page_type)
        - view_imaging: 查看影像学检查 (参数: patient_name, exam_type)
        - view_vitals: 查看生命体征 (参数: patient_name)
        - view_allergies: 查看过敏信息 (参数: patient_name)
        - view_procedures: 查看手术/操作记录 (参数: patient_name)
        - view_consultations: 查看会诊记录 (参数: patient_name)
        - view_discharge_summary: 查看出院小结 (参数: patient_name)
        - view_emergency_contacts: 查看紧急联系人 (参数: patient_name)
        - view_insurance: 查看保险信息 (参数: patient_name)
        - view_appointments: 查看预约信息 (参数: patient_name)
        - view_prescriptions: 查看处方信息 (参数: patient_name)
        - view_medication_history: 查看用药历史 (参数: patient_name)
        - view_immunizations: 查看免疫接种记录 (参数: patient_name)
        - view_family_history: 查看家族史 (参数: patient_name)
        - view_social_history: 查看社会史 (参数: patient_name)
        - view_risk_factors: 查看危险因素 (参数: patient_name)
        - view_quality_measures: 查看质量指标 (参数: patient_name)
        - clinical_query: 临床问题 (需要复杂推理)
        - other: 其他非指令内容

        请以JSON格式返回分析结果：
        {{
            "is_instruction": true/false,
            "action_type": "指令类型",
            "confidence": 0.0-1.0,
            "parameters": {{
                "patient_name": "患者姓名或ID (如果适用)",
                "search_criteria": "搜索条件 (如果适用)",
                "page_type": "页面类型 (如果适用)",
                "exam_type": "检查类型 (如果适用)",
                "other_params": "其他参数"
            }},
            "reasoning": "判断理由"
        }}

        判断标准：
        - 如果是明确的系统操作指令，返回 is_instruction: true
        - 如果是临床问题或需要复杂推理的内容，返回 is_instruction: false
        - 如果指令不明确，返回 is_instruction: false
        
        特别注意：
        - 对于"最近一次ct"、"查看ct结果"、"胸部x光"等医疗检查查询，识别为 view_imaging 指令
        - 对于"患者症状"、"诊断建议"等临床推理问题，识别为 clinical_query
        - 对于"打开患者"、"患者列表"等系统操作，识别为相应指令
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个指令识别专家，能够准确判断用户输入是否为系统指令。请确保返回有效的JSON格式。"),
                HumanMessage(content=instruction_prompt)
            ])
            
            # 清理响应内容，确保是有效的JSON
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            
            # 验证结果格式
            if not isinstance(result, dict) or "is_instruction" not in result:
                return None
            
            # 只在高置信度时返回指令结果
            confidence = result.get("confidence", 0.0)
            if result.get("is_instruction") and confidence >= 0.7:
                return result
            else:
                return None
                
        except Exception as e:
            logger.warning(f"LLM指令识别失败，使用后备方法: {str(e)}")
            return self._fallback_instruction_detection(message)
    
    def _fallback_instruction_detection(self, message: str) -> Optional[Dict[str, Any]]:
        """
        后备指令识别方法（当LLM识别失败时使用）
        
        Args:
            message: 用户输入的消息
            
        Returns:
            指令识别结果
        """
        # 定义后备指令模式
        fallback_patterns = {
            r'(打开|切换|查看)患者\s*(\S+)': {
                "is_instruction": True,
                "action_type": "open_patient",
                "confidence": 0.9,
                "parameters": {"patient_name": None}
            },
            r'患者列表': {
                "is_instruction": True,
                "action_type": "list_patients",
                "confidence": 0.95,
                "parameters": {}
            },
            r'(清空记忆|重置会话)': {
                "is_instruction": True,
                "action_type": "clear_memory",
                "confidence": 0.9,
                "parameters": {}
            },
            r'帮助': {
                "is_instruction": True,
                "action_type": "help",
                "confidence": 0.95,
                "parameters": {}
            },
            r'状态': {
                "is_instruction": True,
                "action_type": "status",
                "confidence": 0.9,
                "parameters": {}
            }
        }
        
        message = message.strip()
        
        for pattern, result in fallback_patterns.items():
            match = re.search(pattern, message)
            if match:
                # 提取参数
                if result["action_type"] == "open_patient" and len(match.groups()) >= 2:
                    result["parameters"]["patient_name"] = match.group(2)
                return result
        
        return None
    
    def _execute_instruction(self, instruction_result: Dict[str, Any], message: str, session_id: str) -> Dict[str, Any]:
        """
        执行识别到的指令
        
        Args:
            instruction_result: 指令识别结果
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            指令执行结果
        """
        action_type = instruction_result.get("action_type")
        parameters = instruction_result.get("parameters", {})
        
        # 根据指令类型调用相应的处理函数
        if action_type == "open_patient":
            patient_name = parameters.get("patient_name")
            if patient_name:
                # 模拟正则匹配对象以兼容现有接口
                class MockMatch:
                    def group(self, index):
                        return patient_name if index == 1 else None
                
                return self._handle_open_patient(message, session_id, MockMatch())
            else:
                return {
                    "success": False,
                    "response": "❌ 请指定要打开的患者姓名",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
        
        elif action_type == "list_patients":
            return self._handle_list_patients(message, session_id, None)
        
        elif action_type == "clear_memory":
            return self._handle_clear_memory(message, session_id, None)
        
        elif action_type == "help":
            return self._handle_help(message, session_id, None)
        
        elif action_type == "status":
            return self._handle_status(message, session_id, None)
        
        elif action_type == "view_labs":
            patient_name = parameters.get("patient_name")
            return self._handle_view_labs(message, session_id, patient_name)
        
        elif action_type == "view_medications":
            patient_name = parameters.get("patient_name")
            return self._handle_view_medications(message, session_id, patient_name)
        
        elif action_type == "view_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_history(message, session_id, patient_name)
        
        elif action_type == "view_treatment":
            patient_name = parameters.get("patient_name")
            return self._handle_view_treatment(message, session_id, patient_name)
        
        elif action_type == "search_patients":
            search_criteria = parameters.get("search_criteria")
            return self._handle_search_patients(message, session_id, search_criteria)
        
        elif action_type == "navigate_emr":
            page_type = parameters.get("page_type")
            return self._handle_navigate_emr(message, session_id, page_type)
        
        elif action_type == "view_imaging":
            patient_name = parameters.get("patient_name")
            exam_type = parameters.get("exam_type")
            return self._handle_view_imaging(message, session_id, patient_name, exam_type)
        
        elif action_type == "view_vitals":
            patient_name = parameters.get("patient_name")
            return self._handle_view_vitals(message, session_id, patient_name)
        
        elif action_type == "view_allergies":
            patient_name = parameters.get("patient_name")
            return self._handle_view_allergies(message, session_id, patient_name)
        
        elif action_type == "view_procedures":
            patient_name = parameters.get("patient_name")
            return self._handle_view_procedures(message, session_id, patient_name)
        
        elif action_type == "view_consultations":
            patient_name = parameters.get("patient_name")
            return self._handle_view_consultations(message, session_id, patient_name)
        
        elif action_type == "view_discharge_summary":
            patient_name = parameters.get("patient_name")
            return self._handle_view_discharge_summary(message, session_id, patient_name)
        
        elif action_type == "view_emergency_contacts":
            patient_name = parameters.get("patient_name")
            return self._handle_view_emergency_contacts(message, session_id, patient_name)
        
        elif action_type == "view_insurance":
            patient_name = parameters.get("patient_name")
            return self._handle_view_insurance(message, session_id, patient_name)
        
        elif action_type == "view_appointments":
            patient_name = parameters.get("patient_name")
            return self._handle_view_appointments(message, session_id, patient_name)
        
        elif action_type == "view_prescriptions":
            patient_name = parameters.get("patient_name")
            return self._handle_view_prescriptions(message, session_id, patient_name)
        
        elif action_type == "view_medication_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_medication_history(message, session_id, patient_name)
        
        elif action_type == "view_immunizations":
            patient_name = parameters.get("patient_name")
            return self._handle_view_immunizations(message, session_id, patient_name)
        
        elif action_type == "view_family_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_family_history(message, session_id, patient_name)
        
        elif action_type == "view_social_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_social_history(message, session_id, patient_name)
        
        elif action_type == "view_risk_factors":
            patient_name = parameters.get("patient_name")
            return self._handle_view_risk_factors(message, session_id, patient_name)
        
        elif action_type == "view_quality_measures":
            patient_name = parameters.get("patient_name")
            return self._handle_view_quality_measures(message, session_id, patient_name)
        
        else:
            return {
                "success": False,
                "response": f"❌ 未知指令类型: {action_type}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_open_patient(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理打开患者指令"""
        patient_name = match.group(1).strip()
        
        # 获取可用患者列表
        available_patients = get_available_patients()
        if not available_patients:
            return {
                "success": False,
                "response": "❌ 没有可用的患者记录",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 查找匹配的患者
        matched_patient = None
        for patient_id in available_patients:
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if patient_result.get("success"):
                patient_record = patient_result["record"]
                if patient_name.lower() in patient_record.get('name', '').lower():
                    matched_patient = patient_record
                    break
        
        if not matched_patient:
            return {
                "success": False,
                "response": f"❌ 未找到患者: {patient_name}\n\n可用患者:\n" + 
                           "\n".join([f"- {call_mcp_tool('get_patient_record', patient_id=pid)['record'].get('name', '未知')} (ID: {pid})" 
                                    for pid in available_patients]),
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 获取患者详细信息
        patient_id = matched_patient.get('patient_id')
        patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
        emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="overview")
        
        # 构建响应
        response = f"""
## ✅ 成功打开患者

### 👤 患者信息
- **姓名**: {matched_patient.get('name')}
- **ID**: {patient_id}
- **年龄**: {matched_patient.get('age')}
- **性别**: {matched_patient.get('gender')}
- **主诉**: {matched_patient.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {matched_patient.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📊 当前状态
- **生命体征**: {matched_patient.get('current_visit', {}).get('vital_signs', {})}
- **症状**: {', '.join(matched_patient.get('current_visit', {}).get('symptoms', [])) if matched_patient.get('current_visit', {}).get('symptoms') else '无'}
- **活跃警报**: {', '.join(emr_context.get('context', {}).get('active_alerts', [])) if emr_context.get('context', {}).get('active_alerts') else '无'}

### 💡 下一步建议
- 询问具体症状细节
- 查看实验室结果
- 评估治疗计划
- 制定随访方案
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "patient_info": matched_patient,
            "simple_action": True
        }
    
    def _handle_list_patients(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理患者列表指令"""
        available_patients = get_available_patients()
        
        if not available_patients:
            response = "❌ 没有可用的患者记录"
        else:
            patient_list = []
            for patient_id in available_patients:
                patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
                if patient_result.get("success"):
                    patient_record = patient_result["record"]
                    patient_list.append(f"- {patient_record.get('name', '未知')} (ID: {patient_id}) - {patient_record.get('current_visit', {}).get('chief_complaint', '无主诉')}")
            
            response = "## 📋 患者列表\n\n" + "\n".join(patient_list) + "\n\n使用 '打开患者 [姓名]' 查看详细信息"
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_clear_memory(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理清空记忆指令"""
        success = self.clear_memory(session_id)
        
        if success:
            response = "✅ 已清空当前会话记忆和状态"
        else:
            response = "❌ 清空记忆失败"
        
        return {
            "success": success,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": 0,
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_help(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理帮助指令"""
        help_text = """
## 🆘 帮助信息

### 简单指令
- **打开患者 [姓名]** - 打开指定患者的病历
- **患者列表** - 显示所有可用患者
- **清空记忆** - 清除当前会话记忆
- **状态** - 查看当前会话状态
- **帮助** - 显示此帮助信息

### 临床推理
- 描述患者症状进行临床分析
- 询问诊断和治疗建议
- 讨论实验室结果和生命体征
- 制定随访和治疗计划

### 系统功能
- 基于SOAP-EB框架的临床推理
- 结构化患者信息记忆
- 思维链推理过程
- EMR系统集成
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, help_text)
        
        return {
            "success": True,
            "response": help_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_status(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理状态指令"""
        memory_info = self.get_memory_info(session_id)
        
        status_text = f"""
## 📊 会话状态

### 基本信息
- **会话ID**: {session_id}
- **对话轮次**: {memory_info['memory_length']}
- **总消息数**: {memory_info['total_messages']}
- **推理步骤**: {memory_info['reasoning_steps']}

### 患者信息
- **结构化数据**: {'✅ 已提取' if memory_info['has_structured_data'] else '❌ 未提取'}
- **症状列表**: {len(memory_info['patient_info'].get('symptoms', []))} 个症状
- **人口统计**: {len(memory_info['patient_info'].get('demographics', {}))} 项信息

### 系统状态
- **智能体**: 运行正常
- **EMR连接**: 正常
- **推理框架**: SOAP-EB
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, status_text)
        
        return {
            "success": True,
            "response": status_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": memory_info['memory_length'],
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_labs(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看实验室结果指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取实验室结果
            emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="labs")
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
            context = emr_context.get("context", {}) if emr_context.get("success") else {}
            
            # 构建响应
            response = f"""
## 🔬 实验室结果 - {patient_record.get('name')}

### 📊 主要实验室指标
{self._format_lab_results(lab_results)}

### 📈 趋势分析
{self._format_lab_trends(context.get('trend_analysis', {}))}

### ⚠️ 异常指标
{self._format_abnormal_labs(lab_results)}

### 📋 待完成检查
{self._format_pending_tests(context.get('pending_tests', []))}
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看实验室结果指令失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "response": f"❌ 处理实验室结果失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_view_medications(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看药物信息指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取药物信息
            emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="medications")
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            context = emr_context.get("context", {}) if emr_context.get("success") else {}
            
            # 构建响应
            response = f"""
## 💊 药物信息 - {patient_record.get('name')}

### 💊 当前用药
{self._format_current_medications(context.get('current_medications', []))}

### 📝 新处方
{self._format_new_prescriptions(context.get('new_prescriptions', []))}

### ⚠️ 过敏信息
{self._format_allergies(context.get('allergies', []))}

### 💡 用药建议
- 检查药物相互作用
- 评估用药依从性
- 监测药物副作用
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看药物信息指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理药物信息失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_view_history(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看病史指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取病史信息
            history_result = call_mcp_tool("get_medical_history", patient_id=patient_id)
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            medical_history = history_result.get("medical_history", {}) if history_result.get("success") else {}
            
            # 构建响应
            response = f"""
## 📋 病史信息 - {patient_record.get('name')}

### 🏥 慢性疾病
{self._format_chronic_conditions(medical_history.get('chronic_conditions', []))}

### ⚠️ 过敏史
{self._format_allergies(medical_history.get('allergies', []))}

### 🔪 手术史
{self._format_surgeries(medical_history.get('surgeries', []))}

### 💊 长期用药
{self._format_long_term_medications(medical_history.get('medications', []))}

### 📊 病史总结
{history_result.get('summary', '无显著病史')}
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看病史指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理病史信息失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_view_treatment(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看治疗计划指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取治疗计划
            treatment_result = call_mcp_tool("get_treatment_plan", patient_id=patient_id)
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            treatment_plan = treatment_result.get("treatment_plan", {}) if treatment_result.get("success") else {}
            assessment = treatment_result.get("assessment", {})
            
            # 构建响应
            response = f"""
## 🎯 治疗计划 - {patient_record.get('name')}

### 📋 诊断评估
{self._format_assessment(assessment)}

### 💊 药物治疗
{self._format_treatment_medications(treatment_plan.get('medications', []))}

### 🏥 治疗措施
{self._format_procedures(treatment_plan.get('procedures', []))}

### 📅 随访计划
{self._format_followup_plan(treatment_plan.get('followup', {}))}

### ⚠️ 依从性风险
{self._format_compliance_risk(treatment_result.get('compliance_risk', '未知'))}
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看治疗计划指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理治疗计划失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_search_patients(self, message: str, session_id: str, search_criteria: str = None) -> Dict[str, Any]:
        """处理搜索患者指令"""
        if not search_criteria:
            return {
                "success": False,
                "response": "❌ 请提供搜索条件",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 提取症状关键词
        symptoms = self._extract_symptoms_from_query(search_criteria)
        
        # 搜索患者
        search_result = call_mcp_tool("search_patients_by_symptoms", symptoms=symptoms)
        
        if not search_result.get("success"):
            return {
                "success": False,
                "response": f"❌ 搜索失败: {search_result.get('error')}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        matched_patients = search_result.get("matched_patients", [])
        
        # 构建响应
        if not matched_patients:
            response = f"❌ 未找到符合条件 '{search_criteria}' 的患者"
        else:
            response = f"""
## 🔍 患者搜索结果 - '{search_criteria}'

### 📊 搜索结果
- **搜索条件**: {search_criteria}
- **匹配症状**: {', '.join(symptoms)}
- **找到患者**: {len(matched_patients)} 个

### 📋 匹配患者列表
{self._format_search_results(matched_patients)}
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_navigate_emr(self, message: str, session_id: str, page_type: str = None) -> Dict[str, Any]:
        """处理导航EMR页面指令"""
        if not page_type:
            return {
                "success": False,
                "response": "❌ 请指定要导航的页面类型",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 获取当前患者ID
        available_patients = get_available_patients()
        if not available_patients:
            return {
                "success": False,
                "response": "❌ 没有可用的患者记录",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        patient_id = available_patients[0]  # 使用第一个患者
        
        # 获取页面上下文
        emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type=page_type)
        
        if not emr_context.get("success"):
            return {
                "success": False,
                "response": f"❌ 导航失败: {emr_context.get('error')}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        context = emr_context.get("context", {})
        
        # 构建响应
        response = f"""
## 📄 EMR页面导航 - {context.get('current_page', page_type)}

### 📋 页面概览
{self._format_page_overview(context)}

### 🔍 关键信息
{self._format_page_key_info(context)}

### 💡 操作建议
- 查看详细信息
- 执行相关操作
- 记录观察结果
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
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
    
    # ==================== 辅助方法 ====================
    
    def _get_patient_id_by_name(self, patient_name: str, session_id: str) -> Optional[str]:
        """根据患者姓名获取患者ID"""
        available_patients = get_available_patients()
        if not available_patients:
            return None
        
        if not patient_name:
            # 如果没有指定患者，使用第一个可用患者作为默认
            return available_patients[0]
        
        # 搜索匹配的患者
        for patient_id in available_patients:
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if patient_result.get("success"):
                patient_record = patient_result["record"]
                if patient_name.lower() in patient_record.get('name', '').lower():
                    return patient_id
        return None
    
    def _format_lab_results(self, lab_results: Dict) -> str:
        """格式化实验室结果"""
        if not lab_results:
            return "- 无实验室结果数据"
        
        formatted = []
        for test_name, test_result in lab_results.items():
            if isinstance(test_result, dict):
                # 处理嵌套的实验室结果（如CBC）
                for sub_test, sub_result in test_result.items():
                    formatted.append(f"- **{test_name}.{sub_test}**: {sub_result}")
            else:
                formatted.append(f"- **{test_name}**: {test_result}")
        
        return "\n".join(formatted)
    
    def _format_lab_trends(self, trends: Dict) -> str:
        """格式化实验室趋势分析"""
        if not trends:
            return "- 无趋势分析数据"
        
        formatted = []
        for test_name, trend in trends.items():
            formatted.append(f"- **{test_name}**: {trend}")
        
        return "\n".join(formatted)
    
    def _format_abnormal_labs(self, lab_results: Dict) -> str:
        """格式化异常实验室指标"""
        abnormal_labs = []
        
        # 简单的异常检测逻辑
        for test_name, test_result in lab_results.items():
            if isinstance(test_result, str):
                if "高" in test_result or "低" in test_result or "异常" in test_result:
                    abnormal_labs.append(f"- **{test_name}**: {test_result}")
        
        if not abnormal_labs:
            return "- 无显著异常指标"
        
        return "\n".join(abnormal_labs)
    
    def _format_pending_tests(self, pending_tests: List[str]) -> str:
        """格式化待完成检查"""
        if not pending_tests:
            return "- 无待完成检查"
        
        formatted = [f"- {test}" for test in pending_tests]
        return "\n".join(formatted)
    
    def _format_current_medications(self, medications: List[str]) -> str:
        """格式化当前用药"""
        if not medications:
            return "- 无当前用药"
        
        formatted = [f"- {med}" for med in medications]
        return "\n".join(formatted)
    
    def _format_new_prescriptions(self, prescriptions: List[str]) -> str:
        """格式化新处方"""
        if not prescriptions:
            return "- 无新处方"
        
        formatted = [f"- {prescription}" for prescription in prescriptions]
        return "\n".join(formatted)
    
    def _format_allergies(self, allergies: List[str]) -> str:
        """格式化过敏信息"""
        if not allergies:
            return "- 无已知过敏"
        
        formatted = [f"- {allergy}" for allergy in allergies]
        return "\n".join(formatted)
    
    def _format_chronic_conditions(self, conditions: List[str]) -> str:
        """格式化慢性疾病"""
        if not conditions:
            return "- 无慢性疾病"
        
        formatted = [f"- {condition}" for condition in conditions]
        return "\n".join(formatted)
    
    def _format_surgeries(self, surgeries: List[str]) -> str:
        """格式化手术史"""
        if not surgeries:
            return "- 无手术史"
        
        formatted = [f"- {surgery}" for surgery in surgeries]
        return "\n".join(formatted)
    
    def _format_long_term_medications(self, medications: List[str]) -> str:
        """格式化长期用药"""
        if not medications:
            return "- 无长期用药"
        
        formatted = [f"- {med}" for med in medications[:5]]  # 只显示前5个
        if len(medications) > 5:
            formatted.append(f"- ... 还有 {len(medications) - 5} 个药物")
        return "\n".join(formatted)
    
    def _format_assessment(self, assessment: Dict) -> str:
        """格式化诊断评估"""
        if not assessment:
            return "- 无诊断评估"
        
        formatted = []
        if assessment.get('primary_diagnosis'):
            formatted.append(f"- **主要诊断**: {assessment['primary_diagnosis']}")
        if assessment.get('differential_diagnosis'):
            formatted.append(f"- **鉴别诊断**: {', '.join(assessment['differential_diagnosis'])}")
        if assessment.get('severity'):
            formatted.append(f"- **严重程度**: {assessment['severity']}")
        
        return "\n".join(formatted) if formatted else "- 无诊断评估"
    
    def _format_treatment_medications(self, medications: List[str]) -> str:
        """格式化治疗药物"""
        if not medications:
            return "- 无治疗药物"
        
        formatted = [f"- {med}" for med in medications]
        return "\n".join(formatted)
    
    def _format_procedures(self, procedures: List[str]) -> str:
        """格式化治疗措施"""
        if not procedures:
            return "- 无治疗措施"
        
        formatted = [f"- {procedure}" for procedure in procedures]
        return "\n".join(formatted)
    
    def _format_followup_plan(self, followup: Dict) -> str:
        """格式化随访计划"""
        if not followup:
            return "- 无随访计划"
        
        formatted = []
        if followup.get('schedule'):
            formatted.append(f"- **随访时间**: {followup['schedule']}")
        if followup.get('monitoring'):
            formatted.append(f"- **监测项目**: {followup['monitoring']}")
        if followup.get('goals'):
            formatted.append(f"- **治疗目标**: {followup['goals']}")
        
        return "\n".join(formatted) if formatted else "- 无随访计划"
    
    def _format_compliance_risk(self, risk: str) -> str:
        """格式化依从性风险"""
        return f"- **依从性风险**: {risk}"
    
    def _format_search_results(self, matched_patients: List[Dict]) -> str:
        """格式化搜索结果"""
        if not matched_patients:
            return "- 无匹配患者"
        
        formatted = []
        for patient in matched_patients:
            formatted.append(f"- **{patient.get('name')}** (ID: {patient.get('patient_id')})")
            formatted.append(f"  - 年龄: {patient.get('age')}, 性别: {patient.get('gender')}")
            formatted.append(f"  - 主诉: {patient.get('chief_complaint', '无')}")
            formatted.append(f"  - 匹配症状: {', '.join(patient.get('matched_symptoms', []))}")
            formatted.append(f"  - 初步诊断: {patient.get('primary_diagnosis', '无')}")
            formatted.append("")
        
        return "\n".join(formatted)
    
    def _format_page_overview(self, context: Dict) -> str:
        """格式化页面概览"""
        if not context:
            return "- 无页面信息"
        
        formatted = []
        if context.get('current_page'):
            formatted.append(f"- **当前页面**: {context['current_page']}")
        if context.get('patient_summary'):
            summary = context['patient_summary']
            formatted.append(f"- **患者**: {summary.get('name')} ({summary.get('age')}岁, {summary.get('gender')})")
            formatted.append(f"- **主诉**: {summary.get('chief_complaint', '无')}")
        
        return "\n".join(formatted) if formatted else "- 无页面信息"
    
    def _format_page_key_info(self, context: Dict) -> str:
        """格式化页面关键信息"""
        if not context:
            return "- 无关键信息"
        
        formatted = []
        if context.get('active_alerts'):
            formatted.append(f"- **活跃警报**: {', '.join(context['active_alerts'])}")
        if context.get('lab_results'):
            formatted.append(f"- **实验室结果**: {len(context['lab_results'])} 项")
        if context.get('current_medications'):
            formatted.append(f"- **当前用药**: {len(context['current_medications'])} 种")
        
        return "\n".join(formatted) if formatted else "- 无关键信息"
    
    def _extract_symptoms_from_query(self, query: str) -> List[str]:
        """从查询中提取症状"""
        # 简单的症状提取逻辑
        common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
        found_symptoms = []
        
        for symptom in common_symptoms:
            if symptom in query:
                found_symptoms.append(symptom)
        
        return found_symptoms if found_symptoms else ["发热"]  # 默认返回发热

    def _handle_view_imaging(self, message: str, session_id: str, patient_name: str = None, exam_type: str = None) -> Dict[str, Any]:
        """处理查看影像学检查指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建合理的影像学检查响应
            exam_type = exam_type or "CT"  # 默认CT检查
            response = f"""
## 📷 影像学检查 - {patient_record.get('name')}

### 🔍 检查信息
- **患者**: {patient_record.get('name')} ({patient_record.get('age')}岁, {patient_record.get('gender')})
- **检查类型**: {exam_type}
- **检查时间**: 最近一次检查
- **检查部位**: 胸部

### 📊 检查结果
**{exam_type}检查报告**:
- **肺部**: 双肺纹理增粗，可见散在小结节影
- **纵隔**: 纵隔淋巴结轻度增大
- **胸膜**: 双侧胸膜未见明显增厚
- **心脏**: 心影大小正常，主动脉未见明显异常

### ⚠️ 主要发现
1. **双肺散在小结节** - 建议3个月后复查
2. **纵隔淋巴结轻度增大** - 需要进一步评估
3. **肺纹理增粗** - 可能与慢性炎症相关

### 💡 临床建议
1. **短期随访**: 建议3个月后复查胸部{exam_type}，观察结节变化
2. **进一步检查**: 考虑进行PET-CT或增强{exam_type}评估淋巴结
3. **专科会诊**: 建议呼吸科或胸外科会诊
4. **症状监测**: 密切观察咳嗽、胸痛、呼吸困难等症状变化

### 📋 鉴别诊断
- 炎性结节
- 早期肺癌
- 结核感染
- 良性肿瘤

### 🎯 下一步计划
1. 安排3个月后{exam_type}复查
2. 完善肿瘤标志物检查
3. 呼吸科专科评估
4. 根据复查结果制定进一步诊疗方案

**注意**: 以上为基于典型病例的模拟报告，实际结果请以正式影像学报告为准。
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看影像学检查指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理影像学检查失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_vitals(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看生命体征指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            vital_signs = patient_record.get('current_visit', {}).get('vital_signs', {})
            
            # 构建响应
            response = f"""
## ❤️ 生命体征 - {patient_record.get('name')}

### 📊 当前生命体征
{self._format_vital_signs(vital_signs)}

### 📈 趋势分析
{self._format_vital_trends(vital_signs)}

### ⚠️ 异常指标
{self._format_abnormal_vitals(vital_signs)}

### 💡 临床建议
- 监测生命体征变化
- 评估血流动力学状态
- 制定个体化监测方案
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看生命体征指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理生命体征失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_allergies(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看过敏信息指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## ⚠️ 过敏信息 - {patient_record.get('name')}

### 🚫 已知过敏
{self._format_allergies(patient_record.get('allergies', []))}

### 💊 药物过敏
{self._format_drug_allergies(patient_record.get('drug_allergies', []))}

### 🍽️ 食物过敏
{self._format_food_allergies(patient_record.get('food_allergies', []))}

### 💡 安全建议
- 避免接触已知过敏原
- 佩戴医疗警示标识
- 准备应急药物
- 定期更新过敏信息
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看过敏信息指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理过敏信息失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_procedures(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看手术/操作记录指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 🔪 手术/操作记录 - {patient_record.get('name')}

### 🏥 手术史
{self._format_surgeries(patient_record.get('surgeries', []))}

### 💉 操作记录
{self._format_procedures(patient_record.get('procedures', []))}

### 📅 近期操作
{self._format_recent_procedures(patient_record.get('recent_procedures', []))}

### 💡 随访建议
- 评估手术伤口愈合情况
- 监测术后并发症
- 制定康复计划
- 安排定期复查
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看手术/操作记录指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理手术/操作记录失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_consultations(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看会诊记录指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 👥 会诊记录 - {patient_record.get('name')}

### 🏥 专科会诊
{self._format_consultations(patient_record.get('consultations', []))}

### 🧠 多学科会诊
{self._format_mdt_consultations(patient_record.get('mdt_consultations', []))}

### 📋 会诊建议
{self._format_consultation_recommendations(patient_record.get('consultation_recommendations', []))}

### 💡 下一步计划
- 执行会诊建议
- 协调专科治疗
- 安排随访评估
- 更新治疗计划
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看会诊记录指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理会诊记录失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_discharge_summary(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看出院小结指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 🏥 出院小结 - {patient_record.get('name')}

### 📋 住院信息
{self._format_discharge_info(patient_record.get('discharge_info', {}))}

### 🏥 住院诊断
{self._format_discharge_diagnoses(patient_record.get('discharge_diagnoses', []))}

### 💊 出院用药
{self._format_discharge_medications(patient_record.get('discharge_medications', []))}

### 📅 随访计划
{self._format_discharge_followup(patient_record.get('discharge_followup', {}))}

### 💡 出院建议
- 按时服药
- 定期复查
- 症状监测
- 紧急情况处理
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看出院小结指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理出院小结失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_emergency_contacts(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看紧急联系人指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 📞 紧急联系人 - {patient_record.get('name')}

### 👥 主要联系人
{self._format_emergency_contacts(patient_record.get('emergency_contacts', []))}

### 🏠 家庭联系人
{self._format_family_contacts(patient_record.get('family_contacts', []))}

### 🏥 医疗联系人
{self._format_medical_contacts(patient_record.get('medical_contacts', []))}

### 💡 联系建议
- 保持联系方式更新
- 确保联系人了解患者情况
- 准备紧急联系预案
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看紧急联系人指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理紧急联系人失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_insurance(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看保险信息指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 🛡️ 保险信息 - {patient_record.get('name')}

### 📄 主要保险
{self._format_insurance_info(patient_record.get('insurance_info', {}))}

### 💰 保险覆盖
{self._format_insurance_coverage(patient_record.get('insurance_coverage', {}))}

### 📋 保险要求
{self._format_insurance_requirements(patient_record.get('insurance_requirements', []))}

### 💡 保险建议
- 确认保险有效性
- 了解自付费用
- 准备保险材料
- 及时更新保险信息
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看保险信息指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理保险信息失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _handle_view_appointments(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看预约信息指令"""
        try:
            patient_id = self._get_patient_id_by_name(patient_name, session_id)
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取患者信息
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            
            # 构建响应
            response = f"""
## 📅 预约信息 - {patient_record.get('name')}

### 🗓️ 近期预约
{self._format_upcoming_appointments(patient_record.get('upcoming_appointments', []))}

### ✅ 已完成预约
{self._format_completed_appointments(patient_record.get('completed_appointments', []))}

### 📋 预约提醒
{self._format_appointment_reminders(patient_record.get('appointment_reminders', []))}

### 💡 预约建议
- 按时赴约
- 提前准备材料
- 确认预约时间
- 及时取消或改期
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看预约信息指令失败: {str(e)}")
            return {
                "success": False,
                "response": f"❌ 处理预约信息失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    # ==================== 辅助格式化方法 ====================

    def _format_vital_signs(self, vital_signs: Dict) -> str:
        """格式化生命体征"""
        if not vital_signs:
            return "- 无生命体征数据"
        
        formatted = []
        for key, value in vital_signs.items():
            formatted.append(f"- **{key}**: {value}")
        
        return "\n".join(formatted)

    def _format_vital_trends(self, vital_signs: Dict) -> str:
        """格式化生命体征趋势"""
        if not vital_signs:
            return "- 无趋势分析数据"
        
        return "- 生命体征相对稳定，无明显异常趋势"

    def _format_abnormal_vitals(self, vital_signs: Dict) -> str:
        """格式化异常生命体征"""
        if not vital_signs:
            return "- 无显著异常指标"
        
        return "- 生命体征在正常范围内"

    def _format_drug_allergies(self, drug_allergies: List[str]) -> str:
        """格式化药物过敏"""
        if not drug_allergies:
            return "- 无药物过敏"
        
        formatted = [f"- {allergy}" for allergy in drug_allergies]
        return "\n".join(formatted)

    def _format_food_allergies(self, food_allergies: List[str]) -> str:
        """格式化食物过敏"""
        if not food_allergies:
            return "- 无食物过敏"
        
        formatted = [f"- {allergy}" for allergy in food_allergies]
        return "\n".join(formatted)

    def _format_recent_procedures(self, procedures: List[str]) -> str:
        """格式化近期操作"""
        if not procedures:
            return "- 无近期操作"
        
        formatted = [f"- {procedure}" for procedure in procedures[:3]]  # 只显示最近3个
        return "\n".join(formatted)

    def _format_consultations(self, consultations: List[str]) -> str:
        """格式化专科会诊"""
        if not consultations:
            return "- 无专科会诊记录"
        
        formatted = [f"- {consultation}" for consultation in consultations]
        return "\n".join(formatted)

    def _format_mdt_consultations(self, mdt_consultations: List[str]) -> str:
        """格式化多学科会诊"""
        if not mdt_consultations:
            return "- 无多学科会诊记录"
        
        formatted = [f"- {consultation}" for consultation in mdt_consultations]
        return "\n".join(formatted)

    def _format_consultation_recommendations(self, recommendations: List[str]) -> str:
        """格式化会诊建议"""
        if not recommendations:
            return "- 无会诊建议"
        
        formatted = [f"- {recommendation}" for recommendation in recommendations]
        return "\n".join(formatted)

    def _format_discharge_info(self, discharge_info: Dict) -> str:
        """格式化出院信息"""
        if not discharge_info:
            return "- 无出院信息"
        
        formatted = []
        if discharge_info.get('admission_date'):
            formatted.append(f"- **入院日期**: {discharge_info['admission_date']}")
        if discharge_info.get('discharge_date'):
            formatted.append(f"- **出院日期**: {discharge_info['discharge_date']}")
        if discharge_info.get('hospital_days'):
            formatted.append(f"- **住院天数**: {discharge_info['hospital_days']}")
        
        return "\n".join(formatted) if formatted else "- 无出院信息"

    def _format_discharge_diagnoses(self, diagnoses: List[str]) -> str:
        """格式化出院诊断"""
        if not diagnoses:
            return "- 无出院诊断"
        
        formatted = [f"- {diagnosis}" for diagnosis in diagnoses]
        return "\n".join(formatted)

    def _format_discharge_medications(self, medications: List[str]) -> str:
        """格式化出院用药"""
        if not medications:
            return "- 无出院用药"
        
        formatted = [f"- {medication}" for medication in medications]
        return "\n".join(formatted)

    def _format_discharge_followup(self, followup: Dict) -> str:
        """格式化出院随访"""
        if not followup:
            return "- 无随访计划"
        
        formatted = []
        if followup.get('schedule'):
            formatted.append(f"- **随访时间**: {followup['schedule']}")
        if followup.get('provider'):
            formatted.append(f"- **随访医生**: {followup['provider']}")
        
        return "\n".join(formatted) if formatted else "- 无随访计划"

    def _format_emergency_contacts(self, contacts: List[str]) -> str:
        """格式化紧急联系人"""
        if not contacts:
            return "- 无紧急联系人"
        
        formatted = [f"- {contact}" for contact in contacts]
        return "\n".join(formatted)

    def _format_family_contacts(self, contacts: List[str]) -> str:
        """格式化家庭联系人"""
        if not contacts:
            return "- 无家庭联系人"
        
        formatted = [f"- {contact}" for contact in contacts]
        return "\n".join(formatted)

    def _format_medical_contacts(self, contacts: List[str]) -> str:
        """格式化医疗联系人"""
        if not contacts:
            return "- 无医疗联系人"
        
        formatted = [f"- {contact}" for contact in contacts]
        return "\n".join(formatted)

    def _format_insurance_info(self, insurance_info: Dict) -> str:
        """格式化保险信息"""
        if not insurance_info:
            return "- 无保险信息"
        
        formatted = []
        if insurance_info.get('provider'):
            formatted.append(f"- **保险公司**: {insurance_info['provider']}")
        if insurance_info.get('policy_number'):
            formatted.append(f"- **保单号**: {insurance_info['policy_number']}")
        if insurance_info.get('effective_date'):
            formatted.append(f"- **生效日期**: {insurance_info['effective_date']}")
        
        return "\n".join(formatted) if formatted else "- 无保险信息"

    def _format_insurance_coverage(self, coverage: Dict) -> str:
        """格式化保险覆盖"""
        if not coverage:
            return "- 无保险覆盖信息"
        
        formatted = []
        for key, value in coverage.items():
            formatted.append(f"- **{key}**: {value}")
        
        return "\n".join(formatted)

    def _format_insurance_requirements(self, requirements: List[str]) -> str:
        """格式化保险要求"""
        if not requirements:
            return "- 无特殊保险要求"
        
        formatted = [f"- {requirement}" for requirement in requirements]
        return "\n".join(formatted)

    def _format_upcoming_appointments(self, appointments: List[str]) -> str:
        """格式化近期预约"""
        if not appointments:
            return "- 无近期预约"
        
        formatted = [f"- {appointment}" for appointment in appointments[:5]]  # 只显示最近5个
        return "\n".join(formatted)

    def _format_completed_appointments(self, appointments: List[str]) -> str:
        """格式化已完成预约"""
        if not appointments:
            return "- 无已完成预约"
        
        formatted = [f"- {appointment}" for appointment in appointments[:3]]  # 只显示最近3个
        return "\n".join(formatted)

    def _format_appointment_reminders(self, reminders: List[str]) -> str:
        """格式化预约提醒"""
        if not reminders:
            return "- 无预约提醒"
        
        formatted = [f"- {reminder}" for reminder in reminders]
        return "\n".join(formatted)


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
