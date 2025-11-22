"""
EMR系统模块
提供完整的EMR系统功能，包括MCP服务器、HTTP API服务和数据管理
"""

__version__ = "1.0.0"
__author__ = "Med-Aider2 Team"

# 只导入实际存在的模块
from .core.emr_tools import MCPEMRTools

__all__ = [
    "MCPEMRTools"
]
