"""
患者工作空间模块
提供灵活的患者数据管理，支持完整的数据空间更新和会话数据源集成
"""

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
        self.patient_cache: Dict[str, PatientData] = {}
        self.session_contexts: Dict[str, Dict[str, Any]] = {}

        # 数据源类型映射
        self.data_source_mapping = {
            "basic_info": ["patient_id", "name", "age", "gender"],
            "medical_history": ["medical_history"],
            "current_status": ["current_visit"],
            "assessment": ["assessment"],
            "treatment": ["treatment_plan"],
            "emr_context": ["emr_context"]
        }

    async def open_patient(self, patient_id: str, session_id: str = "default") -> Dict[str, Any]:
        """
        打开患者，完整更新患者的数据空间
        
        Args:
            patient_id: 患者ID
            session_id: 会话ID
            
        Returns:
            包含患者数据和操作结果的字典
        """
        logger.info(f"🔄 打开患者 {patient_id}，更新数据空间...")

        try:
            # 1. 从EMR获取患者记录
            patient_record = await self._fetch_patient_record(patient_id)
            if not patient_record:
                return {
                    "success": False,
                    "error": f"无法获取患者 {patient_id} 的记录",
                    "session_id": session_id
                }

            # 2. 构建患者数据结构
            patient_data = self._build_patient_data(patient_record)

            # 3. 更新当前患者和工作空间
            self.current_patient = patient_data
            self.patient_cache[patient_id] = patient_data

            # 4. 初始化会话上下文
            self._initialize_session_context(session_id, patient_data)

            # 5. 记录数据源
            data_sources = self._extract_data_sources(patient_data)

            logger.info(f"✅ 成功打开患者 {patient_id}，加载 {len(data_sources)} 个数据源")

            return {
                "success": True,
                "patient_id": patient_id,
                "patient_name": patient_data.name,
                "data_sources": data_sources,
                "last_updated": patient_data.last_updated,
                "session_id": session_id,
                "message": f"已成功打开患者 {patient_data.name} 的数据空间"
            }

        except Exception as e:
            logger.error(f"❌ 打开患者 {patient_id} 失败: {e}")
            return {
                "success": False,
                "error": f"打开患者失败: {e}",
                "session_id": session_id
            }

    async def update_patient_data(self, patient_id: str, data_type: str,
                                  new_data: Dict[str, Any], session_id: str = "default") -> Dict[str, Any]:
        """
        更新患者数据，动态更新工作空间
        
        Args:
            patient_id: 患者ID
            data_type: 数据类型 (basic_info, medical_history, current_status, etc.)
            new_data: 新数据
            session_id: 会话ID
            
        Returns:
            更新结果
        """
        logger.info(f"🔄 更新患者 {patient_id} 的 {data_type} 数据...")

        try:
            # 检查患者是否已打开
            if patient_id not in self.patient_cache:
                return {
                    "success": False,
                    "error": f"患者 {patient_id} 未打开，请先打开患者",
                    "session_id": session_id
                }

            # 获取当前患者数据
            patient_data = self.patient_cache[patient_id]

            # 根据数据类型更新相应字段
            self._update_patient_field(patient_data, data_type, new_data)

            # 更新最后修改时间
            patient_data.last_updated = datetime.now().isoformat()

            # 如果是当前患者，也更新当前患者数据
            if self.current_patient and self.current_patient.patient_id == patient_id:
                self.current_patient = patient_data

            # 更新会话上下文
            self._update_session_context(session_id, data_type, new_data)

            logger.info(f"✅ 成功更新患者 {patient_id} 的 {data_type} 数据")

            return {
                "success": True,
                "patient_id": patient_id,
                "data_type": data_type,
                "last_updated": patient_data.last_updated,
                "session_id": session_id,
                "message": f"已成功更新患者 {patient_data.name} 的 {data_type} 数据"
            }

        except Exception as e:
            logger.error(f"❌ 更新患者 {patient_id} 的 {data_type} 数据失败: {e}")
            return {
                "success": False,
                "error": f"更新患者数据失败: {e}",
                "session_id": session_id
            }

    def close_patient(self, patient_id: str, session_id: str = "default") -> Dict[str, Any]:
        """
        关闭患者，清理工作空间
        
        Args:
            patient_id: 患者ID
            session_id: 会话ID
            
        Returns:
            关闭结果
        """
        logger.info(f"🔒 关闭患者 {patient_id}...")

        try:
            if patient_id in self.patient_cache:
                patient_name = self.patient_cache[patient_id].name
                del self.patient_cache[patient_id]

                # 如果是当前患者，清空当前患者
                if self.current_patient and self.current_patient.patient_id == patient_id:
                    self.current_patient = None

                # 清理会话上下文
                if session_id in self.session_contexts:
                    session_context = self.session_contexts[session_id]
                    if session_context.get("current_patient_id") == patient_id:
                        session_context["current_patient"] = None
                        session_context["current_patient_id"] = None

                logger.info(f"✅ 成功关闭患者 {patient_id}")

                return {
                    "success": True,
                    "patient_id": patient_id,
                    "patient_name": patient_name,
                    "session_id": session_id,
                    "message": f"已关闭患者 {patient_name}"
                }
            else:
                return {
                    "success": False,
                    "error": f"患者 {patient_id} 未打开",
                    "session_id": session_id
                }

        except Exception as e:
            logger.error(f"❌ 关闭患者 {patient_id} 失败: {e}")
            return {
                "success": False,
                "error": f"关闭患者失败: {e}",
                "session_id": session_id
            }


# 全局患者工作空间实例
patient_workspace_instance = PatientWorkspace()


async def test_patient_workspace():
    """测试患者工作空间功能"""
    print("🧪 开始测试 PatientWorkspace...")

    # 创建测试实例
    workspace = PatientWorkspace()

    try:
        # 测试用例1: 打开患者
        print("\n1️⃣ 测试打开患者...")
        result = await workspace.open_patient("P001")
        if result["success"]:
            print(f"   ✅ 成功打开患者: {result['patient_name']}")
            print(f"   数据源: {result['data_sources']}")
        else:
            print(f"   ❌ 打开患者失败: {result['error']}")

        # 测试用例4: 更新患者数据
        print("\n4️⃣ 测试更新患者数据...")
        update_result = await workspace.update_patient_data(
            "P001",
            "current_status",
            {"vital_signs": {"temperature": "37.8°C"}}
        )
        if update_result["success"]:
            print(f"   ✅ 数据更新成功")
        else:
            print(f"   ❌ 数据更新失败: {update_result['error']}")

        # 测试用例5: 关闭患者
        print("\n5️⃣ 测试关闭患者...")
        close_result = workspace.close_patient("P001")
        if close_result["success"]:
            print(f"   ✅ 成功关闭患者: {close_result['patient_name']}")
        else:
            print(f"   ❌ 关闭患者失败: {close_result['error']}")

        print(f"\n🎉 PatientWorkspace 测试完成!")

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import asyncio

    # 运行测试
    asyncio.run(test_patient_workspace())
