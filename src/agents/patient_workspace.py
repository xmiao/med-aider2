"""
患者工作空间模块
提供灵活的患者数据管理，支持完整的数据空间更新和会话数据源集成
"""

import json
import logging
from dataclasses import dataclass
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

    async def update_patient_data(self, patient_id: str, data_type: str,
                                  new_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        更新患者数据，动态更新工作空间
        
        Args:
            patient_id: 患者ID
            data_type: 数据类型 (basic_info, medical_history, current_status, etc.)
            new_data: 新数据
            
        Returns:
            更新结果
        """
        logger.info(f"🔄 更新患者 {patient_id} 的 {data_type} 数据...")

        try:
            # 根据数据类型更新相应字段
            self._update_patient_field(patient_data, data_type, new_data)

            # 更新最后修改时间
            patient_data.last_updated = datetime.now().isoformat()

            logger.info(f"✅ 成功更新患者 {patient_id} 的 {data_type} 数据")

            return {
                "success": True,
                "patient_id": patient_id,
                "data_type": data_type,
                "last_updated": patient_data.last_updated,
                "message": f"已成功更新患者 {patient_data.name} 的 {data_type} 数据"
            }

        except Exception as e:
            logger.error(f"❌ 更新患者 {patient_id} 的 {data_type} 数据失败: {e}")
            return {
                "success": False,
                "error": f"更新患者数据失败: {e}"
            }

# 全局患者工作空间实例
patient_workspace_instance = PatientWorkspace()


async def test_patient_workspace():
    """测试患者工作空间功能"""
    print("🧪 开始测试 PatientWorkspace...")

    # 创建测试实例
    workspace = PatientWorkspace()

if __name__ == "__main__":
    import asyncio
