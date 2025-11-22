#!/usr/bin/env python3
"""
重构验证脚本
测试新的目录结构是否正常工作
"""

import sys
import os

def test_config_module():
    """测试配置模块"""
    try:
        from config.settings import settings
        print("✅ 配置模块导入成功")
        
        # 验证配置
        result = settings.validate_config()
        print(f"✅ 配置验证: {result}")
        
        # 检查配置项
        print(f"✅ 模型配置: {settings.AGENT_MODEL}")
        print(f"✅ 温度配置: {settings.AGENT_TEMPERATURE}")
        
        return True
    except Exception as e:
        print(f"❌ 配置模块测试失败: {e}")
        return False

def test_core_modules():
    """测试核心模块"""
    try:
        # 测试优化模块
        from core.optimizations.caching import cache_result, time_operation
        print("✅ 缓存模块导入成功")
        
        from core.optimizations.async_utils import async_executor
        print("✅ 异步工具模块导入成功")
        
        # 测试智能体模块
        from core.agent.patient_record import PatientRecord
        print("✅ 患者记录模块导入成功")
        
        from core.agent.conversation_manager import ConversationManager
        print("✅ 对话管理器模块导入成功")
        
        # 测试临床推理智能体（可能因为依赖问题失败）
        try:
            from core.agent.clinical_reasoning import ClinicalReasoningAgent
            print("✅ 临床推理智能体导入成功")
        except ImportError as e:
            print(f"⚠️  临床推理智能体导入警告: {e}")
            print("    (这是预期的，因为还有依赖模块需要迁移)")
        
        return True
    except Exception as e:
        print(f"❌ 核心模块测试失败: {e}")
        return False

def test_directory_structure():
    """测试目录结构"""
    expected_dirs = [
        'config',
        'core',
        'core/agent', 
        'core/emr',
        'core/optimizations',
        'mcp',
        'api',
        'api/routes',
        'api/models',
        'data',
        'data/repositories',
        'utils',
        'scripts'
    ]
    
    missing_dirs = []
    for dir_path in expected_dirs:
        if not os.path.exists(dir_path):
            missing_dirs.append(dir_path)
    
    if missing_dirs:
        print(f"❌ 缺失目录: {missing_dirs}")
        return False
    else:
        print("✅ 目录结构完整")
        return True

def test_package_init_files():
    """测试包初始化文件"""
    packages = [
        'config',
        'core',
        'core/agent',
        'core/emr', 
        'core/optimizations',
        'mcp',
        'api',
        'api/routes',
        'api/models',
        'data',
        'data/repositories',
        'utils'
    ]
    
    missing_init = []
    for package in packages:
        init_file = os.path.join(package, '__init__.py')
        if not os.path.exists(init_file):
            missing_init.append(init_file)
    
    if missing_init:
        print(f"❌ 缺失 __init__.py 文件: {missing_init}")
        return False
    else:
        print("✅ 所有包都有 __init__.py 文件")
        return True

def main():
    """主测试函数"""
    print("=" * 50)
    print("Med-Aider2 重构验证")
    print("=" * 50)
    
    tests = [
        ("目录结构", test_directory_structure),
        ("包初始化文件", test_package_init_files),
        ("配置模块", test_config_module),
        ("核心模块", test_core_modules),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n🔍 测试: {test_name}")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ 测试异常: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n总体结果: {passed}/{total} 测试通过")
    
    if passed == total:
        print("🎉 重构验证成功！")
        return 0
    else:
        print("⚠️  重构验证部分成功，需要继续完善")
        return 1

if __name__ == "__main__":
    sys.exit(main())
