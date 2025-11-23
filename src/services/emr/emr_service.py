"""
通过EMR API获得工具
"""

import logging
import os
from typing import Dict, Any
from urllib.parse import urljoin

import requests

logger = logging.getLogger(__name__)


class EMRService():
    """统一的EMR服务实现"""

    def __init__(self, base_url: str = None, timeout: int = 30, max_retries: int = 3, retry_delay: float = 1.0):
        """
        初始化EMR服务
        
        Args:
            base_url: EMR服务基础URL
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            retry_delay: 重试延迟时间（秒）
        """
        if base_url is None:
            base_url = os.getenv('EMR_SERVICE_URL', 'http://localhost:8001')

        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.session = requests.Session()
        self._session_cache = {}  # 会话缓存

        # 设置默认请求头
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'Med-Aider2-EMR-Service/1.0.0'
        })

    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        try:
            response = self.session.get(
                urljoin(self.base_url, '/health'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"EMR服务健康检查失败: {str(e)}")
            return {
                "status": "unhealthy",
                "error": f"连接EMR服务失败: {str(e)}"
            }

    def is_service_available(self) -> bool:
        """检查EMR服务是否可用"""
        try:
            health = self.health_check()
            return health.get('status') == 'healthy'
        except Exception:
            return False

    def enhance_message_with_emr_context(self, message: str, session_id: str) -> str:
        """
        在第一次对话时自动导入EMR环境信息
        
        Args:
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            增强后的消息，包含EMR环境信息
        """
        logger.info(f"为会话 {session_id} 自动导入EMR环境信息...")

        try:
            # 1. 获取可用患者列表
            available_patients = self.get_available_patients()
            if not available_patients:
                logger.warning("没有可用的患者记录")
                return message

            # 2. 获取第一个患者的完整信息作为默认上下文
            default_patient_id = available_patients[0]

            # 3. 获取患者记录
            patient_result = self.get_patient_record(default_patient_id)
            if not patient_result.get("success"):
                logger.warning(f"获取患者记录失败: {patient_result.get('error')}")
                return message

            patient_record = patient_result["record"]

            # 4. 获取EMR页面上下文
            emr_context_result = self.get_emr_context(default_patient_id, "overview")
            emr_context = emr_context_result.get("context", {}) if emr_context_result.get("success") else {}

            # 5. 构建增强的消息
            enhanced_message = f"""
## 📋 当前EMR系统状态：

### 👤 当前患者信息：
- **患者ID**: {default_patient_id}
- **姓名**: {patient_record.get('name', '未知')}
- **年龄**: {patient_record.get('age', '未知')}
- **性别**: {patient_record.get('gender', '未知')}
- **主诉**: {patient_record.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {patient_record.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📄 当前EMR页面：
- **页面类型**: {emr_context.get('current_page', '患者概览')}
- **活跃警报**: {', '.join(emr_context.get('active_alerts', [])) if emr_context.get('active_alerts') else '无'}

### 🔍 患者关键信息：
- **生命体征**: {patient_record.get('current_visit', {}).get('vital_signs', {})}
- **实验室结果**: {patient_record.get('current_visit', {}).get('lab_results', {})}
- **当前症状**: {', '.join(patient_record.get('current_visit', {}).get('symptoms', [])) if patient_record.get('current_visit', {}).get('symptoms') else '无'}

### 📊 系统状态：
- **可用患者总数**: {len(available_patients)}
- **当前会话**: {session_id}
- **数据来源**: 独立EMR服务

---

**用户问题**: {message}

请基于以上EMR系统状态和患者信息，进行临床推理分析。
"""

            logger.info(f"成功导入EMR环境信息，患者: {patient_record.get('name')} (ID: {default_patient_id})")
            return enhanced_message

        except Exception as e:
            logger.error(f"导入EMR环境信息失败: {str(e)}")
            return message

    def get_available_tools(self) -> Dict[str, Any]:
        """
        获取可用的EMR工具列表
        
        从EMR服务器获取工具列表，如果服务器不可用则返回默认工具列表
        
        Returns:
            包含工具信息的字典
        """
        try:
            # 尝试从EMR服务器获取工具列表
            response = self.session.get(
                urljoin(self.base_url, '/mcp/tools'),
                timeout=self.timeout
            )
            response.raise_for_status()
            tools_data = response.json()

            if tools_data.get('available', False):
                logger.info(f"成功从EMR服务器获取 {tools_data.get('count', 0)} 个工具")
                return {
                    "success": True,
                    "tools": tools_data.get('tools', []),
                    "total_tools": tools_data.get('count', 0),
                    "service_name": "Med-Aider2 EMR Service",
                    "version": "2.0.0",
                    "source": "emr_server"
                }
            else:
                logger.warning("EMR服务器返回工具列表不可用，使用默认工具列表")
                return self._get_default_tools()

        except requests.exceptions.RequestException as e:
            logger.warning(f"无法从EMR服务器获取工具列表: {str(e)}，使用默认工具列表")
            return self._get_default_tools()
        except Exception as e:
            logger.error(f"获取工具列表时发生未知错误: {str(e)}，使用默认工具列表")
            return []


# 全局EMR服务实例
_emr_service_instance = None


def get_emr_service(base_url: str = None) -> EMRService:
    """获取EMR服务实例"""
    global _emr_service_instance

    if _emr_service_instance is None:
        _emr_service_instance = EMRService(base_url=base_url)

    return _emr_service_instance


# 全局EMR服务实例
emr_service = get_emr_service()
