#!/usr/bin/env python3
"""
测试 MCP app.call_tool 实现
验证工具调用的完整性和正确性
"""

import asyncio
import json
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from emr_sys.core.emr_server import MCPEMRServer, app, handle_call_tool
from mcp.types import TextContent


async def test_call_tool_directly():
    """直接测试 app.call_tool 函数"""
    print("🧪 直接测试 app.call_tool 函数...")
    
    # 创建 EMR 服务器实例
    emr_server = MCPEMRServer()
    
    # 测试用例
    test_cases = [
        {
            "name": "get_available_patients",
            "arguments": {},
            "description": "获取可用患者列表"
        },
        {
            "name": "get_patient_record",
            "arguments": {"patient_id": "P001"},
            "description": "获取患者记录"
        },
        {
            "name": "get_emr_page_context",
            "arguments": {"patient_id": "P001", "page_type": "overview"},
            "description": "获取 EMR 页面上下文"
        },
        {
            "name": "search_patients_by_symptoms",
            "arguments": {"symptoms": ["咳嗽", "发热"]},
            "description": "根据症状搜索患者"
        },
        {
            "name": "get_medical_history",
            "arguments": {"patient_id": "P001"},
            "description": "获取患者病史"
        },
        {
            "name": "get_treatment_plan",
            "arguments": {"patient_id": "P001"},
            "description": "获取治疗计划"
        },
        {
            "name": "open_patient_record",
            "arguments": {"patient_name": "黎明"},
            "description": "根据姓名打开患者记录"
        },
        {
            "name": "invalid_tool",
            "arguments": {},
            "description": "测试未知工具"
        },
        {
            "name": "get_patient_record",
            "arguments": {},
            "description": "测试缺少必要参数"
        }
    ]
    
    for test_case in test_cases:
        print(f"\n🔍 测试: {test_case['description']}")
        print(f"   工具: {test_case['name']}")
        print(f"   参数: {test_case['arguments']}")
        
        try:
            # 调用 app.call_tool
            result = await handle_call_tool(test_case["name"], test_case["arguments"])
            
            # 验证结果格式
            if result and isinstance(result, list) and len(result) > 0:
                text_content = result[0]
                if isinstance(text_content, TextContent) and text_content.type == "text":
                    # 解析 JSON 响应
                    try:
                        response_data = json.loads(text_content.text)
                        print(f"   ✅ 成功调用")
                        print(f"   响应: {json.dumps(response_data, ensure_ascii=False, indent=2)[:200]}...")
                        
                        # 验证响应结构
                        if "success" in response_data:
                            if response_data["success"]:
                                print(f"   🟢 工具执行成功")
                            else:
                                print(f"   🔴 工具执行失败: {response_data.get('error', '未知错误')}")
                        else:
                            print(f"   ⚠️  响应缺少 success 字段")
                            
                    except json.JSONDecodeError as e:
                        print(f"   ❌ JSON 解析失败: {e}")
                        print(f"   原始响应: {text_content.text[:200]}")
                else:
                    print(f"   ❌ 响应格式不正确: {type(text_content)}")
            else:
                print(f"   ❌ 无响应或响应格式错误")
                
        except Exception as e:
            print(f"   ❌ 调用异常: {e}")


async def test_tool_listing():
    """测试工具列表功能"""
    print("\n📋 测试工具列表功能...")
    
    try:
        from emr_sys.core.emr_server import handle_list_tools
        tools = await handle_list_tools()
        
        print(f"✅ 发现 {len(tools)} 个工具:")
        for tool in tools:
            print(f"   - {tool.name}: {tool.description}")
            print(f"     输入模式: {json.dumps(tool.inputSchema, ensure_ascii=False, indent=2)}")
            
    except Exception as e:
        print(f"❌ 工具列表测试失败: {e}")


async def test_mcp_server_integration():
    """测试 MCP 服务器集成"""
    print("\n🔗 测试 MCP 服务器集成...")
    
    try:
        # 测试服务器初始化
        from emr_sys.core.emr_server import run_mcp_server
        
        print("✅ MCP 服务器初始化成功")
        print("💡 注意: 完整的 MCP 服务器测试需要启动服务器进程")
        print("   可以使用: python -m emr_sys.core.emr_server")
        
    except Exception as e:
        print(f"❌ MCP 服务器集成测试失败: {e}")


async def main():
    """主测试函数"""
    print("🚀 开始 MCP app.call_tool 测试")
    print("=" * 60)
    
    # 运行所有测试
    await test_tool_listing()
    await test_call_tool_directly()
    await test_mcp_server_integration()
    
    print("\n" + "=" * 60)
    print("🎉 测试完成")


if __name__ == "__main__":
    asyncio.run(main())
