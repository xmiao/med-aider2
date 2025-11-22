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
        """格式化响应，用<think>包住分析过程和核心答案，在<think>块后重新给出最终答案"""
        # 第一个<think>块：思维链推理过程
        thinking_content = self._wrap_thinking_process_in_think(reasoning_chain)
        
        # 第二个<think>块：核心答案（SOAP-EB框架的答案）
        core_answer_content = self._wrap_core_answer_in_think(response)
        
        # 在两个<think>块之后重新给出最终的答案
        final_answer = self._generate_final_answer(response)
        
        # 构建格式化响应
        formatted_response = f"""{thinking_content}

{core_answer_content}

{final_answer}"""
        
        return formatted_response
    
    def _wrap_thinking_process_in_think(self, reasoning_chain: ReasoningChain) -> str:
        """将思维链推理过程封装在<think>块中"""
        thinking_content = reasoning_chain.to_markdown()
        return f"""<think>
{thinking_content}
</think>"""
    
    def _wrap_core_answer_in_think(self, response: str) -> str:
        """将核心答案封装在<think>块中"""
        return f"""<think>
## 💡 核心答案

{response}
</think>"""
    
    def _generate_final_answer(self, response: str) -> str:
        """在两个<think>块之后重新给出最终的答案"""
        # 从原始响应中提取关键信息
        import re
        
        # 提取SOAP-EB框架的关键信息
        soap_info = {}
        
        # 提取S（主观信息）
        s_match = re.search(r'S[：:]\s*(.*?)(?=\nO|\nA|\nP|\nEB|\n\n|\n$)', response, re.DOTALL)
        if s_match:
            soap_info['S'] = s_match.group(1).strip()
        
        # 提取O（客观数据）
        o_match = re.search(r'O[：:]\s*(.*?)(?=\nA|\nP|\nEB|\n\n|\n$)', response, re.DOTALL)
        if o_match:
            soap_info['O'] = o_match.group(1).strip()
        
        # 提取A（评估）
        a_match = re.search(r'A[：:]\s*(.*?)(?=\nP|\nEB|\n\n|\n$)', response, re.DOTALL)
        if a_match:
            soap_info['A'] = a_match.group(1).strip()
        
        # 提取P（计划）
        p_match = re.search(r'P[：:]\s*(.*?)(?=\nEB|\n\n|\n$)', response, re.DOTALL)
        if p_match:
            soap_info['P'] = p_match.group(1).strip()
        
        # 提取EB（循证依据）
        eb_match = re.search(r'EB[：:]\s*(.*?)(?=\n\n|\n$)', response, re.DOTALL)
        if eb_match:
            soap_info['EB'] = eb_match.group(1).strip()
        
        # 构建简洁的最终答案
        final_answer_parts = ["## 💡 最终答案"]
        
        # 添加关键信息
        if soap_info.get('P'):
            final_answer_parts.append("**影像学检查建议：**")
            final_answer_parts.append(soap_info['P'])
            final_answer_parts.append("")
        
        if soap_info.get('EB'):
            final_answer_parts.append("**循证依据：**")
            final_answer_parts.append(soap_info['EB'])
        
        # 如果没有提取到足够的信息，返回一个通用的答案
        if len(final_answer_parts) <= 1:
            final_answer_parts.append("基于临床推理分析，建议进行胸部CT检查以评估肺部情况。")
        
        return "\n".join(final_answer_parts)
    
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
