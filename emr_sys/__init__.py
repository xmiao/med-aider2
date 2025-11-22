"""
EMR系统模块
提供完整的EMR系统功能，包括MCP服务器、HTTP API服务和数据管理
"""

__version__ = "1.0.0"
__author__ = "Med-Aider2 Team"

# from .core.emr_server import MCPEMRServer  # 暂时注释掉，避免mcp包依赖问题
from .core.emr_tools import MCPEMRTools
from .services.emr_service import EMRService
from .services.simple_emr_service import SimpleEMRService
from .client.emr_client import EMRClient
from .integration.emr_integration import EMRIntegration
from .mcp_server import MCPEMRServerLauncher

__all__ = [
    # "MCPEMRServer",  # 暂时注释掉，避免mcp包依赖问题
    "MCPEMRTools", 
    "EMRService",
    "SimpleEMRService",
    "EMRClient",
    "EMRIntegration",
    "MCPEMRServerLauncher"
]
