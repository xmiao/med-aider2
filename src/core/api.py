"""
Med-Aider2 RESTful API 服务模块
基于FastAPI构建的临床思维智能体API接口

主要端点：
- /chat: 与临床智能体对话
- /memory/*: 记忆管理相关操作
- /health: 健康检查
- /config: 系统配置信息
"""

import asyncio
import json
import logging
from typing import Optional, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.agents.clinical_agent import ClinicalAgent
from src.core.config import config

# 配置日志
logger = logging.getLogger(__name__)
enhanced_agent_instance = ClinicalAgent()

# ==================== 请求/响应模型定义 ====================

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


# ==================== FastAPI应用配置 ====================

app = FastAPI(
    title="Med-Aider2 临床思维智能体API",
    description="基于LangChain的临床思维医疗助手智能体RESTful API",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应该限制为特定域名
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


# ==================== API端点定义 ====================

@app.get("/", response_model=Dict[str, str])
async def root():
    """API根端点"""
    return {
        "message": "欢迎使用 Med-Aider2 临床思维智能体API",
        "version": "2.0.0",
        "description": "具备临床思维能力的医疗助手智能体",
        "docs": "/docs",
        "health_check": "/health"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """系统健康检查端点"""
    return HealthResponse(
        status="healthy",
        version="2.0.0",
        model=config.AGENT_MODEL
    )


@app.post("/chat", response_model=ChatResponse)
async def chat_with_agent(request: ChatRequest):
    """
    与临床思维智能体对话
    
    输入医疗症状描述，获取专业的临床分析和建议。
    
    Args:
        request: 包含消息内容和会话ID的请求
        
    Returns:
        智能体的临床分析响应
    """
    logger.info(f"处理聊天请求 - 会话: {request.session_id}")

    try:
        # 直接使用全局智能体实例进行异步对话
        result = await enhanced_agent_instance.chat(
            message=request.message,
            session_id=request.session_id
        )

        if result["success"]:
            logger.info(f"聊天请求处理成功 - 会话: {request.session_id}")
            return ChatResponse(
                success=True,
                response=result["response"],
                session_id=result["session_id"],
                timestamp=result.get("timestamp", "未知")
            )
        else:
            logger.error(f"智能体处理失败: {result['error']}")
            raise HTTPException(
                status_code=500,
                detail=f"智能体处理失败: {result['error']}"
            )

    except Exception as e:
        logger.error(f"服务器内部错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"服务器内部错误: {str(e)}"
        )


@app.post("/chat/async", response_model=ChatResponse)
async def async_chat_with_agent(request: ChatRequest):
    """
    异步与临床思维智能体对话
    
    使用异步处理提高响应速度，适合高并发场景。
    
    Args:
        request: 包含消息内容和会话ID的请求
        
    Returns:
        智能体的临床分析响应
    """
    logger.info(f"处理异步聊天请求 - 会话: {request.session_id}")

    try:
        # 使用异步聊天方法
        result = await enhanced_agent_instance.chat(
            message=request.message,
            session_id=request.session_id
        )

        if result["success"]:
            logger.info(f"异步聊天请求处理成功 - 会话: {request.session_id}")
            return ChatResponse(
                success=True,
                response=result["response"],
                session_id=result["session_id"],
                timestamp=result.get("timestamp", "未知")
            )
        else:
            logger.error(f"智能体处理失败: {result['error']}")
            raise HTTPException(
                status_code=500,
                detail=f"智能体处理失败: {result['error']}"
            )

    except Exception as e:
        logger.error(f"服务器内部错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"服务器内部错误: {str(e)}"
        )


@app.post("/chat/stream")
async def stream_chat_with_agent(request: ChatRequest):
    """
    流式与临床思维智能体对话
    
    提供逐字逐句的实时响应体验，显示智能体的思考过程。
    
    Args:
        request: 包含消息内容和会话ID的请求
        
    Returns:
        流式响应，实时输出智能体的思考过程
    """
    logger.info(f"处理流式聊天请求 - 会话: {request.session_id}")

    async def generate_stream():
        """生成流式响应"""
        try:
            # 发送开始事件
            yield f"data: {json.dumps({'type': 'start', 'session_id': request.session_id})}\n\n"
            
            # 使用智能体进行对话
            result = await enhanced_agent_instance.chat(
                message=request.message,
                session_id=request.session_id
            )
            
            if result["success"]:
                # 发送推理过程事件
                if result.get("reasoning_chain"):
                    yield f"data: {json.dumps({'type': 'reasoning_start', 'steps': len(result['reasoning_chain'])})}\n\n"
                    
                    for step in result["reasoning_chain"]:
                        yield f"data: {json.dumps({'type': 'reasoning_step', 'step': step['step'], 'content': step['content']})}\n\n"
                        await asyncio.sleep(0.1)
                    
                    yield f"data: {json.dumps({'type': 'reasoning_end'})}\n\n"
                
                # 发送响应内容
                response_text = result["response"]
                
                # 如果响应包含思考过程标记，进行分离
                if "<think>" in response_text and "</think>" in response_text:
                    think_start = response_text.find("<think>")
                    think_end = response_text.find("</think>")
                    
                    if think_start != -1 and think_end != -1:
                        thinking_process = response_text[think_start + len("<think>"):think_end].strip()
                        final_answer = response_text[think_end + len("</think>"):].strip()
                        
                        # 发送思考过程
                        yield f"data: {json.dumps({'type': 'thinking_start'})}\n\n"
                        for line in thinking_process.split('\n'):
                            if line.strip():
                                yield f"data: {json.dumps({'type': 'thinking_line', 'content': line})}\n\n"
                                await asyncio.sleep(0.05)
                        yield f"data: {json.dumps({'type': 'thinking_end'})}\n\n"
                        
                        # 发送最终答案
                        yield f"data: {json.dumps({'type': 'response_start'})}\n\n"
                        for line in final_answer.split('\n'):
                            if line.strip():
                                yield f"data: {json.dumps({'type': 'response_line', 'content': line})}\n\n"
                                await asyncio.sleep(0.05)
                    else:
                        # 直接发送响应
                        yield f"data: {json.dumps({'type': 'response_start'})}\n\n"
                        for line in response_text.split('\n'):
                            if line.strip():
                                yield f"data: {json.dumps({'type': 'response_line', 'content': line})}\n\n"
                                await asyncio.sleep(0.05)
                else:
                    # 直接发送响应
                    yield f"data: {json.dumps({'type': 'response_start'})}\n\n"
                    for line in response_text.split('\n'):
                        if line.strip():
                            yield f"data: {json.dumps({'type': 'response_line', 'content': line})}\n\n"
                            await asyncio.sleep(0.05)
                
                # 发送统计信息
                yield f"data: {json.dumps({'type': 'stats', 'content': f'响应长度: {len(response_text)} 字符'})}\n\n"
                yield f"data: {json.dumps({'type': 'end', 'success': True})}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'error', 'content': result.get('error', '未知错误')})}\n\n"
                yield f"data: {json.dumps({'type': 'end', 'success': False})}\n\n"

        except Exception as e:
            logger.error(f"流式聊天处理失败: {str(e)}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'处理失败: {str(e)}'})}\n\n"
            yield f"data: {json.dumps({'type': 'end', 'success': False})}\n\n"

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )


@app.post("/memory/clear", response_model=ClearMemoryResponse)
async def clear_memory(request: ClearMemoryRequest):
    """
    清除指定会话的对话记忆
    
    用于重置对话状态，开始新的临床咨询。
    
    Args:
        request: 包含会话ID的请求
        
    Returns:
        清除操作的结果
    """
    logger.info(f"清除记忆请求 - 会话: {request.session_id}")

    try:
        # 使用全局智能体实例清除会话
        from src.agents.clinical_agent import enhanced_agent_instance
        success = enhanced_agent_instance.clear_session(request.session_id)

        if success:
            logger.info(f"记忆清除成功 - 会话: {request.session_id}")
            return ClearMemoryResponse(
                success=True,
                message=f"会话 {request.session_id} 的记忆已清除",
                session_id=request.session_id
            )
        else:
            logger.error("清除记忆失败")
            raise HTTPException(
                status_code=500,
                detail="清除记忆失败"
            )

    except Exception as e:
        logger.error(f"清除记忆失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"清除记忆失败: {str(e)}"
        )


@app.get("/memory/info", response_model=MemoryInfoResponse)
async def get_memory_info(session_id: str = "default"):
    """
    获取指定会话的记忆信息
    
    查看当前会话的对话历史和记忆状态。
    
    Args:
        session_id: 会话标识符
        
    Returns:
        会话记忆信息
    """
    logger.info(f"获取记忆信息 - 会话: {session_id}")

    try:
        from src.agents.clinical_agent import enhanced_agent_instance
        memory_info = enhanced_agent_instance.get_session_info(session_id)
        return MemoryInfoResponse(
            session_id=session_id,
            memory_length=memory_info.get("message_count", 0),
            has_memory=memory_info.get("message_count", 0) > 0,
            total_messages=memory_info.get("message_count", 0)
        )
    except Exception as e:
        logger.error(f"获取记忆信息失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取记忆信息失败: {str(e)}"
        )


@app.get("/config")
async def get_config():
    """获取当前系统配置信息"""
    return {
        "model": config.AGENT_MODEL,
        "temperature": config.AGENT_TEMPERATURE,
        "max_tokens": config.MAX_TOKENS,
        "host": config.HOST,
        "port": config.PORT
    }


# ==================== 应用启动 ====================

if __name__ == "__main__":
    import uvicorn

    logger.info("启动 Med-Aider2 API 服务器...")

    # 使用不同的端口避免与 EMR 服务冲突
    uvicorn.run(
        app,
        host=config.HOST,
        port=8000,  # API 服务使用 8000 端口
        reload=True
    )
