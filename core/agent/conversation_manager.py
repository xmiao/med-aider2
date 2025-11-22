"""
对话管理器模块
负责管理会话状态、记忆和患者信息
"""

import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from langchain_core.messages import HumanMessage, SystemMessage

from config.settings import settings
from .patient_record import PatientRecord
from .reasoning_chain import ReasoningChain

logger = logging.getLogger(__name__)


class ConversationManager:
    """对话管理器类"""
    
    def __init__(self):
        """初始化对话管理器"""
        self.conversation_memory = {}  # 会话记忆存储
        self.patient_records = {}      # 患者记录存储
        self.reasoning_chains = {}     # 思维链存储
        
        logger.info("对话管理器初始化完成")
    
    def initialize_session(self, session_id: str) -> None:
        """初始化会话"""
        if session_id not in self.conversation_memory:
            self.conversation_memory[session_id] = []
            self.patient_records[session_id] = PatientRecord()
            self.reasoning_chains[session_id] = ReasoningChain()
            logger.info(f"初始化会话: {session_id}")
    
    def update_patient_record(self, session_id: str, message: str) -> None:
        """更新患者信息记录"""
        self.initialize_session(session_id)
        patient_record = self.patient_records[session_id]
        
        # 从消息中提取患者信息
        extracted_info = self._extract_patient_info(message)
        
        # 更新患者信息
        if extracted_info.get("demographics"):
            patient_record.demographics.update(extracted_info["demographics"])
        
        if extracted_info.get("symptoms"):
            for symptom in extracted_info["symptoms"]:
                if symptom and symptom not in patient_record.symptoms:
                    patient_record.symptoms.append(symptom)
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": self._get_timestamp(),
            "event": "患者描述",
            "content": message
        })
    
    def update_clinical_memory(self, session_id: str, user_message: str, agent_response: str) -> None:
        """更新临床记忆"""
        self.initialize_session(session_id)
        
        # 添加对话记录
        self.conversation_memory[session_id].append({
            "timestamp": self._get_timestamp(),
            "user": user_message,
            "agent": agent_response
        })
        
        # 限制记忆长度
        if len(self.conversation_memory[session_id]) > 20:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-20:]
    
    def build_clinical_reasoning_messages(self, message: str, session_id: str, patient_info: Dict) -> List:
        """构建临床推理消息"""
        self.initialize_session(session_id)
        
        # 获取会话历史
        conversation_history = self.conversation_memory[session_id][-5:]  # 最近5轮对话
        
        # 构建系统提示
        system_prompt = self._build_system_prompt(patient_info)
        
        # 构建消息列表
        messages = [SystemMessage(content=system_prompt)]
        
        # 添加历史对话
        for turn in conversation_history:
            messages.append(HumanMessage(content=turn["user"]))
            messages.append(SystemMessage(content=turn["agent"]))
        
        # 添加当前消息
        messages.append(HumanMessage(content=message))
        
        return messages
    
    def parse_and_update_reasoning(self, session_id: str, response_content: str) -> Dict[str, Any]:
        """解析响应并更新思维链"""
        reasoning_chain = self.reasoning_chains[session_id]
        
        # 解析响应内容
        structured_response = self._parse_clinical_response(response_content)
        
        # 更新思维链
        reasoning_chain.add_step(
            step_type="clinical_reasoning",
            content=structured_response["reasoning_steps"],
            conclusion=structured_response["conclusion"]
        )
        
        return structured_response
    
    def build_enhanced_response(self, structured_response: Dict, session_id: str, 
                               patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """构建增强的响应"""
        return {
            "success": True,
            "response": structured_response["formatted_response"],
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "SOAP-EB",
            "patient_info": patient_info,
            "reasoning_chain": reasoning_chain.get_chain(),
            "structured_analysis": structured_response["structured_analysis"]
        }
    
    def build_error_response(self, error_message: str, session_id: str) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "success": False,
            "error": error_message,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory.get(session_id, []))
        }
    
    def get_patient_info(self, session_id: str) -> Dict[str, Any]:
        """获取患者结构化信息"""
        self.initialize_session(session_id)
        patient_record = self.patient_records[session_id]
        
        return {
            "demographics": patient_record.demographics,
            "symptoms": patient_record.symptoms,
            "timeline": patient_record.timeline[-10:],  # 最近10个事件
            "summary": patient_record.get_summary()
        }
    
    def get_reasoning_chain(self, session_id: str) -> List[Dict]:
        """获取思维链信息"""
        self.initialize_session(session_id)
        return self.reasoning_chains[session_id].get_chain()
    
    def get_memory_info(self, session_id: str) -> Dict[str, Any]:
        """获取会话记忆信息"""
        self.initialize_session(session_id)
        
        return {
            "session_id": session_id,
            "memory_length": len(self.conversation_memory[session_id]),
            "has_memory": len(self.conversation_memory[session_id]) > 0,
            "total_messages": len(self.conversation_memory[session_id]) * 2  # 用户和智能体各一条
        }
    
    def clear_memory(self, session_id: str) -> bool:
        """清除指定会话的记忆和状态"""
        if session_id in self.conversation_memory:
            self.conversation_memory[session_id] = []
            self.patient_records[session_id] = PatientRecord()
            self.reasoning_chains[session_id] = ReasoningChain()
            logger.info(f"清除会话记忆: {session_id}")
            return True
        return False
    
    def _extract_patient_info(self, message: str) -> Dict[str, Any]:
        """从消息中提取患者信息"""
        extracted_info = {
            "demographics": {},
            "symptoms": []
        }
        
        # 简单的信息提取逻辑
        # 在实际应用中，这里可以使用更复杂的NLP技术
        
        # 提取年龄
        import re
        age_match = re.search(r'(\d+)[岁|年]', message)
        if age_match:
            extracted_info["demographics"]["age"] = int(age_match.group(1))
        
        # 提取性别
        if '男' in message:
            extracted_info["demographics"]["gender"] = "male"
        elif '女' in message:
            extracted_info["demographics"]["gender"] = "female"
        
        # 提取症状关键词
        symptom_keywords = ["发热", "咳嗽", "头痛", "头晕", "恶心", "呕吐", "腹泻", "腹痛", 
                           "胸闷", "心悸", "乏力", "失眠", "食欲不振"]
        
        for keyword in symptom_keywords:
            if keyword in message:
                extracted_info["symptoms"].append(keyword)
        
        return extracted_info
    
    def _build_system_prompt(self, patient_info: Dict) -> str:
        """构建系统提示"""
        base_prompt = settings.SYSTEM_PROMPT
        
        # 添加患者信息
        if patient_info.get("demographics") or patient_info.get("symptoms"):
            patient_context = "\n\n**当前患者信息**:\n"
            
            if patient_info.get("demographics"):
                demographics = patient_info["demographics"]
                if demographics.get("age"):
                    patient_context += f"- 年龄: {demographics['age']}岁\n"
                if demographics.get("gender"):
                    gender = "男性" if demographics['gender'] == "male" else "女性"
                    patient_context += f"- 性别: {gender}\n"
            
            if patient_info.get("symptoms"):
                patient_context += f"- 症状: {', '.join(patient_info['symptoms'])}\n"
            
            base_prompt += patient_context
        
        return base_prompt
    
    def _parse_clinical_response(self, response_content: str) -> Dict[str, Any]:
        """解析临床响应"""
        # 简单的响应解析逻辑
        # 在实际应用中，这里可以使用更复杂的解析技术
        
        return {
            "formatted_response": response_content,
            "reasoning_steps": self._extract_reasoning_steps(response_content),
            "conclusion": self._extract_conclusion(response_content),
            "structured_analysis": {
                "subjective": self._extract_subjective_info(response_content),
                "objective": self._extract_objective_info(response_content),
                "assessment": self._extract_assessment_info(response_content),
                "plan": self._extract_plan_info(response_content)
            }
        }
    
    def _extract_reasoning_steps(self, content: str) -> List[str]:
        """提取推理步骤"""
        # 简单的步骤提取逻辑
        steps = []
        lines = content.split('\n')
        
        for line in lines:
            if any(keyword in line for keyword in ["首先", "然后", "接着", "最后", "因此", "所以"]):
                steps.append(line.strip())
        
        return steps if steps else ["基于临床信息进行综合分析"]
    
    def _extract_conclusion(self, content: str) -> str:
        """提取结论"""
        # 简单的结论提取逻辑
        lines = content.split('\n')
        for line in reversed(lines):  # 从最后开始找
            if any(keyword in line for keyword in ["建议", "结论", "诊断", "考虑"]):
                return line.strip()
        
        return "需要进一步评估和观察"
    
    def _extract_subjective_info(self, content: str) -> str:
        """提取主观信息"""
        return "患者主诉和相关病史信息"
    
    def _extract_objective_info(self, content: str) -> str:
        """提取客观信息"""
        return "临床观察和检查发现"
    
    def _extract_assessment_info(self, content: str) -> str:
        """提取评估信息"""
        return "临床诊断和鉴别诊断"
    
    def _extract_plan_info(self, content: str) -> str:
        """提取计划信息"""
        return "治疗建议和随访计划"
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        return datetime.now().isoformat()
