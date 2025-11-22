"""
测试如何使用 @app.list_tools 获取工具列表

这个脚本演示了如何调用 MCP 服务器的 list_tools 函数来获取可用的工具列表。
"""

import asyncio
import sys
import os

# 添加项目路径到 Python 路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from emr_sys.core.emr_tools import list_tools, mcp_tools


async def test_list_tools():
    """
    测试获取工具列表的功能
    
    这个函数演示了如何：
    1. 调用 list_tools() 函数获取工具列表
    2. 解析工具信息
    3. 显示工具详情
    """
    print("=== 测试 @app.list_tools 功能 ===")
    
    try:
        # 1. 调用 list_tools() 函数获取工具列表
        print("正在获取工具列表...")
        tools = await list_tools()
        
        # 2. 显示工具基本信息
        print(f"\n✅ 成功获取到 {len(tools)} 个工具:")
        
        # 3. 详细显示每个工具的信息
        for i, tool in enumerate(tools, 1):
            print(f"\n--- 工具 {i}: {tool.name} ---")
            print(f"描述: {tool.description}")
            print(f"输入模式: {tool.inputSchema}")
            
            # 显示参数信息
            if tool.inputSchema and 'properties' in tool.inputSchema:
                properties = tool.inputSchema['properties']
                required = tool.inputSchema.get('required', [])
                print("参数:")
                for param_name, param_schema in properties.items():
                    param_type = param_schema.get('type', 'unknown')
                    param_desc = param_schema.get('description', '无描述')
                    is_required = param_name in required
                    required_str = " (必填)" if is_required else " (可选)"
                    print(f"  - {param_name}: {param_type}{required_str} - {param_desc}")
        
        # 4. 演示如何使用这些信息
        print(f"\n📋 工具名称列表: {[tool.name for tool in tools]}")
        
        # 5. 测试工具调用
        print(f"\n🧪 测试工具调用...")
        available_patients = mcp_tools.get_available_patients()
        print(f"可用患者: {available_patients}")
        
        if available_patients:
            # 测试调用一个工具
            patient_id = available_patients[0]
            result = mcp_tools.get_patient_record(patient_id)
            print(f"测试调用 get_patient_record: {result['success']}")
            if result['success']:
                print(f"患者姓名: {result['record'].get('name', '未知')}")
        
    except Exception as e:
        print(f"❌ 获取工具列表失败: {e}")
        import traceback
        traceback.print_exc()


def demonstrate_tool_usage():
    """
    演示如何使用工具列表信息
    
    这个函数展示了如何基于工具列表信息来构建动态的工具调用系统。
    """
    print("\n=== 工具使用演示 ===")
    
    # 模拟一个基于工具列表的动态调用系统
    async def dynamic_tool_discovery():
        tools = await list_tools()
        
        print("动态工具发现系统:")
        print("=" * 50)
        
        for tool in tools:
            print(f"\n工具: {tool.name}")
            print(f"功能: {tool.description}")
            
            # 根据工具名称决定调用方式
            if tool.name == "get_patient_record":
                print("用途: 获取患者完整病历信息")
                print("示例调用: get_patient_record(patient_id='P001')")
            
            elif tool.name == "search_patients_by_symptoms":
                print("用途: 根据症状搜索患者")
                print("示例调用: search_patients_by_symptoms(symptoms=['咳嗽', '发热'])")
            
            elif tool.name == "get_emr_page_context":
                print("用途: 获取EMR页面上下文")
                print("示例调用: get_emr_page_context(patient_id='P001', page_type='overview')")
        
        print("\n" + "=" * 50)
    
    # 运行演示
    asyncio.run(dynamic_tool_discovery())


if __name__ == "__main__":
    """
    主函数 - 运行所有测试
    """
    print("MCP 工具列表测试脚本")
    print("=" * 60)
    
    # 运行基本测试
    asyncio.run(test_list_tools())
    
    # 运行使用演示
    demonstrate_tool_usage()
    
    print("\n🎉 测试完成!")
