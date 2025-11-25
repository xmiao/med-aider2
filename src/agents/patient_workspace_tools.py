"""
患者工作空间工具模块
提供患者工作空间的操作工具，支持命令行交互和智能体集成
"""

import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass

from .patient_workspace import PatientWorkspace

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class PatientWorkspaceTools:
    """
    患者工作空间工具类
    
    提供患者工作空间的命令行操作工具，支持：
    - 打开患者
    - 查看患者信息
    - 更新患者数据
    - 关闭患者
    - 工作空间状态查询
    """

    def __init__(self, workspace: PatientWorkspace):
        """初始化患者工作空间工具"""
        self.workspace = workspace

    async def execute_command(self, command: str, session_id: str = "default") -> ToolResult:
        """
        执行患者工作空间命令
        
        Args:
            command: 命令字符串
            session_id: 会话ID
            
        Returns:
            工具执行结果
        """
        logger.info(f"🛠️ 执行患者工作空间命令: {command}")

        try:
            # 解析命令
            command_parts = command.strip().split()
            if not command_parts:
                return ToolResult(
                    success=False,
                    error="命令为空",
                    message="请输入有效的命令"
                )

            action = command_parts[0].lower()
            args = command_parts[1:]

            # 根据动作类型执行相应操作
            if action in ["open", "打开", "load", "加载"]:
                return await self._handle_open_patient(args, session_id)
            elif action in ["info", "信息", "查看", "show"]:
                return await self._handle_patient_info(args, session_id)
            elif action in ["update", "更新", "modify", "修改"]:
                return await self._handle_update_patient(args, session_id)
            elif action in ["close", "关闭", "exit", "退出"]:
                return await self._handle_close_patient(args, session_id)
            elif action in ["status", "状态", "stats", "统计"]:
                return await self._handle_workspace_status(args, session_id)
            elif action in ["help", "帮助", "?"]:
                return await self._handle_help(args, session_id)
            else:
                # 尝试自动识别患者ID
                if len(command_parts) == 1 and command_parts[0].upper().startswith("P"):
                    return await self._handle_open_patient(command_parts, session_id)
                else:
                    return ToolResult(
                        success=False,
                        error="未知命令",
                        message=f"未知命令: {action}。输入 'help' 查看可用命令"
                    )

        except Exception as e:
            logger.error(f"执行患者工作空间命令失败: {e}")
            return ToolResult(
                success=False,
                error=f"命令执行失败: {e}",
                message=f"命令执行失败: {e}"
            )

    async def _handle_open_patient(self, args: list, session_id: str) -> ToolResult:
        """处理打开患者命令"""
        if not args:
            return ToolResult(
                success=False,
                error="缺少患者ID",
                message="请指定患者ID，例如: open P001"
            )

        patient_id = args[0].upper()
        if not patient_id.startswith("P"):
            patient_id = f"P{patient_id}"

        logger.info(f"🔄 打开患者: {patient_id}")

        try:
            result = await self.workspace.open_patient(patient_id, session_id)
            
            if result["success"]:
                return ToolResult(
                    success=True,
                    message=f"✅ 成功打开患者 {result['patient_name']}",
                    data={
                        "patient_id": result["patient_id"],
                        "patient_name": result["patient_name"],
                        "data_sources": result["data_sources"],
                        "last_updated": result["last_updated"]
                    }
                )
            else:
                return ToolResult(
                    success=False,
                    error=result.get("error", "未知错误"),
                    message=f"❌ 打开患者失败: {result.get('error', '未知错误')}"
                )

        except Exception as e:
            logger.error(f"打开患者失败: {e}")
            return ToolResult(
                success=False,
                error=f"打开患者失败: {e}",
                message=f"❌ 打开患者失败: {e}"
            )

    async def _handle_patient_info(self, args: list, session_id: str) -> ToolResult:
        """处理查看患者信息命令"""
        # 如果没有指定患者ID，使用当前患者
        if not args:
            if not self.workspace.current_patient:
                return ToolResult(
                    success=False,
                    error="没有打开的患者",
                    message="请先打开患者，或指定患者ID"
                )
            patient_id = self.workspace.current_patient.patient_id
        else:
            patient_id = args[0].upper()
            if not patient_id.startswith("P"):
                patient_id = f"P{patient_id}"

        logger.info(f"📋 查看患者信息: {patient_id}")

        try:
            # 获取完整上下文
            context = self.workspace.get_patient_context(patient_id, "full")
            
            if not context.get("success"):
                return ToolResult(
                    success=False,
                    error=context.get("error", "获取患者信息失败"),
                    message=f"❌ 获取患者信息失败: {context.get('error', '未知错误')}"
                )

            patient_data = context
            basic_info = patient_data.get("basic_info", {})
            clinical_data = patient_data.get("clinical_data", {})
            current_status = patient_data.get("current_status", {})

            # 构建信息摘要
            info_summary = {
                "patient_id": patient_id,
                "basic_info": basic_info,
                "medical_history": clinical_data.get("medical_history", {}),
                "current_status": current_status.get("current_visit", {}),
                "assessment": clinical_data.get("assessment", {}),
                "treatment_plan": clinical_data.get("treatment_plan", {})
            }

            return ToolResult(
                success=True,
                message=f"✅ 患者 {basic_info.get('name', '未知')} 的信息",
                data=info_summary
            )

        except Exception as e:
            logger.error(f"查看患者信息失败: {e}")
            return ToolResult(
                success=False,
                error=f"查看患者信息失败: {e}",
                message=f"❌ 查看患者信息失败: {e}"
            )

    async def _handle_update_patient(self, args: list, session_id: str) -> ToolResult:
        """处理更新患者数据命令"""
        if len(args) < 3:
            return ToolResult(
                success=False,
                error="参数不足",
                message="更新命令格式: update <患者ID> <数据类型> <JSON数据>"
            )

        patient_id = args[0].upper()
        if not patient_id.startswith("P"):
            patient_id = f"P{patient_id}"

        data_type = args[1]
        # 合并剩余参数作为JSON数据
        json_data_str = " ".join(args[2:])

        logger.info(f"🔄 更新患者数据: {patient_id} - {data_type}")

        try:
            import json
            new_data = json.loads(json_data_str)
            
            result = await self.workspace.update_patient_data(
                patient_id, data_type, new_data, session_id
            )
            
            if result["success"]:
                return ToolResult(
                    success=True,
                    message=f"✅ 成功更新患者 {result['patient_id']} 的 {data_type} 数据",
                    data={
                        "patient_id": result["patient_id"],
                        "data_type": result["data_type"],
                        "last_updated": result["last_updated"]
                    }
                )
            else:
                return ToolResult(
                    success=False,
                    error=result.get("error", "未知错误"),
                    message=f"❌ 更新患者数据失败: {result.get('error', '未知错误')}"
                )

        except json.JSONDecodeError:
            return ToolResult(
                success=False,
                error="JSON格式错误",
                message="❌ JSON数据格式错误，请检查输入"
            )
        except Exception as e:
            logger.error(f"更新患者数据失败: {e}")
            return ToolResult(
                success=False,
                error=f"更新患者数据失败: {e}",
                message=f"❌ 更新患者数据失败: {e}"
            )

    async def _handle_close_patient(self, args: list, session_id: str) -> ToolResult:
        """处理关闭患者命令"""
        # 如果没有指定患者ID，关闭当前患者
        if not args:
            if not self.workspace.current_patient:
                return ToolResult(
                    success=False,
                    error="没有打开的患者",
                    message="没有需要关闭的患者"
                )
            patient_id = self.workspace.current_patient.patient_id
        else:
            patient_id = args[0].upper()
            if not patient_id.startswith("P"):
                patient_id = f"P{patient_id}"

        logger.info(f"🔒 关闭患者: {patient_id}")

        try:
            result = self.workspace.close_patient(patient_id, session_id)
            
            if result["success"]:
                return ToolResult(
                    success=True,
                    message=f"✅ 成功关闭患者 {result['patient_name']}",
                    data={
                        "patient_id": result["patient_id"],
                        "patient_name": result["patient_name"]
                    }
                )
            else:
                return ToolResult(
                    success=False,
                    error=result.get("error", "未知错误"),
                    message=f"❌ 关闭患者失败: {result.get('error', '未知错误')}"
                )

        except Exception as e:
            logger.error(f"关闭患者失败: {e}")
            return ToolResult(
                success=False,
                error=f"关闭患者失败: {e}",
                message=f"❌ 关闭患者失败: {e}"
            )

    async def _handle_workspace_status(self, args: list, session_id: str) -> ToolResult:
        """处理工作空间状态查询"""
        logger.info("📊 查询工作空间状态")

        try:
            status = self.workspace.get_workspace_status()
            
            return ToolResult(
                success=True,
                message="✅ 工作空间状态",
                data=status
            )

        except Exception as e:
            logger.error(f"查询工作空间状态失败: {e}")
            return ToolResult(
                success=False,
                error=f"查询工作空间状态失败: {e}",
                message=f"❌ 查询工作空间状态失败: {e}"
            )

    async def _handle_help(self, args: list, session_id: str) -> ToolResult:
        """处理帮助命令"""
        help_text = """
📋 患者工作空间命令帮助:

基本操作:
- open/打开 <患者ID>      - 打开患者 (例如: open P001)
- info/信息 [患者ID]      - 查看患者信息 (不指定ID则查看当前患者)
- close/关闭 [患者ID]     - 关闭患者 (不指定ID则关闭当前患者)
- status/状态            - 查看工作空间状态

数据操作:
- update/更新 <患者ID> <数据类型> <JSON数据> - 更新患者数据
  数据类型: basic_info, medical_history, current_status, assessment, treatment

其他:
- help/帮助              - 显示此帮助信息

示例:
  open P001
  info
  update P001 current_status '{"vital_signs": {"temperature": "37.8°C"}}'
  close
        """

        return ToolResult(
            success=True,
            message=help_text.strip(),
            data={"help": "患者工作空间命令帮助"}
        )


# 全局患者工作空间工具实例
def get_patient_workspace_tools(workspace: PatientWorkspace = None) -> PatientWorkspaceTools:
    """获取患者工作空间工具实例"""
    if workspace is None:
        from .patient_workspace import patient_workspace_instance
        workspace = patient_workspace_instance
    
    return PatientWorkspaceTools(workspace)


# 为全局实例创建操作工具
patient_workspace_tools = get_patient_workspace_tools()


async def test_patient_workspace_tools():
    """测试患者工作空间工具功能"""
    print("🧪 开始测试 PatientWorkspaceTools...")

    try:
        from .patient_workspace import patient_workspace_instance
        tools = PatientWorkspaceTools(patient_workspace_instance)

        # 测试用例
        test_cases = [
            {
                "command": "help",
                "description": "帮助命令测试"
            },
            {
                "command": "status",
                "description": "状态查询测试"
            },
            {
                "command": "open P001",
                "description": "打开患者测试"
            },
            {
                "command": "info",
                "description": "查看患者信息测试"
            },
            {
                "command": "close",
                "description": "关闭患者测试"
            }
        ]

        for test_case in test_cases:
            print(f"\n📋 测试: {test_case['description']}")
            print(f"   命令: {test_case['command']}")

            result = await tools.execute_command(test_case["command"], "test_session")

            if result.success:
                print(f"   ✅ 执行成功: {result.message}")
                if result.data:
                    print(f"   数据: {result.data}")
            else:
                print(f"   ❌ 执行失败: {result.error}")

        print(f"\n🎉 PatientWorkspaceTools 测试完成!")

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import asyncio
    
    # 运行测试

