"""
增强版推理链管理
基于大语言模型的智能策略分析和临床推理
"""

import asyncio
import json
import logging
import os
import sys
from typing import Any

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.core.config import config
from src.utils.helpers import *
from src.agents.llm_instance import call_llm_with_response, deepseek_client
from src.agents.patient_workspace import patient_workspace_instance

logger = logging.getLogger(__name__)


class ReasoningStep:
    """推理步骤类"""

    def __init__(self, step_data: Dict[str, Any]):
        self.step_id = step_data.get("step_id")
        self.parent_id = step_data.get("parent_id")
        self.strategy = step_data.get("strategy")
        self.step_name = step_data.get("step_name")
        self.description = step_data.get("description")
        self.tool_info = step_data.get("tool_info")
        self.required_context = step_data.get("required_context")
        self.expected_output = step_data.get("expected_output")
        self.confidence = step_data.get("confidence", 0.5)
        self.result = None
        self.status = "pending"  # pending, running, completed, failed


def _load_doctor_assistant_prompt() -> str:
    """读取医生助手提示文件"""
    prompt_path = os.path.join(os.path.dirname(__file__), "doctor_assistant_prompt.txt")
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"读取医生助手提示文件失败: {e}")
        return "# Role: 临床任务规划师\n你是一个专业的临床决策支持 AI 助手，专为医生设计。"


async def _update_patient_workspace(tool_result: Any, tool_info: Dict[str, Any]) -> None:
    """更新患者工作空间"""
    try:
        if not tool_result or not isinstance(tool_result, dict):
            return

        # 检查工具调用是否成功
        if not tool_result.get("success", False):
            return

        # 根据工具类型提取患者数据
        tool_name = tool_info.get("tool_name", "")
        patient_data = {}

        if "get_patient_record" in tool_name:
            # 处理患者记录数据 - 直接从record中提取
            record_data = tool_result.get("record", {})
            if record_data:
                # 直接从record_data中提取患者信息
                patient_data = {
                    "patient_id": record_data.get("patient_id"),
                    "name": record_data.get("name"),
                    "age": record_data.get("age"),
                    "gender": record_data.get("gender"),
                    "medical_history": record_data.get("medical_history", {}),
                    "current_visit": record_data.get("current_visit", {}),
                    "assessment": record_data.get("assessment", {}),
                    "treatment_plan": record_data.get("treatment_plan", {}),
                    "emr_context": record_data.get("emr_context", {}),
                    "data_sources": [f"tool:{tool_name}"]
                }

                # 如果patient_workspace_instance有EMR客户端，直接调用open_patient
                if hasattr(patient_workspace_instance, 'emr_client') and patient_workspace_instance.emr_client:
                    patient_id = record_data.get("patient_id")
                    if patient_id:
                        await patient_workspace_instance.open_patient(patient_id)
                        logger.info(f"✅ 已通过open_patient更新患者工作空间，患者: {patient_id}")
                        return

        elif "get_medical_history" in tool_name:
            # 处理医疗史数据
            medical_history = tool_result.get("medical_history", {})
            if medical_history:
                patient_data = {
                    "medical_history": medical_history,
                    "data_sources": [f"tool:{tool_name}"]
                }
        elif "get_lab_results" in tool_name:
            # 处理检验结果数据
            lab_results = tool_result.get("lab_results", {})
            if lab_results:
                patient_data = {
                    "assessment": {"lab_results": lab_results},
                    "data_sources": [f"tool:{tool_name}"]
                }
        elif "get_consultation_template" in tool_name:
            # 处理会诊申请单模版数据
            template_data = tool_result.get("template", {})
            if template_data:
                patient_data = {
                    "emr_context": {"consultation_template": template_data},
                    "data_sources": [f"tool:{tool_name}"]
                }
        elif "create_consultation" in tool_name:
            # 处理会诊申请数据
            consultation_data = tool_result.get("consultation", {})
            if consultation_data:
                patient_data = {
                    "treatment_plan": {"consultation": consultation_data},
                    "data_sources": [f"tool:{tool_name}"]
                }

        # 如果有患者数据，更新工作空间
        if patient_data:
            await patient_workspace_instance.update(patient_data)
            logger.info(f"✅ 已更新患者工作空间，工具: {tool_name}")

    except Exception as e:
        logger.error(f"❌ 更新患者工作空间失败: {e}")


def _detect_mode(strategy_data: List[Dict]) -> str:
    """检测处理模式"""
    strategies = [step.get("strategy", "") for step in strategy_data]

    if any("tool" in strategy for strategy in strategies):
        return "emr_api"
    elif any("recursive" in strategy for strategy in strategies):
        return "recursive"
    elif any("clarify" in strategy for strategy in strategies):
        return "clarification"
    elif len(strategies) == 1 and strategies[0] == "explain":
        return "standard_reasoning"
    else:
        return "complex_reasoning"


async def _generate_final_response(execution_results: List[Dict], original_query: str) -> str:
    """生成最终响应"""
    # 收集所有成功步骤的结果
    successful_results = []
    for result in execution_results:
        if result.get("status") == "completed" and result.get("result"):
            result_data = result["result"]

            # 处理工具调用结果
            if isinstance(result_data, dict):
                if result_data.get("success") and "error" not in result_data:
                    successful_results.append(result)
                elif "error" not in result_data:
                    # 即使没有success字段，只要没有error也算成功
                    successful_results.append(result)
            elif isinstance(result_data, str):
                successful_results.append(result)
            # 处理递归步骤返回的完整结果对象
            elif hasattr(result_data, 'get') and isinstance(result_data.get("response"), str):
                successful_results.append({
                    "step_id": result["step_id"],
                    "step_name": result["step_name"],
                    "strategy": result["strategy"],
                    "status": result["status"],
                    "result": result_data.get("response", "")
                })

    if not successful_results:
        return "抱歉，无法处理您的查询。请提供更详细的信息或重新表述您的问题。"

    # 如果有澄清步骤，优先处理
    clarification_steps = [r for r in execution_results if
                           isinstance(r.get("result"), dict) and
                           r.get("result", {}).get("type") == "clarification_needed"]

    if clarification_steps:
        clarification = clarification_steps[0]["result"]
        return f"为了更好的帮助您，我需要了解更多信息：\n\n{clarification['message']}\n\n请提供：{clarification['required_info']}"

    # 生成综合响应
    if len(successful_results) == 1:
        # 单个步骤结果
        result = successful_results[0]["result"]
        step_name = successful_results[0].get("step_name", "")

        # 处理工具调用结果
        if isinstance(result, dict):
            if result.get("success"):
                # 根据工具类型生成响应
                if "get_patient_record" in step_name or "打开患者" in step_name:
                    record = result.get("record", {})
                    # 直接从record中获取患者信息
                    patient_name = record.get("name", "未知患者")
                    patient_id = record.get("patient_id", "未知ID")
                    return f"✅ 已成功打开患者记录\n\n**患者信息**:\n- 姓名: {patient_name}\n- 患者ID: {patient_id}\n- 年龄: {record.get('age', '未知')}\n- 性别: {record.get('gender', '未知')}"

                elif "get_consultation_template" in step_name:
                    template_length = len(result.get("content", ""))
                    return f"✅ 已成功获取会诊申请单模版\n\n模版长度: {template_length} 字符\n\n您可以使用此模版来填写会诊申请信息。"

                elif "create_consultation" in step_name:
                    consultation_id = result.get("consultation_id", "未知")
                    return f"✅ 会诊申请已成功创建\n\n**会诊申请信息**:\n- 会诊ID: {consultation_id}\n- 状态: 已提交\n- 下一步: 等待会诊科室确认"

                else:
                    return f"✅ 操作执行成功\n\n{json.dumps(result, ensure_ascii=False, indent=2)}"
            else:
                return f"❌ 操作执行失败: {result.get('error', '未知错误')}"
        elif isinstance(result, str):
            return result
        else:
            return json.dumps(result, ensure_ascii=False, indent=2)
    else:
        # 多个步骤结果，需要综合
        # 由于LLM不可用，我们手动生成综合响应
        response_parts = []
        for result in successful_results:
            step_name = result.get("step_name", "")
            result_data = result["result"]

            if isinstance(result_data, dict) and result_data.get("success"):
                if "get_patient_record" in step_name:
                    record = result_data.get("record", {})
                    patient_info = record.get("patient_info", {})
                    response_parts.append(f"✅ 已打开患者 {patient_info.get('patient_id', '')}")

                elif "get_consultation_template" in step_name:
                    response_parts.append("✅ 已获取会诊申请单模版")

                elif "create_consultation" in step_name:
                    consultation_id = result_data.get("consultation_id", "")
                    response_parts.append(f"✅ 已创建会诊申请 (ID: {consultation_id})")

        if response_parts:
            return "🎉 操作执行完成\n\n" + "\n".join(response_parts)
        else:
            # 如果无法生成综合响应，返回第一个成功步骤的结果
            first_result = successful_results[0]["result"]
            if isinstance(first_result, str):
                return first_result
            else:
                return json.dumps(first_result, ensure_ascii=False, indent=2)


class ReasoningChain:
    """增强版推理链管理 - 基于LLM的智能策略分析"""

    def __init__(self, deepseek_client=None, emr_client=None):
        self.steps = []
        self.current_step = 0
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client
        self.execution_results = {}

        # 读取医生助手提示
        self.doctor_assistant_prompt = _load_doctor_assistant_prompt()

    def _generate_fallback_strategy(self, message: str) -> List[Dict[str, Any]]:
        """生成回退策略 - 当LLM不可用时使用"""
        logger.info(f"🔄 使用回退策略分析查询: {message}")
        
        # 简单的关键词匹配策略
        if "打开患者" in message or "患者" in message:
            # 提取患者ID
            import re
            patient_id_match = re.search(r'[Pp]\d+', message)
            patient_id = patient_id_match.group() if patient_id_match else "P001"
            
            return [
                {
                    "step_id": "1",
                    "parent_id": None,
                    "strategy": "tool",
                    "step_name": "获取患者记录",
                    "description": f"获取患者 {patient_id} 的基本信息",
                    "tool_info": {
                        "tool_name": "get_patient_record",
                        "parameters": {"patient_id": patient_id}
                    },
                    "required_context": None,
                    "expected_output": f"患者 {patient_id} 的基本信息",
                    "confidence": 0.8
                }
            ]
        elif "会诊" in message:
            return [
                {
                    "step_id": "1",
                    "parent_id": None,
                    "strategy": "tool",
                    "step_name": "获取会诊申请单模版",
                    "description": "获取会诊申请单模版",
                    "tool_info": {
                        "tool_name": "get_consultation_template",
                        "parameters": {}
                    },
                    "required_context": None,
                    "expected_output": "会诊申请单模版",
                    "confidence": 0.7
                }
            ]
        elif "检验" in message or "血常规" in message:
            return [
                {
                    "step_id": "1",
                    "parent_id": None,
                    "strategy": "tool",
                    "step_name": "获取检验结果",
                    "description": "获取患者检验结果",
                    "tool_info": {
                        "tool_name": "get_lab_results",
                        "parameters": {}
                    },
                    "required_context": None,
                    "expected_output": "患者检验结果",
                    "confidence": 0.7
                }
            ]
        else:
            # 默认策略 - 直接解释
            return [
                {
                    "step_id": "1",
                    "parent_id": None,
                    "strategy": "explain",
                    "step_name": "解释查询",
                    "description": f"解释用户查询: {message}",
                    "tool_info": None,
                    "required_context": None,
                    "expected_output": f"对查询 '{message}' 的解释",
                    "confidence": 0.5
                }
            ]

    async def _get_available_tools(self) -> str:
        """获取可用工具列表"""
        logger.info(f"🛠️  获取可用工具列表")
        try:
            if self.emr_client:
                # 获取EMR系统的可用工具
                tools_info = await self.emr_client.get_available_tools()
                return json.dumps(tools_info, ensure_ascii=False, indent=2)
            else:
                return "EMR客户端未初始化，无法获取工具列表"
        except Exception as e:
            logger.error(f"获取工具列表失败: {e}")
            return "无法获取工具列表"

    async def _analyze_query_strategy(self, message: str) -> List[Dict[str, Any]]:
        """使用LLM分析用户查询策略"""
        logger.info(f"🧠 使用LLM分析用户查询策略: {message[:50]}...")

        # 获取可用工具列表
        available_tools = await self._get_available_tools()

        strategy_prompt = f"""
{self.doctor_assistant_prompt}

**可用工具**:
{available_tools}

请分析以下临床查询，并制定详细的任务分解计划：

**临床查询**: {message}

请严格按照指定的JSON格式输出任务计划。如果使用工具，请指定具体的工具名称和参数。
"""

        try:
            response = await call_llm_with_response(
                user_prompt=strategy_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            strategy_data = json.loads(response.choices[0].message.content)
            print(json.dumps(strategy_data, ensure_ascii=False, indent=2))
            return strategy_data
        except Exception as e:
            logger.error(f"LLM策略分析失败: {e}")
            # 当LLM不可用时，直接返回工具调用策略
            return self._generate_fallback_strategy(message)

    async def _execute_step(self, step: ReasoningStep) -> Any:
        """执行单个推理步骤"""
        logger.info(f"🔄 执行步骤 {step.step_id}: {step.step_name}，{step.strategy}")
        step.status = "running"

        try:
            if step.strategy == "explain":
                # 解释性步骤 - 直接调用LLM
                result = await call_llm_with_response(
                    user_prompt=step.description,
                    model=config.AGENT_MODEL,
                    temperature=0.01,
                )
                step.result = result.choices[0].message.content

            elif step.strategy == "tool":
                # 工具调用步骤
                if self.emr_client:
                    # 解析工具调用信息
                    print(step.tool_info)
                    tool_info = step.tool_info
                    if tool_info:
                        step.result = await self.emr_client.call_tool(
                            tool_name=tool_info.get("tool_name"),
                            arguments=tool_info.get("parameters", {})
                        )

                        # 更新患者工作空间
                        await _update_patient_workspace(step.result, tool_info)

                    else:
                        step.result = {"error": "无法解析工具调用信息"}
                else:
                    step.result = {"error": "EMR客户端未初始化"}

            elif step.strategy == "recursive":
                # 递归步骤 - 创建新的推理链
                sub_chain = ReasoningChain(self.deepseek_client, self.emr_client)
                sub_result = await sub_chain.execute_user_query(step.description)
                step.result = sub_result

            elif step.strategy == "synthesize":
                # 综合步骤 - 整合前置步骤结果
                parent_results = []
                for parent_step in self.steps:
                    if parent_step.parent_id == step.step_id and parent_step.result:
                        parent_results.append({
                            "step_name": parent_step.step_name,
                            "result": parent_step.result
                        })

                synthesis_prompt = f"""
请综合以下步骤的结果，形成完整的结论：

**综合任务**: 
{step.description}

**前置步骤结果**:
{json.dumps(parent_results, ensure_ascii=False, indent=2)}

请提供综合性的分析和结论。
"""
                result = await call_llm_with_response(
                    user_prompt=synthesis_prompt,
                    model=config.AGENT_MODEL,
                    temperature=0.1,
                )
                step.result = result.choices[0].message.content

            elif step.strategy == "clarify":
                # 澄清步骤 - 需要更多信息
                step.result = {
                    "type": "clarification_needed",
                    "message": step.description,
                    "required_info": step.required_context
                }

            else:
                step.result = {"error": f"未知策略: {step.strategy}"}

            step.status = "completed"
            logger.info(f"✅ 步骤 {step.step_id} 执行完成, {step.result}")
            return step.result

        except Exception as e:
            step.status = "failed"
            step.result = {"error": f"步骤执行失败: {str(e)}"}
            logger.error(f"❌ 步骤 {step.step_id} 执行失败: {e}")
            return step.result

    async def _execute_steps_recursively(self, steps: List[ReasoningStep]) -> List[Any]:
        """递归执行所有步骤"""
        results = []

        for step in steps:
            # 检查前置条件
            if step.required_context and "前置步骤" in step.required_context:
                # 等待前置步骤完成
                pass

            # 执行当前步骤
            result = await self._execute_step(step)
            results.append({
                "step_id": step.step_id,
                "step_name": step.step_name,
                "strategy": step.strategy,
                "result": result,
                "status": step.status
            })

            # 如果有子步骤，递归执行
            child_steps = [s for s in self.steps if s.parent_id == step.step_id]
            if child_steps:
                child_results = await self._execute_steps_recursively(child_steps)
                results.extend(child_results)

        return results

    async def execute_user_query(self, message: str) -> Dict[str, Any]:
        """使用LLM智能分析用户查询，决定处理策略"""
        logger.info(f"🧠 开始处理用户查询: {message[:50]}...")

        try:
            # 1. 分析查询策略
            strategy_data = await self._analyze_query_strategy(message)

            # 2. 创建步骤对象
            self.steps = [ReasoningStep(step_data) for step_data in strategy_data]

            # 3. 按层级组织步骤
            root_steps = [step for step in self.steps if step.parent_id is None]

            # 4. 递归执行所有步骤
            execution_results = await self._execute_steps_recursively(root_steps)

            # 5. 生成最终响应
            final_response = await _generate_final_response(execution_results, message)

            return {
                "success": True,
                "response": final_response,
                "execution_results": execution_results,
                "steps_count": len(self.steps),
                "mode": _detect_mode(strategy_data)
            }

        except Exception as e:
            logger.error(f"❌ 推理链执行失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "response": f"抱歉，处理查询时出现错误: {str(e)}"
            }


# ============================================================================
# 测试代码
# ============================================================================

async def test_reasoning_chain():
    """测试推理链功能"""
    print("🧪 开始测试推理链...")
    
    # 创建推理链实例
    emr_client = EMRHTTPClient()
    reasoning_chain = ReasoningChain(emr_client=emr_client)
    
    # 简单的测试用例
    test_cases = [
        "打开患者 P001"
    ]
    
    for query in test_cases:
        print(f"\n📋 测试查询: {query}")
        try:
            # 设置超时时间
            result = await asyncio.wait_for(
                reasoning_chain.execute_user_query(query), 
                timeout=120.0
            )
            print(f"✅ 成功: {result.get('success', False)}")
            print(f"🎯 模式: {result.get('mode', 'unknown')}")
            print(f"🔢 步骤: {result.get('steps_count', 0)}")
            print(f"📄 响应长度: {len(result.get('response', ''))} 字符")
        except asyncio.TimeoutError:
            print(f"❌ 测试超时: 查询处理时间过长")
        except Exception as e:
            print(f"❌ 测试异常: {e}")



if __name__ == "__main__":
    """主函数 - 用于直接运行测试"""
    asyncio.run(test_reasoning_chain())
