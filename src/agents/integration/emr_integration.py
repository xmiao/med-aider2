"""
EMR集成模块
负责与EMR系统的交互和上下文增强

提供标准化的EMR系统对接接口，支持：
- 患者数据查询
- EMR页面上下文获取  
- 自动上下文增强
- 错误处理和重试机制
"""

import logging
import time
from typing import Dict, Any, Optional, List
from src.services.emr_client import get_emr_client

logger = logging.getLogger(__name__)


class EMRIntegration:
    """EMR集成管理器
    
    提供与第三方EMR系统对接的标准接口，支持患者数据查询、
    EMR页面上下文获取、自动上下文增强等功能。
    """
    
    def __init__(self, max_retries: int = 3, retry_delay: float = 1.0):
        """
        初始化EMR集成管理器
        
        Args:
            max_retries: 最大重试次数
            retry_delay: 重试延迟时间（秒）
        """
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._session_cache = {}  # 会话缓存
        self.emr_client = get_emr_client()
    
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
            patients_result = self.emr_client.get_available_patients()
            if not patients_result.get("success"):
                logger.warning(f"获取患者列表失败: {patients_result.get('error')}")
                return message
            
            available_patients = patients_result.get("patients", [])
            if not available_patients:
                logger.warning("没有可用的患者记录")
                return message
            
            # 2. 获取第一个患者的完整信息作为默认上下文
            default_patient_id = available_patients[0]
            
            # 3. 获取患者记录
            patient_result = self.emr_client.get_patient_record(default_patient_id)
            if not patient_result.get("success"):
                logger.warning(f"获取患者记录失败: {patient_result.get('error')}")
                return message
            
            patient_record = patient_result["record"]
            
            # 4. 获取EMR页面上下文
            emr_context_result = self.emr_client.get_emr_context(default_patient_id, "overview")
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
            patient_id = self._get_patient_id_by_name(patient_name)
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            # 获取实验室结果
            emr_context = self.emr_client.get_emr_context(patient_id, "labs")
            patient_result = self.emr_client.get_patient_record(patient_id)
            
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
            patient_id = self._get_patient_id_by_name(patient_name)
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.emr_client.get_patient_record(patient_id)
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
            patient_id = self._get_patient_id_by_name(patient_name)
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.emr_client.get_patient_record(patient_id)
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
            patient_id = self._get_patient_id_by_name(patient_name)
            if not patient_id:
                return {
                    "success": False,
                    "error": f"未找到患者: {patient_name or '当前患者'}"
                }
            
            patient_result = self.emr_client.get_patient_record(patient_id)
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
    
    def search_patients_by_symptoms(self, symptoms: list) -> Dict[str, Any]:
        """根据症状搜索患者"""
        try:
            if not symptoms:
                return {
                    "success": False,
                    "error": "请提供症状列表"
                }
            
            result = self.emr_client.search_patients_by_symptoms(symptoms)
            return result
            
        except Exception as e:
            logger.error(f"搜索患者失败: {str(e)}")
            return {
                "success": False,
                "error": f"搜索患者失败: {str(e)}"
            }
    
    def get_emr_page_context(self, patient_id: str, page_type: str) -> Dict[str, Any]:
        """获取EMR页面上下文"""
        try:
            result = self.emr_client.get_emr_context(patient_id, page_type)
            return result
            
        except Exception as e:
            logger.error(f"获取EMR页面上下文失败: {str(e)}")
            return {
                "success": False,
                "error": f"获取EMR页面上下文失败: {str(e)}"
            }
    
    def _get_patient_id_by_name(self, patient_name: str = None) -> Optional[str]:
        """根据患者姓名获取患者ID"""
        from src.utils.helpers import get_patient_id_by_name as helper_get_patient_id
        
        patients_result = self.emr_client.get_available_patients()
        if not patients_result.get("success"):
            return None
        
        available_patients = patients_result.get("patients", [])
        if not available_patients:
            return None
        
        return helper_get_patient_id(patient_name, available_patients)
