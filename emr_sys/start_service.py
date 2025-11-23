"""
EMR统一服务
整合EMR HTTP服务和MCP HTTP网关的单一服务
"""

import argparse
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, List

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# 尝试导入MCP相关依赖
try:
    from mcp.client.stdio import stdio_client
    from mcp.client.session import ClientSession

    MCP_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  MCP依赖未安装: {e}")
    print("💡 请安装依赖: pip install fastapi uvicorn mcp")
    MCP_AVAILABLE = False


    # 创建占位符类
    class stdio_client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return (None, None)

        async def __aexit__(self, *args):
            pass


    class ClientSession:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def initialize(self):
            pass

        async def list_tools(self):
            return type('obj', (object,), {'tools': []})()

        async def call_tool(self, *args, **kwargs):
            raise Exception("MCP功能不可用，请安装相关依赖")

from src.services.emr_http_service import create_emr_service

# ==================== 全局变量 ====================

# MCP相关全局变量
mcp_session = None
available_tools = []


# ==================== 请求/响应模型定义 ====================

class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str
    version: str
    patient_count: int
    mcp_connected: bool
    available_tools: int
    timestamp: str


class ToolCallRequest(BaseModel):
    """工具调用请求模型"""
    tool_name: str
    arguments: Dict[str, Any]


class ToolResponse(BaseModel):
    """工具调用响应模型"""
    success: bool
    result: str = None
    error: str = None


class ServiceInfoResponse(BaseModel):
    """服务信息响应模型"""
    service_name: str
    version: str
    endpoints: Dict[str, str]
    features: List[str]
    status: str
    timestamp: str


# ==================== MCP功能实现 ====================

async def init_mcp_connection():
    """初始化与MCP服务器的连接"""
    global mcp_session, available_tools

    if not MCP_AVAILABLE:
        print("❌ MCP功能不可用，请安装相关依赖")
        return

    try:
        # 使用正确的MCP服务器参数格式
        from mcp.client.stdio import StdioServerParameters
        server_params = StdioServerParameters(
            command="python",
            args=["emr_sys/core/emr_server.py"]
        )

        # 创建连接但不立即关闭
        stdio_context = stdio_client(server_params)
        read, write = await stdio_context.__aenter__()

        session = ClientSession(read, write)
        await session.__aenter__()
        await session.initialize()

        # 获取工具列表
        tools_response = await session.list_tools()
        available_tools = [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema
            }
            for tool in tools_response.tools
        ]

        mcp_session = session
        print("✅ MCP服务器连接成功")
        print(f"📋 可用工具: {[tool['name'] for tool in available_tools]}")

    except Exception as e:
        print(f"❌ 连接MCP服务器失败: {e}")
        mcp_session = None
        available_tools = []


async def close_mcp_connection():
    """关闭MCP连接"""
    global mcp_session
    if mcp_session:
        try:
            await mcp_session.__aexit__(None, None, None)
            mcp_session = None
            print("✅ MCP连接已关闭")
        except Exception as e:
            print(f"❌ 关闭MCP连接失败: {e}")


# ==================== 统一服务实现 ====================

class UnifiedEMRService:
    """统一的EMR服务类"""

    def __init__(self, data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8000):
        """初始化统一服务"""
        self.data_dir = data_dir
        self.host = host
        self.port = port
        self.emr_service = create_emr_service(data_dir, host, port)
        self.app = self._create_app()
        self.emr_service_process = None

    def _create_app(self) -> FastAPI:
        """创建统一的FastAPI应用"""
        
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # 启动逻辑 - 在 yield 之前执行
            if MCP_AVAILABLE:
                await init_mcp_connection()

            yield  # 此处应用开始运行并处理请求

            # 关闭逻辑 - 在 yield 之后执行（可选）
            # 例如：清理资源、关闭数据库连接等
            await close_mcp_connection()

        app = FastAPI(
            title="Med-Aider2 统一服务",
            description="整合EMR系统和MCP工具的单一服务",
            version="2.0.0",
            docs_url="/docs",
            redoc_url="/redoc",
            lifespan=lifespan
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

        # ==================== 统一服务端点 ====================

        @app.get("/", response_model=ServiceInfoResponse)
        async def root():
            """统一服务根端点"""
            return ServiceInfoResponse(
                service_name="Med-Aider2 统一服务",
                version="2.0.0",
                endpoints={
                    "health": "/health",
                    "emr_patients": "/emr/patients",
                    "mcp_tools": "/mcp/tools",
                    "service_info": "/info"
                },
                features=[
                    "EMR系统管理",
                    "MCP工具网关",
                    "患者数据查询",
                    "临床决策支持"
                ],
                status="running",
                timestamp=datetime.now().isoformat()
            )

        @app.get("/health", response_model=HealthResponse)
        async def health_check():
            """统一健康检查端点"""
            # 检查MCP连接状态
            mcp_connected = mcp_session is not None
            tool_count = len(available_tools) if available_tools else 0

            # 模拟患者数量
            import random
            patient_count = random.randint(1, 10)

            # 如果MCP连接成功，系统就是健康的
            overall_status = "healthy" if mcp_connected else "degraded"

            return HealthResponse(
                status=overall_status,
                version="2.0.0",
                patient_count=patient_count,
                mcp_connected=mcp_connected,
                available_tools=tool_count,
                timestamp=datetime.now().isoformat()
            )

        @app.get("/info")
        async def service_info():
            """获取详细服务信息"""
            emr_info = {
                "service": "EMR HTTP Service",
                "host": self.host,
                "port": self.port + 1,
                "data_dir": self.data_dir
            }

            mcp_info = {
                "service": "MCP Gateway",
                "available": MCP_AVAILABLE,
                "connected": mcp_session is not None,
                "tools_count": len(available_tools) if available_tools else 0
            }

            return {
                "service_name": "Med-Aider2 Unified Service",
                "version": "2.0.0",
                "components": {
                    "emr": emr_info,
                    "mcp": mcp_info
                },
                "status": "running",
                "timestamp": datetime.now().isoformat()
            }

        # ==================== EMR服务端点 ====================

        @app.get("/emr/patients")
        async def get_available_patients():
            """获取可用患者列表"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("get_available_patients", {})
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取患者列表失败: {str(e)}")

        @app.get("/emr/patients/{patient_id}")
        async def get_patient_record(patient_id: str):
            """获取患者完整病历"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("get_patient_record", {"patient_id": patient_id})
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取患者记录失败: {str(e)}")

        @app.get("/emr/patients/{patient_id}/context")
        async def get_emr_context(patient_id: str, page_type: str = "overview"):
            """获取EMR页面上下文"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("get_emr_page_context", {
                    "patient_id": patient_id,
                    "page_type": page_type
                })
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取EMR上下文失败: {str(e)}")

        @app.post("/emr/patients/search")
        async def search_patients_by_symptoms(request: Dict[str, Any]):
            """根据症状搜索患者"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("search_patients_by_symptoms", {
                    "symptoms": request.get("symptoms", [])
                })
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"搜索患者失败: {str(e)}")

        @app.get("/emr/patients/{patient_id}/history")
        async def get_medical_history(patient_id: str):
            """获取患者病史"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("get_medical_history", {"patient_id": patient_id})
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取病史失败: {str(e)}")

        @app.get("/emr/patients/{patient_id}/treatment")
        async def get_treatment_plan(patient_id: str):
            """获取患者治疗计划"""
            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            try:
                result = await mcp_session.call_tool("get_treatment_plan", {"patient_id": patient_id})
                if result.content:
                    return json.loads(result.content[0].text)
                else:
                    raise HTTPException(status_code=500, detail="工具调用无返回内容")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取治疗计划失败: {str(e)}")

        # ==================== MCP服务端点 ====================

        @app.get("/mcp/tools")
        async def get_tools():
            """获取所有可用工具的列表"""
            if not MCP_AVAILABLE:
                raise HTTPException(status_code=501, detail="MCP功能不可用，请安装相关依赖")

            if not available_tools:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            return {
                "tools": available_tools,
                "count": len(available_tools),
                "mcp_connected": mcp_session is not None
            }

        @app.post("/mcp/call_tool", response_model=ToolResponse)
        async def call_tool(request: ToolCallRequest):
            """调用指定的工具"""
            if not MCP_AVAILABLE:
                raise HTTPException(status_code=501, detail="MCP功能不可用，请安装相关依赖")

            if not mcp_session:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            # 验证工具是否存在
            tool_names = [tool['name'] for tool in available_tools]
            if request.tool_name not in tool_names:
                raise HTTPException(
                    status_code=404,
                    detail=f"工具 '{request.tool_name}' 不存在。可用工具: {tool_names}"
                )

            try:
                # 调用MCP工具
                result = await mcp_session.call_tool(request.tool_name, request.arguments)

                # 提取结果文本
                if result.content:
                    result_text = result.content[0].text if result.content else "工具执行成功，但无返回内容"
                else:
                    result_text = "工具执行成功，但无返回内容"

                return ToolResponse(success=True, result=result_text)

            except Exception as e:
                return ToolResponse(success=False, error=str(e))

        @app.get("/mcp/tool/{tool_name}")
        async def get_tool_info(tool_name: str):
            """获取特定工具的详细信息"""
            if not MCP_AVAILABLE:
                raise HTTPException(status_code=501, detail="MCP功能不可用，请安装相关依赖")

            if not available_tools:
                raise HTTPException(status_code=503, detail="MCP服务器未连接")

            for tool in available_tools:
                if tool['name'] == tool_name:
                    return tool

            raise HTTPException(
                status_code=404,
                detail=f"工具 '{tool_name}' 不存在"
            )

        # ==================== 集成端点 ====================

        @app.get("/integrated/patient-tools/{patient_id}")
        async def get_patient_with_tools(patient_id: str):
            """获取患者信息及可用工具"""
            try:
                # 获取患者信息
                patient_response = await self.emr_service.app.routes[3].endpoint(patient_id)

                # 获取可用工具
                tools_response = {
                    "tools": available_tools if available_tools else [],
                    "mcp_available": MCP_AVAILABLE,
                    "mcp_connected": mcp_session is not None
                }

                return {
                    "patient": patient_response,
                    "available_tools": tools_response,
                    "integrated": True,
                    "timestamp": datetime.now().isoformat()
                }

            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取集成信息失败: {str(e)}")

    def run_sync(self):
        """同步运行统一服务"""
        logger = logging.getLogger(__name__)

        logger.info(f"🚀 启动Med-Aider2统一服务...")
        logger.info(f"🌐 服务地址: http://{self.host}:{self.port}")
        logger.info(f"📊 EMR服务地址: http://{self.host}:{self.port + 1}")
        logger.info(f"📁 数据目录: {self.data_dir}")
        logger.info(f"🔧 MCP功能: {'可用' if MCP_AVAILABLE else '不可用'}")

        print("=" * 60)
        print("🏥 Med-Aider2 统一服务")
        print("=" * 60)
        print(f"🌐 主服务地址: http://{self.host}:{self.port}")
        print(f"📊 EMR服务地址: http://{self.host}:{self.port + 1}")
        print(f"📁 数据目录: {self.data_dir}")
        print(f"🔧 MCP功能: {'✅ 可用' if MCP_AVAILABLE else '❌ 不可用'}")
        print("=" * 60)
        print("📋 主要端点:")
        print("  - GET /          - 服务信息")
        print("  - GET /health    - 健康检查")
        print("  - GET /info      - 详细服务信息")
        print("  - GET /emr/*     - EMR服务端点")
        print("  - GET /mcp/*     - MCP工具端点")
        print("  - GET /integrated/* - 集成端点")
        print("=" * 60)

        # 启动统一服务
        uvicorn.run(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info"
        )


def create_unified_service(data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0",
                           port: int = 8000) -> UnifiedEMRService:
    """创建统一服务实例"""
    return UnifiedEMRService(data_dir=data_dir, host=host, port=port)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Med-Aider2 统一服务启动器")
    parser.add_argument("--host", default="0.0.0.0", help="服务主机地址")
    parser.add_argument("--port", type=int, default=8000, help="服务端口")
    parser.add_argument("--data-dir", default="emr_sys/data/patient_records", help="患者数据目录")

    args = parser.parse_args()

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 创建并启动统一服务
    service = create_unified_service(
        data_dir=args.data_dir,
        host=args.host,
        port=args.port
    )

    service.run_sync()


if __name__ == "__main__":
    main()
