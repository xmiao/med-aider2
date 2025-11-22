"""
MCP工具模块 - 提供对EMR系统MCP工具的访问

此模块通过RESTful API调用独立的EMR服务，
以保持与现有代码的兼容性。
"""

from src.services.emr_client import call_mcp_tool, get_available_patients

__all__ = ["call_mcp_tool", "get_available_patients"]
