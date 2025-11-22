"""
患者信息结构化记录模块
负责患者信息的提取、存储和管理
"""

import json
import re
import logging
from typing import Dict, List, Optional
from datetime import datetime
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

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
    
    def get_summary(self) -> str:
        """获取患者信息摘要"""
        summary_parts = []
        
        if self.demographics.get("age"):
            summary_parts.append(f"年龄: {self.demographics['age']}岁")
        
        if self.demographics.get("gender"):
            gender = "男性" if self.demographics['gender'] == "male" else "女性"
            summary_parts.append(f"性别: {gender}")
        
        if self.symptoms:
            summary_parts.append(f"症状: {', '.join(self.symptoms)}")
        
        if self.medical_history.get("conditions"):
            summary_parts.append(f"病史: {', '.join(self.medical_history['conditions'])}")
        
        return "; ".join(summary_parts) if summary_parts else "患者信息待补充"
