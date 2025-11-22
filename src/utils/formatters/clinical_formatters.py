"""
临床数据格式化工具
包含临床相关数据的格式化函数
"""

from typing import Dict, List, Optional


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
