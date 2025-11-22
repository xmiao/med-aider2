"""
通用工具函数模块
包含核心工具函数和辅助方法
"""

from typing import Dict, List, Optional
from src.mcp_tools import call_mcp_tool, get_available_patients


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


def validate_patient_data(patient_data: Dict) -> Dict[str, str]:
    """验证患者数据"""
    errors = {}
    
    if not patient_data.get('name'):
        errors['name'] = "患者姓名不能为空"
    
    if not patient_data.get('age'):
        errors['age'] = "患者年龄不能为空"
    
    if not patient_data.get('gender'):
        errors['gender'] = "患者性别不能为空"
    
    return errors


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


def format_timestamp(timestamp: str) -> str:
    """格式化时间戳"""
    from datetime import datetime
    
    try:
        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return timestamp


def calculate_age(birth_date: str) -> Optional[int]:
    """根据出生日期计算年龄"""
    from datetime import datetime
    
    try:
        birth_dt = datetime.strptime(birth_date, '%Y-%m-%d')
        today = datetime.now()
        age = today.year - birth_dt.year
        
        # 如果生日还没到，年龄减1
        if (today.month, today.day) < (birth_dt.month, birth_dt.day):
            age -= 1
            
        return age
    except:
        return None


def is_valid_medical_code(code: str, code_type: str = 'ICD-10') -> bool:
    """验证医疗编码格式"""
    if code_type == 'ICD-10':
        # 简单的ICD-10编码验证
        pattern = r'^[A-Z]\d{2}(\.\d{1,2})?$'
        return bool(re.match(pattern, code))
    
    return False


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
        '恶心呕吐': '恶心'
    }
    
    return term_mapping.get(term, term)
