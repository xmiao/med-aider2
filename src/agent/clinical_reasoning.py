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
import json
import re
import asyncio
import httpx
from typing import Dict, Any, List, Optional, AsyncGenerator
from datetime import datetime
from collections import defaultdict
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.config import config
from src.optimizations import (
    cache_result, time_operation, async_executor, 
    optimize_patient_info_extraction, get_performance_summary
)
from src.mcp_tools import call_mcp_tool, get_available_patients

from .patient_record import PatientRecord
from .reasoning_chain import ReasoningChain
from .recursive_analysis import RecursiveAnalysisAgent
from .helpers import *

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
        
        # 患者信息结构化存储
        self.patient_records = defaultdict(PatientRecord)
        
        # 思维链存储
        self.reasoning_chains = defaultdict(ReasoningChain)
        
        # 递归分析智能体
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
            simple_action_result = self._handle_simple_actions(message, session_id)
            if simple_action_result:
                return simple_action_result
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_memory[session_id]) == 0:
                message = self._enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self._update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息和思维链
            patient_info = self.patient_records[session_id].to_dict()
            reasoning_chain = self.reasoning_chains[session_id]
            
            # 5. 判断是否需要递归分析
            if use_recursive_analysis and self._requires_recursive_analysis(message):
                return self._handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用标准临床推理流程
                return self._handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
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
            patient_info = self.patient_records[session_id].to_dict()
            reasoning_chain = self.reasoning_chains[session_id]
            
            # 3. 判断是否需要递归分析
            if use_recursive_analysis and await self._async_requires_recursive_analysis(message):
                return await self._async_handle_recursive_analysis(message, session_id, patient_info, reasoning_chain)
            else:
                # 使用异步标准临床推理流程
                return await self._async_handle_standard_clinical_reasoning(message, session_id, patient_info, reasoning_chain)
            
        except Exception as e:
            logger.error(f"异步临床推理处理失败: {str(e)}")
            return self._build_error_response(str(e), session_id)
    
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
        self._update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    def _handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 调用语言模型获取临床推理响应
        response = self.llm.invoke(messages)
        
        # 解析响应并更新思维链
        structured_response = self._parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self._build_enhanced_response(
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
    
    def _update_patient_record(self, session_id: str, message: str) -> None:
        """更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        patient_record.update_from_text(message, self.llm)
        
        # 添加时间线记录
        patient_record.timeline.append({
            "timestamp": datetime.now().isoformat(),
            "event": "患者描述",
            "content": message
        })
    
    def _build_clinical_reasoning_messages(self, message: str, session_id: str, patient_info: Dict) -> List:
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

## 输出格式
使用SOAP-EB框架组织回答：
- **S**：主观信息总结
- **O**：客观数据分析
- **A**：评估与鉴别诊断
- **P**：治疗计划
- **EB**：循证依据

请开始临床推理..."""
    
    def _parse_and_update_reasoning(self, session_id: str, response: str) -> Dict[str, Any]:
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
        
        # 格式化响应，包含思维链
        formatted_response = f"{reasoning_chain.to_markdown()}\n\n{response}"
        
        return {
            "original_response": response,
            "formatted_response": formatted_response,
            "reasoning_steps": len(reasoning_chain.steps)
        }
    
    def _update_clinical_memory(self, session_id: str, user_message: str, ai_response: str) -> None:
        """更新临床记忆"""
        # 添加用户消息和AI响应到记忆
        self.conversation_memory[session_id].append(HumanMessage(content=user_message))
        self.conversation_memory[session_id].append(AIMessage(content=ai_response))
        
        # 限制记忆长度，避免token超限
        if len(self.conversation_memory[session_id]) > self.MAX_MEMORY_LENGTH * 2:
            self.conversation_memory[session_id] = self.conversation_memory[session_id][-self.MAX_MEMORY_LENGTH * 2:]
        
        logger.info(f"会话 {session_id} 临床记忆更新，当前长度: {len(self.conversation_memory[session_id])}")
    
    def _build_enhanced_response(self, structured_response: Dict, session_id: str, 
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
    
    def _build_error_response(self, error: str, session_id: str) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "success": False,
            "error": error,
            "session_id": session_id,
            "timestamp": self._get_timestamp()
        }
    
    # ==================== 异步优化方法 ====================
    
    async def _async_update_patient_record(self, session_id: str, message: str) -> None:
        """异步更新患者信息记录"""
        patient_record = self.patient_records[session_id]
        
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
            "timestamp": datetime.now().isoformat(),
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
        self._update_clinical_memory(session_id, message, final_response)
        
        return {
            "success": True,
            "response": final_response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "递归SOAP-EB",
            "patient_info": patient_info,
            "recursive_analysis": True,
            "analysis_result": analysis_result,
            "execution_result": execution_result
        }
    
    async def _async_handle_standard_clinical_reasoning(self, message: str, session_id: str, patient_info: Dict, reasoning_chain: ReasoningChain) -> Dict[str, Any]:
        """异步处理标准临床推理"""
        # 构建增强的临床推理消息
        messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
        
        # 异步调用语言模型获取临床推理响应
        response = await async_executor.invoke_async(self.llm, messages)
        
        # 解析响应并更新思维链
        structured_response = self._parse_and_update_reasoning(session_id, response.content)
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, structured_response["formatted_response"])
        
        # 返回增强的临床推理响应
        return self._build_enhanced_response(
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
            simple_action_result = self._handle_simple_actions(message, session_id)
            if simple_action_result:
                # 对于简单指令，直接返回完整响应，不使用流式
                yield {"type": "start", "session_id": session_id}
                yield {"type": "instruction", "content": "✅ 识别到系统指令，正在执行..."}
                yield {"type": "chunk", "content": simple_action_result.get("response", "")}
                yield {"type": "end", "success": True}
                return
            
            # 2. 如果是第一次对话，自动导入EMR环境信息
            if len(self.conversation_memory[session_id]) == 0:
                message = self._enhance_message_with_emr_context(message, session_id)
            
            # 3. 更新患者信息
            self._update_patient_record(session_id, message)
            
            # 4. 获取当前患者信息
            patient_info = self.patient_records[session_id].to_dict()
            
            # 5. 构建临床推理消息
            messages = self._build_clinical_reasoning_messages(message, session_id, patient_info)
            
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
            self._update_clinical_memory(session_id, message, full_response)
            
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

    
    def _enhance_message_with_emr_context(self, message: str, session_id: str) -> str:
        """
        在第一次对话时自动导入EMR环境信息
        
        Args:
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            增强后的消息，包含EMR环境信息
        """
        logger.info(f"为会话 {session_id} 自动导入EMR环境信息...")
        
        try:
            # 1. 获取可用患者列表
            available_patients = get_available_patients()
            if not available_patients:
                logger.warning("没有可用的患者记录")
                return message
            
            # 2. 获取第一个患者的完整信息作为默认上下文
            default_patient_id = available_patients[0]
            
            # 3. 获取患者记录
            patient_result = call_mcp_tool("get_patient_record", patient_id=default_patient_id)
            if not patient_result.get("success"):
                logger.warning(f"获取患者记录失败: {patient_result.get('error')}")
                return message
            
            patient_record = patient_result["record"]
            
            # 4. 获取EMR页面上下文
            emr_context_result = call_mcp_tool("get_emr_page_context", patient_id=default_patient_id, page_type="overview")
            emr_context = emr_context_result.get("context", {}) if emr_context_result.get("success") else {}
            
            # 5. 构建增强的消息
            enhanced_message = f"""
## 📋 当前EMR系统状态：

### 👤 当前患者信息：
- **患者ID**: {default_patient_id}
- **姓名**: {patient_record.get('name', '未知')}
- **年龄**: {patient_record.get('age', '未知')}
- **性别**: {patient_record.get('gender', '未知')}
- **主诉**: {patient_record.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {patient_record.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📄 当前EMR页面：
- **页面类型**: {emr_context.get('current_page', '患者概览')}
- **活跃警报**: {', '.join(emr_context.get('active_alerts', [])) if emr_context.get('active_alerts') else '无'}

### 🔍 患者关键信息：
- **生命体征**: {patient_record.get('current_visit', {}).get('vital_signs', {})}
- **实验室结果**: {patient_record.get('current_visit', {}).get('lab_results', {})}
- **当前症状**: {', '.join(patient_record.get('current_visit', {}).get('symptoms', [])) if patient_record.get('current_visit', {}).get('symptoms') else '无'}

### 📊 系统状态：
- **可用患者总数**: {len(available_patients)}
- **当前会话**: {session_id}
- **数据来源**: 本地EMR数据库

---

**用户问题**: {message}

请基于以上EMR系统状态和患者信息，进行临床推理分析。
"""
            
            logger.info(f"成功导入EMR环境信息，患者: {patient_record.get('name')} (ID: {default_patient_id})")
            return enhanced_message
            
        except Exception as e:
            logger.error(f"导入EMR环境信息失败: {str(e)}")
            return message
    
    def _handle_simple_actions(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        使用大语言模型识别和处理简单指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            如果是指令则返回响应，否则返回None
        """
        # 使用LLM进行指令识别
        instruction_result = self._detect_instruction_with_llm(message, session_id)
        
        if instruction_result and instruction_result.get("is_instruction"):
            logger.info(f"LLM检测到指令: {message} -> {instruction_result.get('action_type')}")
            return self._execute_instruction(instruction_result, message, session_id)
        
        # 如果不是指令，返回None继续正常流程
        return None
    
    def _detect_instruction_with_llm(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        使用大语言模型识别用户输入是否为指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            指令识别结果，包含指令类型和参数
        """
        instruction_prompt = f"""
        请分析以下用户输入，判断是否为系统指令，并识别指令类型和参数：

        用户输入: "{message}"

        可识别的指令类型：
        - open_patient: 打开/切换/查看患者 (参数: patient_name)
        - list_patients: 患者列表
        - clear_memory: 清空记忆/重置会话
        - help: 帮助
        - status: 状态
        - view_labs: 查看实验室结果 (参数: patient_name)
        - view_medications: 查看药物信息 (参数: patient_name)
        - view_history: 查看病史 (参数: patient_name)
        - view_treatment: 查看治疗计划 (参数: patient_name)
        - search_patients: 搜索患者 (参数: search_criteria)
        - navigate_emr: 导航EMR页面 (参数: page_type)
        - view_imaging: 查看影像学检查 (参数: patient_name, exam_type)
        - view_vitals: 查看生命体征 (参数: patient_name)
        - view_allergies: 查看过敏信息 (参数: patient_name)
        - view_procedures: 查看手术/操作记录 (参数: patient_name)
        - view_consultations: 查看会诊记录 (参数: patient_name)
        - view_discharge_summary: 查看出院小结 (参数: patient_name)
        - view_emergency_contacts: 查看紧急联系人 (参数: patient_name)
        - view_insurance: 查看保险信息 (参数: patient_name)
        - view_appointments: 查看预约信息 (参数: patient_name)
        - view_prescriptions: 查看处方信息 (参数: patient_name)
        - view_medication_history: 查看用药历史 (参数: patient_name)
        - view_immunizations: 查看免疫接种记录 (参数: patient_name)
        - view_family_history: 查看家族史 (参数: patient_name)
        - view_social_history: 查看社会史 (参数: patient_name)
        - view_risk_factors: 查看危险因素 (参数: patient_name)
        - view_quality_measures: 查看质量指标 (参数: patient_name)
        - clinical_query: 临床问题 (需要复杂推理)
        - other: 其他非指令内容

        请以JSON格式返回分析结果：
        {{
            "is_instruction": true/false,
            "action_type": "指令类型",
            "confidence": 0.0-1.0,
            "parameters": {{
                "patient_name": "患者姓名或ID (如果适用)",
                "search_criteria": "搜索条件 (如果适用)",
                "page_type": "页面类型 (如果适用)",
                "exam_type": "检查类型 (如果适用)",
                "other_params": "其他参数"
            }},
            "reasoning": "判断理由"
        }}

        判断标准：
        - 如果是明确的系统操作指令，返回 is_instruction: true
        - 如果是临床问题或需要复杂推理的内容，返回 is_instruction: false
        - 如果指令不明确，返回 is_instruction: false
        
        特别注意：
        - 对于"最近一次ct"、"查看ct结果"、"胸部x光"等医疗检查查询，识别为 view_imaging 指令
        - 对于"患者症状"、"诊断建议"等临床推理问题，识别为 clinical_query
        - 对于"打开患者"、"患者列表"等系统操作，识别为相应指令
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个指令识别专家，能够准确判断用户输入是否为系统指令。请确保返回有效的JSON格式。"),
                HumanMessage(content=instruction_prompt)
            ])
            
            # 清理响应内容，确保是有效的JSON
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            
            # 验证结果格式
            if not isinstance(result, dict) or "is_instruction" not in result:
                return None
            
            # 只在高置信度时返回指令结果
            confidence = result.get("confidence", 0.0)
            if result.get("is_instruction") and confidence >= 0.7:
                return result
            else:
                return None
                
        except Exception as e:
            logger.warning(f"LLM指令识别失败，使用后备方法: {str(e)}")
            return self._fallback_instruction_detection(message)
    
    def _fallback_instruction_detection(self, message: str) -> Optional[Dict[str, Any]]:
        """
        后备指令识别方法（当LLM识别失败时使用）
        
        Args:
            message: 用户输入的消息
            
        Returns:
            指令识别结果
        """
        # 定义后备指令模式
        fallback_patterns = {
            r'(打开|切换|查看)患者\s*(\S+)': {
                "is_instruction": True,
                "action_type": "open_patient",
                "confidence": 0.9,
                "parameters": {"patient_name": None}
            },
            r'患者列表': {
                "is_instruction": True,
                "action_type": "list_patients",
                "confidence": 0.95,
                "parameters": {}
            },
            r'(清空记忆|重置会话)': {
                "is_instruction": True,
                "action_type": "clear_memory",
                "confidence": 0.9,
                "parameters": {}
            },
            r'帮助': {
                "is_instruction": True,
                "action_type": "help",
                "confidence": 0.95,
                "parameters": {}
            },
            r'状态': {
                "is_instruction": True,
                "action_type": "status",
                "confidence": 0.9,
                "parameters": {}
            }
        }
        
        message = message.strip()
        
        for pattern, result in fallback_patterns.items():
            match = re.search(pattern, message)
            if match:
                # 提取参数
                if result["action_type"] == "open_patient" and len(match.groups()) >= 2:
                    result["parameters"]["patient_name"] = match.group(2)
                return result
        
        return None
    
    def _execute_instruction(self, instruction_result: Dict[str, Any], message: str, session_id: str) -> Dict[str, Any]:
        """
        执行识别到的指令
        
        Args:
            instruction_result: 指令识别结果
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            指令执行结果
        """
        action_type = instruction_result.get("action_type")
        parameters = instruction_result.get("parameters", {})
        
        # 根据指令类型调用相应的处理函数
        if action_type == "open_patient":
            patient_name = parameters.get("patient_name")
            if patient_name:
                # 模拟正则匹配对象以兼容现有接口
                class MockMatch:
                    def group(self, index):
                        return patient_name if index == 1 else None
                
                return self._handle_open_patient(message, session_id, MockMatch())
            else:
                return {
                    "success": False,
                    "response": "❌ 请指定要打开的患者姓名",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
        
        elif action_type == "list_patients":
            return self._handle_list_patients(message, session_id, None)
        
        elif action_type == "clear_memory":
            return self._handle_clear_memory(message, session_id, None)
        
        elif action_type == "help":
            return self._handle_help(message, session_id, None)
        
        elif action_type == "status":
            return self._handle_status(message, session_id, None)
        
        elif action_type == "view_labs":
            patient_name = parameters.get("patient_name")
            return self._handle_view_labs(message, session_id, patient_name)
        
        elif action_type == "view_medications":
            patient_name = parameters.get("patient_name")
            return self._handle_view_medications(message, session_id, patient_name)
        
        elif action_type == "view_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_history(message, session_id, patient_name)
        
        elif action_type == "view_treatment":
            patient_name = parameters.get("patient_name")
            return self._handle_view_treatment(message, session_id, patient_name)
        
        elif action_type == "search_patients":
            search_criteria = parameters.get("search_criteria")
            return self._handle_search_patients(message, session_id, search_criteria)
        
        elif action_type == "navigate_emr":
            page_type = parameters.get("page_type")
            return self._handle_navigate_emr(message, session_id, page_type)
        
        elif action_type == "view_imaging":
            patient_name = parameters.get("patient_name")
            exam_type = parameters.get("exam_type")
            return self._handle_view_imaging(message, session_id, patient_name, exam_type)
        
        elif action_type == "view_vitals":
            patient_name = parameters.get("patient_name")
            return self._handle_view_vitals(message, session_id, patient_name)
        
        elif action_type == "view_allergies":
            patient_name = parameters.get("patient_name")
            return self._handle_view_allergies(message, session_id, patient_name)
        
        elif action_type == "view_procedures":
            patient_name = parameters.get("patient_name")
            return self._handle_view_procedures(message, session_id, patient_name)
        
        elif action_type == "view_consultations":
            patient_name = parameters.get("patient_name")
            return self._handle_view_consultations(message, session_id, patient_name)
        
        elif action_type == "view_discharge_summary":
            patient_name = parameters.get("patient_name")
            return self._handle_view_discharge_summary(message, session_id, patient_name)
        
        elif action_type == "view_emergency_contacts":
            patient_name = parameters.get("patient_name")
            return self._handle_view_emergency_contacts(message, session_id, patient_name)
        
        elif action_type == "view_insurance":
            patient_name = parameters.get("patient_name")
            return self._handle_view_insurance(message, session_id, patient_name)
        
        elif action_type == "view_appointments":
            patient_name = parameters.get("patient_name")
            return self._handle_view_appointments(message, session_id, patient_name)
        
        else:
            return {
                "success": False,
                "response": f"❌ 未知指令类型: {action_type}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_open_patient(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理打开患者指令"""
        patient_name = match.group(1).strip()
        
        # 获取可用患者列表
        available_patients = get_available_patients()
        if not available_patients:
            return {
                "success": False,
                "response": "❌ 没有可用的患者记录",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 查找匹配的患者
        matched_patient = None
        for patient_id in available_patients:
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if patient_result.get("success"):
                patient_record = patient_result["record"]
                if patient_name.lower() in patient_record.get('name', '').lower():
                    matched_patient = patient_record
                    break
        
        if not matched_patient:
            return {
                "success": False,
                "response": f"❌ 未找到患者: {patient_name}\n\n可用患者:\n" + 
                           "\n".join([f"- {call_mcp_tool('get_patient_record', patient_id=pid)['record'].get('name', '未知')} (ID: {pid})" 
                                    for pid in available_patients]),
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 获取患者详细信息
        patient_id = matched_patient.get('patient_id')
        patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
        emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="overview")
        
        # 构建响应
        response = f"""
## ✅ 成功打开患者

### 👤 患者信息
- **姓名**: {matched_patient.get('name')}
- **ID**: {patient_id}
- **年龄**: {matched_patient.get('age')}
- **性别**: {matched_patient.get('gender')}
- **主诉**: {matched_patient.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {matched_patient.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📊 当前状态
- **生命体征**: {matched_patient.get('current_visit', {}).get('vital_signs', {})}
- **症状**: {', '.join(matched_patient.get('current_visit', {}).get('symptoms', [])) if matched_patient.get('current_visit', {}).get('symptoms') else '无'}
- **活跃警报**: {', '.join(emr_context.get('context', {}).get('active_alerts', [])) if emr_context.get('context', {}).get('active_alerts') else '无'}

### 💡 下一步建议
- 询问具体症状细节
- 查看实验室结果
- 评估治疗计划
- 制定随访方案
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "patient_info": matched_patient,
            "simple_action": True
        }
    
    def _handle_list_patients(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理患者列表指令"""
        available_patients = get_available_patients()
        
        if not available_patients:
            response = "❌ 没有可用的患者记录"
        else:
            patient_list = []
            for patient_id in available_patients:
                patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
                if patient_result.get("success"):
                    patient_record = patient_result["record"]
                    patient_list.append(f"- {patient_record.get('name', '未知')} (ID: {patient_id}) - {patient_record.get('current_visit', {}).get('chief_complaint', '无主诉')}")
            
            response = "## 📋 患者列表\n\n" + "\n".join(patient_list) + "\n\n使用 '打开患者 [姓名]' 查看详细信息"
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, response)
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_clear_memory(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理清空记忆指令"""
        success = self.clear_memory(session_id)
        
        if success:
            response = "✅ 已清空当前会话记忆和状态"
        else:
            response = "❌ 清空记忆失败"
        
        return {
            "success": success,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": 0,
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_help(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理帮助指令"""
        help_text = """
## 🆘 帮助信息

### 简单指令
- **打开患者 [姓名]** - 打开指定患者的病历
- **患者列表** - 显示所有可用患者
- **清空记忆** - 清除当前会话记忆
- **状态** - 查看当前会话状态
- **帮助** - 显示此帮助信息

### 临床推理
- 描述患者症状进行临床分析
- 询问诊断和治疗建议
- 讨论实验室结果和生命体征
- 制定随访和治疗计划

### 系统功能
- 基于SOAP-EB框架的临床推理
- 结构化患者信息记忆
- 思维链推理过程
- EMR系统集成
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, help_text)
        
        return {
            "success": True,
            "response": help_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_status(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理状态指令"""
        memory_info = self.get_memory_info(session_id)
        
        status_text = f"""
## 📊 会话状态

### 基本信息
- **会话ID**: {session_id}
- **对话轮次**: {memory_info['memory_length']}
- **总消息数**: {memory_info['total_messages']}
- **推理步骤**: {memory_info['reasoning_steps']}

### 患者信息
- **结构化数据**: {'✅ 已提取' if memory_info['has_structured_data'] else '❌ 未提取'}
- **症状列表**: {len(memory_info['patient_info'].get('symptoms', []))} 个症状
- **人口统计**: {len(memory_info['patient_info'].get('demographics', {}))} 项信息

### 系统状态
- **智能体**: 运行正常
- **EMR连接**: 正常
- **推理框架**: SOAP-EB
"""
        
        # 更新会话记忆
        self._update_clinical_memory(session_id, message, status_text)
        
        return {
            "success": True,
            "response": status_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": memory_info['memory_length'],
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_labs(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看实验室结果指令"""
        try:
            patient_id = get_patient_id_by_name(patient_name, get_available_patients())
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取实验室结果
            emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="labs")
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
            context = emr_context.get("context", {}) if emr_context.get("success") else {}
            
            # 构建响应
            response = f"""
## 🔬 实验室结果 - {patient_record.get('name')}

### 📊 主要实验室指标
{format_lab_results(lab_results)}

### 📈 趋势分析
{format_lab_trends(context.get('trend_analysis', {}))}

### ⚠️ 异常指标
{format_abnormal_labs(lab_results)}

### 📋 待完成检查
{format_pending_tests(context.get('pending_tests', []))}
"""
            
            # 更新会话记忆
            self._update_clinical_memory(session_id, message, response)
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "memory_length": len(self.conversation_memory[session_id]),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看实验室结果指令失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "response": f"❌ 处理实验室结果失败: {str(e)}",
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
    
    # 其他指令处理方法（简化版本）
    def _handle_view_medications(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看药物信息指令"""
        return {
            "success": True,
            "response": "## 💊 药物信息\n\n- 当前用药信息\n- 新处方\n- 过敏信息",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_history(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看病史指令"""
        return {
            "success": True,
            "response": "## 📋 病史信息\n\n- 慢性疾病\n- 过敏史\n- 手术史",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_treatment(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看治疗计划指令"""
        return {
            "success": True,
            "response": "## 🎯 治疗计划\n\n- 诊断评估\n- 药物治疗\n- 随访计划",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_search_patients(self, message: str, session_id: str, search_criteria: str = None) -> Dict[str, Any]:
        """处理搜索患者指令"""
        return {
            "success": True,
            "response": "## 🔍 患者搜索\n\n- 搜索结果\n- 匹配患者列表",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_navigate_emr(self, message: str, session_id: str, page_type: str = None) -> Dict[str, Any]:
        """处理导航EMR页面指令"""
        return {
            "success": True,
            "response": f"## 📄 EMR页面导航 - {page_type}\n\n- 页面概览\n- 关键信息",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_imaging(self, message: str, session_id: str, patient_name: str = None, exam_type: str = None) -> Dict[str, Any]:
        """处理查看影像学检查指令"""
        return {
            "success": True,
            "response": f"## 📷 影像学检查 - {exam_type or 'CT'}\n\n- 检查信息\n- 检查结果\n- 临床建议",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_vitals(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看生命体征指令"""
        return {
            "success": True,
            "response": "## ❤️ 生命体征\n\n- 当前生命体征\n- 趋势分析\n- 异常指标",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_allergies(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看过敏信息指令"""
        return {
            "success": True,
            "response": "## ⚠️ 过敏信息\n\n- 已知过敏\n- 药物过敏\n- 食物过敏",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_procedures(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看手术/操作记录指令"""
        return {
            "success": True,
            "response": "## 🔪 手术/操作记录\n\n- 手术史\n- 操作记录\n- 近期操作",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_consultations(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看会诊记录指令"""
        return {
            "success": True,
            "response": "## 👥 会诊记录\n\n- 专科会诊\n- 多学科会诊\n- 会诊建议",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_discharge_summary(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看出院小结指令"""
        return {
            "success": True,
            "response": "## 🏥 出院小结\n\n- 住院信息\n- 出院诊断\n- 随访计划",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_emergency_contacts(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看紧急联系人指令"""
        return {
            "success": True,
            "response": "## 📞 紧急联系人\n\n- 主要联系人\n- 家庭联系人\n- 医疗联系人",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_insurance(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看保险信息指令"""
        return {
            "success": True,
            "response": "## 🛡️ 保险信息\n\n- 主要保险\n- 保险覆盖\n- 保险要求",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_appointments(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看预约信息指令"""
        return {
            "success": True,
            "response": "## 📅 预约信息\n\n- 近期预约\n- 已完成预约\n- 预约提醒",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "memory_length": len(self.conversation_memory[session_id]),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }


# 全局智能体实例
agent_instance = ClinicalReasoningAgent()
