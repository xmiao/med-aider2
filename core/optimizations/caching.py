"""
缓存优化模块
提供函数缓存和性能监控功能
"""

import functools
import time
import logging
from typing import Any, Callable, Dict

logger = logging.getLogger(__name__)


# 简单的内存缓存
_cache_store: Dict[str, Any] = {}


def cache_result(ttl: int = 300):
    """
    缓存函数结果的装饰器
    
    Args:
        ttl: 缓存存活时间（秒）
        
    Returns:
        装饰器函数
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # 生成缓存键
            cache_key = f"{func.__name__}:{str(args)}:{str(kwargs)}"
            
            # 检查缓存
            if cache_key in _cache_store:
                cached_data = _cache_store[cache_key]
                if time.time() - cached_data['timestamp'] < ttl:
                    logger.debug(f"缓存命中: {func.__name__}")
                    return cached_data['result']
                else:
                    # 缓存过期，删除
                    del _cache_store[cache_key]
            
            # 执行函数并缓存结果
            result = func(*args, **kwargs)
            _cache_store[cache_key] = {
                'result': result,
                'timestamp': time.time()
            }
            
            logger.debug(f"缓存设置: {func.__name__}")
            return result
        
        return wrapper
    return decorator


def time_operation(operation_name: str = None):
    """
    计时操作的装饰器
    
    Args:
        operation_name: 操作名称
        
    Returns:
        装饰器函数
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            result = func(*args, **kwargs)
            end_time = time.time()
            
            duration = end_time - start_time
            name = operation_name or func.__name__
            
            logger.info(f"操作 '{name}' 耗时: {duration:.3f}秒")
            
            return result
        
        return wrapper
    return decorator


def clear_cache():
    """清除所有缓存"""
    _cache_store.clear()
    logger.info("缓存已清除")


def get_cache_stats() -> Dict[str, Any]:
    """获取缓存统计信息"""
    return {
        "total_entries": len(_cache_store),
        "cache_keys": list(_cache_store.keys())
    }


def optimize_patient_info_extraction(patient_record: Any, message: str) -> Dict[str, Any]:
    """
    优化患者信息提取
    
    Args:
        patient_record: 患者记录对象
        message: 用户消息
        
    Returns:
        提取的患者信息
    """
    # 简单的信息提取优化
    extracted_info = {
        "demographics": {},
        "symptoms": []
    }
    
    # 提取年龄
    import re
    age_match = re.search(r'(\d+)[岁|年]', message)
    if age_match:
        extracted_info["demographics"]["age"] = int(age_match.group(1))
    
    # 提取性别
    if '男' in message:
        extracted_info["demographics"]["gender"] = "male"
    elif '女' in message:
        extracted_info["demographics"]["gender"] = "female"
    
    # 提取症状关键词
    symptom_keywords = ["发热", "咳嗽", "头痛", "头晕", "恶心", "呕吐", "腹泻", "腹痛", 
                       "胸闷", "心悸", "乏力", "失眠", "食欲不振"]
    
    for keyword in symptom_keywords:
        if keyword in message:
            extracted_info["symptoms"].append(keyword)
    
    return extracted_info


def get_performance_summary() -> Dict[str, Any]:
    """
    获取性能摘要
    
    Returns:
        性能统计信息
    """
    return {
        "cache_stats": get_cache_stats(),
        "timestamp": time.time()
    }
