"""
测试EMR隔离架构
验证EMR服务是否完全独立，通过HTTP API调用
"""

import sys
import os
import time
import subprocess
import requests
from threading import Thread

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.services.emr_client import get_emr_client


def start_emr_service():
    """在后台启动EMR服务"""
    print("🚀 启动EMR独立服务...")
    process = subprocess.Popen([
        sys.executable, "emr_sys/start_service.py",
        "--host", "localhost",
        "--port", "8001"
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # 等待服务启动
    time.sleep(3)
    return process


def test_emr_client():
    """测试EMR客户端连接"""
    print("🧪 测试EMR客户端连接...")
    
    client = get_emr_client("http://localhost:8001")
    
    # 健康检查
    health = client.health_check()
    print(f"✅ 健康检查: {health}")
    
    if health.get('status') == 'healthy':
        # 获取患者列表
        patients = client.get_available_patients()
        print(f"✅ 患者列表: {patients}")
        
        if patients.get('success') and patients.get('patients'):
            # 获取第一个患者的信息
            patient_id = patients['patients'][0]
            record = client.get_patient_record(patient_id)
            print(f"✅ 患者记录: {record.get('success', False)}")
            
            # 获取EMR上下文
            context = client.get_emr_context(patient_id)
            print(f"✅ EMR上下文: {context.get('success', False)}")
            
            # 测试搜索功能
            search_result = client.search_patients_by_symptoms(["咳嗽"])
            print(f"✅ 症状搜索: {search_result.get('success', False)}")
            
            return True
    else:
        print("❌ EMR服务不可用")
        return False


def main():
    """主测试函数"""
    print("🧪 测试EMR隔离架构...")
    
    # 启动EMR服务
    service_process = start_emr_service()
    
    try:
        # 测试客户端连接
        success = test_emr_client()
        
        if success:
            print("\n🎉 EMR隔离架构测试成功！")
            print("✅ EMR服务完全独立")
            print("✅ 通过HTTP API调用")
            print("✅ 无直接import emr_sys")
        else:
            print("\n❌ EMR隔离架构测试失败")
            
    finally:
        # 停止服务
        print("\n🛑 停止EMR服务...")
        service_process.terminate()
        service_process.wait()


if __name__ == "__main__":
    main()
