"""
智能体核心模块
基于LangChain构建的医疗助手智能体
"""
from typing import Dict, Any
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import config


class SimpleAgent:
    """简单智能体实现"""
    
    def __init__(self):
        """初始化智能体"""
        config.validate_config()
        
        # 初始化语言模型
        self.llm = ChatOpenAI(
            model=config.AGENT_MODEL,
            temperature=config.AGENT_TEMPERATURE,
            max_tokens=config.MAX_TOKENS,
            openai_api_key=config.OPENAI_API_KEY,
            base_url=config.OPENAI_BASE_URL
        )
        
        # 设置系统提示
        self.system_prompt = config.SYSTEM_PROMPT
    
    def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与智能体对话
        
        Args:
            message: 用户消息
            session_id: 会话ID，用于区分不同用户的对话
            
        Returns:
            包含响应和元数据的字典
        """
        try:
            # 构建消息
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(content=message)
            ]
            
            # 获取响应
            response = self.llm.invoke(messages)
            
            return {
                "success": True,
                "response": response.content,
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def clear_memory(self, session_id: str = "default") -> bool:
        """
        清除指定会话的记忆（简化实现）
        
        Args:
            session_id: 会话ID
            
        Returns:
            操作是否成功
        """
        # 简化实现，实际应用中需要维护会话记忆
        return True


# 全局智能体实例
agent_instance = SimpleAgent()
