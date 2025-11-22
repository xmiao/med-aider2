"""
EMR系统核心模块
提供EMR系统的核心功能，包括MCP服务器和工具类
"""

from .emr_server import MCPEMRServer
from .emr_tools import MCPEMRTools

__all__ = [
    "MCPEMRServer",
    "MCPEMRTools"
]
