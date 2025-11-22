"""
简化的EMR独立服务
不依赖MCP包，直接使用现有的MCP工具功能
"""

import asyncio
import json
import logging
import os
import sys
from typing import Dict, Any, List, Optional
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

# 导入现有的MCP工具
from ..core.emr_tools import MCPEMRTools

logger = logging.getLogger(__name__)


class SimpleEMRService:
    """简化的EMR独立服务类"""
    
    def __init__(self, data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8002):
        """
        初始化简化的EMR独立服务
        
        Args:
            data_dir: 患者数据目录
            host: 服务主机地址
            port: 服务端口
        """
        self.data_dir = data_dir
        self.host = host
        self.port = port
        self.emr_tools = MCPEMRTools(data_dir)
        self.app = self._create_fastapi_app()
        self._setup_routes()
    
    def _create_fastapi_app(self) -> FastAPI:
        """创建FastAPI应用"""
        app = FastAPI(
            title="Med-Aider2 EMR Service (Simple)",
            description="简化的EMR系统服务，提供患者数据访问和临床决策支持",
            version="1.0.0"
        )
        
        # 添加CORS中间件
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        return app
    
    def _setup_routes(self):
        """设置API路由"""
        
        @self.app.get("/")
        async def root():
            """服务根路径"""
            return {
                "service": "Med-Aider2 EMR Service (Simple)",
                "version": "1.0.0",
                "status": "running",
                "timestamp": datetime.now().isoformat()
            }
        
        @self.app.get("/health")
        async def health_check():
            """健康检查"""
            return {
                "status": "healthy",
                "patients_loaded": len(self.emr_tools.patient_records),
                "timestamp": datetime.now().isoformat()
            }
        
        @self.app.get("/patients")
        async def get_available_patients():
            """获取可用患者列表"""
            try:
                patients = list(self.emr_tools.patient_records.keys())
                return {
                    "success": True,
                    "patients": patients,
                    "total": len(patients),
                    "timestamp": datetime.now().isoformat()
                }
            except Exception as e:
                logger.error(f"获取患者列表失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取患者列表失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}")
        async def get_patient_record(patient_id: str):
            """获取患者完整病历"""
            try:
                result = self.emr_tools.get_patient_record(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取患者记录失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取患者记录失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}/context")
        async def get_emr_context(patient_id: str, page_type: str = "overview"):
            """获取EMR页面上下文"""
            try:
                result = self.emr_tools.get_emr_page_context(patient_id, page_type)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取EMR上下文失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取EMR上下文失败: {str(e)}")
        
        @self.app.post("/patients/search")
        async def search_patients_by_symptoms(symptoms: List[str]):
            """根据症状搜索患者"""
            try:
                if not symptoms:
                    raise HTTPException(status_code=400, detail="请提供症状列表")
                
                result = self.emr_tools.search_patients_by_symptoms(symptoms)
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"搜索患者失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"搜索患者失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}/history")
        async def get_medical_history(patient_id: str):
            """获取患者病史"""
            try:
                result = self.emr_tools.get_medical_history(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取病史失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取病史失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}/treatment")
        async def get_treatment_plan(patient_id: str):
            """获取患者治疗计划"""
            try:
                result = self.emr_tools.get_treatment_plan(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取治疗计划失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取治疗计划失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}/labs")
        async def get_lab_results(patient_id: str):
            """获取患者实验室结果"""
            try:
                result = self.emr_tools.get_emr_page_context(patient_id, "labs")
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取实验室结果失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取实验室结果失败: {str(e)}")
        
        @self.app.get("/patients/{patient_id}/medications")
        async def get_medications(patient_id: str):
            """获取患者药物信息"""
            try:
                result = self.emr_tools.get_emr_page_context(patient_id, "medications")
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                return result
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取药物信息失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取药物信息失败: {str(e)}")
    
    async def start_service(self):
        """启动EMR服务"""
        logger.info(f"启动简化的EMR服务在 {self.host}:{self.port}")
        
        config = uvicorn.Config(
            app=self.app,
            host=self.host,
            port=self.port,
            log_level="info"
        )
        server = uvicorn.Server(config)
        
        await server.serve()
    
    def run_sync(self):
        """同步运行服务（用于命令行启动）"""
        asyncio.run(self.start_service())


def create_simple_emr_service(data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8002) -> SimpleEMRService:
    """创建简化的EMR服务实例"""
    return SimpleEMRService(data_dir=data_dir, host=host, port=port)


if __name__ == "__main__":
    # 命令行启动简化的EMR服务
    import argparse
    
    parser = argparse.ArgumentParser(description="启动简化的EMR独立服务")
    parser.add_argument("--host", default="0.0.0.0", help="服务主机地址")
    parser.add_argument("--port", type=int, default=8002, help="服务端口")
    parser.add_argument("--data-dir", default="emr_sys/data/patient_records", help="患者数据目录")
    
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建并启动服务
    service = create_simple_emr_service(
        data_dir=args.data_dir,
        host=args.host,
        port=args.port
    )
    
    print(f"🚀 启动简化的EMR独立服务...")
    print(f"📊 数据目录: {args.data_dir}")
    print(f"🌐 服务地址: http://{args.host}:{args.port}")
    print(f"👥 加载患者数: {len(service.emr_tools.patient_records)}")
    
    service.run_sync()
