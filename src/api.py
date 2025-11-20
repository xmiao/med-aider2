"""
RESTful API 服务模块
基于FastAPI构建的智能体API接口
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any

from src.agent import agent_instance
from src.config import config


# 定义请求和响应模型
class ChatRequest(BaseModel):
    """聊天请求模型"""
    message: str
    session_id: Optional[str] = "default"


class ChatResponse(BaseModel):
    """聊天响应模型"""
    success: bool
    response: Optional[str] = None
    error: Optional[str] = None
    session_id: str
    timestamp: str


class ClearMemoryRequest(BaseModel):
    """清除记忆请求模型"""
    session_id: Optional[str] = "default"


class ClearMemoryResponse(BaseModel):
    """清除记忆响应模型"""
    success: bool
    message: str
    session_id: str


class MemoryInfoResponse(BaseModel):
    """记忆信息响应模型"""
    session_id: str
    memory_length: int
    has_memory: bool
    total_messages: int


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str
    version: str
    model: str


# 创建FastAPI应用
app = FastAPI(
    title="Med-Aider2 智能体API",
    description="基于LangChain的医疗助手智能体RESTful API",
    version="1.0.0"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应该限制为特定域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=Dict[str, str])
async def root():
    """根端点"""
    return {
        "message": "欢迎使用 Med-Aider2 智能体API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查端点"""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        model=config.AGENT_MODEL
    )


@app.post("/chat", response_model=ChatResponse)
async def chat_with_agent(request: ChatRequest):
    """
    与智能体对话
    
    Args:
        request: 聊天请求，包含消息和会话ID
        
    Returns:
        智能体的响应
    """
    try:
        result = agent_instance.chat(
            message=request.message,
            session_id=request.session_id
        )
        
        if result["success"]:
            return ChatResponse(
                success=True,
                response=result["response"],
                session_id=result["session_id"],
                timestamp=result["timestamp"]
            )
        else:
            raise HTTPException(
                status_code=500,
                detail=f"智能体处理失败: {result['error']}"
            )
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"服务器内部错误: {str(e)}"
        )


@app.post("/memory/clear", response_model=ClearMemoryResponse)
async def clear_memory(request: ClearMemoryRequest):
    """
    清除指定会话的记忆
    
    Args:
        request: 清除记忆请求，包含会话ID
        
    Returns:
        清除操作的结果
    """
    try:
        success = agent_instance.clear_memory(request.session_id)
        
        if success:
            return ClearMemoryResponse(
                success=True,
                message=f"会话 {request.session_id} 的记忆已清除",
                session_id=request.session_id
            )
        else:
            raise HTTPException(
                status_code=500,
                detail="清除记忆失败"
            )
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"清除记忆失败: {str(e)}"
        )


@app.get("/memory/info", response_model=MemoryInfoResponse)
async def get_memory_info(session_id: str = "default"):
    """
    获取指定会话的记忆信息
    
    Args:
        session_id: 会话ID
        
    Returns:
        记忆信息
    """
    try:
        memory_info = agent_instance.get_memory_info(session_id)
        return MemoryInfoResponse(**memory_info)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取记忆信息失败: {str(e)}"
        )


@app.get("/config")
async def get_config():
    """获取当前配置信息"""
    return {
        "model": config.AGENT_MODEL,
        "temperature": config.AGENT_TEMPERATURE,
        "max_tokens": config.MAX_TOKENS,
        "host": config.HOST,
        "port": config.PORT
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=config.HOST,
        port=config.PORT,
        reload=True
    )
