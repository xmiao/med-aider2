"""
EMR系统MCP服务器启动器
提供MCP服务器功能，支持在med-aider上自动注册
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from .core.emr_server import run_mcp_server, test_mcp_server

logger = logging.getLogger(__name__)


class MCPEMRServerLauncher:
    """MCP EMR服务器启动器"""
    
    def __init__(self, data_dir: str = "emr_sys/data/patient_records"):
        """
        初始化MCP服务器启动器
        
        Args:
            data_dir: 患者数据目录
        """
        self.data_dir = data_dir
        self.server_process = None
    
    async def start_server(self) -> bool:
        """启动MCP服务器"""
        try:
            logger.info("🚀 启动EMR MCP服务器...")
            
            # 检查数据目录
            if not os.path.exists(self.data_dir):
                logger.warning(f"数据目录不存在: {self.data_dir}")
                logger.info(f"创建数据目录: {self.data_dir}")
                os.makedirs(self.data_dir, exist_ok=True)
            
            # 运行MCP服务器
            await run_mcp_server()
            return True
            
        except Exception as e:
            logger.error(f"启动MCP服务器失败: {str(e)}")
            return False
    
    def test_server(self) -> bool:
        """测试MCP服务器功能"""
        try:
            logger.info("🧪 测试EMR MCP服务器功能...")
            test_mcp_server()
            logger.info("✅ MCP服务器测试通过")
            return True
        except Exception as e:
            logger.error(f"MCP服务器测试失败: {str(e)}")
            return False
    
    def generate_mcp_config(self, server_path: str = None) -> Dict[str, Any]:
        """
        生成MCP服务器配置
        
        Args:
            server_path: 服务器路径，如果为None则使用当前文件路径
            
        Returns:
            MCP服务器配置
        """
        if server_path is None:
            server_path = str(Path(__file__).absolute())
        
        config = {
            "mcpServers": {
                "med-aider2-emr-server": {
                    "command": "python",
                    "args": [server_path, "--mcp-mode"],
                    "env": {
                        "PYTHONPATH": str(project_root),
                        "EMR_DATA_DIR": self.data_dir
                    }
                }
            }
        }
        
        return config
    
    def save_mcp_config(self, config_path: str = "mcp_config.json") -> bool:
        """
        保存MCP服务器配置到文件
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            是否保存成功
        """
        try:
            config = self.generate_mcp_config()
            
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            
            logger.info(f"✅ MCP服务器配置已保存到: {config_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存MCP配置失败: {str(e)}")
            return False
    
    def register_with_med_aider(self, med_aider_config_path: str = None) -> bool:
        """
        自动注册到med-aider系统
        
        Args:
            med_aider_config_path: med-aider配置文件路径
            
        Returns:
            是否注册成功
        """
        try:
            logger.info("🔗 自动注册到med-aider系统...")
            
            # 生成MCP配置
            config = self.generate_mcp_config()
            
            if med_aider_config_path is None:
                # 尝试在常见位置查找med-aider配置文件
                possible_paths = [
                    "~/.med-aider/mcp_config.json",
                    "~/.config/med-aider/mcp_config.json",
                    "./med-aider-mcp-config.json"
                ]
                
                for path in possible_paths:
                    expanded_path = os.path.expanduser(path)
                    if os.path.exists(expanded_path):
                        med_aider_config_path = expanded_path
                        break
            
            if med_aider_config_path and os.path.exists(med_aider_config_path):
                # 合并到现有的med-aider配置
                with open(med_aider_config_path, 'r', encoding='utf-8') as f:
                    existing_config = json.load(f)
                
                # 合并配置
                if "mcpServers" not in existing_config:
                    existing_config["mcpServers"] = {}
                
                existing_config["mcpServers"].update(config["mcpServers"])
                
                # 保存合并后的配置
                with open(med_aider_config_path, 'w', encoding='utf-8') as f:
                    json.dump(existing_config, f, indent=2, ensure_ascii=False)
                
                logger.info(f"✅ 已注册到med-aider配置文件: {med_aider_config_path}")
            else:
                # 创建新的配置文件
                config_path = "med-aider-emr-mcp-config.json"
                self.save_mcp_config(config_path)
                logger.info(f"✅ 已创建med-aider MCP配置文件: {config_path}")
                logger.info(f"📋 请将此文件内容添加到med-aider的MCP配置中")
            
            return True
            
        except Exception as e:
            logger.error(f"注册到med-aider失败: {str(e)}")
            return False


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="EMR MCP服务器启动器")
    parser.add_argument("--data-dir", default="emr_sys/data/patient_records", help="患者数据目录")
    parser.add_argument("--test", action="store_true", help="测试服务器功能")
    parser.add_argument("--register", action="store_true", help="自动注册到med-aider")
    parser.add_argument("--mcp-mode", action="store_true", help="MCP服务器模式")
    
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建启动器
    launcher = MCPEMRServerLauncher(data_dir=args.data_dir)
    
    if args.test:
        # 测试模式
        success = launcher.test_server()
        sys.exit(0 if success else 1)
    
    elif args.register:
        # 注册模式
        success = launcher.register_with_med_aider()
        sys.exit(0 if success else 1)
    
    elif args.mcp_mode:
        # MCP服务器模式
        logger.info("🔧 启动MCP服务器模式...")
        await launcher.start_server()
    
    else:
        # 交互模式
        print("🚀 EMR MCP服务器启动器")
        print("=" * 40)
        
        while True:
            print("\n请选择操作:")
            print("1. 测试服务器功能")
            print("2. 自动注册到med-aider")
            print("3. 启动MCP服务器")
            print("4. 退出")
            
            choice = input("\n请输入选择 (1-4): ").strip()
            
            if choice == "1":
                launcher.test_server()
            
            elif choice == "2":
                launcher.register_with_med_aider()
            
            elif choice == "3":
                print("🔧 启动MCP服务器...")
                await launcher.start_server()
                break
            
            elif choice == "4":
                print("👋 再见!")
                break
            
            else:
                print("❌ 无效选择，请重新输入")


if __name__ == "__main__":
    asyncio.run(main())
