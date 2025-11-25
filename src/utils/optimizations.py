"""
性能优化模块
包含缓存、异步处理和性能监控功能
"""
import asyncio
import functools
import logging
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class LRUCache:
    """LRU缓存实现"""

    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.cache = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        if key not in self.cache:
            return None
        # 移动到最近使用位置
        self.cache.move_to_end(key)
        return self.cache[key]

    def set(self, key: str, value: Any) -> None:
        """设置缓存值"""
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value

        # 如果超过最大大小，移除最久未使用的
        if len(self.cache) > self.max_size:
            self.cache.popitem(last=False)

    def clear(self) -> None:
        """清空缓存"""
        self.cache.clear()


class PerformanceMonitor:
    """性能监控器"""

    def __init__(self):
        self.metrics = {}
        self.start_time = None

    def start_timer(self, operation: str):
        """开始计时"""
        self.start_time = time.time()
        self.metrics[operation] = {
            'start_time': self.start_time,
            'end_time': None,
            'duration': None
        }

    def end_timer(self, operation: str):
        """结束计时"""
        if operation in self.metrics and self.metrics[operation]['end_time'] is None:
            end_time = time.time()
            self.metrics[operation]['end_time'] = end_time
            self.metrics[operation]['duration'] = end_time - self.metrics[operation]['start_time']

    def get_metrics(self) -> Dict[str, Any]:
        """获取性能指标"""
        return self.metrics.copy()


# 全局缓存实例
query_cache = LRUCache(max_size=50)
patient_info_cache = LRUCache(max_size=20)
performance_monitor = PerformanceMonitor()


def cache_result(ttl: int = 300):
    """缓存装饰器"""

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # 生成缓存键
            cache_key = f"{func.__name__}:{str(args)}:{str(kwargs)}"

            # 检查缓存
            cached_result = query_cache.get(cache_key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {func.__name__}")
                return cached_result

            # 执行函数
            result = await func(*args, **kwargs)

            # 缓存结果
            query_cache.set(cache_key, result)

            return result

        return wrapper

    return decorator


def time_operation(operation_name: str):
    """计时装饰器（支持同步和异步函数）"""

    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            performance_monitor.start_timer(operation_name)
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                performance_monitor.end_timer(operation_name)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            performance_monitor.start_timer(operation_name)
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                performance_monitor.end_timer(operation_name)

        # 根据函数类型返回相应的包装器
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator




class AsyncLLMExecutor:
    """异步LLM执行器"""

    def __init__(self, max_workers: int = 5):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.loop = asyncio.get_event_loop()

    async def invoke_async(self, llm_instance, messages):
        """异步调用LLM"""
        return await self.loop.run_in_executor(
            self.executor,
            lambda: llm_instance.invoke(messages)
        )

    def shutdown(self):
        """关闭执行器"""
        self.executor.shutdown(wait=True)


# 全局异步执行器
async_executor = AsyncLLMExecutor()


async def batch_process_queries(queries: list, processor_func) -> list:
    """批量处理查询"""
    tasks = [processor_func(query) for query in queries]
    return await asyncio.gather(*tasks, return_exceptions=True)


def optimize_patient_info_extraction(patient_record, text: str) -> Dict[str, Any]:
    """优化患者信息提取，避免重复LLM调用"""
    # 检查是否可以从缓存中获取类似的患者信息
    cache_key = f"patient_extract:{hash(text)}"
    cached_info = patient_info_cache.get(cache_key)

    if cached_info:
        return cached_info

    # 使用简化的提取逻辑，避免复杂的LLM调用
    extracted_info = {
        "demographics": {},
        "symptoms": [],
        "medical_history": {},
        "vital_signs": {}
    }

    # 简单的关键词提取（作为后备方案）
    symptom_keywords = ["头痛", "发热", "咳嗽", "胸痛", "腹痛", "恶心", "呕吐", "腹泻", "乏力"]
    age_patterns = ["岁", "年龄", "年方"]
    gender_patterns = ["男", "女", "男性", "女性"]

    # 提取症状
    for keyword in symptom_keywords:
        if keyword in text:
            extracted_info["symptoms"].append(keyword)

    # 提取年龄和性别（简化版本）
    for pattern in age_patterns:
        if pattern in text:
            # 简单的年龄提取逻辑
            pass

    for pattern in gender_patterns:
        if pattern in text:
            if pattern in ["男", "男性"]:
                extracted_info["demographics"]["gender"] = "male"
            elif pattern in ["女", "女性"]:
                extracted_info["demographics"]["gender"] = "female"

    # 缓存结果
    patient_info_cache.set(cache_key, extracted_info)

    return extracted_info


def get_performance_summary() -> Dict[str, Any]:
    """获取性能摘要"""
    metrics = performance_monitor.get_metrics()
    summary = {
        "total_operations": len(metrics),
        "average_duration": 0,
        "slowest_operation": None,
        "cache_hit_rate": 0
    }

    total_duration = 0
    max_duration = 0

    for operation, data in metrics.items():
        if data.get('duration'):
            duration = data['duration']
            total_duration += duration
            if duration > max_duration:
                max_duration = duration
                summary['slowest_operation'] = operation

    if metrics:
        summary['average_duration'] = total_duration / len(metrics)

    # 计算缓存命中率（简化版本）
    summary['cache_hit_rate'] = len(query_cache.cache) / query_cache.max_size if query_cache.max_size > 0 else 0

    return summary
