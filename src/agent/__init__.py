"""
Med-Aider2 临床推理智能体模块包

此包包含基于SOAP-EB框架的临床推理智能体的所有核心组件，
按照逻辑功能进行了模块化拆分，便于维护和扩展。

模块结构：
- patient_record.py: 患者信息结构化记录
- reasoning_chain.py: 思维链推理过程记录
- recursive_analysis.py: 递归分析和决策智能体
- clinical_reasoning.py: 临床推理智能体核心
- helpers.py: 辅助方法和工具函数
"""

from .patient_record import PatientRecord
from .reasoning_chain import ReasoningChain
from .recursive_analysis import RecursiveAnalysisAgent
from .clinical_reasoning import ClinicalReasoningAgent, agent_instance
from .helpers import *

__all__ = [
    "PatientRecord",
    "ReasoningChain", 
    "RecursiveAnalysisAgent",
    "ClinicalReasoningAgent",
    "agent_instance",
    # 辅助方法
    "format_lab_results",
    "format_lab_trends",
    "format_abnormal_labs",
    "format_pending_tests",
    "format_current_medications",
    "format_new_prescriptions",
    "format_allergies",
    "format_chronic_conditions",
    "format_surgeries",
    "format_long_term_medications",
    "format_assessment",
    "format_treatment_medications",
    "format_procedures",
    "format_followup_plan",
    "format_compliance_risk",
    "format_search_results",
    "format_page_overview",
    "format_page_key_info",
    "format_vital_signs",
    "format_vital_trends",
    "format_abnormal_vitals",
    "format_drug_allergies",
    "format_food_allergies",
    "format_recent_procedures",
    "format_consultations",
    "format_mdt_consultations",
    "format_consultation_recommendations",
    "format_discharge_info",
    "format_discharge_diagnoses",
    "format_discharge_medications",
    "format_discharge_followup",
    "format_emergency_contacts",
    "format_family_contacts",
    "format_medical_contacts",
    "format_insurance_info",
    "format_insurance_coverage",
    "format_insurance_requirements",
    "format_upcoming_appointments",
    "format_completed_appointments",
    "format_appointment_reminders",
    "get_patient_id_by_name",
    "extract_symptoms_from_query"
]

__version__ = "2.0.0"
__author__ = "Med-Aider2 Team"
__description__ = "基于SOAP-EB框架的临床推理智能体模块包"
