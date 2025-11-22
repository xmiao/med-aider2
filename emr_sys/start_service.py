"""
EMR独立服务启动器
启动独立的EMR HTTP服务
"""

import argparse
import logging
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services.emr_http_service import create_emr_service


def main():
    """启动EMR独立服务"""
    parser = argparse.ArgumentParser(description="启动EMR独立服务")
    parser.add_argument("--host", default="0.0.0.0", help="服务主机地址")
    parser.add_argument("--port", type=int, default=8001, help="服务端口")
    parser.add_argument("--data-dir", default="../emr_sys/data/patient_records", help="患者数据目录")
    
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建并启动服务
    service = create_emr_service(
        data_dir=args.data_dir,
        host=args.host,
        port=args.port
    )
    
    print(f"🚀 启动EMR独立服务...")
    print(f"📊 数据目录: {args.data_dir}")
    print(f"🌐 服务地址: http://{args.host}:{args.port}")
    
    # 通过健康检查获取患者数量
    try:
        health_response = service.emr_service.health_check()
        patient_count = health_response.get('patient_count', 0)
        print(f"👥 加载患者数: {patient_count}")
    except Exception as e:
        print(f"👥 加载患者数: 未知 (健康检查失败: {str(e)})")
    
    service.run_sync()


if __name__ == "__main__":
    main()
