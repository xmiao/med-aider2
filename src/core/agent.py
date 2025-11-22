"""
Med-Aider2 临床思维智能体核心模块
基于SOAP-EB框架的临床推理引擎

注意：此文件已重构为模块化结构，主要功能已迁移到 src/agent 包中。
此文件保留作为向后兼容的入口点。
"""

import logging
from src.agents.clinical.reasoning import (
    ClinicalReasoningAgent,
    agent_instance
)
from src.models.patient import PatientRecord
from src.agents.clinical.chain import ReasoningChain
from src.agents.clinical.analysis import RecursiveAnalysisAgent
from src.utils.helpers import (
    # 辅助方法
    format_lab_results,
    format_lab_trends,
    format_abnormal_labs,
    format_pending_tests,
    format_current_medications,
    format_new_prescriptions,
    format_allergies,
    format_chronic_conditions,
    format_surgeries,
    format_long_term_medications,
    format_assessment,
    format_treatment_medications,
    format_procedures,
    format_followup_plan,
    format_compliance_risk,
    format_search_results,
    format_page_overview,
    format_page_key_info,
    format_vital_signs,
    format_vital_trends,
    format_abnormal_vitals,
    format_drug_allergies,
    format_food_allergies,
    format_recent_procedures,
    format_consultations,
    format_mdt_consultations,
    format_consultation_recommendations,
    format_discharge_info,
    format_discharge_diagnoses,
    format_discharge_medications,
    format_discharge_followup,
    format_emergency_contacts,
    format_family_contacts,
    format_medical_contacts,
    format_insurance_info,
    format_insurance_coverage,
    format_insurance_requirements,
    format_upcoming_appointments,
    format_completed_appointments,
    format_appointment_reminders,
    get_patient_id_by_name,
    extract_symptoms_from_query
)


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
