"""
医疗数据验证工具
包含医疗相关数据的验证函数
"""

from typing import Dict, List, Optional


def validate_patient_data(patient_data: Dict) -> Dict[str, str]:
    """验证患者数据"""
    errors = {}
    
    if not patient_data.get('name'):
        errors['name'] = "患者姓名不能为空"
    
    if not patient_data.get('age'):
        errors['age'] = "患者年龄不能为空"
    else:
        try:
            age = int(patient_data['age'])
            if age < 0 or age > 150:
                errors['age'] = "年龄必须在0-150之间"
        except ValueError:
            errors['age'] = "年龄必须是数字"
    
    if not patient_data.get('gender'):
        errors['gender'] = "患者性别不能为空"
    elif patient_data['gender'] not in ['男', '女', '未知']:
        errors['gender'] = "性别必须是'男'、'女'或'未知'"
    
    return errors


def is_valid_medical_code(code: str, code_type: str = 'ICD-10') -> bool:
    """验证医疗编码格式"""
    import re
    
    if code_type == 'ICD-10':
        # ICD-10编码格式：字母+数字，可能有小数点
        pattern = r'^[A-Z]\d{2}(\.\d{1,2})?$'
        return bool(re.match(pattern, code))
    
    elif code_type == 'ICD-9':
        # ICD-9编码格式：数字，可能有小数点
        pattern = r'^\d{3}(\.\d{1,2})?$'
        return bool(re.match(pattern, code))
    
    elif code_type == 'CPT':
        # CPT编码格式：5位数字
        pattern = r'^\d{5}$'
        return bool(re.match(pattern, code))
    
    return False


def validate_lab_results(lab_results: Dict) -> Dict[str, str]:
    """验证实验室结果"""
    errors = {}
    
    if not isinstance(lab_results, dict):
        errors['lab_results'] = "实验室结果必须是字典格式"
        return errors
    
    for test_name, test_value in lab_results.items():
        if not isinstance(test_name, str):
            errors[f'lab_{test_name}'] = f"测试名称必须是字符串: {test_name}"
            continue
        
        if isinstance(test_value, dict):
            # 处理嵌套的实验室结果
            for sub_test, sub_value in test_value.items():
                if not isinstance(sub_value, (int, float, str)):
                    errors[f'lab_{test_name}_{sub_test}'] = f"测试值必须是数字或字符串: {sub_value}"
        elif not isinstance(test_value, (int, float, str)):
            errors[f'lab_{test_name}'] = f"测试值必须是数字或字符串: {test_value}"
    
    return errors


def validate_medication_dosage(medication: Dict) -> Dict[str, str]:
    """验证药物剂量"""
    errors = {}
    
    required_fields = ['name', 'dosage', 'frequency']
    for field in required_fields:
        if not medication.get(field):
            errors[field] = f"{field}不能为空"
    
    # 验证剂量格式
    if medication.get('dosage'):
        dosage = medication['dosage']
        if not isinstance(dosage, (int, float, str)):
            errors['dosage'] = "剂量必须是数字或字符串"
        elif isinstance(dosage, str):
            # 检查剂量字符串格式
            if not any(char.isdigit() for char in dosage):
                errors['dosage'] = "剂量必须包含数字"
    
    # 验证频率格式
    if medication.get('frequency'):
        frequency = medication['frequency']
        if not isinstance(frequency, str):
            errors['frequency'] = "频率必须是字符串"
        elif not any(keyword in frequency for keyword in ['每日', '每', '次', '小时']):
            errors['frequency'] = "频率格式不正确"
    
    return errors


def validate_vital_signs(vital_signs: Dict) -> Dict[str, str]:
    """验证生命体征数据"""
    errors = {}
    
    if not isinstance(vital_signs, dict):
        errors['vital_signs'] = "生命体征必须是字典格式"
        return errors
    
    # 常见生命体征范围验证
    vital_ranges = {
        'temperature': (35.0, 42.0),  # 体温(摄氏度)
        'heart_rate': (30, 200),      # 心率(次/分)
        'respiratory_rate': (8, 40),  # 呼吸频率(次/分)
        'blood_pressure_systolic': (60, 250),  # 收缩压(mmHg)
        'blood_pressure_diastolic': (30, 150),  # 舒张压(mmHg)
        'oxygen_saturation': (70, 100)  # 血氧饱和度(%)
    }
    
    for vital_name, vital_value in vital_signs.items():
        if vital_name in vital_ranges:
            try:
                value = float(vital_value)
                min_val, max_val = vital_ranges[vital_name]
                if value < min_val or value > max_val:
                    errors[vital_name] = f"{vital_name}超出正常范围({min_val}-{max_val})"
            except (ValueError, TypeError):
                errors[vital_name] = f"{vital_name}必须是数字"
    
    return errors
