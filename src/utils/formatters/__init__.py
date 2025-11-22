"""
格式化工具模块
包含各种数据格式化函数
"""

from .clinical_formatters import (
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
    format_vital_signs,
    format_vital_trends,
    format_abnormal_vitals,
    format_drug_allergies,
    format_food_allergies,
    format_recent_procedures,
    format_consultations,
    format_mdt_consultations,
    format_consultation_recommendations
)

from .emr_formatters import (
    format_page_overview,
    format_page_key_info,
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
    format_appointment_reminders
)

__all__ = [
    # 临床格式化函数
    'format_lab_results',
    'format_lab_trends',
    'format_abnormal_labs',
    'format_pending_tests',
    'format_current_medications',
    'format_new_prescriptions',
    'format_allergies',
    'format_chronic_conditions',
    'format_surgeries',
    'format_long_term_medications',
    'format_assessment',
    'format_treatment_medications',
    'format_procedures',
    'format_followup_plan',
    'format_compliance_risk',
    'format_search_results',
    'format_vital_signs',
    'format_vital_trends',
    'format_abnormal_vitals',
    'format_drug_allergies',
    'format_food_allergies',
    'format_recent_procedures',
    'format_consultations',
    'format_mdt_consultations',
    'format_consultation_recommendations',
    
    # EMR格式化函数
    'format_page_overview',
    'format_page_key_info',
    'format_discharge_info',
    'format_discharge_diagnoses',
    'format_discharge_medications',
    'format_discharge_followup',
    'format_emergency_contacts',
    'format_family_contacts',
    'format_medical_contacts',
    'format_insurance_info',
    'format_insurance_coverage',
    'format_insurance_requirements',
    'format_upcoming_appointments',
    'format_completed_appointments',
    'format_appointment_reminders'
]
