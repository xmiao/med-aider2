"""
EMR系统服务模块
提供HTTP API服务和简化的EMR服务
"""

from .emr_service import EMRService
from .simple_emr_service import SimpleEMRService

__all__ = [
    "EMRService",
    "SimpleEMRService"
]
