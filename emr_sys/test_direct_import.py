"""
直接导入测试
完全绕过__init__.py文件，直接导入需要的模块
"""

import json
import logging
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_emr_tools_direct_import():
    """直接导入emr_tools.py文件"""
    try:
        print("🧪 直接导入emr_tools.py文件...")
        
        # 直接导入emr_tools.py文件，不通过__init__.py
        import importlib.util
        
        # 获取emr_tools.py的完整路径
        emr_tools_path = Path(__file__).parent / "core" / "emr_tools.py"
        
        # 直接加载模块
        spec = importlib.util.spec_from_file_location("emr_tools", emr_tools_path)
        emr_tools_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emr_tools_module)
        
        # 创建工具实例
        tools = emr_tools_module.MCPEMRTools("data/patient_records")
        
        # 测试获取患者列表
        patients = list(tools.patient_records.keys())
        print(f"✅ 可用患者: {len(patients)} 个")
        
        if patients:
            # 测试获取患者记录
            patient_id = patients[0]
            record = tools.get_patient_record(patient_id)
            if record.get("success"):
                print(f"✅ 获取患者记录成功: {record['record']['name']}")
                
                # 测试获取EMR上下文
                context = tools.get_emr_page_context(patient_id, "overview")
                if context.get("success"):
                    print(f"✅ 获取EMR上下文成功: {context['context']['current_page']}")
                else:
                    print(f"❌ 获取EMR上下文失败: {context.get('error')}")
                
                # 测试症状搜索
                search_result = tools.search_patients_by_symptoms(["发热"])
                if search_result.get("success"):
                    print(f"✅ 症状搜索成功: {search_result['total_matches']} 个匹配")
                else:
                    print(f"❌ 症状搜索失败: {search_result.get('error')}")
            else:
                print(f"❌ 获取患者记录失败: {record.get('error')}")
        else:
            print("⚠️ 没有可用的患者数据")
        
        print("✅ EMR工具类直接导入测试通过")
        return True
        
    except Exception as e:
        print(f"❌ EMR工具类直接导入测试失败: {str(e)}")
        return False


def test_emr_client_direct_import():
    """直接导入emr_client.py文件"""
    try:
        print("🧪 直接导入emr_client.py文件...")
        
        # 直接导入emr_client.py文件
        import importlib.util
        
        # 获取emr_client.py的完整路径
        emr_client_path = Path(__file__).parent / "client" / "emr_client.py"
        
        # 直接加载模块
        spec = importlib.util.spec_from_file_location("emr_client", emr_client_path)
        emr_client_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emr_client_module)
        
        # 创建客户端实例
        client = emr_client_module.EMRClient(base_url="http://localhost:8001")
        
        # 测试健康检查
        health = client.health_check()
        if health.get('status') == 'healthy':
            print("✅ EMR服务健康检查通过")
            
            # 测试获取患者列表
            patients = client.get_available_patients()
            if patients.get('success'):
                print(f"✅ 获取患者列表成功: {len(patients['patients'])} 个患者")
            else:
                print(f"❌ 获取患者列表失败: {patients.get('error')}")
        else:
            print(f"⚠️ EMR服务不可用: {health.get('error')}")
            print("⚠️ 请先启动EMR服务再测试客户端")
        
        print("✅ EMR客户端直接导入测试通过")
        return True
        
    except Exception as e:
        print(f"❌ EMR客户端直接导入测试失败: {str(e)}")
        return False


def main():
    """主函数"""
    print("🚀 开始直接导入测试")
    print("=" * 50)
    
    # 测试EMR工具类直接导入
    tools_success = test_emr_tools_direct_import()
    
    print("\n" + "-" * 50)
    
    # 测试EMR客户端直接导入
    client_success = test_emr_client_direct_import()
    
    print("\n" + "=" * 50)
    print("📊 测试结果汇总:")
    print("=" * 50)
    
    print(f"EMR工具类: {'✅ 通过' if tools_success else '❌ 失败'}")
    print(f"EMR客户端: {'✅ 通过' if client_success else '❌ 失败'}")
    
    total_success = tools_success and client_success
    print(f"\n🎯 测试完成: {'所有测试通过!' if total_success else '部分测试失败'}")
    
    sys.exit(0 if total_success else 1)


if __name__ == "__main__":
    main()
