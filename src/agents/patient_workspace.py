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

# 全局患者工作空间实例
patient_workspace_instance = PatientWorkspace()

async def test_patient_workspace():
    """测试患者工作空间功能"""
    print("🧪 开始测试 PatientWorkspace...")

    # 创建测试实例
    workspace = PatientWorkspace()

    # 测试清空功能
    print("\n1. 测试清空功能:")
    result = workspace.clear()
    print(f"清空结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 测试更新功能
    print("\n2. 测试更新功能:")
    update_data = {
        "patient_id": "P001",
        "name": "张三",
        "age": 45,
        "gender": "男",
        "medical_history": {
            "高血压": "5年",
            "糖尿病": "2年"
        },
        "current_visit": {
            "主诉": "胸闷、气短3天",
            "就诊时间": "2025-11-29"
        }
    }
    result = await workspace.update(update_data)
    print(f"更新结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 测试显示功能
    print("\n3. 测试显示功能:")
    result = workspace.show()
    print(f"显示结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 测试结构功能
    print("\n4. 测试结构功能:")
    result = workspace.structure()
    print(f"结构结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 测试数据更新功能
    print("\n5. 测试数据更新功能:")
    new_assessment = {
        "assessment": {
            "初步诊断": "冠心病可能",
            "建议检查": ["心电图", "心脏彩超", "血脂检查"]
        }
    }
    result = await workspace.update(new_assessment)
    print(f"数据更新结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 再次显示更新后的数据
    print("\n6. 更新后显示:")
    result = workspace.show()
    print(f"更新后数据: {json.dumps(result, ensure_ascii=False, indent=2)}")

    print("\n✅ 测试完成!")


if __name__ == "__main__":
    import asyncio

