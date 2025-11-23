"""
EMR系统模块
提供完整的EMR系统功能，包括MCP服务器、HTTP API服务和数据管理
"""

__version__ = "1.0.0"
__author__ = "Med-Aider2 Team"

try:
    from .core.emr_tools import EMRTools
    EMRTOOLS_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  EMRTools依赖未完全安装: {e}")
    print("💡 部分功能可能受限，如需完整功能请安装MCP依赖")
    EMRTOOLS_AVAILABLE = False
    
    # 创建占位符类
    class EMRTools:
        def __init__(self, *args, **kwargs):
            pass
        
        def get_available_patients(self):
            return []

__all__ = [
    "EMRTools"
]
