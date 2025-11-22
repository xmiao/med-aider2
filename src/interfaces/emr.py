"""
EMR系统接口定义
定义与EMR系统交互的标准接口
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any


class EMRInterface(ABC):
    """EMR系统抽象接口"""
    
    @abstractmethod
    def get_available_patients(self) -> List[str]:
        """获取可用患者列表"""
        pass
    
    @abstractmethod
    def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者完整病历"""
        pass
    
    @abstractmethod
    def get_emr_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
        """获取EMR页面上下文"""
        pass
    
    @abstractmethod
    def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """根据症状搜索患者"""
        pass
    
    @abstractmethod
    def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """获取患者病史"""
        pass
    
    @abstractmethod
    def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """获取患者治疗计划"""
        pass
    
    @abstractmethod
    def get_lab_results(self, patient_id: str) -> Dict[str, Any]:
        """获取患者实验室结果"""
        pass
    
    @abstractmethod
    def get_medications(self, patient_id: str) -> Dict[str, Any]:
        """获取患者药物信息"""
        pass
    
    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        pass
    
    @abstractmethod
    def is_service_available(self) -> bool:
        """检查服务是否可用"""
        pass


class EMRIntegrationInterface(ABC):
    """EMR集成管理器接口"""
    
    @abstractmethod
    def enhance_message_with_emr_context(self, message: str, session_id: str) -> str:
        """在第一次对话时自动导入EMR环境信息"""
        pass
    
    @abstractmethod
    def get_patient_lab_results(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者实验室结果"""
        pass
    
    @abstractmethod
    def get_patient_medications(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者药物信息"""
        pass
    
    @abstractmethod
    def get_patient_history(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者病史"""
        pass
    
    @abstractmethod
    def get_patient_treatment_plan(self, patient_name: str = None) -> Dict[str, Any]:
        """获取患者治疗计划"""
        pass
