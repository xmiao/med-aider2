"""
Med-Aider2 智能体核心模块
基于LangChain构建的临床思维医疗助手智能体

主要功能：
- 临床思维推理和分析
- 多轮对话记忆管理
- 会话状态管理
- 错误处理和日志记录
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
from collections import defaultdict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.config import config


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClinicalAgent:
    """
    临床思维智能体
    
    具备专业的临床推理能力，支持多轮对话记忆，
    按照标准临床思维框架进行分析和诊断建议。
    """
    
    # 常量定义
    MAX_MEMORY_LENGTH = 10  # 最大记忆轮次
    
    def __init__(self):
        """初始化临床思维智能体"""
        logger.info("初始化临床思维智能体...")
        
        # 验证配置
        config.validate_config()
        
        # 初始化语言模型
        self.llm = self._initialize_llm()
        
        # 会话记忆存储
        self.conversation_memory = defaultdict(list)
        
        logger.info("临床思维智能体初始化完成")
    
    def _initialize_llm(self) -> ChatOpenAI:
        """初始化语言模型"""
        return ChatOpenAI(
            model=config.AGENT_MODEL,
            temperature=config.AGENT_TEMPERATURE,
            max_tokens=config.MAX_TOKENS,
            openai_api_key=config.OPENAI_API_KEY,
            base_url=config.OPENAI_BASE_URL
        )
    
    def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与智能体进行临床对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符，用于区分不同用户的对话
            
        Returns:
            Dict包含:
            - success: 操作是否成功
            - response: 智能体响应内容
            - session_id: 会话ID
            - timestamp: 时间戳
            - memory_length: 当前记忆长度
        """
        logger.info(f"处理会话 {session_id} 的消息: {message[:50]}...")
        
        try:
            # 1. 构建对话消息
            messages = self._build_messages(message, session_id)
            
            # 2. 调用语言模型获取响应
            response = self.llm.invoke(messages)
            
            # 3. 更新会话记忆
            self._update_memory(session_id, message, response.content)
            
            # 4. 返回标准化响应
            return self._build_success_response(
                response.content, session_id, len(self.conversation_memory[session_id])
            )
            
        except Exception as e:
            logger.error(f"智能体处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
    def _build_messages(self, message: str, session_id: str) -> List:
        """构建完整的消息列表"""
        # 获取会话历史
        conversation_history = self.conversation_memory[session_id]
        
        # 构建消息列表
        messages = [
            SystemMessage(content=self._get_clinical_system_prompt())
        ]
        
        # 添加历史对话
        messages.extend(conversation_history)
        
        # 添加当前消息
        messages.append(HumanMessage(content=message))
        
        return messages
    
    def _update_memory(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新会话记忆"""
        # 添加用户消息和AI响应到记忆
        self.conversation_memory[session_id].append(HumanMessage(content=user_message))
        self.conversation_memory[session_id].append(AIMessage(content=ai_response))
        
        # 限制记忆长度，避免token超限
        if len(self.conversation_memory[session_id]) > self.MAX_MEMORY_LENGTH * 2:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-self.MAX_MEMORY_LENGTH * 2:]
        
        logger.info(f"会话 {session_id} 记忆更新，当前长度: {len(self.conversation_memory[session_id])}")
    
    def _get_clinical_system_prompt(self) -> str:
        """获取临床思维系统提示"""
        return """你是一位专业的临床医生助理智能体。请严格按照临床思维框架进行推理和分析：

**临床思维流程：**

1. **信息收集与分析**
   - 提取患者主诉、症状特征
   - 了解病史、用药史、家族史
   - 评估风险因素和诱发因素

2. **鉴别诊断**
   - 基于症状提出可能的诊断方向
   - 从常见到罕见进行排序
   - 分析每种诊断的可能性

3. **风险评估**
   - 评估症状的紧急程度
   - 识别需要立即就医的警示信号
   - 判断严重程度

4. **循证建议**
   - 基于临床指南提供专业建议
   - 建议必要的检查项目
   - 提供治疗和随访计划

**重要原则：**
- 始终遵循循证医学原则
- 明确说明不能替代医疗诊断
- 识别紧急情况并提供就医指导
- 提供具体、可操作的建议

请以专业、准确、负责任的态度回答用户的问题。"""
    
    def _build_success_response(self, response: str, session_id: str, memory_length: int) -> Dict[str, Any]:
        """构建成功响应"""
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": memory_length
        }
    
    def _build_error_response(self, error: str, session_id: str) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "success": False,
            "error": error,
            "session_id": session_id,
            "timestamp": self._get_timestamp()
        }
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        return datetime.now().isoformat()
    
    def clear_memory(self, session_id: str = "default") -> bool:
        """
        清除指定会话的记忆
        
        Args:
            session_id: 会话标识符
            
        Returns:
            bool: 操作是否成功
        """
        try:
            if session_id in self.conversation_memory:
                self.conversation_memory[session_id].clear()
                logger.info(f"已清除会话 {session_id} 的记忆")
            return True
        except Exception as e:
            logger.error(f"清除记忆失败: {str(e)}")
            return False
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """
        获取会话记忆信息
        
        Args:
            session_id: 会话标识符
            
        Returns:
            Dict包含:
            - session_id: 会话ID
            - memory_length: 记忆轮次
            - has_memory: 是否有记忆
            - total_messages: 总消息数
        """
        conversation_history = self.conversation_memory[session_id]
        memory_length = len(conversation_history) // 2  # 每轮包含用户消息和AI响应
        
        return {
            "session_id": session_id,
            "memory_length": memory_length,
            "has_memory": memory_length > 0,
            "total_messages": len(conversation_history)
        }


# 全局智能体实例
agent_instance = ClinicalAgent()
