"""
Med-Aider2 RESTful API 服务模块
基于FastAPI构建的临床思维智能体API接口

主要端点：
- /chat: 与临床智能体对话
- /memory/*: 记忆管理相关操作
- /health: 健康检查
- /config: 系统配置信息
"""

import logging
import json
import time
import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any

from src.agent import agent_instance
from src.config import config


# 配置日志
logger = logging.getLogger(__name__)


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
        result = agent_instance.chat(
            message=request.message,
            session_id=request.session_id
        )
        
        if result["success"]:
            logger.info(f"聊天请求处理成功 - 会话: {request.session_id}")
            return ChatResponse(
                success=True,
                response=result["response"],
                session_id=result["session_id"],
                timestamp=result["timestamp"]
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
        result = await agent_instance.async_chat(
            message=request.message,
            session_id=request.session_id
        )
        
        if result["success"]:
            logger.info(f"异步聊天请求处理成功 - 会话: {request.session_id}")
            return ChatResponse(
                success=True,
                response=result["response"],
                session_id=result["session_id"],
                timestamp=result["timestamp"]
            )
        else:
            logger.error(f"异步智能体处理失败: {result['error']}")
            raise HTTPException(
                status_code=500,
                detail=f"异步智能体处理失败: {result['error']}"
            )
            
    except Exception as e:
        logger.error(f"异步服务器内部错误: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"异步服务器内部错误: {str(e)}"
        )


@app.post("/chat/stream")
async def stream_chat_with_agent(request: ChatRequest):
    """
    流式与临床思维智能体对话
    
    实时流式输出智能体的响应内容，提供更好的用户体验。
    
    Args:
        request: 包含消息内容和会话ID的请求
        
    Returns:
        流式响应，实时输出智能体的思考过程
    """
    logger.info(f"处理流式聊天请求 - 会话: {request.session_id}")
    
    async def generate_stream():
        """生成流式响应"""
        try:
            # 首先发送开始信号
            yield f"data: {json.dumps({'type': 'start', 'session_id': request.session_id})}\n\n"
            
            # 处理简单指令（快速响应）
            simple_action_result = agent_instance._handle_simple_actions(request.message, request.session_id)
            if simple_action_result:
                # 如果是简单指令，直接返回完整响应
                response_text = simple_action_result.get('response', '')
                
                # 发送指令识别成功事件
                yield f"data: {json.dumps({'type': 'instruction', 'content': '✅ 识别到系统指令，正在执行...'})}\n\n"
                
                # 流式输出指令响应
                for chunk in _chunk_text(response_text, chunk_size=30):
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"
                    await asyncio.sleep(0.01)  # 小延迟让输出更流畅
                
                yield f"data: {json.dumps({'type': 'end', 'success': True})}\n\n"
                return
            
            # 对于复杂推理，模拟流式输出
            yield f"data: {json.dumps({'type': 'thinking', 'content': '🧠 正在分析临床信息...'})}\n\n"
            await asyncio.sleep(0.5)  # 模拟思考时间
            
            # 获取完整响应
            result = agent_instance.chat(
                message=request.message,
                session_id=request.session_id
            )
            
            if result["success"]:
                # 流式输出响应内容
                response_text = result["response"]
                
                # 先输出思维链部分
                if "🧠 思维链推理过程" in response_text:
                    yield f"data: {json.dumps({'type': 'reasoning', 'content': '🧠 思维链推理过程'})}\n\n"
                    await asyncio.sleep(0.3)
                    
                    thinking_part = response_text.split("🧠 思维链推理过程")[1].split("\n\n")[0]
                    for chunk in _chunk_text(thinking_part, chunk_size=20):
                        yield f"data: {json.dumps({'type': 'reasoning_chunk', 'content': chunk})}\n\n"
                        await asyncio.sleep(0.02)
                    
                    yield f"data: {json.dumps({'type': 'reasoning_end', 'content': '思维链推理完成'})}\n\n"
                    await asyncio.sleep(0.2)
                
                # 然后输出主要响应内容
                main_response = response_text.split("🧠 思维链推理过程")[-1] if "🧠 思维链推理过程" in response_text else response_text
                
                # 发送主要响应开始信号
                yield f"data: {json.dumps({'type': 'response_start', 'content': '📋 临床分析结果'})}\n\n"
                await asyncio.sleep(0.2)
                
                # 逐字输出主要响应内容
                for chunk in _chunk_text(main_response, chunk_size=1):
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"
                    await asyncio.sleep(0.01)  # 减少延迟以获得更流畅的体验
                
                # 发送响应统计信息
                yield f"data: {json.dumps({'type': 'stats', 'content': f'响应长度: {len(main_response)} 字符'})}\n\n"
                
                yield f"data: {json.dumps({'type': 'end', 'success': True})}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'error', 'content': result['error']})}\n\n"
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
        success = agent_instance.clear_memory(request.session_id)
        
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
        memory_info = agent_instance.get_memory_info(session_id)
        return MemoryInfoResponse(**memory_info)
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


def _chunk_text(text: str, chunk_size: int = 1) -> list:
    """
    将文本分割成逐字小块，用于真正的流式输出
    
    Args:
        text: 要分割的文本
        chunk_size: 每个块的大小（设置为1实现逐字输出）
        
    Returns:
        文本块列表
    """
    chunks = []
    for i in range(0, len(text), chunk_size):
        chunk = text[i:i + chunk_size]
        chunks.append(chunk)
        # 添加小延迟以模拟实时输出
        time.sleep(0.02)  # 减少延迟以获得更流畅的体验
    return chunks


# ==================== 应用启动 ====================

if __name__ == "__main__":
    import uvicorn
    
    logger.info("启动 Med-Aider2 API 服务器...")
    
    uvicorn.run(
        app,
        host=config.HOST,
        port=config.PORT,
        reload=True
    )
