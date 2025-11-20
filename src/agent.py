"""
智能体核心模块
基于LangChain构建的医疗助手智能体
"""
from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from collections import defaultdict

from src.config import config


class ClinicalAgent:
    """具备临床思维和记忆功能的智能体"""
    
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
        
        # 会话记忆存储
        self.conversation_memory = defaultdict(list)
        
        # 临床思维模板
        self.clinical_thinking_prompt = """
作为专业的医疗助手，请按照以下临床思维流程进行分析：

1. **信息收集**：
   - 识别关键症状和体征
   - 了解病史、用药史、家族史
   - 评估风险因素

2. **初步分析**：
   - 可能的鉴别诊断
   - 症状的严重程度评估
   - 紧急程度判断

3. **专业建议**：
   - 需要进行的检查或评估
   - 生活方式调整建议
   - 就医指导

4. **安全边界**：
   - 明确说明不能替代医疗诊断
   - 识别需要紧急就医的情况
   - 建议专业医疗咨询

请基于以上流程提供专业、负责任的回答。
"""
    
    def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与智能体对话，具备记忆功能
        
        Args:
            message: 用户消息
            session_id: 会话ID，用于区分不同用户的对话
            
        Returns:
            包含响应和元数据的字典
        """
        try:
            # 获取会话历史
            conversation_history = self.conversation_memory[session_id]
            
            # 构建消息列表
            messages = [
                SystemMessage(content=self.system_prompt + "\n\n" + self.clinical_thinking_prompt)
            ]
            
            # 添加历史对话
            messages.extend(conversation_history)
            
            # 添加当前消息
            messages.append(HumanMessage(content=message))
            
            # 获取响应
            response = self.llm.invoke(messages)
            
            # 更新会话记忆
            self.conversation_memory[session_id].append(HumanMessage(content=message))
            self.conversation_memory[session_id].append(AIMessage(content=response.content))
            
            # 限制记忆长度，避免token超限
            if len(self.conversation_memory[session_id]) > 10:
                self.conversation_memory[session_id] = self.conversation_memory[session_id][-10:]
            
            return {
                "success": True,
                "response": response.content,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id])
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
        清除指定会话的记忆
        
        Args:
            session_id: 会话ID
            
        Returns:
            操作是否成功
        """
        try:
            if session_id in self.conversation_memory:
                self.conversation_memory[session_id].clear()
                return True
            return True  # 即使会话不存在也返回成功
        except Exception:
            return False
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """
        获取会话记忆信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            记忆信息字典
        """
        conversation_history = self.conversation_memory[session_id]
        # 计算实际对话轮次（每轮包含用户消息和AI响应）
        memory_length = len(conversation_history) // 2
        return {
            "session_id": session_id,
            "memory_length": memory_length,
            "has_memory": memory_length > 0,
            "total_messages": len(conversation_history)
        }


# 全局智能体实例
agent_instance = ClinicalAgent()
