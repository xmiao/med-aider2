"""
工具注册系统
提供自动工具注册和元数据提取功能
"""

import logging
import inspect
from typing import Dict, Any, Callable

logger = logging.getLogger(__name__)

# 工具注册表：集中管理所有工具的定义和实现
TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {}


def register_tool(func: Callable = None, *, name: str = None, description: str = None, input_schema: dict = None):
    """装饰器工厂：自动注册工具到注册表，支持从代码中自动提取元数据"""
    
    def decorator(func: Callable):
        # 自动提取工具元数据
        tool_name = name or func.__name__
        tool_description = description or (func.__doc__.strip().split('\n')[0] if func.__doc__ else func.__name__)
        
        # 自动生成输入模式
        if input_schema is None:
            tool_input_schema = _generate_input_schema_from_function(func)
        else:
            tool_input_schema = input_schema
        
        # 将工具信息存储到注册表
        TOOL_REGISTRY[tool_name] = {
            "name": tool_name,
            "description": tool_description,
            "input_schema": tool_input_schema,
            "handler": func
        }
        return func
    
    if func is None:
        return decorator
    else:
        return decorator(func)


def _generate_input_schema_from_function(func: Callable) -> dict:
    """从函数签名和类型注解自动生成输入模式"""
    from typing import get_type_hints
    
    schema = {
        "type": "object",
        "properties": {},
        "required": []
    }
    
    try:
        # 获取函数签名
        sig = inspect.signature(func)
        type_hints = get_type_hints(func)
        
        # 跳过self参数（如果是方法）
        parameters = list(sig.parameters.values())
        if parameters and parameters[0].name == 'self':
            parameters = parameters[1:]
        
        for param in parameters:
            param_name = param.name
            
            # 获取参数类型
            param_type = type_hints.get(param_name, str)
            
            # 确定JSON类型
            if param_type == str:
                json_type = "string"
            elif param_type == int:
                json_type = "integer"
            elif param_type == float:
                json_type = "number"
            elif param_type == bool:
                json_type = "boolean"
            elif param_type == list:
                json_type = "array"
            elif param_type == dict:
                json_type = "object"
            else:
                json_type = "string"  # 默认类型
            
            # 构建参数描述
            param_description = f"参数 {param_name}"
            if param.annotation != inspect.Parameter.empty:
                param_description += f" (类型: {param.annotation})"
            
            # 添加到schema
            schema["properties"][param_name] = {
                "type": json_type,
                "description": param_description
            }
            
            # 如果参数没有默认值，则标记为必需
            if param.default == inspect.Parameter.empty:
                schema["required"].append(param_name)
        
        return schema
    
    except Exception as e:
        # 如果自动生成失败，返回一个基本的schema
        logger.warning(f"自动生成输入模式失败 {func.__name__}: {str(e)}")
        return {
            "type": "object",
            "properties": {},
            "required": []
        }


def get_tool_registry() -> Dict[str, Dict[str, Any]]:
    """获取工具注册表"""
    return TOOL_REGISTRY


def get_tool_info(tool_name: str) -> Dict[str, Any]:
    """获取特定工具的详细信息"""
    return TOOL_REGISTRY.get(tool_name)


def list_tools() -> list:
    """获取所有可用工具的列表"""
    return [
        {
            "name": tool_info["name"],
            "description": tool_info["description"],
            "parameters": tool_info["input_schema"]
        }
        for tool_info in TOOL_REGISTRY.values()
    ]


def clear_registry():
    """清空工具注册表（主要用于测试）"""

