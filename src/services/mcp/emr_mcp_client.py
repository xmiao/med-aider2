"""
MCP EMR客户端 - 使用真正的mcp包实现
基于Model Context Protocol 1.22.0标准的EMR系统客户端实现
"""

import asyncio
import json
import logging
import os
from typing import Dict, Any, List, Optional, AsyncGenerator
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession
from mcp.types import TextContent

logger = logging.getLogger(__name__)


class MCPEMRClient:
    """MCP EMR客户端类"""
    
    def __init__(self, server_command: str = "python", server_args: List[str] = None):
        """初始化MCP EMR客户端"""
        if server_args is None:
            server_args = ["emr_sys/core/emr_server.py"]
        
        from mcp.client.stdio import StdioServerParameters
        self.server_params = StdioServerParameters(
            command=server_command,
            args=server_args
        )
        self.session = None
        self.available_tools = []
    
    async def connect(self):
        """连接到MCP服务器"""
        try:
            async with stdio_client(self.server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    self.session = session
                    await session.initialize()
                    
                    # 获取可用工具列表
                    tools_result = await session.list_tools()
                    self.available_tools = [tool.name for tool in tools_result.tools]
                    
                    logger.info(f"✅ 成功连接到MCP EMR服务器，发现 {len(self.available_tools)} 个工具: {self.available_tools}")
                    return True
                    
        except Exception as e:
            logger.error(f"❌ 连接MCP EMR服务器失败: {str(e)}")
            return False
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用MCP工具"""
        if not self.session:
            return {
                "success": False,
                "error": "未连接到MCP服务器"
            }
        
        try:
            result = await self.session.call_tool(tool_name, arguments)
            if result.content:
                # 解析JSON响应
                text_content = result.content[0].text
                try:
                    return json.loads(text_content)
                except json.JSONDecodeError:
                    return {
                        "success": True,
                        "raw_response": text_content
                    }
            else:
                return {
                    "success": False,
                    "error": "工具调用无返回内容"
                }
                
        except Exception as e:
            logger.error(f"❌ MCP工具调用失败 {tool_name}: {str(e)}")
            return {
                "success": False,
                "error": f"工具调用异常: {str(e)}"
            }
    
    async def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者完整病历"""
        return await self.call_tool("get_patient_record", {"patient_id": patient_id})
    
    async def get_emr_page_context(self, patient_id: str, page_type: str = "current") -> Dict[str, Any]:
        """获取EMR页面上下文"""
        return await self.call_tool("get_emr_page_context", {
            "patient_id": patient_id,
            "page_type": page_type
        })
    
    async def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """根据症状搜索患者"""
        return await self.call_tool("search_patients_by_symptoms", {"symptoms": symptoms})
    
    async def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """获取患者病史"""
        return await self.call_tool("get_medical_history", {"patient_id": patient_id})
    
    async def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """获取患者治疗计划"""
        return await self.call_tool("get_treatment_plan", {"patient_id": patient_id})
    
    async def get_available_patients(self) -> Dict[str, Any]:
        """获取可用患者列表"""
        return await self.call_tool("get_available_patients", {})
    
    async def open_patient_record(self, patient_name: str) -> Dict[str, Any]:
        """根据患者姓名打开患者病历"""
        return await self.call_tool("open_patient_record", {"patient_name": patient_name})
    
    def get_available_tools(self) -> List[str]:
        """获取可用工具列表"""
        return self.available_tools


# 全局MCP客户端实例
_mcp_client_instance = None


async def get_mcp_client() -> MCPEMRClient:
    """获取MCP客户端实例"""
    global _mcp_client_instance
    
    if _mcp_client_instance is None:
        _mcp_client_instance = MCPEMRClient()
        await _mcp_client_instance.connect()
    
    return _mcp_client_instance


async def test_mcp_client():
    """测试MCP客户端功能"""
    print("🧪 测试MCP客户端...")
    
    try:
        client = await get_mcp_client()
        
        # 测试获取可用患者
        print("📋 获取可用患者列表...")
        result = await client.get_available_patients()
        print(f"✅ 可用患者: {result}")
        
        # 测试打开患者病历
        print("🔍 测试打开患者病历...")
        result = await client.open_patient_record("黎明")
        print(f"✅ 打开患者结果: {result}")
        
        return True
        
    except Exception as e:
        print(f"❌ MCP客户端测试失败: {str(e)}")
        return False


if __name__ == "__main__":
    # 运行测试
    asyncio.run(test_mcp_client())
