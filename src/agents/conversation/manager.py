"""
对话管理模块
负责会话记忆管理和对话流程控制
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.models.patient import PatientRecord
from src.agents.clinical.chain import ReasoningChain

logger = logging.getLogger(__name__)


class ConversationManager:
    """对话管理器"""
    
    def __init__(self):
        # 会话记忆存储
        self.conversation_memory = defaultdict(list)
        
        # 患者信息结构化存储
        self.patient_records = defaultdict(PatientRecord)
        
        # 思维链存储
        self.reasoning_chains = defaultdict(ReasoningChain)
        
        # 常量定义
        self.MAX_MEMORY_LENGTH = 12  # 最大记忆轮次
    
    def update_patient_record(self, session_id: str, message: str) -> None:
        """更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        patient_record.update_from_text(message, None)  # 这里需要传入LLM实例
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": datetime.now().isoformat(),
            "event": "患者描述",
            "content": message
        })
    
    def build_clinical_reasoning_messages(self, message: str, session_id: str, patient_info: Dict) -> List:
        """构建临床推理消息列表"""
        # 获取会话历史
        conversation_history = self.conversation_memory[session_id]
        
        # 构建消息列表
        messages = [
            SystemMessage(content=self._get_enhanced_system_prompt(patient_info))
        ]
        
        # 添加历史对话
        messages.extend(conversation_history)
        
        # 添加当前消息
        messages.append(HumanMessage(content=message))
        
        return messages
    
    def _get_enhanced_system_prompt(self, patient_info: Dict) -> str:
        """获取增强的系统提示，包含思维链要求"""
        import json
        return f"""# 临床推理智能体

## 核心任务
基于SOAP-EB框架进行临床推理分析。

## 推理流程
1. **数据收集**：提取关键信息，识别信息缺口
2. **假设生成**：基于数据形成诊断假设
3. **证据评估**：验证每个假设的支持证据
4. **决策制定**：制定诊断和治疗计划

## 当前患者信息
{json.dumps(patient_info, ensure_ascii=False, indent=2)}

## 重要指令
- 你的分析过程会被系统自动提取并用<think>标签包裹
- 你的最终回答应该直接明了，不包含分析过程
- 使用SOAP-EB框架组织最终回答，但不要提及推理步骤

## 输出格式
直接提供临床建议，使用SOAP-EB框架：
- **S**：主观信息总结
- **O**：客观数据分析
- **A**：评估与鉴别诊断
- **P**：治疗计划
- **EB**：循证依据

请提供直接明了的临床建议..."""
    
    def parse_and_update_reasoning(self, session_id: str, response: str) -> Dict[str, Any]:
        """解析响应并更新思维链"""
        reasoning_chain = self.reasoning_chains[session_id]
        
        # 只在第一次对话时添加基础步骤，避免重复
        if len(reasoning_chain.steps) == 0:
            # 添加数据采集步骤
            reasoning_chain.add_step("数据采集", "从患者输入中提取关键临床信息")
            
            # 添加假设形成步骤
            reasoning_chain.add_step("假设形成", "基于症状和病史形成初步诊断假设")
            
            # 添加推理验证步骤  
            reasoning_chain.add_step("推理验证", "评估每个假设的支持证据和排除标准")
            
            # 添加决策制定步骤
            reasoning_chain.add_step("决策制定", "制定诊断和治疗计划")
        
        # 分离分析过程和最终回答
        formatted_response = self._format_response_with_thinking(response, reasoning_chain)
        
        return {
            "original_response": response,
            "formatted_response": formatted_response,
            "reasoning_steps": len(reasoning_chain.steps)
        }
    
    def _format_response_with_thinking(self, response: str, reasoning_chain: ReasoningChain) -> str:
        """格式化响应，用<think>包住分析过程，在think标签后重新给出原始问题的答案"""
        # 提取思维链作为分析过程（已经包含<think>标签）
        thinking_content = reasoning_chain.to_markdown()
        
        # 从原始响应中提取关键信息，重新构建答案
        # 这里我们基于思维链和原始响应，重新总结答案
        summary_answer = self._extract_summary_answer(response)
        
        # 构建格式化响应 - 在think标签后重新给出原始问题的答案
        formatted_response = f"""{thinking_content}

## 💡 核心答案

{summary_answer}"""
        
        return formatted_response
    
    def _extract_summary_answer(self, response: str) -> str:
        """从原始响应中提取并重新总结答案"""
        # 这里可以添加逻辑来从响应中提取关键信息并重新组织
        # 目前先返回原始响应，后续可以增强这个逻辑
        return response
    
    def update_clinical_memory(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新临床记忆"""
        # 添加用户消息和AI响应到记忆
        self.conversation_memory[session_id].append(HumanMessage(content=user_message))
        self.conversation_memory[session_id].append(AIMessage(content=ai_response))
        
        # 限制记忆长度，避免token超限
        if len(self.conversation_memory[session_id]) > self.MAX_MEMORY_LENGTH * 2:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-self.MAX_MEMORY_LENGTH * 2:]
        
        logger.info(f"会话 {session_id} 临床记忆更新，当前长度: {len(self.conversation_memory[session_id])}")
    
    def build_enhanced_response(self, structured_response: Dict, session_id: str, 
                               patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """构建增强的临床推理响应"""
        return {
            "success": True,
            "response": structured_response["formatted_response"],
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "SOAP-EB",
            "patient_info": patient_info,
            "reasoning_steps": structured_response["reasoning_steps"],
            "has_structured_data": bool(patient_info.get("demographics") or patient_info.get("symptoms"))
        }
    
    def build_error_response(self, error: str, session_id: str) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "success": False,
            "error": error,
            "session_id": session_id,
            "timestamp": self._get_timestamp()
        }
    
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
            if session_id in self.patient_records:
                self.patient_records[session_id] = PatientRecord()
            if session_id in self.reasoning_chains:
                self.reasoning_chains[session_id] = ReasoningChain()
            logger.info(f"已清除会话 {session_id} 的所有记忆和状态")
            return True
        except Exception as e:
            logger.error(f"清除临床记忆失败: {str(e)}")
            return False
    
    def get_patient_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取患者结构化信息"""
        patient_record = self.patient_records[session_id]
        return patient_record.to_dict()
    
    def get_reasoning_chain(self, session_id: str = "default") -> List[Dict]:
        """获取思维链信息"""
        reasoning_chain = self.reasoning_chains[session_id]
        return reasoning_chain.steps
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """
        获取会话记忆信息
        
        Args:
            session_id: 会话标识符
            
        Returns:
            Dict包含完整的会话状态信息
        """
        conversation_history = self.conversation_memory[session_id]
        memory_length = len(conversation_history) // 2
        patient_info = self.get_patient_info(session_id)
        reasoning_steps = len(self.get_reasoning_chain(session_id))
        
        return {
            "session_id": session_id,
            "memory_length": memory_length,
            "has_memory": memory_length > 0,
            "total_messages": len(conversation_history),
            "patient_info": patient_info,
            "reasoning_steps": reasoning_steps,
            "has_structured_data": bool(patient_info.get("demographics") or patient_info.get("symptoms"))
        }
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        return datetime.now().isoformat()
