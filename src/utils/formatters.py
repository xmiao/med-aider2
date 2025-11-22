"""
统一的格式化工具模块
整合原有的临床格式化和EMR格式化功能
"""

import json
import re
from typing import Dict, Any, List, Optional
from datetime import datetime


def format_clinical_response(response_data: Dict[str, Any]) -> str:
    """格式化临床响应"""
    if not response_data.get("success"):
        return f"❌ 处理失败: {response_data.get('error', '未知错误')}"
    
    response = response_data.get("response", "")
    
    # 如果响应已经是格式化好的，直接返回
    if "##" in response or "###" in response:
        return response
    
    # 否则进行基本格式化
    formatted_parts = []
    
    # 添加会话信息
    if response_data.get("session_id"):
        formatted_parts.append(f"**会话ID**: {response_data['session_id']}")
    
    if response_data.get("timestamp"):
        formatted_parts.append(f"**时间**: {format_timestamp(response_data['timestamp'])}")
    
    # 添加推理框架信息
    if response_data.get("reasoning_framework"):
        formatted_parts.append(f"**推理框架**: {response_data['reasoning_framework']}")
    
    # 添加响应内容
    formatted_parts.append("")
    formatted_parts.append("## 📋 临床分析结果")
    formatted_parts.append(response)
    
    # 添加患者信息
    if response_data.get("patient_info"):
        patient_info = response_data["patient_info"]
        if patient_info.get("demographics") or patient_info.get("symptoms"):
            formatted_parts.append("")
            formatted_parts.append("## 👤 患者信息")
            
            if patient_info.get("demographics"):
                formatted_parts.append("**基本信息**:")
                for key, value in patient_info["demographics"].items():
                    if value:
                        formatted_parts.append(f"- {key}: {value}")
            
            if patient_info.get("symptoms"):
                formatted_parts.append("**症状**:")
                for symptom in patient_info["symptoms"]:
                    if symptom:
                        formatted_parts.append(f"- {symptom}")
    
    return "\n".join(formatted_parts)


def format_emr_data(emr_data: Dict[str, Any]) -> str:
    """格式化EMR数据"""
    if not emr_data.get("success"):
        return f"❌ EMR数据获取失败: {emr_data.get('error', '未知错误')}"
    
    formatted_parts = []
    
    # 患者基本信息
    if emr_data.get("patient_name"):
        formatted_parts.append(f"**患者**: {emr_data['patient_name']}")
    
    # 实验室结果
    if emr_data.get("lab_results"):
        formatted_parts.append("")
        formatted_parts.append("## 🧪 实验室结果")
        lab_results = emr_data["lab_results"]
        for test_name, result in lab_results.items():
            formatted_parts.append(f"- **{test_name}**: {result}")
    
    # 药物信息
    if emr_data.get("current_medications"):
        formatted_parts.append("")
        formatted_parts.append("## 💊 当前药物")
        for med in emr_data["current_medications"]:
            formatted_parts.append(f"- {med}")
    
    # 过敏信息
    if emr_data.get("allergies"):
        formatted_parts.append("")
        formatted_parts.append("## ⚠️ 过敏信息")
        for allergy in emr_data["allergies"]:
            formatted_parts.append(f"- {allergy}")
    
    # 慢性疾病
    if emr_data.get("chronic_conditions"):
        formatted_parts.append("")
        formatted_parts.append("## 🏥 慢性疾病")
        for condition in emr_data["chronic_conditions"]:
            formatted_parts.append(f"- {condition}")
    
    # 手术史
    if emr_data.get("surgeries"):
        formatted_parts.append("")
        formatted_parts.append("## 🔪 手术史")
        for surgery in emr_data["surgeries"]:
            formatted_parts.append(f"- {surgery}")
    
    # 评估和治疗计划
    if emr_data.get("assessment"):
        formatted_parts.append("")
        formatted_parts.append("## 🩺 评估")
        assessment = emr_data["assessment"]
        if assessment.get("primary_diagnosis"):
            formatted_parts.append(f"**主要诊断**: {assessment['primary_diagnosis']}")
        if assessment.get("differential_diagnosis"):
            formatted_parts.append(f"**鉴别诊断**: {', '.join(assessment['differential_diagnosis'])}")
    
    if emr_data.get("treatment_plan"):
        formatted_parts.append("")
        formatted_parts.append("## 📋 治疗计划")
        treatment_plan = emr_data["treatment_plan"]
        if treatment_plan.get("medications"):
            formatted_parts.append("**药物治疗**:")
            for med in treatment_plan["medications"]:
                formatted_parts.append(f"- {med}")
        if treatment_plan.get("procedures"):
            formatted_parts.append("**治疗措施**:")
            for procedure in treatment_plan["procedures"]:
                formatted_parts.append(f"- {procedure}")
    
    return "\n".join(formatted_parts)


def format_patient_summary(patient_data: Dict[str, Any]) -> str:
    """格式化患者摘要"""
    formatted_parts = []
    
    # 基本信息
    if patient_data.get("name"):
        formatted_parts.append(f"**姓名**: {patient_data['name']}")
    
    if patient_data.get("age"):
        formatted_parts.append(f"**年龄**: {patient_data['age']}")
    
    if patient_data.get("gender"):
        formatted_parts.append(f"**性别**: {patient_data['gender']}")
    
    # 主诉
    if patient_data.get("current_visit", {}).get("chief_complaint"):
        formatted_parts.append(f"**主诉**: {patient_data['current_visit']['chief_complaint']}")
    
    # 症状
    if patient_data.get("current_visit", {}).get("symptoms"):
        formatted_parts.append("**症状**:")
        for symptom in patient_data['current_visit']['symptoms']:
            formatted_parts.append(f"- {symptom}")
    
    # 生命体征
    if patient_data.get("current_visit", {}).get("vital_signs"):
        formatted_parts.append("**生命体征**:")
        vitals = patient_data['current_visit']['vital_signs']
        for key, value in vitals.items():
            formatted_parts.append(f"- {key}: {value}")
    
    # 初步诊断
    if patient_data.get("assessment", {}).get("primary_diagnosis"):
        formatted_parts.append(f"**初步诊断**: {patient_data['assessment']['primary_diagnosis']}")
    
    return "\n".join(formatted_parts)


def format_timestamp(timestamp: str) -> str:
    """格式化时间戳"""
    try:
        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return timestamp


def format_error_message(error_data: Dict[str, Any]) -> str:
    """格式化错误消息"""
    error_type = error_data.get("type", "未知错误")
    error_message = error_data.get("message", "无详细信息")
    
    formatted_parts = []
    formatted_parts.append("❌ **系统错误**")
    formatted_parts.append(f"**错误类型**: {error_type}")
    formatted_parts.append(f"**错误信息**: {error_message}")
    
    # 添加建议
    if error_type == "连接错误":
        formatted_parts.append("")
        formatted_parts.append("💡 **建议**:")
        formatted_parts.append("- 检查网络连接")
        formatted_parts.append("- 确认服务是否正常运行")
        formatted_parts.append("- 稍后重试")
    
    elif error_type == "数据错误":
        formatted_parts.append("")
        formatted_parts.append("💡 **建议**:")
        formatted_parts.append("- 检查输入数据的格式")
        formatted_parts.append("- 确认数据完整性")
        formatted_parts.append("- 联系技术支持")
    
    return "\n".join(formatted_parts)


def format_reasoning_chain(reasoning_steps: List[Dict]) -> str:
    """格式化推理链"""
    if not reasoning_steps:
        return "暂无推理过程记录"
    
    formatted_parts = []
    formatted_parts.append("## 🧠 推理过程")
    
    for step in reasoning_steps:
        step_num = step.get("step", 0)
        step_type = step.get("type", "未知")
        content = step.get("content", "")
        timestamp = step.get("timestamp", "")
        
        formatted_parts.append(f"### 步骤 {step_num + 1}: {step_type}")
        formatted_parts.append(content)
        
        if step.get("evidence"):
            formatted_parts.append("**证据**:")
            for evidence in step["evidence"]:
                formatted_parts.append(f"- {evidence}")
        
        if timestamp:
            formatted_parts.append(f"*时间: {format_timestamp(timestamp)}*")
        
        formatted_parts.append("")
    
    return "\n".join(formatted_parts)
