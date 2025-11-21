"""
Med-Aider2 临床思维智能体核心模块
基于SOAP-EB框架的临床推理引擎

核心特性：
- SOAP-EB临床推理框架
- 多轮对话迭代推理
- 假设-演绎循环
- 循证医学支持
- 会话状态管理
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.config import config


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClinicalReasoningAgent:
    """
    临床推理智能体
    
    基于SOAP-EB框架，实现真正的临床思维过程：
    - 数据采集与激活
    - 形成假设
    - 假设-演绎循环
    - 诊断与决策
    - 反思与元认知
    """
    
    # 常量定义
    MAX_MEMORY_LENGTH = 12  # 最大记忆轮次
    MAX_DIFFERENTIAL_DIAGNOSIS = 5  # 最大鉴别诊断数量
    
    def __init__(self):
        """初始化临床推理智能体"""
        logger.info("初始化临床推理智能体...")
        
        # 验证配置
        config.validate_config()
        
        # 初始化语言模型
        self.llm = self._initialize_llm()
        
        # 会话记忆存储
        self.conversation_memory = defaultdict(list)
        
        # 会话状态存储（用于跟踪推理状态）
        self.session_states = defaultdict(dict)
        
        logger.info("临床推理智能体初始化完成")
    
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
        与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 获取当前会话状态
            session_state = self._get_session_state(session_id)
            
            # 2. 构建增强的临床推理消息
            messages = self._build_clinical_reasoning_messages(message, session_id, session_state)
            
            # 3. 调用语言模型获取临床推理响应
            response = self.llm.invoke(messages)
            
            # 4. 更新会话记忆和状态
            self._update_clinical_memory(session_id, message, response.content)
            self._update_session_state(session_id, message, response.content)
            
            # 5. 返回标准化临床推理响应
            return self._build_clinical_response(
                response.content, session_id, len(self.conversation_memory[session_id])
            )
            
        except Exception as e:
            logger.error(f"临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
    def _build_clinical_reasoning_messages(self, message: str, session_id: str, session_state: Dict) -> List:
        """构建临床推理消息列表"""
        # 获取会话历史
        conversation_history = self.conversation_memory[session_id]
        
        # 构建消息列表
        messages = [
            SystemMessage(content=self._get_soap_eb_system_prompt(session_state))
        ]
        
        # 添加历史对话
        messages.extend(conversation_history)
        
        # 添加当前消息
        messages.append(HumanMessage(content=message))
        
        return messages
    
    def _get_soap_eb_system_prompt(self, session_state: Dict) -> str:
        """获取SOAP-EB临床推理系统提示"""
        return f"""你是一位顶级的临床医生智能体，你的核心任务是模拟严谨、循证的临床推理过程。
你必须严格遵循以下 **SOAP-EB** 框架，并清晰地展示你的每一步思考。

**框架：SOAP-EB (Subjective, Objective, Assessment, Plan, Evidence-Based)**

1.  **S (主观信息):** 
    - 提取并总结用户输入中的所有主观信息（主诉、症状、病史等）
    - 与之前的对话历史进行信息整合
    - 识别信息缺口和需要澄清的关键点

2.  **O (客观信息):**
    - 整合所有已知的客观信息（生命体征、检查结果）
    - 明确当前缺乏的关键客观数据
    - 基于现有信息评估客观证据的可靠性

3.  **A (评估与推理):** 
    **这是最关键的部分，必须详细展开：**
    
    *   **问题列表:** 列出1-3个最核心的临床问题
    *   **鉴别诊断:** 
        - 列出可能的诊断（最多{self.MAX_DIFFERENTIAL_DIAGNOSIS}个）
        - 对每个诊断提供"支持点"和"不支持点"
        - 评估可能性（高/中/低）
        - 说明诊断的优先级排序
    *   **关键信息差:** 
        - 明确指出为了明确诊断，目前最需要的信息是什么
        - 提出具体的下一步信息收集计划

4.  **P (计划):**
    *   **诊断计划:** 提出下一步的检查或问诊建议
    *   **治疗计划:** 如果可能，提出初步治疗建议
    *   **患者教育:** 给出需要向患者解释和沟通的关键点

5.  **EB (循证支持):**
    *   在形成关键诊断或治疗建议时，必须引用循证依据
    *   说明建议的循证医学等级
    *   明确说明证据的局限性

**重要规则:**
- 你的回答必须严格按照 S-O-A-P-EB 的结构组织
- 推理过程必须有理有据，不能凭空下结论
- 表达不确定性，使用"可能性为"、"需要排除"、"倾向于"等词语
- 保持专业、严谨、谨慎的态度
- 在多轮对话中，要基于新信息不断修正推理

**当前会话状态:**
{self._format_session_state(session_state)}

请开始你的临床推理..."""
    
    def _format_session_state(self, session_state: Dict) -> str:
        """格式化会话状态信息"""
        if not session_state:
            return "这是第一次对话，开始新的临床推理过程。"
        
        state_info = []
        if 'differential_diagnosis' in session_state:
            state_info.append(f"当前鉴别诊断: {session_state['differential_diagnosis']}")
        if 'key_questions' in session_state:
            state_info.append(f"待澄清问题: {session_state['key_questions']}")
        if 'assessment' in session_state:
            state_info.append(f"初步评估: {session_state['assessment']}")
        
        return "\n".join(state_info) if state_info else "会话状态正常"
    
    def _get_session_state(self, session_id: str) -> Dict:
        """获取会话状态"""
        return self.session_states.get(session_id, {})
    
    def _update_session_state(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新会话状态"""
        # 这里可以添加更复杂的逻辑来从AI响应中提取状态信息
        # 目前使用简化的状态跟踪
        current_state = self.session_states.get(session_id, {})
        
        # 更新关键信息
        current_state['last_interaction'] = datetime.now().isoformat()
        current_state['message_count'] = current_state.get('message_count', 0) + 1
        
        self.session_states[session_id] = current_state
    
    def _update_clinical_memory(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新临床记忆"""
        # 添加用户消息和AI响应到记忆
        self.conversation_memory[session_id].append(HumanMessage(content=user_message))
        self.conversation_memory[session_id].append(AIMessage(content=ai_response))
        
        # 限制记忆长度，避免token超限
        if len(self.conversation_memory[session_id]) > self.MAX_MEMORY_LENGTH * 2:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-self.MAX_MEMORY_LENGTH * 2:]
        
        logger.info(f"会话 {session_id} 临床记忆更新，当前长度: {len(self.conversation_memory[session_id])}")
    
    def _build_clinical_response(self, response: str, session_id: str, memory_length: int) -> Dict[str, Any]:
        """构建临床推理响应"""
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": memory_length,
            "reasoning_framework": "SOAP-EB"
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
        清除指定会话的记忆和状态
        
        Args:
            session_id: 会话标识符
            
        Returns:
            bool: 操作是否成功
        """
        try:
            if session_id in self.conversation_memory:
                self.conversation_memory[session_id].clear()
            if session_id in self.session_states:
                self.session_states[session_id] = {}
            logger.info(f"已清除会话 {session_id} 的临床记忆和状态")
            return True
        except Exception as e:
            logger.error(f"清除临床记忆失败: {str(e)}")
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
            - session_state: 会话状态信息
        """
        conversation_history = self.conversation_memory[session_id]
        memory_length = len(conversation_history) // 2  # 每轮包含用户消息和AI响应
        session_state = self.session_states.get(session_id, {})
        
        return {
            "session_id": session_id,
            "memory_length": memory_length,
            "has_memory": memory_length > 0,
            "total_messages": len(conversation_history),
            "session_state": session_state
        }


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
