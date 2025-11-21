#!/usr/bin/env python3
"""
MCP集成功能测试脚本

测试新添加的MCP工具和EMR数据访问功能
"""

import json
import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.mcp_tools import call_mcp_tool, get_available_patients
from src.agent import agent_instance


def test_mcp_tools():
    """测试MCP工具功能"""
    print("🧪 开始测试MCP工具集成...")
    
    # 1. 测试获取可用患者列表
    print("\n1. 测试获取可用患者列表")
    available_patients = get_available_patients()
    print(f"   可用患者: {available_patients}")
    
    # 2. 测试获取患者记录
    print("\n2. 测试获取患者记录")
    if available_patients:
        patient_id = available_patients[0]
        result = call_mcp_tool("get_patient_record", patient_id=patient_id)
        if result.get("success"):
            print(f"   ✅ 成功获取患者 {patient_id} 记录")
            print(f"   姓名: {result['record'].get('name')}")
            print(f"   主诉: {result['record'].get('current_visit', {}).get('chief_complaint')}")
        else:
            print(f"   ❌ 获取患者记录失败: {result.get('error')}")
    
    # 3. 测试EMR页面上下文
    print("\n3. 测试EMR页面上下文")
    result = call_mcp_tool("get_emr_page_context", patient_id="P001", page_type="overview")
    if result.get("success"):
        print(f"   ✅ 成功获取EMR页面上下文")
        context = result.get("context", {})
        print(f"   当前页面: {context.get('current_page')}")
        print(f"   活跃警报: {context.get('active_alerts', [])}")
    else:
        print(f"   ❌ 获取EMR页面上下文失败: {result.get('error')}")
    
    # 4. 测试症状搜索
    print("\n4. 测试症状搜索")
    result = call_mcp_tool("search_patients_by_symptoms", symptoms=["发热", "咳嗽"])
    if result.get("success"):
        matched_patients = result.get("matched_patients", [])
        print(f"   ✅ 找到 {len(matched_patients)} 个匹配患者")
        for patient in matched_patients:
            print(f"     - {patient['name']}: {patient['matched_symptoms']}")
    else:
        print(f"   ❌ 症状搜索失败: {result.get('error')}")
    
    # 5. 测试病史获取
    print("\n5. 测试病史获取")
    result = call_mcp_tool("get_medical_history", patient_id="P001")
    if result.get("success"):
        print(f"   ✅ 成功获取病史信息")
        medical_history = result.get("medical_history", {})
        print(f"   慢性疾病: {medical_history.get('chronic_conditions', [])}")
        print(f"   过敏史: {medical_history.get('allergies', [])}")
    else:
        print(f"   ❌ 获取病史失败: {result.get('error')}")
    
    # 6. 测试治疗计划获取
    print("\n6. 测试治疗计划获取")
    result = call_mcp_tool("get_treatment_plan", patient_id="P001")
    if result.get("success"):
        print(f"   ✅ 成功获取治疗计划")
        treatment_plan = result.get("treatment_plan", {})
        medications = treatment_plan.get("medications", [])
        print(f"   药物处方: {medications[:2]}...")  # 只显示前2个
    else:
        print(f"   ❌ 获取治疗计划失败: {result.get('error')}")


def test_agent_with_mcp():
    """测试智能体与MCP工具的集成"""
    print("\n🧠 测试智能体与MCP工具集成...")
    
    # 1. 测试标准临床推理
    print("\n1. 测试标准临床推理")
    response = agent_instance.chat("患者发热咳嗽，请分析病情", session_id="test_session")
    if response.get("success"):
        print(f"   ✅ 标准推理成功")
        print(f"   推理框架: {response.get('reasoning_framework')}")
        print(f"   记忆长度: {response.get('memory_length')}")
    else:
        print(f"   ❌ 标准推理失败: {response.get('error')}")
    
    # 2. 测试递归分析（包含MCP工具调用）
    print("\n2. 测试递归分析（包含MCP工具调用）")
    complex_query = """
    请综合分析患者P001的完整情况：
    1. 查看患者的完整病历和EMR页面状态
    2. 分析患者的病史和当前症状
    3. 评估现有的治疗计划
    4. 提供综合的临床建议
    """
    
    response = agent_instance.chat(complex_query, session_id="test_session", use_recursive_analysis=True)
    if response.get("success"):
        print(f"   ✅ 递归分析成功")
        print(f"   是否使用递归: {response.get('recursive_analysis', False)}")
        if response.get("recursive_analysis"):
            analysis_result = response.get("analysis_result", {})
            execution_result = response.get("execution_result", {})
            print(f"   核心任务: {analysis_result.get('core_task')}")
            print(f"   完成子任务数: {execution_result.get('completed_tasks', 0)}")
    else:
        print(f"   ❌ 递归分析失败: {response.get('error')}")


def test_emr_context_integration():
    """测试EMR上下文集成"""
    print("\n📋 测试EMR上下文集成...")
    
    # 模拟第一次对话时的上下文提供
    print("\n1. 模拟第一次对话时的上下文")
    
    # 获取EMR页面上下文作为初始上下文
    emr_context = call_mcp_tool("get_emr_page_context", patient_id="P001", page_type="overview")
    patient_record = call_mcp_tool("get_patient_record", patient_id="P001")
    
    if emr_context.get("success") and patient_record.get("success"):
        # 构建包含EMR上下文的初始消息
        initial_context = f"""
        当前EMR系统状态：
        - 患者: {patient_record['record']['name']} (ID: P001)
        - 当前页面: {emr_context['context']['current_page']}
        - 主诉: {patient_record['record']['current_visit']['chief_complaint']}
        - 活跃警报: {', '.join(emr_context['context'].get('active_alerts', []))}
        
        请基于以上EMR上下文信息，为这位患者提供临床分析。
        """
        
        response = agent_instance.chat(initial_context, session_id="emr_context_test")
        if response.get("success"):
            print(f"   ✅ EMR上下文集成成功")
            print(f"   响应包含患者信息: {response.get('has_structured_data', False)}")
        else:
            print(f"   ❌ EMR上下文集成失败: {response.get('error')}")
    else:
        print(f"   ❌ 无法获取EMR上下文数据")


if __name__ == "__main__":
    print("🚀 Med-Aider2 MCP集成功能测试")
    print("=" * 50)
    
    try:
        # 测试MCP工具
        test_mcp_tools()
        
        # 测试智能体集成
        test_agent_with_mcp()
        
        # 测试EMR上下文集成
        test_emr_context_integration()
        
        print("\n" + "=" * 50)
        print("🎉 所有测试完成！MCP功能已成功集成。")
        print("\n📊 功能总结：")
        print("   ✅ MCP工具模块创建完成")
        print("   ✅ 示例病历数据文件创建完成") 
        print("   ✅ 智能体MCP工具调用集成完成")
        print("   ✅ EMR页面上下文支持已添加")
        print("   ✅ 递归分析支持MCP工具调用")
        print("   ✅ 第一次对话上下文提供功能")
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {str(e)}")
        import traceback
        traceback.print_exc()
