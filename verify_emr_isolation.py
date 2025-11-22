"""
验证EMR隔离架构
检查代码结构，确保没有直接import emr_sys
"""

import os
import re


def check_direct_imports():
    """检查是否有直接import emr_sys的地方"""
    print("🔍 检查直接import emr_sys...")
    
    direct_imports = []
    
    for root, dirs, files in os.walk("."):
        # 跳过一些目录
        if any(skip in root for skip in [".git", "__pycache__", ".pytest_cache"]):
            continue
            
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        
                    # 检查是否有直接import emr_sys
                    if re.search(r'from\s+emr_sys|import\s+emr_sys', content):
                        direct_imports.append(file_path)
                        
                except Exception as e:
                    print(f"⚠️  读取文件失败 {file_path}: {e}")
    
    if direct_imports:
        print("❌ 发现直接import emr_sys的文件:")
        for file_path in direct_imports:
            print(f"   - {file_path}")
        return False
    else:
        print("✅ 没有发现直接import emr_sys的文件")
        return True


def check_emr_client_usage():
    """检查是否使用EMR客户端"""
    print("\n🔍 检查EMR客户端使用情况...")
    
    emr_client_usage = []
    
    for root, dirs, files in os.walk("src"):
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        
                    # 检查是否使用EMR客户端
                    if "get_emr_client" in content or "EMRClient" in content:
                        emr_client_usage.append(file_path)
                        
                except Exception as e:
                    print(f"⚠️  读取文件失败 {file_path}: {e}")
    
    if emr_client_usage:
        print("✅ 使用EMR客户端的文件:")
        for file_path in emr_client_usage:
            print(f"   - {file_path}")
        return True
    else:
        print("❌ 没有发现使用EMR客户端的文件")
        return False


def check_emr_service_files():
    """检查EMR服务相关文件"""
    print("\n🔍 检查EMR服务相关文件...")
    
    required_files = [
        "src/services/emr_http_service.py",
        "src/services/emr_client.py", 
        "emr_sys/start_service.py"
    ]
    
    missing_files = []
    existing_files = []
    
    for file_path in required_files:
        if os.path.exists(file_path):
            existing_files.append(file_path)
        else:
            missing_files.append(file_path)
    
    if existing_files:
        print("✅ 存在的EMR服务文件:")
        for file_path in existing_files:
            print(f"   - {file_path}")
    
    if missing_files:
        print("❌ 缺失的EMR服务文件:")
        for file_path in missing_files:
            print(f"   - {file_path}")
        return False
    
    return True


def main():
    """主验证函数"""
    print("🧪 验证EMR隔离架构...\n")
    
    # 检查直接import
    import_check = check_direct_imports()
    
    # 检查EMR客户端使用
    client_check = check_emr_client_usage()
    
    # 检查EMR服务文件
    file_check = check_emr_service_files()
    
    print("\n" + "="*50)
    
    if import_check and client_check and file_check:
        print("🎉 EMR隔离架构验证成功！")
        print("✅ 无直接import emr_sys")
        print("✅ 使用EMR客户端进行HTTP调用")
        print("✅ EMR服务文件完整")
        print("\n📋 架构总结:")
        print("   - EMR服务完全独立运行")
        print("   - 通过RESTful API提供服务")
        print("   - 客户端通过HTTP调用访问")
        print("   - 支持服务发现和负载均衡")
    else:
        print("❌ EMR隔离架构验证失败")
        print("请检查上述问题并修复")


if __name__ == "__main__":
    main()
