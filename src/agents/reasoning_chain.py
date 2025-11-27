"""
增强版推理链管理
基于大语言模型的智能策略分析和临床推理
"""

import asyncio
import json
import logging
import os
import sys
from idlelib import query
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

    async def execute_user_query(self, message: str, session_id: str) -> Dict[str, Any]:
        """使用LLM智能分析用户查询，决定处理策略"""
        logger.info(f"🧠 使用LLM分析用户查询策略: {message[:50]}...")

        strategy_prompt =  //todo: read 'doctor_assistant_prompt.txt'

        try:
            response = await call_llm_with_response(
                user_prompt=strategy_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                response_format_type='json_object'
            )

            strategy_data = json.loads(response.choices[0].message.content)
        except Exception as e:
            pass

        # [
        #   {
        #     "step_id": "string", // 唯一的步骤ID，如 "1", "2", "1.1", "1.2"
        #     "parent_id": "string | null", // 父步骤的ID，如果是根步骤则为 null
        #     "strategy": "tool | explain | recursive | synthesize | clarify", // 从策略库中选择
        #     "step_name": "string", // 简洁、明确的步骤名称
        #     "description": "string", // 详细描述此步骤的目标和要做什么
        #     "required_context": "string", // 执行此步骤需要哪些前置信息或数据
        #     "expected_output": "string", // 此步骤完成后预期会得到什么样的结果
        #     "confidence": 0.9 // 你对此步骤规划和策略选择的信心度 (0.0-1.0)
        #   }
        #   // ... 更多步骤
        # ]

        step_output = []
        for step //todo: for all steps, recursivly execute user query

            if step.strategy == "explain":
                rst =  await call_llm_with_response( user_prompt=step.description,
                    model=config.AGENT_MODEL,
                    temperature=0.1, )
                step_output.append(rst)

            elif step.strategy == "tool_call":
                ...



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
