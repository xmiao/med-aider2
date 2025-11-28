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


class ReasoningChain:
    """增强版推理链管理 - 基于LLM的智能策略分析"""

    def __init__(self, deepseek_client=None, emr_client=None):
        self.steps = []
        self.current_step = 0
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client
        self.execution_results = {}

        # 读取医生助手提示
        self.doctor_assistant_prompt = self._load_doctor_assistant_prompt()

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

    def _load_doctor_assistant_prompt(self) -> str:
        """读取医生助手提示文件"""
        prompt_path = os.path.join(os.path.dirname(__file__), "doctor_assistant_prompt.txt")
        try:
            with open(prompt_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"读取医生助手提示文件失败: {e}")
            return "# Role: 临床任务规划师\n你是一个专业的临床决策支持 AI 助手，专为医生设计。"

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
            # 返回默认策略
            return [{
                "step_id": "1",
                "parent_id": None,
                "strategy": "explain",
                "step_name": "基础分析",
                "description": f"分析查询: {message}",
                "required_context": "用户查询内容",
                "expected_output": "对查询的基本分析和回应",
                "confidence": 0.8
            }]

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
                    else:
                        step.result = {"error": "无法解析工具调用信息"}
                else:
                    step.result = {"error": "EMR客户端未初始化"}
                return step.result

                # 整理工具输出信息
                if step.result and not isinstance(step.result, dict) or "error" not in step.result:
                    # 构造prompt，使用大语言模型整理工具输出
                    tool_output_prompt = f"""
请根据要求整理以下工具调用的输出结果: 
要求：
------
{step.description}

原始信息：
-------
{json.dumps(step.result, ensure_ascii=False, indent=2)}

准确严谨回应要求

请用中文回答，保持专业性和可读性。
"""
                    try:
                        formatted_result = await call_llm_with_response(
                            user_prompt=tool_output_prompt,
                            model=config.AGENT_MODEL,
                            temperature=0.1,
                        )
                        step.result = formatted_result.choices[0].message.content
                    except Exception as e:
                        logger.warning(f"工具输出整理失败，使用原始结果: {e}")
                        # 如果整理失败，保持原始结果
                        step.result = f"工具调用原始结果:\n{json.dumps(step.result, ensure_ascii=False, indent=2)}"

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
            final_response = await self._generate_final_response(execution_results, message)

            return {
                "success": True,
                "response": final_response,
                "execution_results": execution_results,
                "steps_count": len(self.steps),
                "mode": self._detect_mode(strategy_data)
            }

        except Exception as e:
            logger.error(f"❌ 推理链执行失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "response": f"抱歉，处理查询时出现错误: {str(e)}"
            }

    async def _generate_final_response(self, execution_results: List[Dict], original_query: str) -> str:
        """生成最终响应"""
        # 收集所有成功步骤的结果
        successful_results = []
        for result in execution_results:
            if result.get("status") == "completed" and result.get("result"):
                result_data = result["result"]
                # 处理递归步骤的结果
                if isinstance(result_data, dict):
                    if "error" not in result_data:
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
            if isinstance(result, str):
                return result
            else:
                return json.dumps(result, ensure_ascii=False, indent=2)
        else:
            # 多个步骤结果，需要综合
            synthesis_prompt = f"""
基于以下步骤的执行结果，为原始查询提供一个综合性的回答：

**原始查询**: {original_query}

**执行结果**:
{json.dumps(successful_results, ensure_ascii=False, indent=2)}

请提供一个专业、完整、易于理解的综合回答。
"""
            try:
                response = await call_llm_with_response(
                    user_prompt=synthesis_prompt,
                    model=config.AGENT_MODEL,
                    temperature=0.1,
                )
                return response.choices[0].message.content
            except Exception as e:
                # 如果综合失败，返回第一个成功步骤的结果
                first_result = successful_results[0]["result"]
                if isinstance(first_result, str):
                    return first_result
                else:
                    return json.dumps(first_result, ensure_ascii=False, indent=2)

    def _detect_mode(self, strategy_data: List[Dict]) -> str:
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
            # {
            #     "name": "简单指令测试",
            #     "query": "清除记忆",
            #     "expected_mode": "standard_reasoning"
            # },
            {
                "name": "工具调用测试",
                "query": "查看患者 P001 的信息",
                "expected_mode": "emr_api"
            },
            {
                "name": "工具调用测试",
                "query": "请心内科会诊，给出会诊申请"
            },
            # {
            #     "name": "复杂临床推理测试",
            #     "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
            #     "expected_mode": "complex_reasoning"
            # },
            # {
            #     "name": "标准推理测试",
            #     "query": "头痛应该怎么办",
            #     "expected_mode": "standard_reasoning"
            # }
        ]

        results = []

        for test_case in test_cases:
            print(f"\n📋 测试: {test_case['name']}")
            print(f"   查询: {test_case['query'][:50]}{'...' if len(test_case['query']) > 50 else ''}")

            try:
                # 执行用户查询
                result = await reasoning_chain.execute_user_query(test_case["query"])

                if result.get("success"):
                    actual_mode = result.get("mode", "unknown")
                    expected_mode = test_case["expected_mode"]

                    print(f"   ✅ 执行成功")
                    print(f"   检测模式: {actual_mode}")
                    print(f"   预期模式: {expected_mode}")
                    print(f"   模式匹配: {'✅' if actual_mode == expected_mode else '❌'}")
                    print(f"   响应长度: {len(result.get('response', ''))} 字符")
                    print(f"   步骤数量: {result.get('steps_count', 0)}")

                    if result.get("execution_results"):
                        print(f"   执行结果: {len(result['execution_results'])} 个步骤")

                else:
                    print(f"   ❌ 执行失败: {result.get('error', '未知错误')}")

                results.append({
                    "test_name": test_case["name"],
                    "success": result.get("success", False),
                    "actual_mode": result.get("mode", "unknown"),
                    "expected_mode": test_case["expected_mode"],
                    "mode_match": result.get("mode") == test_case["expected_mode"],
                    "response_length": len(result.get("response", "")),
                    "steps_count": result.get("steps_count", 0)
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
