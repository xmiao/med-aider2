"""
EMR服务客户端
用于与独立EMR服务进行通信
"""

import json
import logging
import requests
from typing import Dict, Any, List, Optional
from urllib.parse import urljoin

logger = logging.getLogger(__name__)


class EMRClient:
    """EMR服务客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8001", timeout: int = 30):
        """
        初始化EMR客户端
        
        Args:
            base_url: EMR服务基础URL
            timeout: 请求超时时间（秒）
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.session = requests.Session()
        
        # 设置默认请求头
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'Med-Aider2-EMR-Client/1.0.0'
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
    
    def get_available_patients(self) -> Dict[str, Any]:
        """获取可用患者列表"""
        try:
            response = self.session.get(
                urljoin(self.base_url, '/patients'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取患者列表失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取患者列表失败: {str(e)}"
            }
    
    def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者完整病历"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取患者记录失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取患者记录失败: {str(e)}"
            }
    
    def get_emr_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
        """获取EMR页面上下文"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}/context'),
                params={'page_type': page_type},
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取EMR上下文失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取EMR上下文失败: {str(e)}"
            }
    
    def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """根据症状搜索患者"""
        try:
            response = self.session.post(
                urljoin(self.base_url, '/patients/search'),
                json=symptoms,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"搜索患者失败: {str(e)}")
            return {
                "success": False,
                "error": f"搜索患者失败: {str(e)}"
            }
    
    def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """获取患者病史"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}/history'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取病史失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取病史失败: {str(e)}"
            }
    
    def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """获取患者治疗计划"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}/treatment'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取治疗计划失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取治疗计划失败: {str(e)}"
            }
    
    def get_lab_results(self, patient_id: str) -> Dict[str, Any]:
        """获取患者实验室结果"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}/labs'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取实验室结果失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取实验室结果失败: {str(e)}"
            }
    
    def get_medications(self, patient_id: str) -> Dict[str, Any]:
        """获取患者药物信息"""
        try:
            response = self.session.get(
                urljoin(self.base_url, f'/patients/{patient_id}/medications'),
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取药物信息失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取药物信息失败: {str(e)}"
            }
    
    def is_service_available(self) -> bool:
        """检查EMR服务是否可用"""
        try:
            health = self.health_check()
            return health.get('status') == 'healthy'
        except Exception:
            return False


# 全局EMR客户端实例
_emr_client_instance = None


def get_emr_client(base_url: str = None) -> EMRClient:
    """获取EMR客户端实例"""
    global _emr_client_instance
    
    if _emr_client_instance is None:
        if base_url is None:
            # 从环境变量获取配置
            import os
            base_url = os.getenv('EMR_SERVICE_URL', 'http://localhost:8001')
        
        _emr_client_instance = EMRClient(base_url=base_url)
    
    return _emr_client_instance


def call_emr_service(endpoint: str, method: str = 'GET', **kwargs) -> Dict[str, Any]:
    """
    调用EMR服务API
    
    Args:
        endpoint: API端点
        method: HTTP方法
        **kwargs: 请求参数
        
    Returns:
        API响应
    """
    client = get_emr_client()
    
    try:
        url = urljoin(client.base_url, endpoint)
        
        if method.upper() == 'GET':
            response = client.session.get(url, params=kwargs, timeout=client.timeout)
        elif method.upper() == 'POST':
            response = client.session.post(url, json=kwargs, timeout=client.timeout)
        else:
            return {
                "success": False,
                "error": f"不支持的HTTP方法: {method}"
            }
        
        response.raise_for_status()
        return response.json()
        
    except requests.exceptions.RequestException as e:
        logger.error(f"调用EMR服务失败 {endpoint}: {str(e)}")
        return {
            "success": False,
            "error": f"调用EMR服务失败: {str(e)}"
        }


# 兼容性函数，保持与现有代码的兼容
def get_available_patients() -> List[str]:
    """获取可用患者列表（兼容现有接口）"""
    client = get_emr_client()
    result = client.get_available_patients()
    
    if result.get('success'):
        return result.get('patients', [])
    else:
        logger.warning(f"获取患者列表失败: {result.get('error')}")
        return []


def call_mcp_tool(tool_name: str, **kwargs) -> Dict[str, Any]:
    """
    调用MCP工具（兼容现有接口）
    
    Args:
        tool_name: 工具名称
        **kwargs: 工具参数
        
    Returns:
        工具调用结果
    """
    client = get_emr_client()
    
    try:
        if tool_name == "get_patient_record":
            return client.get_patient_record(kwargs.get('patient_id'))
        elif tool_name == "get_emr_page_context":
            return client.get_emr_context(
                kwargs.get('patient_id'),
                kwargs.get('page_type', 'overview')
            )
        elif tool_name == "search_patients_by_symptoms":
            return client.search_patients_by_symptoms(kwargs.get('symptoms', []))
        elif tool_name == "get_medical_history":
            return client.get_medical_history(kwargs.get('patient_id'))
        elif tool_name == "get_treatment_plan":
            return client.get_treatment_plan(kwargs.get('patient_id'))
        else:
            return {
                "success": False,
                "error": f"未知工具: {tool_name}",
                "available_tools": [
                    "get_patient_record",
                    "get_emr_page_context",
                    "search_patients_by_symptoms",
                    "get_medical_history",
                    "get_treatment_plan"
                ]
            }
    except Exception as e:
        logger.error(f"调用EMR工具失败 {tool_name}: {str(e)}")
        return {
            "success": False,
            "error": f"工具调用异常: {str(e)}"
        }


if __name__ == "__main__":
    # 测试EMR客户端
    import sys
    
    client = get_emr_client()
    
    print("🧪 测试EMR客户端连接...")
    
    # 健康检查
    health = client.health_check()
    print(f"✅ 健康检查: {health}")
    
    if health.get('status') == 'healthy':
        # 获取患者列表
        patients = client.get_available_patients()
        print(f"✅ 患者列表: {patients}")
        
        if patients.get('success') and patients.get('patients'):
            # 获取第一个患者的信息
            patient_id = patients['patients'][0]
            record = client.get_patient_record(patient_id)
            print(f"✅ 患者记录: {record.get('success', False)}")
            
            # 获取EMR上下文
            context = client.get_emr_context(patient_id)
            print(f"✅ EMR上下文: {context.get('success', False)}")
    else:
        print("❌ EMR服务不可用")
        sys.exit(1)
