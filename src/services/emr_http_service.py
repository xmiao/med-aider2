"""
EMR HTTP服务实现
提供RESTful API接口的EMR系统服务
"""

import json
import logging
import os
from typing import Dict, Any, List
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.services.emr.emr_service import get_emr_service

logger = logging.getLogger(__name__)


# ==================== 请求/响应模型定义 ====================

class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str
    version: str
    patient_count: int
    timestamp: str


class PatientListResponse(BaseModel):
    """患者列表响应模型"""
    success: bool
    patients: List[str]
    total_count: int
    timestamp: str


class PatientRecordResponse(BaseModel):
    """患者记录响应模型"""
    success: bool
    patient_id: str
    record: Dict[str, Any]
    timestamp: str
    source: str


class EMRContextResponse(BaseModel):
    """EMR上下文响应模型"""
    success: bool
    patient_id: str
    page_type: str
    context: Dict[str, Any]
    timestamp: str
    source: str


class SearchPatientsRequest(BaseModel):
    """搜索患者请求模型"""
    symptoms: List[str]


class SearchPatientsResponse(BaseModel):
    """搜索患者响应模型"""
    success: bool
    search_symptoms: List[str]
    matched_patients: List[Dict[str, Any]]
    total_matches: int
    timestamp: str


class MedicalHistoryResponse(BaseModel):
    """病史响应模型"""
    success: bool
    patient_id: str
    medical_history: Dict[str, Any]
    summary: str
    timestamp: str


class TreatmentPlanResponse(BaseModel):
    """治疗计划响应模型"""
    success: bool
    patient_id: str
    treatment_plan: Dict[str, Any]
    assessment: Dict[str, Any]
    compliance_risk: str
    timestamp: str


# ==================== EMR HTTP服务类 ====================

class EMRHTTPService:
    """EMR HTTP服务类"""
    
    def __init__(self, data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8001):
        """初始化EMR HTTP服务"""
        self.data_dir = data_dir
        self.host = host
        self.port = port
        self.emr_service = get_emr_service()
        self.app = self._create_app()
    
    def _create_app(self) -> FastAPI:
        """创建FastAPI应用"""
        app = FastAPI(
            title="Med-Aider2 EMR系统API",
            description="电子病历系统RESTful API服务",
            version="1.0.0",
            docs_url="/docs",
            redoc_url="/redoc"
        )
        
        # 添加CORS中间件
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["*"],
        )
        
        # 注册路由
        self._register_routes(app)
        
        return app
    
    def _register_routes(self, app: FastAPI):
        """注册API路由"""
        
        @app.get("/", response_model=Dict[str, str])
        async def root():
            """API根端点"""
            return {
                "message": "欢迎使用 Med-Aider2 EMR系统API",
                "version": "1.0.0",
                "description": "电子病历系统RESTful API服务",
                "docs": "/docs",
                "health_check": "/health"
            }
        
        @app.get("/health", response_model=HealthResponse)
        async def health_check():
            """系统健康检查端点"""
            try:
                # 通过API获取患者数量
                patients = self.emr_service.get_available_patients()
                patient_count = len(patients) if patients else 0
                
                return HealthResponse(
                    status="healthy",
                    version="1.0.0",
                    patient_count=patient_count,
                    timestamp=datetime.now().isoformat()
                )
            except Exception as e:
                logger.error(f"健康检查失败: {str(e)}")
                return HealthResponse(
                    status="unhealthy",
                    version="1.0.0",
                    patient_count=0,
                    timestamp=datetime.now().isoformat()
                )
        
        @app.get("/patients", response_model=PatientListResponse)
        async def get_available_patients():
            """获取可用患者列表"""
            try:
                patients = self.emr_service.get_available_patients()
                return PatientListResponse(
                    success=True,
                    patients=patients,
                    total_count=len(patients),
                    timestamp=datetime.now().isoformat()
                )
            except Exception as e:
                logger.error(f"获取患者列表失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取患者列表失败: {str(e)}")
        
        @app.get("/patients/{patient_id}", response_model=PatientRecordResponse)
        async def get_patient_record(patient_id: str):
            """获取患者完整病历"""
            try:
                result = self.emr_service.get_patient_record(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                
                return PatientRecordResponse(
                    success=True,
                    patient_id=patient_id,
                    record=result["record"],
                    timestamp=result["timestamp"],
                    source=result["source"]
                )
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取患者记录失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取患者记录失败: {str(e)}")
        
        @app.get("/patients/{patient_id}/context", response_model=EMRContextResponse)
        async def get_emr_context(patient_id: str, page_type: str = "overview"):
            """获取EMR页面上下文"""
            try:
                result = self.emr_service.get_emr_page_context(patient_id, page_type)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                
                return EMRContextResponse(
                    success=True,
                    patient_id=patient_id,
                    page_type=page_type,
                    context=result["context"],
                    timestamp=result["timestamp"],
                    source=result["source"]
                )
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取EMR上下文失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取EMR上下文失败: {str(e)}")
        
        @app.post("/patients/search", response_model=SearchPatientsResponse)
        async def search_patients_by_symptoms(request: SearchPatientsRequest):
            """根据症状搜索患者"""
            try:
                result = self.emr_service.search_patients_by_symptoms(request.symptoms)
                return SearchPatientsResponse(
                    success=True,
                    search_symptoms=result["search_symptoms"],
                    matched_patients=result["matched_patients"],
                    total_matches=result["total_matches"],
                    timestamp=result["timestamp"]
                )
            except Exception as e:
                logger.error(f"搜索患者失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"搜索患者失败: {str(e)}")
        
        @app.get("/patients/{patient_id}/history", response_model=MedicalHistoryResponse)
        async def get_medical_history(patient_id: str):
            """获取患者病史"""
            try:
                result = self.emr_service.get_medical_history(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                
                return MedicalHistoryResponse(
                    success=True,
                    patient_id=patient_id,
                    medical_history=result["medical_history"],
                    summary=result["summary"],
                    timestamp=result["timestamp"]
                )
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取病史失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取病史失败: {str(e)}")
        
        @app.get("/patients/{patient_id}/treatment", response_model=TreatmentPlanResponse)
        async def get_treatment_plan(patient_id: str):
            """获取患者治疗计划"""
            try:
                result = self.emr_service.get_treatment_plan(patient_id)
                if not result.get("success"):
                    raise HTTPException(status_code=404, detail=result.get("error"))
                
                return TreatmentPlanResponse(
                    success=True,
                    patient_id=patient_id,
                    treatment_plan=result["treatment_plan"],
                    assessment=result["assessment"],
                    compliance_risk=result["compliance_risk"],
                    timestamp=result["timestamp"]
                )
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"获取治疗计划失败: {str(e)}")
                raise HTTPException(status_code=500, detail=f"获取治疗计划失败: {str(e)}")
    
    def run_sync(self):
        """同步运行服务"""
        import uvicorn
        
        logger.info(f"启动EMR HTTP服务: http://{self.host}:{self.port}")
        
        uvicorn.run(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info"
        )


def create_emr_service(data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8001) -> EMRHTTPService:
    """创建EMR HTTP服务实例"""
    return EMRHTTPService(data_dir=data_dir, host=host, port=port)


if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建并启动服务
    service = create_emr_service()
    service.run_sync()
