#!/usr/bin/env python3
"""
基础导入测试脚本
快速验证关键模块是否能够正常导入
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_basic_imports():
    """测试基础模块导入"""
    print("🧪 测试基础模块导入...")
    
    try:
        # 测试核心模块
        from src.agents.clinical.reasoning import agent_instance
        print("✅ src.agents.clinical.reasoning 导入成功")
        
        # 测试服务模块
        from src.services.emr.emr_service import get_emr_service
        print("✅ src.services.emr.emr_service 导入成功")
        
        # 测试工具模块
        from src.utils.formatters import format_lab_results, format_assessment
        print("✅ src.utils.formatters 导入成功")
        
        from src.utils.validators import validate_patient_data, is_valid_medical_code
        print("✅ src.utils.validators 导入成功")
        
        from src.utils.helpers import get_patient_id_by_name, extract_symptoms_from_query
        print("✅ src.utils.helpers 导入成功")
        
        # 测试接口模块
        from src.interfaces.emr import EMRInterface, EMRIntegrationInterface
        print("✅ src.interfaces.emr 导入成功")
        
        # 测试MCP工具模块
        from src.mcp_tools import call_mcp_tool, get_available_patients
        print("✅ src.mcp_tools 导入成功")
        
        print("🎉 所有基础模块导入成功！")
        return True
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False

def test_service_instantiation():
    """测试服务实例化"""
    print("\n🧪 测试服务实例化...")
    
    try:
        from src.services.emr.emr_service import get_emr_service
        
        # 测试EMR服务实例化
        emr_service = get_emr_service()
        print("✅ EMR服务实例化成功")
        
        # 测试服务可用性检查
        is_available = emr_service.is_service_available()
        print(f"📊 EMR服务可用性: {'可用' if is_available else '不可用'}")
        
        print("🎉 服务实例化测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 服务实例化测试失败: {e}")
        return False

def test_formatters():
    """测试格式化工具"""
    print("\n🧪 测试格式化工具...")
    
    try:
        from src.utils.formatters import (
            format_lab_results, 
            format_assessment,
            format_vital_signs
        )
        
        # 测试实验室结果格式化
        lab_results = {
            "WBC": "12.5 x10^9/L",
            "Hb": "13.2 g/dL",
            "PLT": "250 x10^9/L"
        }
        formatted_labs = format_lab_results(lab_results)
        print("✅ 实验室结果格式化成功")
        
        # 测试诊断评估格式化
        assessment = {
            "primary_diagnosis": "社区获得性肺炎",
            "differential_diagnosis": ["支气管炎", "肺结核"],
            "severity": "中度"
        }
        formatted_assessment = format_assessment(assessment)
        print("✅ 诊断评估格式化成功")
        
        # 测试生命体征格式化
        vital_signs = {
            "temperature": "37.2°C",
            "heart_rate": "88 bpm",
            "respiratory_rate": "18 rpm"
        }
        formatted_vitals = format_vital_signs(vital_signs)
        print("✅ 生命体征格式化成功")
        
        print("🎉 格式化工具测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 格式化工具测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 开始基础架构验证测试...\n")
    
    tests = [
        test_basic_imports,
        test_service_instantiation,
        test_formatters
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ 测试 {test.__name__} 异常: {e}")
            results.append(False)
    
    print("\n" + "="*50)
    print("📊 测试结果汇总:")
    
    passed = sum(results)
    total = len(results)
    
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    if passed == total:
        print("🎉 所有基础测试通过！架构清理成功！")
        return 0
    else:
        print("⚠️  部分测试失败，请检查架构问题")
        return 1

if __name__ == "__main__":
    sys.exit(main())
