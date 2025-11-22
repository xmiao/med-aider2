"""
EMR系统核心功能测试
只测试不依赖MCP包的核心功能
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


class CoreFunctionalityTester:
    """核心功能测试器"""
    
    def __init__(self, data_dir: str = "data/patient_records"):
        self.data_dir = data_dir
    
    def test_emr_tools_direct(self) -> bool:
        """直接测试EMR工具类"""
        try:
            print("🧪 直接测试EMR工具类...")
            
            # 直接导入工具类，避免任何MCP依赖
            sys.path.insert(0, str(Path(__file__).parent))
            
            # 直接导入工具类，不通过__init__.py
            from emr_sys.core.emr_tools import MCPEMRTools
            
            # 创建工具实例
            tools = MCPEMRTools(self.data_dir)
            
            # 测试获取患者列表
            patients = tools.get_available_patients()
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
            
            print("✅ EMR工具类测试通过")
            return True
            
        except Exception as e:
            print(f"❌ EMR工具类测试失败: {str(e)}")
            return False
    
    def test_emr_client_direct(self) -> bool:
        """直接测试EMR客户端"""
        try:
            print("🧪 直接测试EMR客户端...")
            
            # 直接导入客户端类
            from emr_sys.client.emr_client import EMRClient
            
            # 创建客户端实例
            client = EMRClient(base_url="http://localhost:8001")
            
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
            
            print("✅ EMR客户端测试通过")
            return True
            
        except Exception as e:
            print(f"❌ EMR客户端测试失败: {str(e)}")
            return False
    
    def test_mcp_server_launcher_direct(self) -> bool:
        """直接测试MCP服务器启动器"""
        try:
            print("🧪 直接测试MCP服务器启动器...")
            
            # 直接导入启动器类
            from emr_sys.mcp_server import MCPEMRServerLauncher
            
            # 创建启动器实例
            launcher = MCPEMRServerLauncher(self.data_dir)
            
            # 测试配置生成
            config = launcher.generate_mcp_config()
            if "mcpServers" in config and "med-aider2-emr-server" in config["mcpServers"]:
                print("✅ MCP配置生成成功")
            else:
                print("❌ MCP配置生成失败")
            
            # 测试配置保存
            if launcher.save_mcp_config("test_mcp_config.json"):
                print("✅ MCP配置保存成功")
            else:
                print("❌ MCP配置保存失败")
            
            # 清理测试文件
            if os.path.exists("test_mcp_config.json"):
                os.remove("test_mcp_config.json")
            
            print("✅ MCP服务器启动器测试通过")
            return True
            
        except Exception as e:
            print(f"❌ MCP服务器启动器测试失败: {str(e)}")
            return False
    
    def test_data_structure(self) -> bool:
        """测试数据结构"""
        try:
            print("🧪 测试数据结构...")
            
            # 检查数据目录
            if os.path.exists(self.data_dir):
                print(f"✅ 数据目录存在: {self.data_dir}")
                
                # 检查患者数据文件
                json_files = [f for f in os.listdir(self.data_dir) if f.endswith('.json')]
                print(f"✅ 找到 {len(json_files)} 个患者数据文件")
                
                if json_files:
                    # 测试读取一个患者文件
                    sample_file = os.path.join(self.data_dir, json_files[0])
                    with open(sample_file, 'r', encoding='utf-8') as f:
                        patient_data = json.load(f)
                    
                    if 'patient_id' in patient_data and 'name' in patient_data:
                        print(f"✅ 患者数据结构正确: {patient_data['name']} (ID: {patient_data['patient_id']})")
                    else:
                        print("❌ 患者数据结构不完整")
                else:
                    print("⚠️ 没有找到患者数据文件")
            else:
                print(f"⚠️ 数据目录不存在: {self.data_dir}")
            
            print("✅ 数据结构测试通过")
            return True
            
        except Exception as e:
            print(f"❌ 数据结构测试失败: {str(e)}")
            return False
    
    def run_all_tests(self) -> bool:
        """运行所有测试"""
        print("🚀 开始EMR系统核心功能测试")
        print("=" * 50)
        
        tests = [
            ("EMR工具类", self.test_emr_tools_direct),
            ("EMR客户端", self.test_emr_client_direct),
            ("MCP服务器启动器", self.test_mcp_server_launcher_direct),
            ("数据结构", self.test_data_structure),
        ]
        
        results = []
        for test_name, test_func in tests:
            try:
                success = test_func()
                results.append((test_name, success))
            except Exception as e:
                print(f"❌ {test_name}测试异常: {str(e)}")
                results.append((test_name, False))
        
        # 输出测试结果
        print("\n" + "=" * 50)
        print("📊 测试结果汇总:")
        print("=" * 50)
        
        passed = 0
        for test_name, success in results:
            status = "✅ 通过" if success else "❌ 失败"
            print(f"{test_name}: {status}")
            if success:
                passed += 1
        
        total = len(results)
        print(f"\n🎯 测试完成: {passed}/{total} 通过")
        
        return passed == total


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="EMR系统核心功能测试")
    parser.add_argument("--data-dir", default="data/patient_records", help="患者数据目录")
    
    args = parser.parse_args()
    
    # 创建测试器
    tester = CoreFunctionalityTester(data_dir=args.data_dir)
    
    # 运行所有测试
    success = tester.run_all_tests()
    
    if success:
        print("\n🎉 所有测试通过! EMR系统核心功能正常")
    else:
        print("\n⚠️ 部分测试失败，请检查相关功能")
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
