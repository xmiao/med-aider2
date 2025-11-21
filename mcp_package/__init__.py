"""
Med-Aider2 MCP Package
符合Model Context Protocol标准的EMR系统工具包
"""

__version__ = "1.0.0"
__author__ = "Med-Aider2 Team"
__description__ = "基于Model Context Protocol的EMR系统工具包"

from .emr_server import EMRServer
from .tools import list_tools, call_tool

__all__ = ["EMRServer", "list_tools", "call_tool"]
