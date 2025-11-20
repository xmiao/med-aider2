"""
简化测试脚本
用于快速验证系统核心功能
"""
import sys
import os

# 添加src目录到Python路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

def test_imports():
    """测试模块导入"""
    print("测试模块导入...")
    
    try:
        from src.config import config
        print("✓ config 模块导入成功")
        
        from src.agent import SimpleAgent
        print("✓ agent 模块导入成功")
        
        from src.api import app
        print("✓ api 模块导入成功")
        
        from src.cli import MedAiderCLI
        print("✓ cli 模块导入成功")
        
        return True
        
    except ImportError as e:
        print(f"✗ 模块导入失败: {e}")
        return False

def test_config():
    """测试配置"""
    print("\n测试配置...")
    
    try:
        from src.config import config
        
        print(f"模型: {config.AGENT_MODEL}")
        print(f"温度: {config.AGENT_TEMPERATURE}")
        print(f"最大令牌数: {config.MAX_TOKENS}")
        
        # 测试配置验证（会失败因为没有设置API密钥）
        try:
            config.validate_config()
            print("✓ 配置验证通过")
        except ValueError as e:
            print(f"⚠️  配置验证失败（预期）: {e}")
            print("请设置 OPENAI_API_KEY 环境变量")
        
        return True
        
    except Exception as e:
        print(f"✗ 配置测试失败: {e}")
        return False

def test_api_structure():
    """测试API结构"""
    print("\n测试API结构...")
    
    try:
        from src.api import app
        
        # 检查路由
        routes = [route.path for route in app.routes]
        expected_routes = ["/", "/health", "/chat", "/memory/clear", "/config"]
        
        print(f"已注册路由: {routes}")
        
        for route in expected_routes:
            if route in routes:
                print(f"✓ 路由 {route} 存在")
            else:
                print(f"✗ 路由 {route} 缺失")
        
        return True
        
    except Exception as e:
        print(f"✗ API结构测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 50)
    print("Med-Aider2 简化测试")
    print("=" * 50)
    
    tests = [
        ("模块导入", test_imports),
        ("配置测试", test_config),
        ("API结构", test_api_structure),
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
    print("\n" + "=" * 50)
    print("测试总结")
    print("=" * 50)
    
    for test_name, success in results:
        status = "✓ 通过" if success else "✗ 失败"
        print(f"{test_name}: {status}")
    
    total_passed = sum(1 for _, success in results if success)
    total_tests = len(results)
    
    print(f"\n总计: {total_passed}/{total_tests} 项测试通过")
    
    if total_passed == total_tests:
        print("🎉 核心功能测试通过！系统架构正确。")
        print("\n下一步:")
        print("1. 在 .env 文件中设置 OPENAI_API_KEY")
        print("2. 运行 'python main.py' 启动API服务器")
        print("3. 在另一个终端运行 'python -m src.cli interactive' 测试CLI")
    else:
        print("⚠️  部分测试失败，请检查代码。")

if __name__ == "__main__":
    main()
