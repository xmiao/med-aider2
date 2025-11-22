"""
EMR数据格式化工具
包含EMR系统相关数据的格式化函数
"""

from typing import Dict, List, Optional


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
