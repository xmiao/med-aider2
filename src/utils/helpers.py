"""
通用工具函数模块
包含核心工具函数和辅助方法
"""

import json
import re
from typing import Dict, List, Optional


def get_patient_id_by_name(patient_name: str, available_patients: List[str]) -> Optional[str]:
    """根据患者姓名获取患者ID"""
    if not available_patients:
        return None

    if not patient_name:
        # 如果没有指定患者，使用第一个可用患者作为默认
        return available_patients[0]

    # 简化的患者匹配逻辑
    for patient_id in available_patients:
        # 假设患者ID包含姓名信息
        if patient_name.lower() in patient_id.lower():
            return patient_id
    return None


async def extract_symptoms_from_query(query: str) -> List[str]:
    """从查询中提取症状 - 使用LLM动态分析"""
    try:
        from src.agents.llm_instance import call_llm_with_response
        from src.core.config import config
        
        # 使用LLM分析症状
        analysis_prompt = f"""
你是一个专业的医疗症状分析专家。请从以下患者查询中提取所有医疗症状。

**患者查询**: {query}

**分析要求**:
1. 识别查询中提到的所有症状
2. 使用标准医学术语描述症状
3. 按照严重程度排序（从重到轻）
4. 如果没有明确症状，返回空列表

**输出格式**:
请直接返回JSON格式的症状列表，不要添加任何解释。
例如：["发热", "咳嗽", "胸痛"]

请分析该查询并提取症状：
        """
        
        response = await call_llm_with_response(
            user_prompt=analysis_prompt,
            model=config.AGENT_MODEL,
            temperature=0.1,
            max_tokens=200
        )
        
        # 解析LLM返回的结果
        try:
            symptoms = json.loads(response.choices[0].message.content.strip())
            if isinstance(symptoms, list) and symptoms:
                return symptoms
            else:
                return []
        except json.JSONDecodeError:
            # 如果JSON解析失败，使用简单的关键词匹配作为后备
            return _extract_symptoms_fallback(query)
            
    except Exception as e:
        # 如果LLM调用失败，使用简单的关键词匹配作为后备
        return _extract_symptoms_fallback(query)

def _extract_symptoms_fallback(query: str) -> List[str]:
    """症状提取的后备方案"""
    common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
    found_symptoms = []
    
    for symptom in common_symptoms:
        if symptom in query:
            found_symptoms.append(symptom)
    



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
