"""
临床智能体 - 精简版
完全基于LLM的临床对话处理，移除所有硬编码逻辑
"""
import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, List

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import PatientWorkspace
from src.core.config import config

logger = logging.getLogger(__name__)


class ClinicalAgent:
    """临床智能体 - 精简版"""

    def __init__(self):
        """初始化临床智能体"""
        logger.info("🚀 初始化临床智能体...")

        # 验证配置
        config.validate_config()

        # 初始化EMR客户端
        self.emr_client = EMRHTTPClient(base_url="http://localhost:8001")

        # 初始化患者工作空间
        self.patient_workspace = PatientWorkspace(self.emr_client)
        
        # 初始化统一LLM策略
        from src.agents.strategies.unified_llm_strategy import get_unified_llm_strategy
        self.unified_strategy = get_unified_llm_strategy(self.emr_client, self.patient_workspace)
        
        # 会话管理
        self.sessions = {}

        logger.info("✅ 临床智能体初始化完成")

    async def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """与临床智能体进行对话"""
        logger.info(f"💬 处理临床对话 [{session_id}]: {message[:50]}...")

        try:
            # 获取会话历史
            session_history = self.get_session_history(session_id)
            
            # 构建上下文消息
            context_messages = []
            if session_history:
                recent_history = session_history[-5:]  # 限制历史长度
                for history_item in recent_history:
                    context_messages.append({
                        "role": "user",
                        "content": history_item["user_message"]
                    })
                    if history_item["agent_response"]:
                        context_messages.append({
                            "role": "assistant",
                            "content": history_item["agent_response"]
                        })

            # 使用统一LLM策略处理对话
            analysis_result = await self.unified_strategy.analyze_and_plan(
                message, 
                context={"session_id": session_id, "context_messages": context_messages}
            )
            
            # 基于分析结果执行操作
            result = await self.unified_strategy.execute_with_llm(
                analysis_result,
                message,
                session_id,
                context_messages
            )
            
            # 如果执行失败，使用标准推理作为后备
            if not result.get("success"):
                from src.agents.strategies.unified_llm_strategy import LLMAnalysisResult
                fallback_analysis = LLMAnalysisResult(
                    strategy_type="standard",
                    confidence=0.5,
                    reasoning="后备标准推理",
                    complexity_score=5,
                    requires_recursion=False
                )
                
                fallback_result = await self.unified_strategy.execute_with_llm(
                    fallback_analysis,
                    message,
                    session_id,
                    context_messages
                )
                
                if fallback_result.get("success"):
                    result = fallback_result

            # 保存会话记录
            self._save_session_record(session_id, message, result)

            return result

        except Exception as e:
            logger.error(f"❌ 临床对话处理失败: {e}")
            return {
                "success": False,
                "error": f"临床对话处理失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _save_session_record(self, session_id: str, message: str, result: Dict[str, Any]):
        """保存会话记录"""
        if session_id not in self.sessions:
            self.sessions[session_id] = []

        self.sessions[session_id].append({
            "timestamp": self._get_timestamp(),
            "user_message": message,
            "agent_response": result.get("response", ""),
            "strategy_used": result.get("strategy_used", "unknown"),
            "success": result.get("success", False)
        })

    def get_session_history(self, session_id: str = "default") -> List[Dict[str, Any]]:
        """获取会话历史"""
        return self.sessions.get(session_id, [])

    def clear_session(self, session_id: str = "default") -> bool:
        """清除指定会话的历史"""
        if session_id in self.sessions:
            self.sessions[session_id] = []
            logger.info(f"🗑️  已清除会话 {session_id} 的历史")
            return True
        return False

    def get_session_info(self, session_id: str = "default") -> Dict[str, Any]:
        """获取会话信息"""
        history = self.get_session_history(session_id)
        return {
            "session_id": session_id,
            "message_count": len(history),
            "last_active": history[-1]["timestamp"] if history else None,
            "strategies_used": list(set(msg["strategy_used"] for msg in history)) if history else []
        }

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        return datetime.now().isoformat()


# 全局临床智能体实例
enhanced_agent_instance = ClinicalAgent()


def sync_chat(message: str, session_id: str = "default") -> Dict[str, Any]:
    """同步聊天方法包装器"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    if loop.is_running():
        future = asyncio.run_coroutine_threadsafe(enhanced_agent_instance.chat(message, session_id), loop)
        return future.result()
    else:
        return loop.run_until_complete(enhanced_agent_instance.chat(message, session_id))


async def test_clinical_agent():
    """测试临床智能体功能"""
    print("🧪 开始测试临床智能体...")

    try:
        # 初始化智能体
        agent = ClinicalAgent()
        print("✅ 临床智能体初始化成功")

        # 测试用例
        test_cases = [
            {
                "name": "简单命令 - 帮助",
                "query": "帮助",
                "expected_strategy": "simple_command"
            },
            {
                "name": "工具调用 - 打开患者",
                "query": "打开 P001",
                "expected_strategy": "tool_call"
            },
            {
                "name": "会诊申请",
                "query": "向心内科申请会诊",
                "expected_strategy": "consultation"
            },
            {
                "name": "复杂推理",
                "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
                "expected_strategy": "recursive"
            },
            {
                "name": "标准咨询",
                "query": "头痛应该怎么办？",
                "expected_strategy": "standard"
            }
        ]

        results = []

        for test_case in test_cases:
            print(f"\n📋 测试: {test_case['name']}")
            print(f"   查询: {test_case['query'][:60]}...")

            try:
                result = await agent.chat(test_case["query"], "test_session")

                if result.get("success"):
                    actual_strategy = result.get("strategy_used", "unknown")
                    expected_strategy = test_case["expected_strategy"]

                    print(f"   ✅ 执行成功")
                    print(f"   检测策略: {actual_strategy}")
                    print(f"   预期策略: {expected_strategy}")
                    print(f"   策略匹配: {'✅' if actual_strategy == expected_strategy else '❌'}")
                    print(f"   响应长度: {len(result.get('response', ''))} 字符")

                    if result.get("data"):
                        print(f"   复杂度评分: {result['data'].get('complexity_score', 'N/A')}")
                        print(f"   置信度: {result['data'].get('confidence', 'N/A')}")

                else:
                    print(f"   ❌ 执行失败: {result.get('error', '未知错误')}")

                results.append({
                    "test_name": test_case["name"],
                    "success": result.get("success", False),
                    "actual_strategy": result.get("strategy_used", "unknown"),
                    "expected_strategy": test_case["expected_strategy"],
                    "strategy_match": result.get("strategy_used") == test_case["expected_strategy"],
                    "response_length": len(result.get("response", "")),
                    "error": result.get("error")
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
        strategy_match_count = sum(1 for r in results if r.get("strategy_match", False))

        print(f"   总测试数: {total_tests}")
        print(f"   成功数: {success_count}")
        print(f"   成功率: {success_count / total_tests * 100:.1f}%")
        print(f"   策略匹配率: {strategy_match_count / total_tests * 100:.1f}%")

        # 按策略统计
        strategy_stats = {}
        for result in results:
            strategy = result.get("actual_strategy", "unknown")
            if strategy not in strategy_stats:
                strategy_stats[strategy] = 0
            strategy_stats[strategy] += 1

        print(f"\n📈 策略使用统计:")
        for strategy, count in strategy_stats.items():
            print(f"   {strategy}: {count} 次")

        print(f"\n🎉 临床智能体测试完成!")

        # 关闭 EMR 客户端连接
        await agent.emr_client.close()

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import asyncio
    asyncio.run(test_clinical_agent())
