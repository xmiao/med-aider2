"""
通用工具函数模块 - 精简版
完全基于LLM的工具函数，移除硬编码逻辑
"""
import json
import re
from typing import Dict, List, Optional


async def extract_symptoms_from_query(query: str) -> List[str]:
    """使用LLM从查询中提取症状"""
    try:
        from src.agents.llm_instance import call_llm_with_response
        from src.core.config import config
        
        prompt = f"""从患者查询中提取所有医疗症状。

查询: {query}

请直接返回JSON格式的症状列表，例如：["发热", "咳嗽", "胸痛"]
如果没有症状，返回空列表：[]"""
        
        response = await call_llm_with_response(
            user_prompt=prompt,
            model=config.AGENT_MODEL,
            temperature=0.1,
            max_tokens=200
        )
        
        try:
            symptoms = json.loads(response.choices[0].message.content.strip())
            return symptoms if isinstance(symptoms, list) else []
        except json.JSONDecodeError:
            return []
            
    except Exception:
        return []


def sanitize_medical_text(text: str) -> str:
    """清理医疗文本，移除敏感信息"""
    # 移除身份证号
    text = re.sub(r'\d{17}[\dXx]', '[身份证号]', text)
    # 移除电话号码
    text = re.sub(r'1[3-9]\d{9}', '[电话号码]', text)
    # 移除邮箱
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
        if (today.month, today.day) < (birth_dt.month, birth_dt.day):
            age -= 1
        return age
    except:
        return None


async def normalize_medical_text_with_llm(text: str) -> str:
    """使用LLM标准化医疗文本"""
    try:
        from src.agents.llm_instance import call_llm_with_response
        from src.core.config import config
        
        prompt = f"""标准化以下医疗文本，使用标准医学术语。

原文: {text}

请返回标准化后的文本，保持原意但使用更准确的医学术语。"""
        
        response = await call_llm_with_response(
            user_prompt=prompt,
            model=config.AGENT_MODEL,
            temperature=0.1,
            max_tokens=200
        )
        
        return response.choices[0].message.content.strip()
    except Exception:
        return text


async def analyze_medical_query_with_llm(query: str) -> Dict[str, Any]:
    """使用LLM分析医疗查询"""
    try:
        from src.agents.llm_instance import call_llm_with_response
        from src.core.config import config
        
        prompt = f"""分析以下医疗查询，提取关键信息。

查询: {query}

请返回JSON格式的分析结果：
{{
    "symptoms": ["症状1", "症状2"],
    "severity": "mild/moderate/severe",
    "urgency": "low/medium/high",
    "possible_categories": ["类别1", "类别2"],
    "key_concerns": ["关切1", "关切2"]
}}"""
        
        response = await call_llm_with_response(
            user_prompt=prompt,
            model=config.AGENT_MODEL,
            temperature=0.1,
            max_tokens=300
        )
        
        result = json.loads(response.choices[0].message.content.strip())
        return result if isinstance(result, dict) else {}
    except Exception:
        return {}
