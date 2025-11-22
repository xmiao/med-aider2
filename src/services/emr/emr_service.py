"""
统一的EMR服务实现
整合原有的EMR客户端和集成服务功能
"""

import json
import logging
import requests
import os
from typing import Dict, Any, List, Optional
from urllib.parse import urljoin

from src.interfaces.emr import EMRInterface, EMRIntegrationInterface
from src.utils.helpers import get_patient_id_by_name

logger = logging.getLogger(__name__)


class EMRService(EMRInterface, EMRIntegrationInterface):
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
    
    def get_available_patients(self) -> List[str]:
        """获取可用患者列表"""
        try:
            response = self.session.get(
                urljoin(self.base_url, '/patients'),
                timeout=self.timeout
            )
            response.raise_for_status()
            result = response.json()
            
            if result.get('success'):
                return result.get('patients', [])
            else:
                logger.warning(f"获取患者列表失败: {result.get('error')}")
                return []
                
        except requests.exceptions.RequestException as e:
            logger.error(f"获取患者列表失败: {str(e)}")
            return []
    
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
    
    def get_emr_page_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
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
            logger.error(f"获取EMR页面上下文失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取EMR页面上下文失败: {str(e)}"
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
    
    def get_patient_lab_results(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者实验室结果"""
        try:
            available_patients = self.get_available_patients()
            patient_id = get_patient_id_by_name(patient_name, available_patients)
            
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            # 获取实验室结果
            emr_context = self.get_emr_context(patient_id, "labs")
            patient_result = self.get_patient_record(patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "error": f"获取患者信息失败: {patient_result.get('error')}"
                }
            
            patient_record = patient_result["record"]
            lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
            context = emr_context.get("context", {}) if emr_context.get("success") else {}
            
            return {
                "success": True,
                "patient_name": patient_record.get('name'),
                "lab_results": lab_results,
                "trend_analysis": context.get('trend_analysis', {}),
                "pending_tests": context.get('pending_tests', [])
            }
            
        except Exception as e:
            logger.error(f"获取实验室结果失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": f"处理实验室结果失败: {str(e)}"
            }
    
    def get_patient_medications(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者药物信息"""
        try:
            available_patients = self.get_available_patients()
            patient_id = get_patient_id_by_name(patient_name, available_patients)
            
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.get_patient_record(patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "error": f"获取患者信息失败: {patient_result.get('error')}"
                }
            
            patient_record = patient_result["record"]
            medications = patient_record.get('current_visit', {}).get('medications', [])
            allergies = patient_record.get('allergies', [])
            
            return {
                "success": True,
                "patient_name": patient_record.get('name'),
                "current_medications": medications,
                "allergies": allergies
            }
            
        except Exception as e:
            logger.error(f"获取药物信息失败: {str(e)}")
            return {
                "success": False,
                "error": f"处理药物信息失败: {str(e)}"
            }
    
    def get_patient_history(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者病史"""
        try:
            available_patients = self.get_available_patients()
            patient_id = get_patient_id_by_name(patient_name, available_patients)
            
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.get_patient_record(patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "error": f"获取患者信息失败: {patient_result.get('error')}"
                }
            
            patient_record = patient_result["record"]
            medical_history = patient_record.get('medical_history', {})
            chronic_conditions = medical_history.get('conditions', [])
            surgeries = medical_history.get('surgeries', [])
            
            return {
                "success": True,
                "patient_name": patient_record.get('name'),
                "chronic_conditions": chronic_conditions,
                "surgeries": surgeries,
                "medical_history": medical_history
            }
            
        except Exception as e:
            logger.error(f"获取病史失败: {str(e)}")
            return {
                "success": False,
                "error": f"处理病史失败: {str(e)}"
            }
    
    def get_patient_treatment_plan(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者治疗计划"""
        try:
            available_patients = self.get_available_patients()
            patient_id = get_patient_id_by_name(patient_name, available_patients)
            
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.get_patient_record(patient_id)
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "error": f"获取患者信息失败: {patient_result.get('error')}"
                }
            
            patient_record = patient_result["record"]
            assessment = patient_record.get('assessment', {})
            treatment_plan = patient_record.get('treatment_plan', {})
            
            return {
                "success": True,
                "patient_name": patient_record.get('name'),
                "assessment": assessment,
                "treatment_plan": treatment_plan
            }
            
        except Exception as e:
            logger.error(f"获取治疗计划失败: {str(e)}")
            return {
                "success": False,
                "error": f"处理治疗计划失败: {str(e)}"
            }


    def get_available_tools(self) -> Dict[str, Any]:
        """
        获取可用的EMR工具列表
        
        Returns:
            包含工具信息的字典
        """
        tools = [
            {
                "name": "get_patient_record",
                "description": "获取患者完整病历信息",
                "parameters": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID (例如: P001, P002)",
                        "required": True
                    }
                }
            },
            {
                "name": "get_emr_page_context",
                "description": "获取EMR页面上下文信息",
                "parameters": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID",
                        "required": True
                    },
                    "page_type": {
                        "type": "string",
                        "description": "页面类型: current, overview, labs, medications",
                        "default": "current",
                        "required": False
                    }
                }
            },
            {
                "name": "search_patients_by_symptoms",
                "description": "根据症状搜索匹配的患者",
                "parameters": {
                    "symptoms": {
                        "type": "array",
                        "description": "症状列表",
                        "required": True
                    }
                }
            },
            {
                "name": "get_medical_history",
                "description": "获取患者详细病史信息",
                "parameters": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID",
                        "required": True
                    }
                }
            },
            {
                "name": "get_treatment_plan",
                "description": "获取患者治疗计划",
                "parameters": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID",
                        "required": True
                    }
                }
            },
            {
                "name": "get_available_patients",
                "description": "获取可用的患者列表",
                "parameters": {}
            },
            {
                "name": "open_patient_record",
                "description": "根据患者姓名打开患者病历",
                "parameters": {
                    "patient_name": {
                        "type": "string",
                        "description": "患者姓名 (例如: 黎明, 曾丽)",
                        "required": True
                    }
                }
            }
        ]
        
        return {
            "success": True,
            "tools": tools,
            "total_tools": len(tools),
            "service_name": "Med-Aider2 EMR Service",
            "version": "2.0.0"
        }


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
