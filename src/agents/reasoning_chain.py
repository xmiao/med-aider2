"""
增强版推理链管理
基于大语言模型的智能策略分析和临床推理
"""

import asyncio
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import patient_workspace_instance
from src.core.config import config
from src.utils.helpers import *
from src.agents.llm_instance import call_llm_with_response, deepseek_client

logger = logging.getLogger(__name__)


class ReasoningChain:
    """增强版推理链管理 - 基于LLM的智能策略分析"""

    def __init__(self, deepseek_client=None, emr_client=None):
        self.steps = []
        self.current_step = 0
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client

    def add_step(self, step_type: str, content: str, evidence: List[str] = None):
        """添加推理步骤"""
        self.steps.append({
            "step": self.current_step,
            "type": step_type,
            "content": content,
            "evidence": evidence or [],
            "timestamp": self._get_timestamp()
        })
        self.current_step += 1

    def get_current_chain(self) -> List[Dict]:
        """获取当前推理链"""
        return self.steps

    def clear(self):
        """清空推理链"""
        self.steps = []
        self.current_step = 0

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()

    async def analyze_user_query_for_strategy(self, message: str, session_id: str) -> Dict[str, Any]:
        """使用LLM智能分析用户查询，决定处理策略"""
        logger.info(f"🧠 使用LLM分析用户查询策略: {message[:50]}...")

        strategy_prompt = f"""
        请分析以下临床查询，确定最适合的处理策略：

        查询内容：{message}

        可选的策略类型：
        1. simple_command - 简单指令（如清除记忆、重置会话等）
        2. tool_call - 需要调用工具（如打开患者、查看病历等）
        3. recursive - 复杂临床场景需要递归分析（如多症状分析、诊断推理等）
        4. standard - 标准临床推理（如症状咨询、简单诊断等）

        请返回JSON格式：
        {{
            "strategy": "策略类型",
            "reasoning": "策略选择的理由",
            "confidence": 0.9
        }}
        """

        try:
            response = await call_llm_with_response(
                user_prompt=strategy_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            strategy_data = json.loads(response.choices[0].message.content)
            
            return {
                "success": True,
                "strategy": strategy_data.get("strategy", "standard"),
                "reasoning": strategy_data.get("reasoning", "默认使用标准临床推理"),
                "confidence": strategy_data.get("confidence", 0.8),
                "session_id": session_id
            }

        except Exception as e:
            logger.error(f"❌ LLM策略分析失败: {e}")
            return {
                "success": False,
                "strategy": "standard",
                "reasoning": f"策略分析失败，使用默认策略: {e}",
                "confidence": 0.5,
                "session_id": session_id
            }

    async def execute_strategy(self, strategy_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行分析后的策略"""
        strategy = strategy_data.get("strategy")
        user_query = strategy_data.get("user_query", "")
        session_id = strategy_data.get("session_id", "default")
        context_messages = strategy_data.get("context_messages", [])

        # 创建推理链来统一管理步骤
        reasoning_chain = ReasoningChain(self.deepseek_client, self.emr_client)
        reasoning_chain.add_step("策略分析", f"确定处理策略: {strategy} - {strategy_data.get('reasoning', '')}")

        if strategy == "simple_command":
            return await self.handle_simple_command(user_query, session_id, reasoning_chain)
        elif strategy == "tool_call":
            return await self.call_tool_with_llm(user_query, session_id, reasoning_chain, context_messages)
        elif strategy == "recursive":
            return await self.handle_recursive_analysis(user_query, session_id, reasoning_chain, context_messages)
        else:  # standard
            return await self.handle_standard_reasoning(user_query, session_id, reasoning_chain, context_messages)

    async def handle_simple_command(self, message: str, session_id: str,
                                   reasoning_chain: Optional['ReasoningChain'] = None) -> Dict[str, Any]:
        """处理简单指令"""
        reasoning_chain.add_step("执行简单指令", f"处理指令: {message}")

        # 使用LLM解析和执行简单指令
        command_prompt = f"""
        请解析并执行以下简单指令：

        指令：{message}

        可能的指令类型：
        - 清除记忆/重置会话
        - 查看患者信息
        - 查看推理链
        - 其他系统指令

        请返回JSON格式的执行结果：
        {{
            "action": "执行的指令类型",
            "response": "执行结果描述",
            "success": true
        }}
        """

        try:
            response = await call_llm_with_response(
                user_prompt=command_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            result = json.loads(response.choices[0].message.content)
            reasoning_chain.add_step("指令执行完成", f"执行结果: {result.get('response', '')}")

            return {
                "success": result.get("success", True),
                "response": result.get("response", "指令执行完成"),
                "session_id": session_id,
                "mode": "command",
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

        except Exception as e:
            reasoning_chain.add_step("指令执行失败", f"执行异常: {e}")
            return {
                "success": False,
                "error": f"简单指令执行失败: {e}",
                "session_id": session_id,
                "reasoning_chain": reasoning_chain.get_current_chain()
            }

    async def call_tool_with_llm(self, user_query: str, session_id: str = "default",
                                 reasoning_chain: Optional['ReasoningChain'] = None,
                                 context_messages: List[Dict] = None) -> Dict[str, Any]:
        """使用LLM智能调用工具"""
        reasoning_chain.add_step("工具调用流程", "启动智能工具调用")

        try:
            # 获取可用工具
            emr_tools = await self.emr_client.get_available_tools()
            if not emr_tools:
                reasoning_chain.add_step("工具发现失败", "EMR API没有提供任何工具")
                return {"success": False, "error": "EMR API 没有提供任何工具"}

            # 转换为函数调用格式
            http_tools = [{
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["parameters"]
                }
            } for tool in emr_tools]

            # 构建上下文消息
            messages_with_context = context_messages.copy() if context_messages else []
            messages_with_context.append({"role": "user", "content": user_query})

            # 让LLM决定工具调用
            response = await call_llm_with_response(
                user_prompt=user_query,
                model=config.AGENT_MODEL,
                messages=messages_with_context,
                tools=http_tools,
                tool_choice="auto"
            )

            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls

            if tool_calls:
                # 执行工具调用
                messages_for_final = [
                    {"role": "user", "content": user_query},
                    {
                        "role": "assistant",
                        "content": response_message.content,
                        "tool_calls": [{
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        } for tc in tool_calls]
                    },
                ]

                for tool_call in tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)

                    try:
                        result = await self.emr_client.call_tool(tool_name, tool_args)
                        tool_result = json.dumps(result, ensure_ascii=False, indent=2)
                    except Exception as e:
                        tool_result = f"工具执行出错: {e}"

                    messages_for_final.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": tool_name,
                        "content": tool_result,
                    })

                # 生成最终答案
                final_response = await call_llm_with_response(
                    user_prompt="请基于工具调用结果回答用户的问题",
                    model=config.AGENT_MODEL,
                    messages=messages_for_final
                )

                return {
                    "success": True,
                    "response": final_response.choices[0].message.content,
                    "tools_used": [tc.function.name for tc in tool_calls],
                    "session_id": session_id,
                    "mode": "emr_api"
                }
            else:
                return {
                    "success": True,
                    "response": response_message.content,
                    "tools_used": [],
                    "session_id": session_id,
                    "mode": "direct"
                }

        except Exception as e:
            reasoning_chain.add_step("工具调用失败", f"执行异常: {e}")
            return {"success": False, "error": f"工具调用失败: {e}"}

    async def handle_recursive_analysis(self, message: str, session_id: str,
                                        reasoning_chain: Optional['ReasoningChain'] = None,
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """处理递归分析任务 - 使用LLM智能拆解和整合"""
        reasoning_chain.add_step("递归分析", f"分析复杂查询: {message}")

        try:
            # 第一步：任务拆解
            decomposition_prompt = f"""
            请将以下临床任务拆解成合理的步骤：

            任务：{message}

            请返回JSON格式的任务拆解结果：
            {{
                "steps": [
                    {{
                        "task_id": "步骤标识",
                        "description": "步骤描述",
                        "tool_required": false,
                        "tool_name": "如果需要工具，指定工具名称",
                        "tool_parameters": {{}}
                    }}
                ]
            }}
            """

            decomposition_response = await call_llm_with_response(
                user_prompt=decomposition_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            tasks_data = json.loads(decomposition_response.choices[0].message.content)
            tasks = tasks_data.get("steps", [])

            # 第二步：执行任务
            execution_results = []
            for task in tasks:
                task_result = await self._execute_task(task, message)
                execution_results.append(task_result)

            # 第三步：结果整合
            integration_prompt = f"""
            基于以下任务执行结果，进行综合临床分析：

            原始问题：{message}

            任务执行结果：{json.dumps(execution_results, ensure_ascii=False, indent=2)}

            请提供综合的临床分析和建议。
            """

            integration_response = await call_llm_with_response(
                user_prompt=integration_prompt,
                model=config.AGENT_MODEL
            )

            return {
                "success": True,
                "response": integration_response.choices[0].message.content,
                "session_id": session_id,
                "recursive_analysis": True,
                "execution_results": execution_results,
                "mode": "recursive"
            }

        except Exception as e:
            reasoning_chain.add_step("递归分析失败", f"执行异常: {e}")
            return {
                "success": False,
                "error": f"递归分析失败: {e}",
                "session_id": session_id
            }

    async def _execute_task(self, task: Dict, original_query: str) -> Dict[str, Any]:
        """执行单个任务"""
        if task.get("tool_required"):
            # 工具调用
            tool_name = task.get("tool_name")
            tool_params = task.get("tool_parameters", {})
            
            try:
                result = await self.emr_client.call_tool(tool_name, tool_params)
                return {
                    "task_id": task.get("task_id"),
                    "description": task.get("description"),
                    "success": True,
                    "tool_used": True,
                    "result": result
                }
            except Exception as e:
                return {
                    "task_id": task.get("task_id"),
                    "description": task.get("description"),
                    "success": False,
                    "tool_used": True,
                    "error": f"工具调用失败: {e}"
                }
        else:
            # LLM推理
            reasoning_prompt = f"""
            执行临床推理任务：

            任务描述：{task.get('description')}
            原始查询：{original_query}

            请提供专业的临床推理结果。
            """

            try:
                reasoning_response = await call_llm_with_response(
                    user_prompt=reasoning_prompt,
                    model=config.AGENT_MODEL
                )

                return {
                    "task_id": task.get("task_id"),
                    "description": task.get("description"),
                    "success": True,
                    "tool_used": False,
                    "result": reasoning_response.choices[0].message.content
                }
            except Exception as e:
                return {
                    "task_id": task.get("task_id"),
                    "description": task.get("description"),
                    "success": False,
                    "tool_used": False,
                    "error": f"推理失败: {e}"
                }

    async def handle_standard_reasoning(self, message: str, session_id: str,
                                        reasoning_chain: Optional['ReasoningChain'] = None,
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """处理标准临床推理 - 使用LLM思维链"""
        reasoning_chain.add_step("标准临床推理", f"分析用户查询: {message}")

        try:
            # 使用LLM进行思维链推理
            thinking_prompt = f"""
            请对以下临床问题进行思维链推理：

            问题：{message}

            请按照临床思维进行推理，包括：
            1. 症状和体征分析
            2. 可能的病理生理机制
            3. 鉴别诊断考虑
            4. 风险评估
            5. 初步诊断和治疗建议

            请提供详细的推理过程和最终建议。
            """

            # 构建包含上下文的消息
            messages_with_context = context_messages.copy() if context_messages else []
            messages_with_context.append({"role": "user", "content": thinking_prompt})

            thinking_response = await call_llm_with_response(
                user_prompt=thinking_prompt,
                model=config.AGENT_MODEL,
                messages=messages_with_context
            )

            reasoning_chain.add_step("思维链推理", thinking_response.choices[0].message.content)

            return {
                "success": True,
                "response": thinking_response.choices[0].message.content,
                "session_id": session_id,
                "reasoning_chain": reasoning_chain.get_current_chain(),
                "mode": "standard_reasoning"
            }

        except Exception as e:
            reasoning_chain.add_step("标准推理失败", f"执行异常: {e}")
            return {
                "success": False,
                "error": f"标准临床推理失败: {e}",
                "session_id": session_id
            }

    async def execute_clinical_dialogue(self, message: str, session_id: str = "default",
                                        context_messages: List[Dict] = None) -> Dict[str, Any]:
        """执行临床对话处理"""
        logger.info(f"💬 执行临床对话: {message[:50]}...")

        try:
            # 使用LLM分析策略
            strategy_data = await self.analyze_user_query_for_strategy(message, session_id)
            strategy_data["user_query"] = message
            strategy_data["context_messages"] = context_messages or []

            # 执行策略
            result = await self.execute_strategy(strategy_data)
            return result

        except Exception as e:
            logger.error(f"❌ 临床对话执行失败: {e}")
            return {
                "success": False,
                "error": f"临床对话执行失败: {e}",
                "session_id": session_id
            }


async def test_enhanced_reasoning_chain():
    """测试增强版推理链功能"""
    print("🧪 开始测试增强版 ReasoningChain...")

    try:
        # 创建客户端实例
        mock_deepseek = deepseek_client
        emr_client_instance = EMRHTTPClient(base_url="http://localhost:8001")

        # 创建推理链实例
        reasoning_chain = ReasoningChain(mock_deepseek, emr_client_instance)

        # 测试用例
        test_cases = [
            {
                "name": "简单指令测试",
                "query": "清除记忆",
                "expected_mode": "command"
            },
            {
                "name": "工具调用测试",
                "query": "查看患者 P001 的信息",
                "expected_mode": "emr_api"
            },
            {
                "name": "复杂临床推理测试",
                "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
                "expected_mode": "recursive"
            },
            {
                "name": "标准推理测试",
                "query": "头痛应该怎么办",
                "expected_mode": "standard_reasoning"
            }
        ]

        results = []

        for test_case in test_cases:
            print(f"\n📋 测试: {test_case['name']}")
            print(f"   查询: {test_case['query'][:50]}{'...' if len(test_case['query']) > 50 else ''}")

            try:
                # 执行临床对话
                result = await reasoning_chain.execute_clinical_dialogue(test_case["query"], "test_session")

                if result.get("success"):
                    actual_mode = result.get("mode", "unknown")
                    expected_mode = test_case["expected_mode"]

                    print(f"   ✅ 执行成功")
                    print(f"   检测模式: {actual_mode}")
                    print(f"   预期模式: {expected_mode}")
                    print(f"   模式匹配: {'✅' if actual_mode == expected_mode else '❌'}")
                    print(f"   响应长度: {len(result.get('response', ''))} 字符")

                    if result.get("tools_used"):
                        print(f"   使用工具: {result.get('tools_used')}")

                else:
                    print(f"   ❌ 执行失败: {result.get('error', '未知错误')}")

                results.append({
                    "test_name": test_case["name"],
                    "success": result.get("success", False),
                    "actual_mode": result.get("mode", "unknown"),
                    "expected_mode": test_case["expected_mode"],
                    "mode_match": result.get("mode") == test_case["expected_mode"],
                    "response_length": len(result.get("response", "")),
                    "tools_used": result.get("tools_used", [])
                })

            except Exception as e:
                print(f"   💥 测试异常: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "success": False,
                    "error": str(e)
                })

        # 生成测试报告
        print(f"\n📊 测试报告:")
        total_tests = len(test_cases)
        success_count = sum(1 for r in results if r.get("success", False))
        mode_match_count = sum(1 for r in results if r.get("mode_match", False))

        print(f"   总测试数: {total_tests}")
        print(f"   成功数: {success_count}")
        print(f"   成功率: {success_count / total_tests * 100:.1f}%")
        print(f"   模式匹配率: {mode_match_count / total_tests * 100:.1f}%")

        # 按模式统计
        mode_stats = {}
        for result in results:
            mode = result.get("actual_mode", "unknown")
            if mode not in mode_stats:
                mode_stats[mode] = 0
            mode_stats[mode] += 1

        print(f"\n📈 模式使用统计:")
        for mode, count in mode_stats.items():
            print(f"   {mode}: {count} 次")

        print(f"\n🎉 增强版推理链测试完成!")

        # 关闭 EMR 客户端连接
        await emr_client_instance.close()

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主函数 - 运行测试"""
    print("🚀 启动增强版 ReasoningChain 测试...")

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 运行异步测试
    asyncio.run(test_enhanced_reasoning_chain())


if __name__ == "__main__":
    main()
