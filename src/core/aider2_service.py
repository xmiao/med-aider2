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


class ChatResponse(BaseModel):
    """聊天响应模型"""
    success: bool
    response: Optional[str] = None
    error: Optional[str] = None
    timestamp: str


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
    logger.info(f"处理聊天请求")

    try:
        # 直接使用全局智能体实例进行异步对话
        result = await enhanced_agent_instance.chat(
            message=request.message,
            session_id="api_session"
        )

        if result["success"]:
            logger.info(f"聊天请求处理成功")
            return ChatResponse(
                success=True,
                response=result["response"],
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
    logger.info(f"处理异步聊天请求")

    try:
        # 使用异步聊天方法
        result = await enhanced_agent_instance.chat(
            message=request.message,
            session_id="api_session_async"
        )

        if result["success"]:
            logger.info(f"异步聊天请求处理成功")
            return ChatResponse(
                success=True,
                response=result["response"],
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
    logger.info(f"处理流式聊天请求")

    async def generate_stream():
        """生成流式响应"""
        try:
            # 发送开始事件
            yield f"data: {json.dumps({'type': 'start'})}\n\n"

            # 使用智能体进行对话
            result = await enhanced_agent_instance.chat(
                message=request.message,
                session_id="api_session_stream"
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
