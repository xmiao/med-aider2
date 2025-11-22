#!/usr/bin/env python3
"""
架构清理验证测试
快速验证架构清理后的模块导入和基本功能
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_module_imports():
    """测试模块导入"""
    print("🧪 测试模块导入...")
    
    try:
        # 测试核心模块
        from src.agents.clinical.reasoning import ClinicalReasoningAgent
        print("✅ src.agents.clinical.reasoning 导入成功")
        
        # 测试服务模块
        from src.services.emr.emr_service import EMRService, get_emr_service
        print("✅ src.services.emr.emr_service 导入成功")
        
        # 测试工具模块
        from src.utils.formatters import format_lab_results, format_assessment
        print("✅ src.utils.formatters 导入成功")
        
        from src.utils.validators import validate_patient_data
        print("✅ src.utils.validators 导入成功")
        
        from src.utils.helpers import get_patient_id_by_name
        print("✅ src.utils.helpers 导入成功")
        
        # 测试接口模块
        from src.interfaces.emr import EMRInterface, EMRIntegrationInterface
        print("✅ src.interfaces.emr 导入成功")
        
        print("🎉 所有模块导入成功！")
        return True
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False

def test_service_functionality():
    """测试服务功能"""
    print("\n🧪 测试服务功能...")
    
    try:
        from src.services.emr.emr_service import EMRService
        
        # 创建EMR服务实例
        emr_service = EMRService()
        print("✅ EMR服务实例化成功")
        
        # 测试服务方法存在性
        methods = [
            'health_check', 'get_available_patients', 'get_patient_record',
            'get_emr_context', 'enhance_message_with_emr_context',
            'get_patient_lab_results', 'get_patient_medications'
        ]
        
        for method in methods:
            if hasattr(emr_service, method):
                print(f"✅ 方法 {method} 存在")
            else:
                print(f"❌ 方法 {method} 不存在")
                return False
        
        print("🎉 服务功能测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 服务功能测试失败: {e}")
        return False

def test_formatter_functionality():
    """测试格式化工具功能"""
    print("\n🧪 测试格式化工具功能...")
    
    try:
        from src.utils.formatters import (
            format_lab_results, 
            format_assessment,
            format_vital_signs
        )
        
        # 测试实验室结果格式化
        lab_results = {"WBC": "12.5 x10^9/L", "Hb": "13.2 g/dL"}
        formatted_labs = format_lab_results(lab_results)
        print("✅ 实验室结果格式化成功")
        
        # 测试诊断评估格式化
        assessment = {
            "primary_diagnosis": "社区获得性肺炎",
            "differential_diagnosis": ["支气管炎", "肺结核"]
        }
        formatted_assessment = format_assessment(assessment)
        print("✅ 诊断评估格式化成功")
        
        # 测试生命体征格式化
        vital_signs = {
            "temperature": "37.2°C",
            "heart_rate": "88 bpm"
        }
        formatted_vitals = format_vital_signs(vital_signs)
        print("✅ 生命体征格式化成功")
        
        print("🎉 格式化工具测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 格式化工具测试失败: {e}")
        return False

def test_interface_implementation():
    """测试接口实现"""
    print("\n🧪 测试接口实现...")
    
    try:
        from src.services.emr.emr_service import EMRService
        from src.interfaces.emr import EMRInterface, EMRIntegrationInterface
        
        # 检查EMR服务是否实现了所有接口
        emr_service = EMRService()
        
        # 检查EMRInterface实现
        emr_interface_methods = [
            method for method in dir(EMRInterface) 
            if not method.startswith('_')
        ]
        
        for method in emr_interface_methods:
            if hasattr(emr_service, method):
                print(f"✅ EMRInterface.{method} 已实现")
            else:
                print(f"❌ EMRInterface.{method} 未实现")
                return False
        
        # 检查EMRIntegrationInterface实现
        emr_integration_methods = [
            method for method in dir(EMRIntegrationInterface) 
            if not method.startswith('_')
        ]
        
        for method in emr_integration_methods:
            if hasattr(emr_service, method):
                print(f"✅ EMRIntegrationInterface.{method} 已实现")
            else:
                print(f"❌ EMRIntegrationInterface.{method} 未实现")
                return False
        
        print("🎉 接口实现测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 接口实现测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 开始架构清理验证测试...\n")
    
    tests = [
        test_module_imports,
        test_service_functionality,
        test_formatter_functionality,
        test_interface_implementation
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
        print("🎉 所有测试通过！架构清理成功！")
        return 0
    else:
        print("⚠️  部分测试失败，请检查架构问题")
        return 1

if __name__ == "__main__":
    sys.exit(main())
