"""
统一的验证工具模块
整合原有的医疗数据验证功能
"""

import re
from typing import Dict, List, Optional, Any


def validate_patient_data(patient_data: Dict) -> Dict[str, str]:
    """验证患者数据"""
    errors = {}
    
    if not patient_data.get('name'):
        errors['name'] = "患者姓名不能为空"
    
    if not patient_data.get('age'):
        errors['age'] = "患者年龄不能为空"
    elif not isinstance(patient_data['age'], (int, str)):
        errors['age'] = "年龄格式不正确"
    
    if not patient_data.get('gender'):
        errors['gender'] = "患者性别不能为空"
    elif patient_data['gender'] not in ['男', '女', '未知']:
        errors['gender'] = "性别必须是'男'、'女'或'未知'"
    
    return errors


def validate_medical_code(code: str, code_type: str = 'ICD-10') -> bool:
    """验证医疗编码格式"""
    if code_type == 'ICD-10':
        # 简单的ICD-10编码验证
        pattern = r'^[A-Z]\d{2}(\.\d{1,2})?$'
        return bool(re.match(pattern, code))
    
    return False


def validate_symptoms(symptoms: List[str]) -> Dict[str, str]:
    """验证症状列表"""
    errors = {}
    
    if not symptoms:
        errors['symptoms'] = "症状列表不能为空"
        return errors
    
    for i, symptom in enumerate(symptoms):
        if not symptom or not symptom.strip():
            errors[f'symptom_{i}'] = f"症状 {i+1} 不能为空"
        elif len(symptom) > 100:
            errors[f'symptom_{i}'] = f"症状 {i+1} 长度不能超过100个字符"
    
    return errors


def validate_lab_results(lab_results: Dict[str, Any]) -> Dict[str, str]:
    """验证实验室结果"""
    errors = {}
    
    if not lab_results:
        errors['lab_results'] = "实验室结果不能为空"
        return errors
    
    for test_name, result in lab_results.items():
        if not test_name or not test_name.strip():
            errors['test_name'] = "检测项目名称不能为空"
        
        if result is None:
            errors[f'result_{test_name}'] = f"{test_name} 的结果不能为空"
    
    return errors


def validate_medications(medications: List[str]) -> Dict[str, str]:
    """验证药物列表"""
    errors = {}
    
    if not medications:
        return errors  # 药物列表可以为空
    
    for i, medication in enumerate(medications):
        if not medication or not medication.strip():
            errors[f'medication_{i}'] = f"药物 {i+1} 不能为空"
        elif len(medication) > 50:
            errors[f'medication_{i}'] = f"药物 {i+1} 名称长度不能超过50个字符"
    
    return errors


def validate_vital_signs(vital_signs: Dict[str, Any]) -> Dict[str, str]:
    """验证生命体征"""
    errors = {}
    
    if not vital_signs:
        return errors  # 生命体征可以为空
    
    # 体温验证
    if 'temperature' in vital_signs:
        temp = vital_signs['temperature']
        if not isinstance(temp, (int, float)) or temp < 35 or temp > 42:
            errors['temperature'] = "体温应在35-42℃之间"
    
    # 心率验证
    if 'heart_rate' in vital_signs:
        hr = vital_signs['heart_rate']
        if not isinstance(hr, (int, float)) or hr < 40 or hr > 200:
            errors['heart_rate'] = "心率应在40-200次/分之间"
    
    # 血压验证
    if 'blood_pressure' in vital_signs:
        bp = vital_signs['blood_pressure']
        if not isinstance(bp, str) or not re.match(r'^\d{2,3}/\d{2,3}$', bp):
            errors['blood_pressure'] = "血压格式应为'收缩压/舒张压'"
    
    # 呼吸频率验证
    if 'respiratory_rate' in vital_signs:
        rr = vital_signs['respiratory_rate']
        if not isinstance(rr, (int, float)) or rr < 8 or rr > 40:
            errors['respiratory_rate'] = "呼吸频率应在8-40次/分之间"
    
    return errors


def validate_diagnosis(diagnosis: Dict[str, Any]) -> Dict[str, str]:
    """验证诊断信息"""
    errors = {}
    
    if not diagnosis:
        errors['diagnosis'] = "诊断信息不能为空"
        return errors
    
    if not diagnosis.get('primary_diagnosis'):
        errors['primary_diagnosis'] = "主要诊断不能为空"
    
    if diagnosis.get('differential_diagnosis'):
        if not isinstance(diagnosis['differential_diagnosis'], list):
            errors['differential_diagnosis'] = "鉴别诊断必须是列表"
    
    return errors


def validate_treatment_plan(treatment_plan: Dict[str, Any]) -> Dict[str, str]:
    """验证治疗计划"""
    errors = {}
    
    if not treatment_plan:
        errors['treatment_plan'] = "治疗计划不能为空"
        return errors
    
    if treatment_plan.get('medications'):
        if not isinstance(treatment_plan['medications'], list):
            errors['medications'] = "药物治疗必须是列表"
    
    if treatment_plan.get('procedures'):
        if not isinstance(treatment_plan['procedures'], list):
            errors['procedures'] = "治疗措施必须是列表"
    
    if treatment_plan.get('follow_up'):
        if not isinstance(treatment_plan['follow_up'], dict):
            errors['follow_up'] = "随访计划必须是字典"
    
    return errors


def validate_medical_text(text: str, field_name: str = "文本") -> Dict[str, str]:
    """验证医疗文本"""
    errors = {}
    
    if not text or not text.strip():
        errors[field_name] = f"{field_name}不能为空"
        return errors
    
    if len(text) > 1000:
        errors[field_name] = f"{field_name}长度不能超过1000个字符"
    
    # 检查是否包含敏感信息
    sensitive_patterns = [
        r'\d{17}[\dXx]',  # 身份证号
        r'1[3-9]\d{9}',   # 手机号
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'  # 邮箱
    ]
    
    for pattern in sensitive_patterns:
        if re.search(pattern, text):
            errors[field_name] = f"{field_name}包含敏感信息"
            break
    
    return errors


def is_valid_age(age: any) -> bool:
    """验证年龄是否有效"""
    try:
        age_int = int(age)
        return 0 <= age_int <= 150
    except (ValueError, TypeError):
        return False


def is_valid_gender(gender: str) -> bool:
    """验证性别是否有效"""
    return gender in ['男', '女', '未知']


def sanitize_medical_text(text: str) -> str:
    """清理医疗文本，移除敏感信息"""
    import re
    
    # 移除可能的身份证号
    text = re.sub(r'\d{17}[\dXx]', '[身份证号]', text)
    
    # 移除可能的电话号码
    text = re.sub(r'1[3-9]\d{9}', '[电话号码]', text)
    
    # 移除可能的邮箱
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[邮箱]', text)
    
    return text


def normalize_medical_term(term: str) -> str:
    """标准化医学术语"""
    # 简单的标准化处理
    term = term.strip().lower()
    
    # 常见医学术语标准化
    term_mapping = {
        '发烧': '发热',
        '拉肚子': '腹泻',
        '心慌': '心悸',
        '喘不上气': '气短',
        '恶心呕吐': '恶心',
        '头疼': '头痛',
        '肚子疼': '腹痛'
    }
    
    return term_mapping.get(term, term)
