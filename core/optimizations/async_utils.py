"""
异步工具模块
提供异步执行和并发处理功能
"""

import asyncio
import logging
from typing import Any, Callable, List, Coroutine
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)


class AsyncExecutor:
    """异步执行器类"""
    
    def __init__(self, max_workers: int = 10):
        """初始化异步执行器"""
        self.max_workers = max_workers
        self.thread_pool = ThreadPoolExecutor(max_workers=max_workers)
        logger.info(f"异步执行器初始化完成，最大工作线程数: {max_workers}")
    
    async def invoke_async(self, func: Callable, *args, **kwargs) -> Any:
        """
        异步调用函数
        
        Args:
            func: 要调用的函数
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            函数执行结果
        """
        try:
            # 如果函数已经是协程，直接等待
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            else:
                # 使用线程池执行同步函数
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(
                    self.thread_pool, 
                    lambda: func(*args, **kwargs)
                )
        except Exception as e:
            logger.error(f"异步调用失败: {str(e)}")
            raise
    
    async def batch_execute(self, tasks: List[Coroutine]) -> List[Any]:
        """
        批量执行异步任务
        
        Args:
            tasks: 异步任务列表
            
        Returns:
            任务执行结果列表
        """
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理异常结果
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"任务 {i} 执行失败: {str(result)}")
            
            return results
        except Exception as e:
            logger.error(f"批量执行失败: {str(e)}")
            raise
    
    def shutdown(self):
        """关闭执行器"""
        self.thread_pool.shutdown(wait=True)
        logger.info("异步执行器已关闭")


# 全局异步执行器实例
async_executor = AsyncExecutor()


async def safe_async_call(func: Callable, *args, **kwargs) -> Any:
    """
    安全的异步调用
    
    Args:
        func: 要调用的函数
        *args: 位置参数
        **kwargs: 关键字参数
        
    Returns:
        函数执行结果或错误信息
    """
    try:
        return await async_executor.invoke_async(func, *args, **kwargs)
    except Exception as e:
        logger.error(f"安全异步调用失败: {str(e)}")
        return {"success": False, "error": str(e)}


async def with_timeout(coro: Coroutine, timeout: float = 30.0) -> Any:
    """
    带超时的异步执行
    
    Args:
        coro: 协程对象
        timeout: 超时时间（秒）
        
    Returns:
        执行结果或超时异常
    """
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning(f"异步操作超时: {timeout}秒")
        raise
    except Exception as e:
        logger.error(f"带超时的异步执行失败: {str(e)}")
        raise


def run_async_sync(coro: Coroutine) -> Any:
    """
    在同步环境中运行异步函数
    
    Args:
        coro: 协程对象
        
    Returns:
        执行结果
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        # 如果没有事件循环，创建新的
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(coro)


class RateLimiter:
    """速率限制器"""
    
    def __init__(self, calls_per_second: float = 1.0):
        """初始化速率限制器"""
        self.calls_per_second = calls_per_second
        self.min_interval = 1.0 / calls_per_second
        self.last_call_time = 0
    
    async def acquire(self):
        """获取执行许可"""
        current_time = asyncio.get_event_loop().time()
        elapsed = current_time - self.last_call_time
        
        if elapsed < self.min_interval:
            wait_time = self.min_interval - elapsed
            await asyncio.sleep(wait_time)
        
        self.last_call_time = asyncio.get_event_loop().time()
