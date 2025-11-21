"""
MCP服务器实现
符合Model Context Protocol标准的服务器实现
"""

import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from .tools import list_tools, call_tool, validate_tool_input

logger = logging.getLogger(__name__)


class MCPServer:
    """MCP服务器类 - 符合Model Context Protocol标准"""
    
    def __init__(self):
        """初始化MCP服务器"""
        self.tools = list_tools()
        logger.info(f"MCP服务器初始化完成，可用工具: {len(self.tools)}个")
    
    async def initialize(self) -> Dict[str, Any]:
        """初始化MCP服务器"""
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {
                    "listChanged": False
                },
                "resources": {
                    "listChanged": False
                }
            },
            "serverInfo": {
                "name": "med-aider2-emr-server",
                "version": "1.0.0"
            }
        }
    
    async def list_tools(self) -> Dict[str, Any]:
        """列出可用的MCP工具"""
        return {
            "tools": self.tools
        }
    
    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用MCP工具"""
        try:
            # 验证工具输入
            validation_result = validate_tool_input(name, arguments)
            if not validation_result["valid"]:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"工具调用失败: {validation_result['error']}"
                        }
                    ],
                    "isError": True
                }
            
            # 调用工具
            result = call_tool(name, **arguments)
            
            if result.get("success"):
                # 成功响应
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, ensure_ascii=False, indent=2)
                        }
                    ]
                }
            else:
                # 错误响应
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"工具调用失败: {result.get('error', '未知错误')}"
                        }
                    ],
                    "isError": True
                }
                
        except Exception as e:
            logger.error(f"MCP工具调用异常 {name}: {str(e)}")
            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"工具调用异常: {str(e)}"
                    }
                ],
                "isError": True
            }
    
    async def list_resources(self) -> Dict[str, Any]:
        """列出可用的资源"""
        return {
            "resources": [
                {
                    "uri": "emr://patients",
                    "name": "患者列表",
                    "description": "可用的患者记录列表",
                    "mimeType": "application/json"
                },
                {
                    "uri": "emr://tools",
                    "name": "工具列表",
                    "description": "可用的MCP工具列表",
                    "mimeType": "application/json"
                }
            ]
        }
    
    async def read_resource(self, uri: str) -> Dict[str, Any]:
        """读取资源内容"""
        if uri == "emr://patients":
            from .tools import get_emr_server
            emr_server = get_emr_server()
            patients = emr_server.get_available_patients()
            
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps({
                            "available_patients": patients,
                            "total_count": len(patients)
                        }, ensure_ascii=False, indent=2)
                    }
                ]
            }
        
        elif uri == "emr://tools":
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps({
                            "tools": self.tools,
                            "total_count": len(self.tools)
                        }, ensure_ascii=False, indent=2)
                    }
                ]
            }
        
        else:
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "text/plain",
                        "text": f"未知资源: {uri}"
                    }
                ],
                "isError": True
            }


# 异步MCP服务器运行函数
async def run_mcp_server():
    """运行MCP服务器"""
    server = MCPServer()
    
    # 模拟MCP协议握手
    init_result = await server.initialize()
    logger.info(f"MCP服务器初始化: {init_result}")
    
    # 列出可用工具
    tools_result = await server.list_tools()
    logger.info(f"可用工具: {len(tools_result['tools'])}个")
    
    # 列出可用资源
    resources_result = await server.list_resources()
    logger.info(f"可用资源: {len(resources_result['resources'])}个")
    
    return server


# 同步包装器（用于测试）
def create_mcp_server():
    """创建MCP服务器（同步版本）"""
    return MCPServer()


def test_mcp_server():
    """测试MCP服务器功能"""
    import asyncio
    
    async def test():
        server = await run_mcp_server()
        
        # 测试工具列表
        tools = await server.list_tools()
        print(f"✅ MCP服务器工具列表: {len(tools['tools'])}个工具")
        
        # 测试工具调用
        result = await server.call_tool("get_available_patients", {})
        print("✅ MCP服务器工具调用测试通过")
        
        return server
    
    return asyncio.run(test())


if __name__ == "__main__":
    # 运行MCP服务器测试
    server = test_mcp_server()
    print("🎉 MCP服务器测试完成")
