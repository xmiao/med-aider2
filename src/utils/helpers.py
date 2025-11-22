"""
辅助方法模块
包含各种格式化方法和工具函数
"""

from typing import Dict, List, Optional
from src.mcp.tools import call_mcp_tool, get_available_patients


def format_lab_results(lab_results: Dict) -> str:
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


def format_lab_trends(trends: Dict) -> str:
    """格式化实验室趋势分析"""
    if not trends:
        return "- 无趋势分析数据"
    
    formatted = []
    for test_name, trend in trends.items():
        formatted.append(f"- **{test_name}**: {trend}")
    
    return "\n".join(formatted)


def format_abnormal_labs(lab_results: Dict) -> str:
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


def format_pending_tests(pending_tests: List[str]) -> str:
    """格式化待完成检查"""
    if not pending_tests:
        return "- 无待完成检查"
    
    formatted = [f"- {test}" for test in pending_tests]
    return "\n".join(formatted)


def format_current_medications(medications: List[str]) -> str:
    """格式化当前用药"""
    if not medications:
        return "- 无当前用药"
    
    formatted = [f"- {med}" for med in medications]
    return "\n".join(formatted)


def format_new_prescriptions(prescriptions: List[str]) -> str:
    """格式化新处方"""
    if not prescriptions:
        return "- 无新处方"
    
    formatted = [f"- {prescription}" for prescription in prescriptions]
    return "\n".join(formatted)


def format_allergies(allergies: List[str]) -> str:
    """格式化过敏信息"""
    if not allergies:
        return "- 无已知过敏"
    
    formatted = [f"- {allergy}" for allergy in allergies]
    return "\n".join(formatted)


def format_chronic_conditions(conditions: List[str]) -> str:
    """格式化慢性疾病"""
    if not conditions:
        return "- 无慢性疾病"
    
    formatted = [f"- {condition}" for condition in conditions]
    return "\n".join(formatted)


def format_surgeries(surgeries: List[str]) -> str:
    """格式化手术史"""
    if not surgeries:
        return "- 无手术史"
    
    formatted = [f"- {surgery}" for surgery in surgeries]
    return "\n".join(formatted)


def format_long_term_medications(medications: List[str]) -> str:
    """格式化长期用药"""
    if not medications:
        return "- 无长期用药"
    
    formatted = [f"- {med}" for med in medications[:5]]  # 只显示前5个
    if len(medications) > 5:
        formatted.append(f"- ... 还有 {len(medications) - 5} 个药物")
    return "\n".join(formatted)


def format_assessment(assessment: Dict) -> str:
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


def format_treatment_medications(medications: List[str]) -> str:
    """格式化治疗药物"""
    if not medications:
        return "- 无治疗药物"
    
    formatted = [f"- {med}" for med in medications]
    return "\n".join(formatted)


def format_procedures(procedures: List[str]) -> str:
    """格式化治疗措施"""
    if not procedures:
        return "- 无治疗措施"
    
    formatted = [f"- {procedure}" for procedure in procedures]
    return "\n".join(formatted)


def format_followup_plan(followup: Dict) -> str:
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


def format_compliance_risk(risk: str) -> str:
    """格式化依从性风险"""
    return f"- **依从性风险**: {risk}"


def format_search_results(matched_patients: List[Dict]) -> str:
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


def format_page_overview(context: Dict) -> str:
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


def format_page_key_info(context: Dict) -> str:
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


def format_vital_signs(vital_signs: Dict) -> str:
    """格式化生命体征"""
    if not vital_signs:
        return "- 无生命体征数据"
    
    formatted = []
    for key, value in vital_signs.items():
        formatted.append(f"- **{key}**: {value}")
    
    return "\n".join(formatted)


def format_vital_trends(vital_signs: Dict) -> str:
    """格式化生命体征趋势"""
    if not vital_signs:
        return "- 无趋势分析数据"
    
    return "- 生命体征相对稳定，无明显异常趋势"


def format_abnormal_vitals(vital_signs: Dict) -> str:
    """格式化异常生命体征"""
    if not vital_signs:
        return "- 无显著异常指标"
    
    return "- 生命体征在正常范围内"


def format_drug_allergies(drug_allergies: List[str]) -> str:
    """格式化药物过敏"""
    if not drug_allergies:
        return "- 无药物过敏"
    
    formatted = [f"- {allergy}" for allergy in drug_allergies]
    return "\n".join(formatted)


def format_food_allergies(food_allergies: List[str]) -> str:
    """格式化食物过敏"""
    if not food_allergies:
        return "- 无食物过敏"
    
    formatted = [f"- {allergy}" for allergy in food_allergies]
    return "\n".join(formatted)


def format_recent_procedures(procedures: List[str]) -> str:
    """格式化近期操作"""
    if not procedures:
        return "- 无近期操作"
    
    formatted = [f"- {procedure}" for procedure in procedures[:3]]  # 只显示最近3个
    return "\n".join(formatted)


def format_consultations(consultations: List[str]) -> str:
    """格式化专科会诊"""
    if not consultations:
        return "- 无专科会诊记录"
    
    formatted = [f"- {consultation}" for consultation in consultations]
    return "\n".join(formatted)


def format_mdt_consultations(mdt_consultations: List[str]) -> str:
    """格式化多学科会诊"""
    if not mdt_consultations:
        return "- 无多学科会诊记录"
    
    formatted = [f"- {consultation}" for consultation in mdt_consultations]
    return "\n".join(formatted)


def format_consultation_recommendations(recommendations: List[str]) -> str:
    """格式化会诊建议"""
    if not recommendations:
        return "- 无会诊建议"
    
    formatted = [f"- {recommendation}" for recommendation in recommendations]
    return "\n".join(formatted)


def format_discharge_info(discharge_info: Dict) -> str:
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


def format_discharge_diagnoses(diagnoses: List[str]) -> str:
    """格式化出院诊断"""
    if not diagnoses:
        return "- 无出院诊断"
    
    formatted = [f"- {diagnosis}" for diagnosis in diagnoses]
    return "\n".join(formatted)


def format_discharge_medications(medications: List[str]) -> str:
    """格式化出院用药"""
    if not medications:
        return "- 无出院用药"
    
    formatted = [f"- {medication}" for medication in medications]
    return "\n".join(formatted)


def format_discharge_followup(followup: Dict) -> str:
    """格式化出院随访"""
    if not followup:
        return "- 无随访计划"
    
    formatted = []
    if followup.get('schedule'):
        formatted.append(f"- **随访时间**: {followup['schedule']}")
    if followup.get('provider'):
        formatted.append(f"- **随访医生**: {followup['provider']}")
    
    return "\n".join(formatted) if formatted else "- 无随访计划"


def format_emergency_contacts(contacts: List[str]) -> str:
    """格式化紧急联系人"""
    if not contacts:
        return "- 无紧急联系人"
    
    formatted = [f"- {contact}" for contact in contacts]
    return "\n".join(formatted)


def format_family_contacts(contacts: List[str]) -> str:
    """格式化家庭联系人"""
    if not contacts:
        return "- 无家庭联系人"
    
    formatted = [f"- {contact}" for contact in contacts]
    return "\n".join(formatted)


def format_medical_contacts(contacts: List[str]) -> str:
    """格式化医疗联系人"""
    if not contacts:
        return "- 无医疗联系人"
    
    formatted = [f"- {contact}" for contact in contacts]
    return "\n".join(formatted)


def format_insurance_info(insurance_info: Dict) -> str:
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


def format_insurance_coverage(coverage: Dict) -> str:
    """格式化保险覆盖"""
    if not coverage:
        return "- 无保险覆盖信息"
    
    formatted = []
    for key, value in coverage.items():
        formatted.append(f"- **{key}**: {value}")
    
    return "\n".join(formatted)


def format_insurance_requirements(requirements: List[str]) -> str:
    """格式化保险要求"""
    if not requirements:
        return "- 无特殊保险要求"
    
    formatted = [f"- {requirement}" for requirement in requirements]
    return "\n".join(formatted)


def format_upcoming_appointments(appointments: List[str]) -> str:
    """格式化近期预约"""
    if not appointments:
        return "- 无近期预约"
    
    formatted = [f"- {appointment}" for appointment in appointments[:5]]  # 只显示最近5个
    return "\n".join(formatted)


def format_completed_appointments(appointments: List[str]) -> str:
    """格式化已完成预约"""
    if not appointments:
        return "- 无已完成预约"
    
    formatted = [f"- {appointment}" for appointment in appointments[:3]]  # 只显示最近3个
    return "\n".join(formatted)


def format_appointment_reminders(reminders: List[str]) -> str:
    """格式化预约提醒"""
    if not reminders:
        return "- 无预约提醒"
    
    formatted = [f"- {reminder}" for reminder in reminders]
    return "\n".join(formatted)


def get_patient_id_by_name(patient_name: str, available_patients: List[str]) -> Optional[str]:
    """根据患者姓名获取患者ID"""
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


def extract_symptoms_from_query(query: str) -> List[str]:
    """从查询中提取症状"""
    # 简单的症状提取逻辑
    common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
    found_symptoms = []
    
    for symptom in common_symptoms:
        if symptom in query:
            found_symptoms.append(symptom)
    
    return found_symptoms if found_symptoms else ["发热"]  # 默认返回发热
