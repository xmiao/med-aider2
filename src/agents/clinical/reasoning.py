"""
临床推理智能体核心模块
基于SOAP-EB框架的临床推理引擎

核心特性：
- SOAP-EB临床推理框架
- 多轮对话迭代推理
- 假设-演绎循环
- 循证医学支持
- 结构化患者信息记忆
- 思维链输出
- 递归分析和决策
- MCP工具调用集成
"""

import logging
import asyncio
import httpx
import json
from typing import Dict, Any, List, Optional, AsyncGenerator
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.core.config import config
from src.utils.optimizations import (
    cache_result, time_operation, async_executor, 
    optimize_patient_info_extraction, get_performance_summary
)

from src.models.patient import PatientRecord
from .chain import ReasoningChain
from .analysis import RecursiveAnalysisAgent
from src.agents.integration.instruction import InstructionHandler
from src.agents.conversation.manager import ConversationManager
from src.agents.integration.emr import EMRIntegration
from src.utils.helpers import *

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
    - 结构化患者信息记忆
    - 思维链输出
    - 递归分析和决策
    - MCP工具调用集成
    """
    
    def __init__(self):
        """初始化临床推理智能体"""
        logger.info("初始化临床推理智能体...")
        
        # 验证配置
        config.validate_config()
        
        # 初始化语言模型
        self.llm = self._initialize_llm()
        
        # 初始化模块
        self.conversation_manager = ConversationManager()
        self.instruction_handler = InstructionHandler(self.llm)
        self.emr_integration = EMRIntegration()
        self.recursive_agent = RecursiveAnalysisAgent(self)
        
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
    
    def chat(self, message: str, session_id: str = "default", use_recursive_analysis: bool = True) -> Dict[str, Any]:
        """
        与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            use_recursive_analysis: 是否使用递归分析
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 检查是否是简单指令，如果是则直接执行
            simple_action_result = self.instruction_handler.detect_and_execute_instruction(message, session_id)
            if simple_action_result:
                return simple_action_result
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_manager.conversation_memory[session_id]) == 0:
                message = self.emr_integration.enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self.conversation_manager.update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息和思维链
            patient_info = self.conversation_manager.get_patient_info(session_id)
            reasoning_chain = self.conversation_manager.reasoning_chains[session_id]
            
            # 5. 判断是否需要递归分析
            if use_recursive_analysis and self._requires_recursive_analysis(message):
                return self._handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用标准临床推理流程
                return self._handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"临床推理处理失败: {str(e)}")
            return self.conversation_manager.build_error_response(str(e), session_id)
    
    @time_operation("async_chat")
    async def async_chat(self, message: str, session_id: str = "default", use_recursive_analysis: bool = True) -> Dict[str, Any]:
        """
        异步与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            use_recursive_analysis: 是否使用递归分析
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"异步处理会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 异步更新患者信息
            await self._async_update_patient_record(session_id, message)
            
            # 2. 获取当前患者信息和思维链
            patient_info = self.conversation_manager.get_patient_info(session_id)
            reasoning_chain = self.conversation_manager.reasoning_chains[session_id]
            
            # 3. 判断是否需要递归分析
            if use_recursive_analysis and await self._async_requires_recursive_analysis(message):
                return await self._async_handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用异步标准临床推理流程
                return await self._async_handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"异步临床推理处理失败: {str(e)}")
            return self.conversation_manager.build_error_response(str(e), session_id)
    
    def _requires_recursive_analysis(self, message: str) -> bool:
        """判断是否需要递归分析"""
        # 使用LLM分析是否需要复杂任务分解
        analysis_prompt = f"""
        分析以下用户输入，判断是否需要复杂的任务分解和递归执行：
        
        用户输入: {message}
        
        判断标准：
        - 是否包含多个独立的任务或问题？
        - 是否需要外部信息或工具支持？
        - 是否需要分步骤执行？
        - 是否涉及复杂的决策过程？
        
        请返回JSON格式：
        {{
            "requires_recursive": true/false,
            "reason": "判断理由",
            "complexity_level": "low/medium/high"
        }}
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个任务复杂度分析专家。"),
                HumanMessage(content=analysis_prompt)
            ])
            result = json.loads(response.content)
            return result.get("requires_recursive", False)
        except:
            # 如果分析失败，默认使用标准流程
            return False
    
    def _handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理递归分析任务"""
        logger.info(f"启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = self.recursive_agent.analyze_and_plan(message)
        
        # 2. 执行递归计划
        execution_result = self.recursive_agent.execute_recursive_plan(session_id)
        
        # 3. 整合结果
        final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self.conversation_manager.update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_manager.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    def _handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self.conversation_manager.build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 调用语言模型获取临床推理响应
        response = self.llm.invoke(messages)
        
        # 解析响应并更新思维链
        structured_response = self.conversation_manager.parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self.conversation_manager.update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self.conversation_manager.build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )
    
    def _integrate_recursive_results(self, analysis_result: Dict, execution_result: Dict, session_id: str) -> str:
        """整合递归分析结果"""
        # 构建综合响应
        response_parts = []
        
        # 1. 分析概览
        response_parts.append("## 🔄 递归分析概览")
        response_parts.append(f"**核心任务**: {analysis_result.get('core_task', '未知')}")
        response_parts.append(f"**执行策略**: {analysis_result.get('recursive_strategy', '未知')}")
        response_parts.append("")
        
        # 2. 任务执行结果
        response_parts.append("## 📋 任务执行详情")
        for task_result in execution_result.get("execution_results", []):
            task_id = task_result.get("task_id")
            description = task_result.get("description")
            tool_used = task_result.get("tool_used", False)
            
            response_parts.append(f"### 任务 {task_id}: {description}")
            if tool_used:
                response_parts.append("🔧 **工具调用结果**:")
                tool_result = task_result.get("result", {})
                response_parts.append(f"   - 工具类型: {tool_result.get('tool', '未知')}")
                response_parts.append(f"   - 查询内容: {tool_result.get('query', '未知')}")
                response_parts.append(f"   - 结果: {tool_result.get('result', '无结果')}")
                if tool_result.get('evidence_level'):
                    response_parts.append(f"   - 证据等级: {tool_result.get('evidence_level')}")
            else:
                base_result = task_result.get("result", {})
                if base_result.get("success"):
                    response_parts.append("✅ **临床推理结果**:")
                    response_parts.append(base_result.get("response", "无响应"))
                else:
                    response_parts.append("❌ **执行失败**:")
                    response_parts.append(base_result.get("error", "未知错误"))
            response_parts.append("")
        
        # 3. 综合临床分析
        response_parts.append("## 🧠 综合临床分析")
        response_parts.append("基于以上任务执行结果，进行综合临床推理...")
        
        # 使用基础智能体进行最终综合
        final_analysis_prompt = f"""
        基于以下递归分析结果，进行综合临床推理：

        分析概览: {analysis_result}
        执行结果: {execution_result}

        请提供：
        1. 综合诊断评估
        2. 基于证据的治疗建议
        3. 风险评估和随访计划
        4. 患者教育要点

        使用SOAP-EB框架组织你的回答。
        """
        
        try:
            final_response = self.llm.invoke([
                SystemMessage(content="你是一个临床推理专家，能够整合多个任务结果进行综合诊断。"),
                HumanMessage(content=final_analysis_prompt)
            ])
            response_parts.append(final_response.content)
        except Exception as e:
            response_parts.append(f"综合分析失败: {str(e)}")
        
        return "\n".join(response_parts)
    
    # ==================== 异步优化方法 ====================
    
    async def _async_update_patient_record(self, session_id: str, message: str) -> None:
        """异步更新患者信息记录"""
        patient_record = self.conversation_manager.patient_records[session_id]
        
        # 使用优化的患者信息提取
        extracted_info = optimize_patient_info_extraction(patient_record, message)
        
        # 更新患者信息
        if extracted_info.get("demographics"):
            patient_record.demographics.update(extracted_info["demographics"])
        
        if extracted_info.get("symptoms"):
            for symptom in extracted_info["symptoms"]:
                if symptom and symptom not in patient_record.symptoms:
                    patient_record.symptoms.append(symptom)
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": self._get_timestamp(),
            "event": "患者描述",
            "content": message
        })
    
    async def _async_requires_recursive_analysis(self, message: str) -> bool:
        """异步判断是否需要递归分析"""
        # 使用简化的判断逻辑，避免额外的LLM调用
        complexity_keywords = ["多个", "复杂", "详细", "全面", "系统", "分步骤", "多方面"]
        if any(keyword in message for keyword in complexity_keywords):
            return True
        
        # 如果消息长度超过阈值，考虑使用递归分析
        if len(message) > 200:
            return True
        
        return False
    
    async def _async_handle_recursive_analysis(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理递归分析任务"""
        logger.info(f"异步启动递归分析: {message[:50]}...")
        
        # 1. 分析和规划
        analysis_result = self.recursive_agent.analyze_and_plan(message)
        
        # 2. 异步执行递归计划
        execution_result = await self.recursive_agent.async_execute_recursive_plan(session_id)
        
        # 3. 整合结果
        final_response = self._integrate_recursive_results(analysis_result, execution_result, session_id)
        
        # 4. 更新记忆
        self.conversation_manager.update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_manager.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    async def _async_handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self.conversation_manager.build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 异步调用语言模型获取临床推理响应
        response = await async_executor.invoke_async(self.llm, messages)
        
        # 解析响应并更新思维链
        structured_response = self.conversation_manager.parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self.conversation_manager.update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self.conversation_manager.build_enhanced_response(
            structured_response, session_id, patient_info, reasoning_chain
        )
    
    async def stream_chat(self, message: str, session_id: str = "default") -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式与智能体进行临床推理对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Yields:
            流式响应事件
        """
        logger.info(f"处理流式会话 {session_id} 的临床推理: {message[:50]}...")
        
        try:
            # 1. 检查是否是简单指令，如果是则直接执行
            simple_action_result = self.instruction_handler.detect_and_execute_instruction(message, session_id)
            if simple_action_result:
                # 对于简单指令，直接返回完整响应，不使用流式
                yield {"type": "start", "session_id": session_id}
                yield {"type": "instruction", "content": "✅ 识别到系统指令，正在执行..."}
                yield {"type": "chunk", "content": simple_action_result.get("response", "")}
                yield {"type": "end", "success": True}
                return
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_manager.conversation_memory[session_id]) == 0:
                message = self.emr_integration.enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self.conversation_manager.update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息
            patient_info = self.conversation_manager.get_patient_info(session_id)
            
            # 5. 构建临床推理消息
            messages = self.conversation_manager.build_clinical_reasoning_messages(message, session_id, patient_info)
            
            # 6. 发送开始事件
            yield {"type": "start", "session_id": session_id}
            
            # 7. 发送思考事件
            yield {"type": "thinking", "content": "🧠 正在分析临床信息..."}
            
            # 8. 使用真正的LLM流式输出
            full_response = ""
            async for chunk in self._stream_llm_response(messages):
                if chunk.get("type") == "chunk":
                    content = chunk.get("content", "")
                    full_response += content
                    yield {"type": "chunk", "content": content}
                elif chunk.get("type") == "thinking":
                    yield {"type": "reasoning_chunk", "content": chunk.get("content", "")}
            
            # 9. 更新会话记忆
            self.conversation_manager.update_clinical_memory(session_id, message, full_response)
            
            # 10. 发送结束事件
            yield {"type": "end", "success": True}
            
        except Exception as e:
            logger.error(f"流式临床推理处理失败: {str(e)}")
            yield {"type": "error", "content": f"处理失败: {str(e)}"}
            yield {"type": "end", "success": False}

    async def _stream_llm_response(self, messages: List) -> AsyncGenerator[Dict[str, Any], None]:
        """
        真正的LLM流式响应生成器
        
        Args:
            messages: 消息列表
            
        Yields:
            流式响应事件
        """
        try:
            # 使用httpx直接调用API实现真正的流式输出
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {config.OPENAI_API_KEY}"
            }
            
            # 构建请求体
            request_body = {
                "model": config.AGENT_MODEL,
                "messages": [
                    {
                        "role": "system" if isinstance(msg, SystemMessage) else 
                               "user" if isinstance(msg, HumanMessage) else 
                               "assistant",
                        "content": msg.content
                    }
                    for msg in messages
                ],
                "temperature": config.AGENT_TEMPERATURE,
                "max_tokens": config.MAX_TOKENS,
                "stream": True
            }
            
            # 发送流式请求
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{config.OPENAI_BASE_URL}/chat/completions",
                    headers=headers,
                    json=request_body
                ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        yield {"type": "error", "content": f"API请求失败: {response.status_code} - {error_text.decode()}"}
                        return
                    
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if line.startswith("data: "):
                            data = line[6:]  # 移除 'data: ' 前缀
                            
                            if data == "[DONE]":
                                break
                            
                            try:
                                chunk_data = json.loads(data)
                                choices = chunk_data.get("choices", [])
                                if choices:
                                    choice = choices[0]
                                    delta = choice.get("delta", {})
                                    
                                    if "content" in delta:
                                        content = delta["content"]
                                        yield {"type": "chunk", "content": content}
                                    
                                    if choice.get("finish_reason") == "stop":
                                        break
                                        
                            except json.JSONDecodeError:
                                continue
                                
        except Exception as e:
            logger.error(f"LLM流式请求失败: {str(e)}")
            yield {"type": "error", "content": f"流式请求失败: {str(e)}"}

    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def clear_memory(self, session_id: str = "default") -> bool:
        """清除指定会话的记忆和状态"""
        return self.conversation_manager.clear_memory(session_id)
    
    def get_patient_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取患者结构化信息"""
        return self.conversation_manager.get_patient_info(session_id)
    
    def get_reasoning_chain(self, session_id: str = "default") -> List[Dict]:
        """获取思维链信息"""
        return self.conversation_manager.get_reasoning_chain(session_id)
    
    def get_memory_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取会话记忆信息"""
        return self.conversation_manager.get_memory_info(session_id)


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
