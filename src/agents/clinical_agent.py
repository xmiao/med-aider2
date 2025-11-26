"""
临床智能体模块
支持临床推理、分析和思维链功能
支持完整的、深入的临床对话，包括简单命令、推理命令和复杂临床场景
"""

import logging
import os
import sys
from datetime import datetime
from typing import Any

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.emr_client import EMRHTTPClient
from src.agents.simplified_reasoning_chain import SimplifiedReasoningChain, StrategicReasoningChain, ReasoningChain
from src.agents.patient_workspace import PatientWorkspace
from src.core.config import config
from src.utils.helpers import *
from src.utils.optimizations import time_operation

logger = logging.getLogger(__name__)


class ClinicalAgent:
    """
    增强版临床智能体
    
    支持完整的临床对话，包括：
    - 简单命令执行
    - 数据检索和查询
    - 临床推理和分析
    - 复杂临床场景处理
    - 紧急情况评估
    """

    def __init__(self):
        """初始化增强版临床智能体"""
        logger.info("🚀 初始化增强版临床智能体...")

        # 验证配置
        config.validate_config()

        # 初始化全局 DeepSeek 客户端
        self.deepseek_client = self._initialize_deepseek_client()

        # 初始化EMR客户端
        self.emr_client = EMRHTTPClient(base_url="http://localhost:8001")

        # 初始化临床推理引擎（使用简化推理链）
        self.reasoning_engine = SimplifiedReasoningChain(self.emr_client)

        # 会话管理
        self.sessions = {}

        logger.info("✅ 增强版临床智能体初始化完成")

    def _initialize_deepseek_client(self):
        """初始化 DeepSeek 客户端"""
        try:
            from src.agents.llm_instance import deepseek_client
            return deepseek_client
        except Exception as e:
            logger.error(f"❌ 初始化 DeepSeek 客户端失败: {e}")
            raise

    @time_operation("clinical_chat")
    async def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与临床智能体进行对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"💬 处理临床对话 [{session_id}]: {message[:50]}...")

        try:
            # 获取当前会话的历史上下文
            session_history = self.get_session_history(session_id)

            # 构建上下文信息
            context_messages = []
            if session_history:
                # 添加最近的历史对话（最多5轮）
                recent_history = session_history[-5:]  # 限制历史长度避免token超限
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

            # 使用临床推理引擎处理对话，传递上下文
            result = await self.reasoning_engine.execute_clinical_dialogue(
                message,
                session_id,
                context_messages
            )

            # 记录会话历史
            if session_id not in self.sessions:
                self.sessions[session_id] = []

            self.sessions[session_id].append({
                "timestamp": self._get_timestamp(),
                "user_message": message,
                "agent_response": result.get("response", ""),
                "mode": result.get("mode", "unknown"),
                "tools_used": result.get("tools_used", []),
                "reasoning_steps": result.get("reasoning_chain", [])
            })

            return result

        except Exception as e:
            logger.error(f"❌ 临床对话处理失败: {e}")
            return {
                "success": False,
                "error": f"临床对话处理失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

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
            "modes_used": list(set(msg["mode"] for msg in history)) if history else []
        }

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        return datetime.now().isoformat()


# 全局增强版临床智能体实例
enhanced_agent_instance = ClinicalAgent()


# 同步包装方法
def sync_chat(message: str, session_id: str = "default") -> Dict[str, Any]:
    """
    同步聊天方法包装器
    
    Args:
        message: 用户输入的消息内容
        session_id: 会话标识符
        
    Returns:
        包含临床推理过程和结果的响应
    """
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    if loop.is_running():
        # 如果事件循环已经在运行，使用 run_coroutine_threadsafe
        future = asyncio.run_coroutine_threadsafe(enhanced_agent_instance.chat(message, session_id), loop)
        return future.result()
    else:
        # 否则使用 run_until_complete
        return loop.run_until_complete(enhanced_agent_instance.chat(message, session_id))


async def test_enhanced_clinical_agent():
    """测试增强版临床智能体功能"""
    print("🧪 开始测试增强版临床智能体...")

    try:
        # 初始化智能体
        agent = ClinicalAgent()
        print("✅ 增强版临床智能体初始化成功")

        # 测试用例
        test_cases = [
            # {
            #     "name": "简单命令 - 查看患者信息",
            #     "query": "打开曾丽，最近的血常规",
            #     "expected_mode": "data_retrieval"
            # },
            # {
            #     "name": "需要推理的命令 - 可能的诊断",
            #     "query": "患者发热、咳嗽、乏力，可能的诊断是什么？",
            #     "expected_mode": "clinical_reasoning"
            # },
            # {
            #     "name": "复杂命令 - 肺癌风险评估",
            #     "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
            #     "expected_mode": "complex_scenario"
            # },
            {
                "name": "复杂命令 - 心电图分析",
                "query": "患者男性，55岁，有高血压病史，近期出现胸痛症状，心电图显示窦性心动过速，ST段压低，T波倒置，请分析心电图结果并建议进一步检查",
                "expected_mode": "complex_scenario"
            },
            # {
            #     "name": "紧急情况评估",
            #     "query": "患者突然胸痛、呼吸困难，感觉快要晕倒了，怎么办？",
            #     "expected_mode": "emergency_assessment"
            # },
            # {
            #     "name": "简单临床推理",
            #     "query": "头痛应该怎么办？",
            #     "expected_mode": "clinical_reasoning"
            # }
        ]

        results = []

        for test_case in test_cases:
            print(f"\n📋 测试: {test_case['name']}")
            print(f"   查询: {test_case['query'][:60]}...")

            try:
                result = await agent.chat(test_case["query"], "test_session")

                if result.get("success"):
                    actual_mode = result.get("mode", "unknown")
                    expected_mode = test_case["expected_mode"]

                    print(f"   ✅ 执行成功")
                    print(f"   检测模式: {actual_mode}")
                    print(f"   预期模式: {expected_mode}")
                    print(f"   模式匹配: {'✅' if actual_mode == expected_mode else '❌'}")
                    print(f"   响应长度: {len(result.get('response', ''))} 字符")
                    print(f"   结果: {result}")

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

        # 显示会话历史
        print(f"\n📝 会话历史:")
        history = agent.get_session_history("test_session")
        for i, msg in enumerate(history, 1):
            print(f"   {i}. [{msg['mode']}] {msg['user_message']}")

        print(f"\n🎉 增强版临床智能体测试完成!")

        # 关闭 EMR 客户端连接
        await agent.emr_client.close()

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import asyncio

    # 运行测试
    asyncio.run(test_enhanced_clinical_agent())
