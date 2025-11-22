"""
工具函数模块
提供通用的辅助函数
"""

import re
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)


def extract_symptoms_from_query(query: str) -> List[str]:
    """
    从查询中提取症状
    
    Args:
        query: 用户查询文本
        
    Returns:
        提取的症状列表
    """
    symptom_keywords = [
        "发热", "咳嗽", "头痛", "头晕", "恶心", "呕吐", "腹泻", "腹痛",
        "胸闷", "心悸", "乏力", "失眠", "食欲不振", "气短", "呼吸困难"
    ]
    
    found_symptoms = []
    for symptom in symptom_keywords:
        if symptom in query:
            found_symptoms.append(symptom)
    
    return found_symptoms


def get_patient_id_by_name(name: str) -> str:
    """
    根据患者姓名获取患者ID（简化实现）
    
    Args:
        name: 患者姓名
        
    Returns:
        患者ID
    """
    # 在实际应用中，这里应该查询数据库
    # 这里使用简化的映射
    name_to_id = {
        "张三": "P001",
        "李四": "P002", 
        "王五": "P003"
    }
    
    return name_to_id.get(name, "P001")


def format_lab_results(lab_data: Dict) -> str:
    """格式化实验室结果"""
    if not lab_data:
        return "无实验室结果"
    
    formatted = "实验室结果:\n"
    for test_name, result in lab_data.items():
        formatted += f"- {test_name}: {result}\n"
    
    return formatted


def format_vital_signs(vitals: Dict) -> str:
    """格式化生命体征"""
    if not vitals:
        return "无生命体征记录"
    
    formatted = "生命体征:\n"
    for sign_name, value in vitals.items():
        formatted += f"- {sign_name}: {value}\n"
    
    return formatted


def format_assessment(assessment: Dict) -> str:
    """格式化评估信息"""
    if not assessment:
        return "无评估信息"
    
    formatted = "临床评估:\n"
    if assessment.get("primary_diagnosis"):
        formatted += f"- 主要诊断: {assessment['primary_diagnosis']}\n"
    if assessment.get("severity"):
        formatted += f"- 严重程度: {assessment['severity']}\n"
    
    return formatted


def format_treatment_medications(medications: List[str]) -> str:
    """格式化治疗药物"""
    if not medications:
        return "无药物治疗"
    
    formatted = "治疗药物:\n"
    for med in medications:
        formatted += f"- {med}\n"
    
    return formatted


def format_procedures(procedures: List[str]) -> str:
    """格式化治疗程序"""
    if not procedures:
        return "无治疗程序"
    
    formatted = "治疗程序:\n"
    for procedure in procedures:
        formatted += f"- {procedure}\n"
    
    return formatted


def format_allergies(allergies: List[str]) -> str:
    """格式化过敏信息"""
    if not allergies:
        return "无已知过敏"
    
    formatted = "过敏史:\n"
    for allergy in allergies:
        formatted += f"- {allergy}\n"
    
    return formatted


def format_chronic_conditions(conditions: List[str]) -> str:
    """格式化慢性疾病"""
    if not conditions:
        return "无慢性疾病"
    
    formatted = "慢性疾病:\n"
    for condition in conditions:
        formatted += f"- {condition}\n"
    
    return formatted


def optimize_patient_info_extraction(patient_record: Any, message: str) -> Dict[str, Any]:
    """
    优化患者信息提取
    
    Args:
        patient_record: 患者记录对象
        message: 用户消息
        
    Returns:
        提取的患者信息
    """
    # 简单的信息提取优化
    extracted_info = {
        "demographics": {},
        "symptoms": []
    }
    
    # 提取年龄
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
