"""
EMR系统核心模块
提供EMR系统的核心功能，包括MCP服务器和工具类
"""

# from .emr_server import MCPEMRServer  # 暂时注释掉，避免mcp包依赖问题
from .emr_tools import MCPEMRTools

__all__ = [
    # "MCPEMRServer",  # 暂时注释掉，避免mcp包依赖问题
    "MCPEMRTools"
]
