"""
递归分析和决策智能体模块
负责复杂任务的分解和递归执行
"""

import json
import re
import logging
import asyncio
from typing import Dict, Any, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage

from src.mcp.tools import call_mcp_tool, get_available_patients

logger = logging.getLogger(__name__)


class RecursiveAnalysisAgent:
    """递归分析和决策智能体"""
    
    def __init__(self, base_agent):
        self.base_agent = base_agent
        self.task_queue = []
        self.completed_tasks = []
        self.current_analysis = {}
    
    def analyze_and_plan(self, user_input: str) -> Dict[str, Any]:
        """分析用户输入并制定递归执行计划"""
        analysis_prompt = f"""
        请分析以下用户输入，制定一个递归执行计划：

        用户输入: {user_input}

        分析要求：
        1. 识别核心任务和目标
        2. 分解为可执行的子任务
        3. 评估是否需要外部工具（如互联网搜索证据）
        4. 确定任务执行的优先级和依赖关系
        5. 制定递归执行策略

        请以JSON格式返回分析结果，确保格式正确：
        {{
            "core_task": "主要任务描述",
            "subtasks": [
                {{
                    "id": 1,
                    "description": "子任务描述",
                    "requires_tool": true/false,
                    "tool_type": "search/info/calculate/other",
                    "priority": "high/medium/low",
                    "dependencies": []
                }}
            ],
            "recursive_strategy": "递归执行策略描述",
            "expected_output": "预期输出描述"
        }}
        """
        
        try:
            response = self.base_agent.llm.invoke([
                SystemMessage(content="你是一个任务分析和规划专家，能够将复杂任务分解为可执行的子任务。请确保返回有效的JSON格式。"),
                HumanMessage(content=analysis_prompt)
            ])
            
            # 清理响应内容，确保是有效的JSON
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            analysis_result = json.loads(content)
            self.current_analysis = analysis_result
            self.task_queue = analysis_result.get("subtasks", [])
            
            return analysis_result
        except Exception as e:
            logger.error(f"任务分析失败: {str(e)}")
            # 返回默认的分析结果
            return {
                "core_task": "分析复杂临床病例",
                "subtasks": [
                    {
                        "id": 1,
                        "description": "评估患者症状和病史",
                        "requires_tool": False,
                        "tool_type": "",
                        "priority": "high",
                        "dependencies": []
                    },
                    {
                        "id": 2,
                        "description": "查找相关临床指南和证据",
                        "requires_tool": True,
                        "tool_type": "search",
                        "priority": "high",
                        "dependencies": [1]
                    },
                    {
                        "id": 3,
                        "description": "制定诊断和治疗计划",
                        "requires_tool": False,
                        "tool_type": "",
                        "priority": "medium",
                        "dependencies": [1, 2]
                    }
                ],
                "recursive_strategy": "按优先级顺序执行，先完成基础评估再查找证据最后制定计划",
                "expected_output": "完整的临床分析和治疗建议"
            }
    
    def execute_recursive_plan(self, session_id: str = "default") -> Dict[str, Any]:
        """递归执行任务计划"""
        if not self.task_queue:
            return {"success": True, "message": "没有待执行任务", "completed_tasks": self.completed_tasks}
        
        execution_results = []
        
        while self.task_queue:
            task = self.task_queue.pop(0)
            logger.info(f"执行任务 {task['id']}: {task['description']}")
            
            try:
                # 执行任务
                if task.get("requires_tool", False):
                    # 需要工具调用的任务
                    tool_result = self._call_tool(task, session_id)
                    execution_results.append({
                        "task_id": task["id"],
                        "description": task["description"],
                        "result": tool_result,
                        "tool_used": True
                    })
                else:
                    # 使用基础智能体处理的任务
                    base_result = self.base_agent.chat(task["description"], session_id)
                    execution_results.append({
                        "task_id": task["id"],
                        "description": task["description"],
                        "result": base_result,
                        "tool_used": False
                    })
                
                self.completed_tasks.append(task)
                
            except Exception as e:
                logger.error(f"任务执行失败: {str(e)}")
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "error": str(e),
                    "tool_used": task.get("requires_tool", False)
                })
        
        return {
            "success": True,
            "execution_results": execution_results,
            "completed_tasks": len(self.completed_tasks),
            "analysis": self.current_analysis
        }
    
    async def async_execute_recursive_plan(self, session_id: str = "default") -> Dict[str, Any]:
        """异步执行递归计划"""
        if not self.task_queue:
            return {"success": True, "message": "没有待执行任务", "completed_tasks": self.completed_tasks}
        
        execution_results = []
        
        # 异步执行任务队列
        tasks = []
        for task in self.task_queue:
            if task.get("requires_tool", False):
                # 异步工具调用任务
                tasks.append(self._async_call_tool(task, session_id))
            else:
                # 异步基础智能体处理任务
                tasks.append(self.base_agent.async_chat(task["description"], session_id, use_recursive_analysis=False))
        
        # 并发执行所有任务
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for i, result in enumerate(results):
            task = self.task_queue[i]
            if isinstance(result, Exception):
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "error": str(result),
                    "tool_used": task.get("requires_tool", False)
                })
            else:
                execution_results.append({
                    "task_id": task["id"],
                    "description": task["description"],
                    "result": result,
                    "tool_used": task.get("requires_tool", False)
                })
                self.completed_tasks.append(task)
        
        # 清空任务队列
        self.task_queue.clear()
        
        return {
            "success": True,
            "execution_results": execution_results,
            "completed_tasks": len(self.completed_tasks),
            "analysis": self.current_analysis
        }
    
    def _call_tool(self, task: Dict, session_id: str) -> Dict[str, Any]:
        """调用MCP工具"""
        tool_type = task.get("tool_type", "")
        description = task.get("description", "")
        
        # 使用实际的MCP工具调用
        if tool_type == "emr_search":
            # 搜索患者病历
            search_query = self._extract_search_query(description)
            symptoms = self._extract_symptoms_from_query(search_query)
            result = call_mcp_tool("search_patients_by_symptoms", symptoms=symptoms)
            return {
                "tool": "emr_search",
                "query": search_query,
                "result": result,
                "evidence_level": "EMR数据库"
            }
        elif tool_type == "emr_info":
            # 获取患者信息
            patient_id = self._extract_patient_id(description)
            if patient_id:
                result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            else:
                # 如果没有明确患者ID，获取第一个可用患者
                available_patients = get_available_patients()
                if available_patients:
                    result = call_mcp_tool("get_patient_record", patient_id=available_patients[0])
                else:
                    result = {"success": False, "error": "没有可用的患者记录"}
            return {
                "tool": "emr_info",
                "query": description,
                "result": result,
                "source": "EMR系统"
            }
        elif tool_type == "emr_context":
            # 获取EMR页面上下文
            patient_id = self._extract_patient_id(description) or "P001"  # 默认使用P001
            page_type = self._extract_page_type(description)
            result = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type=page_type)
            return {
                "tool": "emr_context",
                "query": description,
                "result": result,
                "source": "EMR系统页面"
            }
        elif tool_type == "medical_history":
            # 获取病史信息
            patient_id = self._extract_patient_id(description) or "P001"
            result = call_mcp_tool("get_medical_history", patient_id=patient_id)
            return {
                "tool": "medical_history",
                "query": description,
                "result": result,
                "source": "EMR病史记录"
            }
        elif tool_type == "treatment_plan":
            # 获取治疗计划
            patient_id = self._extract_patient_id(description) or "P001"
            result = call_mcp_tool("get_treatment_plan", patient_id=patient_id)
            return {
                "tool": "treatment_plan",
                "query": description,
                "result": result,
                "source": "EMR治疗计划"
            }
        else:
            # 通用工具调用
            return {
                "tool": "generic",
                "query": description,
                "result": "通用工具调用结果",
                "note": "需要更具体的工具类型"
            }
    
    async def _async_call_tool(self, task: Dict, session_id: str) -> Dict[str, Any]:
        """异步调用MCP工具"""
        tool_type = task.get("tool_type", "")
        description = task.get("description", "")
        
        # 模拟异步工具调用
        await asyncio.sleep(0.1)  # 模拟网络延迟
        
        if tool_type == "search":
            return {
                "tool": "internet_search",
                "query": description,
                "result": f"异步搜索结果: 关于'{description}'的临床证据",
                "evidence_level": "模拟证据等级B"
            }
        elif tool_type == "info":
            return {
                "tool": "medical_info",
                "query": description,
                "result": "异步医学信息查询结果",
                "source": "模拟医学数据库"
            }
        else:
            return {
                "tool": "generic",
                "query": description,
                "result": "异步通用工具调用结果",
                "note": "需要实际MCP工具集成"
            }
    
    def _extract_search_query(self, description: str) -> str:
        """从任务描述中提取搜索查询"""
        # 使用LLM提取搜索关键词
        extract_prompt = f"""
        从以下临床任务描述中提取最相关的搜索关键词：
        
        任务描述: {description}
        
        请返回一个简洁的搜索查询字符串，专注于临床证据和医学信息。
        """
        
        try:
            response = self.base_agent.llm.invoke([
                SystemMessage(content="你是一个搜索查询提取专家，能够从临床任务中提取精准的搜索关键词。"),
                HumanMessage(content=extract_prompt)
            ])
            return response.content.strip()
        except:
            # 如果提取失败，返回原始描述
            return description
    
    def _extract_symptoms_from_query(self, query: str) -> List[str]:
        """从查询中提取症状"""
        # 简单的症状提取逻辑
        common_symptoms = ["发热", "咳嗽", "头痛", "腹痛", "腹泻", "胸闷", "气短", "心悸", "乏力", "恶心"]
        found_symptoms = []
        
        for symptom in common_symptoms:
            if symptom in query:
                found_symptoms.append(symptom)
        
        return found_symptoms if found_symptoms else ["发热"]  # 默认返回发热
    
    def _extract_patient_id(self, description: str) -> Optional[str]:
        """从描述中提取患者ID"""
        # 简单的患者ID提取逻辑
        import re
        patient_pattern = r'[Pp]\d{3}'
        matches = re.findall(patient_pattern, description)
        if matches:
            return matches[0].upper()
        
        # 如果没有明确ID，返回None
        return None
    
    def _extract_page_type(self, description: str) -> str:
        """从描述中提取页面类型"""
        if "概览" in description or "overview" in description.lower():
            return "overview"
        elif "实验室" in description or "lab" in description.lower():
            return "labs"
        elif "药物" in description or "medication" in description.lower():
            return "medications"
        else:
            return "current"
