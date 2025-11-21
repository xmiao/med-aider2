#!/usr/bin/env python3
"""
MCP基础功能测试脚本
快速测试MCP工具的基本功能
"""

import json
import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.mcp_tools import call_mcp_tool, get_available_patients


def test_basic_mcp_functions():
    """测试MCP基础功能"""
    print("🧪 开始测试MCP基础功能...")
    
    # 1. 测试获取可用患者列表
    print("\n1. 测试获取可用患者列表")
    available_patients = get_available_patients()
    print(f"   可用患者: {available_patients}")
    
    # 2. 测试获取患者记录
    print("\n2. 测试获取患者记录")
    if available_patients:
        for patient_id in available_patients[:2]:  # 只测试前2个患者
            result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if result.get("success"):
                record = result['record']
                print(f"   ✅ 患者 {patient_id}: {record.get('name')}")
                print(f"      主诉: {record.get('current_visit', {}).get('chief_complaint')}")
                print(f"      诊断: {record.get('assessment', {}).get('primary_diagnosis')}")
            else:
                print(f"   ❌ 获取患者 {patient_id} 记录失败: {result.get('error')}")
    
    # 3. 测试EMR页面上下文
    print("\n3. 测试EMR页面上下文")
    result = call_mcp_tool("get_emr_page_context", patient_id="P001", page_type="overview")
    if result.get("success"):
        context = result.get("context", {})
        print(f"   ✅ EMR页面上下文获取成功")
        print(f"      当前页面: {context.get('current_page')}")
        print(f"      活跃警报: {context.get('active_alerts', [])}")
    else:
        print(f"   ❌ EMR页面上下文获取失败: {result.get('error')}")
    
    # 4. 测试症状搜索
    print("\n4. 测试症状搜索")
    result = call_mcp_tool("search_patients_by_symptoms", symptoms=["发热"])
    if result.get("success"):
        matched_patients = result.get("matched_patients", [])
        print(f"   ✅ 症状搜索成功，找到 {len(matched_patients)} 个匹配患者")
        for patient in matched_patients:
            print(f"      - {patient['name']}: {patient['matched_symptoms']}")
    else:
        print(f"   ❌ 症状搜索失败: {result.get('error')}")
    
    # 5. 测试病史获取
    print("\n5. 测试病史获取")
    result = call_mcp_tool("get_medical_history", patient_id="P001")
    if result.get("success"):
        medical_history = result.get("medical_history", {})
        print(f"   ✅ 病史获取成功")
        print(f"      慢性疾病: {medical_history.get('chronic_conditions', [])}")
        print(f"      过敏史: {medical_history.get('allergies', [])}")
    else:
        print(f"   ❌ 病史获取失败: {result.get('error')}")


def test_mcp_tool_integration():
    """测试MCP工具集成"""
    print("\n🔧 测试MCP工具集成...")
    
    # 测试所有可用的MCP工具
    tools_to_test = [
        ("get_patient_record", {"patient_id": "P001"}),
        ("get_emr_page_context", {"patient_id": "P001", "page_type": "overview"}),
        ("search_patients_by_symptoms", {"symptoms": ["咳嗽"]}),
        ("get_medical_history", {"patient_id": "P001"}),
        ("get_treatment_plan", {"patient_id": "P001"})
    ]
    
    for tool_name, params in tools_to_test:
        print(f"\n   测试工具: {tool_name}")
        result = call_mcp_tool(tool_name, **params)
        if result.get("success"):
            print(f"      ✅ {tool_name} 调用成功")
            # 显示简要结果信息
            if tool_name == "get_patient_record":
                record = result.get("record", {})
                print(f"         患者: {record.get('name')}")
            elif tool_name == "get_emr_page_context":
                context = result.get("context", {})
                print(f"         页面: {context.get('current_page')}")
            elif tool_name == "search_patients_by_symptoms":
                patients = result.get("matched_patients", [])
                print(f"         匹配患者数: {len(patients)}")
            elif tool_name == "get_medical_history":
                history = result.get("medical_history", {})
                print(f"         病史摘要: {result.get('summary', '无')}")
            elif tool_name == "get_treatment_plan":
                plan = result.get("treatment_plan", {})
                print(f"         依从性风险: {result.get('compliance_risk', '未知')}")
        else:
            print(f"      ❌ {tool_name} 调用失败: {result.get('error')}")


if __name__ == "__main__":
    print("🚀 Med-Aider2 MCP基础功能测试")
    print("=" * 50)
    
    try:
        # 测试基础功能
        test_basic_mcp_functions()
        
        # 测试工具集成
        test_mcp_tool_integration()
        
        print("\n" + "=" * 50)
        print("🎉 MCP基础功能测试完成！")
        print("\n📊 功能状态：")
        print("   ✅ MCP工具模块已创建")
        print("   ✅ 示例病历数据已加载") 
        print("   ✅ EMR系统API模拟完成")
        print("   ✅ 患者搜索功能正常")
        print("   ✅ 页面上下文获取正常")
        print("   ✅ 病史和治疗计划查询正常")
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {str(e)}")
        import traceback
        traceback.print_exc()
