"""
系统测试脚本
用于验证 Med-Aider2 智能体系统的各个组件
"""
import sys
import os
import time
import requests
from typing import Dict, Any

# 添加src目录到Python路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.config import config
from src.agent import MedAiderAgent


def test_config():
    """测试配置模块"""
    print("=" * 50)
    print("测试配置模块...")
    print("=" * 50)
    
    try:
        # 测试配置验证
        config.validate_config()
        print("✓ 配置验证通过")
    except ValueError as e:
        print(f"✗ 配置验证失败: {e}")
        print("请确保已设置 OPENAI_API_KEY 环境变量")
        return False
    
    print(f"模型: {config.AGENT_MODEL}")
    print(f"温度: {config.AGENT_TEMPERATURE}")
    print(f"最大令牌数: {config.MAX_TOKENS}")
    print(f"服务器地址: {config.HOST}:{config.PORT}")
    return True


def test_agent():
    """测试智能体模块"""
    print("\n" + "=" * 50)
    print("测试智能体模块...")
    print("=" * 50)
    
    try:
        agent = MedAiderAgent()
        print("✓ 智能体初始化成功")
        
        # 测试简单对话
        test_message = "你好，请介绍一下你自己"
        print(f"发送测试消息: {test_message}")
        
        response = agent.chat(test_message)
        
        if response["success"]:
            print("✓ 智能体响应成功")
            print(f"响应内容: {response['response'][:100]}...")
        else:
            print(f"✗ 智能体响应失败: {response['error']}")
            return False
            
        return True
        
    except Exception as e:
        print(f"✗ 智能体测试失败: {e}")
        return False


def test_api_connection():
    """测试API连接"""
    print("\n" + "=" * 50)
    print("测试API连接...")
    print("=" * 50)
    
    base_url = f"http://{config.HOST}:{config.PORT}"
    
    try:
        # 测试健康检查
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code == 200:
            print("✓ API健康检查通过")
        else:
            print(f"✗ API健康检查失败: {response.status_code}")
            return False
        
        # 测试配置端点
        response = requests.get(f"{base_url}/config", timeout=5)
        if response.status_code == 200:
            print("✓ 配置端点测试通过")
            config_data = response.json()
            print(f"当前配置: {config_data}")
        else:
            print(f"✗ 配置端点测试失败: {response.status_code}")
            return False
            
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"✗ API连接测试失败: {e}")
        print("请确保API服务器正在运行")
        return False


def test_cli_commands():
    """测试CLI命令"""
    print("\n" + "=" * 50)
    print("测试CLI命令...")
    print("=" * 50)
    
    try:
        # 测试CLI模块导入
        from src.cli import MedAiderCLI
        
        cli = MedAiderCLI()
        print("✓ CLI模块导入成功")
        
        # 测试连接检查
        if cli.test_connection():
            print("✓ CLI连接测试通过")
        else:
            print("✗ CLI连接测试失败")
            return False
            
        return True
        
    except Exception as e:
        print(f"✗ CLI测试失败: {e}")
        return False


def run_all_tests():
    """运行所有测试"""
    print("开始 Med-Aider2 系统测试")
    print("=" * 60)
    
    tests = [
        ("配置模块", test_config),
        ("智能体模块", test_agent),
        ("API连接", test_api_connection),
        ("CLI命令", test_cli_commands),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"✗ {test_name} 测试异常: {e}")
            results.append((test_name, False))
    
    # 输出测试总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    for test_name, success in results:
        status = "✓ 通过" if success else "✗ 失败"
        print(f"{test_name}: {status}")
    
    total_passed = sum(1 for _, success in results if success)
    total_tests = len(results)
    
    print(f"\n总计: {total_passed}/{total_tests} 项测试通过")
    
    if total_passed == total_tests:
        print("🎉 所有测试通过！系统可以正常使用。")
        return True
    else:
        print("⚠️  部分测试失败，请检查相关配置。")
        return False


if __name__ == "__main__":
    run_all_tests()
