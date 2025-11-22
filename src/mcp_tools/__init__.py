"""
MCP工具模块 - 提供对EMR系统MCP工具的访问

此模块通过MCP标准协议调用EMR服务器工具，
保持与MCP架构的兼容性。
"""

import json
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


def call_mcp_tool(tool_name: str, **kwargs) -> Dict[str, Any]:
    """
    调用MCP工具（兼容现有接口）
    
    Args:
        tool_name: 工具名称
        **kwargs: 工具参数
        
    Returns:
        工具调用结果
    """
    # 这个函数现在应该通过MCP客户端调用真正的MCP服务器
    # 这里返回一个占位符响应，表示需要通过MCP协议调用
    return {
        "success": False,
        "error": f"请通过MCP客户端调用工具: {tool_name}",
        "available_tools": [
            "get_patient_record",
            "get_emr_page_context",
            "search_patients_by_symptoms",
            "get_medical_history",
            "get_treatment_plan",
            "get_available_patients",
            "open_patient_record"
        ]
    }


def get_available_patients() -> List[str]:
    """获取可用患者列表（兼容现有接口）"""
    # 这个函数现在应该通过MCP客户端调用真正的MCP服务器
    return []


__all__ = ["call_mcp_tool", "get_available_patients"]
