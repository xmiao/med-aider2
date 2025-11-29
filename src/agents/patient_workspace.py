"""
患者工作空间模块
提供灵活的患者数据管理，支持完整的数据空间更新和会话数据源集成
"""

import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

@dataclass
class PatientData:
    """患者数据结构"""
    patient_id: str
    name: str
    age: int
    gender: str
    medical_history: Dict[str, Any]
    current_visit: Dict[str, Any]
    assessment: Dict[str, Any]
    treatment_plan: Dict[str, Any]
    emr_context: Dict[str, Any]
    last_updated: str
    data_sources: List[str]

class PatientWorkspace:
    """
    患者工作空间管理类
    
    功能：
    - 在打开患者时，完整更新患者的数据空间
    - 在增加患者数据时，可以更新这个空间
    - 在会话时，患者的数据空间作为数据源来进行
    - 配合 langchain 使用，增强 reasoning_chain
    """

    def __init__(self, emr_client=None):
        """初始化患者工作空间"""
        self.emr_client = emr_client
        self.current_patient: Optional[PatientData] = None
        self.workspace_data: Dict[str, Any] = {}

    def clear(self) -> Dict[str, Any]:
        """
        清空患者工作空间
        
        Returns:
            清空结果
        """
        logger.info("🧹 清空患者工作空间...")
        self.current_patient = None
        self.workspace_data = {}
        
        return {
            "cmd": "clear",
            "success": True,
            "message": "患者工作空间已清空",
            "timestamp": datetime.now().isoformat()
        }

    async def update(self, data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        更新患者工作空间
        
        Args:
            data: 更新数据
            
        Returns:
            更新结果
        """
        logger.info(f"🔄 更新患者的工作空间...")

        try:
            # 如果提供了数据，直接更新
            if data:
                self.workspace_data.update(data)
                self.workspace_data["last_updated"] = datetime.now().isoformat()

                # 同时更新当前患者对象
                if self.current_patient:
                    for key, value in data.items():
                        if hasattr(self.current_patient, key):
                            setattr(self.current_patient, key, value)

            logger.info(f"✅ 成功更新患者的工作空间")
            
            return {
                "cmd": "update",
                "success": True,
                "data": self.workspace_data,
                "message": f"已成功更新患者的工作空间",
                "timestamp": self.workspace_data.get("last_updated")
            }

        except Exception as e:
            logger.error(f"❌ 更新患者的工作空间失败: {e}")
            return {
                "cmd": "update",
                "success": False,
                "error": f"更新患者工作空间失败: {e}",
                "timestamp": datetime.now().isoformat()
            }

    def show(self) -> Dict[str, Any]:
        """
        显示当前工作空间数据
        
        Returns:
            工作空间数据
        """
        logger.info("📋 显示患者工作空间数据...")
        
        return {
            "cmd": "show",
            "success": True,
            "data": self.workspace_data,
            "message": "当前患者工作空间数据",
            "timestamp": datetime.now().isoformat()
        }

    def structure(self) -> Dict[str, Any]:
        """
        显示工作空间数据结构
        
        Returns:
            数据结构信息
        """
        logger.info("📊 显示患者工作空间数据结构...")
        
        structure_info = {
            "patient_id": "string - 患者ID",
            "name": "string - 患者姓名",
            "age": "int - 患者年龄",
            "gender": "string - 患者性别",
            "medical_history": "dict - 病史信息",
            "current_visit": "dict - 当前就诊信息",
            "assessment": "dict - 评估信息",
            "treatment_plan": "dict - 治疗方案",
            "emr_context": "dict - EMR上下文",
            "last_updated": "string - 最后更新时间",
            "data_sources": "list - 数据来源"
        }
        
        return {
            "cmd": "structure",
            "success": True,
            "structure": structure_info,
            "current_data_keys": list(self.workspace_data.keys()) if self.workspace_data else [],
            "message": "患者工作空间数据结构",
            "timestamp": datetime.now().isoformat()
        }

    def get_current_patient(self) -> Optional[PatientData]:
        """获取当前患者数据"""
        return self.current_patient

    async def open_patient(self, patient_id: str) -> Dict[str, Any]:
        """
        打开患者记录并更新工作空间
        
        Args:
            patient_id: 患者ID
            
        Returns:
            打开结果
        """
        logger.info(f"🔄 打开患者: {patient_id}")
        
        try:
            if not self.emr_client:
                return {
                    "success": False,
                    "error": "EMR客户端未初始化",
                    "timestamp": datetime.now().isoformat()
                }

            # 获取患者记录
            patient_record = await self.emr_client.get_patient_record(patient_id)
            
            if not patient_record.get("success"):
                return {
                    "success": False,
                    "error": f"获取患者记录失败: {patient_record.get('error', '未知错误')}",
                    "timestamp": datetime.now().isoformat()
                }

            # 提取患者数据
            record_data = patient_record.get("record", {})
            
            # 创建患者数据对象 - 直接从record_data中提取信息
            self.current_patient = PatientData(
                patient_id=patient_id,
                name=record_data.get("name", "未知"),
                age=record_data.get("age", 0),
                gender=record_data.get("gender", "未知"),
                medical_history=record_data.get("medical_history", {}),
                current_visit=record_data.get("current_visit", {}),
                assessment=record_data.get("assessment", {}),
                treatment_plan=record_data.get("treatment_plan", {}),
                emr_context=record_data.get("emr_context", {}),
                last_updated=datetime.now().isoformat(),
                data_sources=[f"emr:{patient_id}"]
            )

            # 更新工作空间数据
            self.workspace_data = {
                "patient_id": self.current_patient.patient_id,
                "name": self.current_patient.name,
                "age": self.current_patient.age,
                "gender": self.current_patient.gender,
                "medical_history": self.current_patient.medical_history,
                "current_visit": self.current_patient.current_visit,
                "assessment": self.current_patient.assessment,
                "treatment_plan": self.current_patient.treatment_plan,
                "emr_context": self.current_patient.emr_context,
                "last_updated": self.current_patient.last_updated,
                "data_sources": self.current_patient.data_sources
            }

            logger.info(f"✅ 成功打开患者: {self.current_patient.name} (ID: {patient_id})")
            
            return {
                "success": True,
                "patient_id": patient_id,
                "patient_name": self.current_patient.name,
                "message": f"成功打开患者 {self.current_patient.name}",
                "timestamp": self.current_patient.last_updated
            }

        except Exception as e:
            logger.error(f"❌ 打开患者失败: {e}")
            return {
                "success": False,
                "error": f"打开患者失败: {e}",
                "timestamp": datetime.now().isoformat()
            }

    def get_patient_context_for_llm(self) -> str:
        """
        获取当前患者的上下文信息用于LLM
        
        Returns:
            患者上下文信息字符串
        """
        if not self.current_patient:
            return "当前没有打开的患者。请先打开患者记录。"

        context_parts = []
        
        # 基本信息
        context_parts.append(f"患者基本信息:")
        context_parts.append(f"- 姓名: {self.current_patient.name}")
        context_parts.append(f"- 年龄: {self.current_patient.age}")
        context_parts.append(f"- 性别: {self.current_patient.gender}")
        context_parts.append(f"- 患者ID: {self.current_patient.patient_id}")

        # 当前就诊信息
        current_visit = self.current_patient.current_visit
        if current_visit:
            context_parts.append(f"\n当前就诊信息:")
            if current_visit.get("chief_complaint"):
                context_parts.append(f"- 主诉: {current_visit['chief_complaint']}")
            if current_visit.get("symptoms"):
                context_parts.append(f"- 症状: {', '.join(current_visit['symptoms'])}")
            if current_visit.get("vital_signs"):
                context_parts.append(f"- 生命体征: {current_visit['vital_signs']}")

        # 病史信息
        medical_history = self.current_patient.medical_history
        if medical_history:
            context_parts.append(f"\n病史信息:")
            if medical_history.get("chronic_conditions"):
                context_parts.append(f"- 慢性疾病: {', '.join(medical_history['chronic_conditions'])}")
            if medical_history.get("allergies"):
                context_parts.append(f"- 过敏史: {', '.join(medical_history['allergies'])}")
            if medical_history.get("surgeries"):
                context_parts.append(f"- 手术史: {', '.join(medical_history['surgeries'])}")

        # 评估信息
        assessment = self.current_patient.assessment
        if assessment:
            context_parts.append(f"\n评估信息:")
            if assessment.get("primary_diagnosis"):
                context_parts.append(f"- 初步诊断: {assessment['primary_diagnosis']}")
            if assessment.get("differential_diagnosis"):
                context_parts.append(f"- 鉴别诊断: {', '.join(assessment['differential_diagnosis'])}")

        # 治疗方案
        treatment_plan = self.current_patient.treatment_plan
        if treatment_plan:
            context_parts.append(f"\n治疗方案:")
            if treatment_plan.get("medications"):
                context_parts.append(f"- 药物: {', '.join(treatment_plan['medications'])}")
            if treatment_plan.get("procedures"):
                context_parts.append(f"- 治疗措施: {', '.join(treatment_plan['procedures'])}")

        return "\n".join(context_parts)

# 全局患者工作空间实例

patient_workspace_instance = PatientWorkspace()
