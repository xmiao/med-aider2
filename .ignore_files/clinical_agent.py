"""
临床智能体模块
支持临床推理、分析和思维链功能
支持完整的、深入的临床对话，包括简单命令、推理命令和复杂临床场景
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional
from datetime import datetime

from src.agents.emr_client import EMRHTTPClient
from src.core.config import config
from src.utils.helpers import *
from src.utils.optimizations import time_operation

logger = logging.getLogger(__name__)


class ClinicalReasoningEngine:
    """临床推理引擎 - 支持完整的临床对话流程"""
    
    def __init__(self, deepseek_client, emr_client):
        self.deepseek_client = deepseek_client
        self.emr_client = emr_client
        self.conversation_history = {}
        
        # 临床对话模式定义
        self.clinical_modes = {
            "simple_command": {
                "keywords": ["打开", "查看", "搜索", "获取", "清除", "重置"],
                "description": "简单指令执行"
            },
            "data_retrieval": {
                "keywords": ["患者", "病历", "记录", "信息", "病史", "检查"],
                "description": "数据检索和查询"
            },
            "clinical_reasoning": {
                "keywords": ["诊断", "可能", "应该", "建议", "分析", "评估"],
                "description": "临床推理和分析"
            },
            "complex_scenario": {
                "keywords": ["患者", "症状", "体征", "检查", "治疗", "多个", "复杂"],
                "description": "复杂临床场景处理"
            },
            "emergency_assessment": {
                "keywords": ["紧急", "危险", "立即", "马上", "急诊", "抢救"],
                "description": "紧急情况评估"
            }
        }
        
        # 临床推理框架
        self.reasoning_framework = {
            "SOAP": ["主观信息", "客观信息", "评估", "计划"],
            "EBM": ["问题构建", "证据检索", "证据评估", "应用决策"],
            "DDx": ["主要症状", "鉴别诊断", "风险评估", "检查建议"]
        }

    def analyze_clinical_intent(self, message: str) -> Dict[str, Any]:
        """分析临床对话意图"""
        message_lower = message.lower()
        
        # 检测紧急情况
        if any(keyword in message_lower for keyword in self.clinical_modes["emergency_assessment"]["keywords"]):
            return {
                "mode": "emergency_assessment",
                "priority": "high",
                "description": "紧急情况评估",
                "requires_immediate_attention": True
            }
        
        # 检测复杂临床场景
        clinical_keywords_count = sum(
            1 for mode in ["complex_scenario", "clinical_reasoning"] 
            for keyword in self.clinical_modes[mode]["keywords"] 
            if keyword in message_lower
        )
        
        if clinical_keywords_count >= 3 or len(message) > 100:
            return {
                "mode": "complex_scenario",
                "priority": "medium",
                "description": "复杂临床场景分析",
                "requires_tool_calls": True
            }
        
        # 检测数据检索需求
        if any(keyword in message_lower for keyword in self.clinical_modes["data_retrieval"]["keywords"]):
            return {
                "mode": "data_retrieval",
                "priority": "medium",
                "description": "患者数据检索",
                "requires_tool_calls": True
            }
        
        # 检测临床推理需求
        if any(keyword in message_lower for keyword in self.clinical_modes["clinical_reasoning"]["keywords"]):
            return {
                "mode": "clinical_reasoning",
                "priority": "medium",
                "description": "临床推理分析",
                "requires_tool_calls": False
            }
        
        # 默认简单指令
        return {
            "mode": "simple_command",
            "priority": "low",
            "description": "简单指令执行",
            "requires_tool_calls": False
        }

    async def execute_clinical_dialogue(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """执行完整的临床对话"""
        logger.info(f"🧠 开始临床对话分析: {message[:50]}...")
        
        try:
            # 1. 分析临床意图
            intent_analysis = self.analyze_clinical_intent(message)
            logger.info(f"📊 临床意图分析: {intent_analysis}")
            
            # 2. 根据意图执行相应流程
            if intent_analysis["mode"] == "emergency_assessment":
                return await self.handle_emergency_assessment(message, session_id)
            elif intent_analysis["mode"] == "complex_scenario":
                return await self.handle_complex_scenario(message, session_id)
            elif intent_analysis["mode"] == "data_retrieval":
                return await self.handle_data_retrieval(message, session_id)
            elif intent_analysis["mode"] == "clinical_reasoning":
                return await self.handle_clinical_reasoning(message, session_id)
            else:
                return await self.handle_simple_command(message, session_id)
                
        except Exception as e:
            logger.error(f"❌ 临床对话执行失败: {e}")
            return {
                "success": False,
                "error": f"临床对话执行失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    async def handle_emergency_assessment(self, message: str, session_id: str) -> Dict[str, Any]:
        """处理紧急情况评估"""
        logger.info(f"🚨 处理紧急情况评估: {message}")
        
        # 紧急情况不需要工具调用，直接使用LLM进行快速评估
        emergency_prompt = f"""
        紧急医疗情况评估：

        患者描述：{message}

        请立即：
        1. 评估紧急程度和风险等级
        2. 识别需要立即就医的警示信号
        3. 提供紧急处理建议
        4. 建议就医方式和时间

        请以清晰、紧急的语气回答。
        """
        
        try:
            response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=[
                    {"role": "system", "content": "你是一个急诊医生，能够快速评估医疗紧急情况。"},
                    {"role": "user", "content": emergency_prompt}
                ],
                temperature=0.3
            )
            
            return {
                "success": True,
                "response": response.choices[0].message.content,
                "session_id": session_id,
                "mode": "emergency_assessment",
                "priority": "high",
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            logger.error(f"❌ 紧急评估失败: {e}")
            return {
                "success": False,
                "error": f"紧急评估失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    async def handle_complex_scenario(self, message: str, session_id: str) -> Dict[str, Any]:
        """处理复杂临床场景"""
        logger.info(f"🔍 处理复杂临床场景: {message[:50]}...")
        
        try:
            # 1. 获取可用工具
            tools = await self.emr_client.get_available_tools()
            if not tools:
                logger.warning("❌ 没有可用的EMR工具")
                return await self.handle_clinical_reasoning(message, session_id)
            
            # 2. 构建工具调用格式
            http_tools = []
            for tool in tools:
                http_tool = {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": tool["parameters"]
                    }
                }
                http_tools.append(http_tool)
            
            # 3. 使用LLM分析并调用工具
            complex_prompt = f"""
            你是一个专业的临床医生，需要处理以下复杂临床场景：

            {message}

            请使用可用的EMR工具获取必要的患者信息，然后进行全面的临床分析。
            
            分析框架：
            - 信息收集：获取相关患者数据
            - 症状分析：识别关键症状和体征
            - 鉴别诊断：列出可能的诊断
            - 风险评估：评估紧急程度和并发症风险
            - 检查建议：推荐合适的检查项目
            - 治疗计划：制定初步治疗建议
            
            请根据需要调用工具获取信息。
            """
            
            response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=[{"role": "user", "content": complex_prompt}],
                tools=http_tools,
                tool_choice="auto"
            )
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            messages_for_final = [
                {"role": "user", "content": complex_prompt},
                response_message
            ]
            
            tools_used = []
            raw_results = []
            
            # 执行工具调用
            if tool_calls:
                for tool_call in tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        tool_args = json.loads(tool_call.function.arguments)
                        result = await self.emr_client.call_tool(tool_name, tool_args)
                        tool_result = json.dumps(result, ensure_ascii=False, indent=2)
                        
                        messages_for_final.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": tool_name,
                            "content": tool_result
                        })
                        
                        tools_used.append(tool_name)
                        raw_results.append(tool_result)
                        
                    except Exception as e:
                        logger.error(f"❌ 工具调用失败 {tool_name}: {e}")
            
            # 生成最终回答
            final_response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=messages_for_final
            )
            
            return {
                "success": True,
                "response": final_response.choices[0].message.content,
                "session_id": session_id,
                "mode": "complex_scenario",
                "tools_used": tools_used,
                "raw_tool_results": raw_results,
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            logger.error(f"❌ 复杂场景处理失败: {e}")
            return {
                "success": False,
                "error": f"复杂场景处理失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    async def handle_data_retrieval(self, message: str, session_id: str) -> Dict[str, Any]:
        """处理数据检索请求"""
        logger.info(f"📊 处理数据检索: {message[:50]}...")
        
        try:
            # 获取可用工具
            tools = await self.emr_client.get_available_tools()
            if not tools:
                return {
                    "success": False,
                    "error": "没有可用的EMR工具",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 构建工具调用格式
            http_tools = []
            for tool in tools:
                http_tool = {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": tool["parameters"]
                    }
                }
                http_tools.append(http_tool)
            
            # 使用LLM决定工具调用
            data_prompt = f"""
            用户请求：{message}
            
            请使用合适的EMR工具获取请求的信息，然后提供清晰的数据展示。
            """
            
            response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=[{"role": "user", "content": data_prompt}],
                tools=http_tools,
                tool_choice="auto"
            )
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            if not tool_calls:
                # 如果没有工具调用，直接返回回答
                return {
                    "success": True,
                    "response": response_message.content,
                    "session_id": session_id,
                    "mode": "data_retrieval",
                    "tools_used": [],
                    "timestamp": self._get_timestamp()
                }
            
            # 执行工具调用并整合结果
            messages_for_final = [
                {"role": "user", "content": data_prompt},
                response_message
            ]
            
            tools_used = []
            raw_results = []
            
            for tool_call in tool_calls:
                tool_name = tool_call.function.name
                try:
                    tool_args = json.loads(tool_call.function.arguments)
                    result = await self.emr_client.call_tool(tool_name, tool_args)
                    tool_result = json.dumps(result, ensure_ascii=False, indent=2)
                    
                    messages_for_final.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": tool_name,
                        "content": tool_result
                    })
                    
                    tools_used.append(tool_name)
                    raw_results.append(tool_result)
                    
                except Exception as e:
                    logger.error(f"❌ 数据检索工具调用失败 {tool_name}: {e}")
            
            # 生成格式化回答
            final_response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=messages_for_final
            )
            
            return {
                "success": True,
                "response": final_response.choices[0].message.content,
                "session_id": session_id,
                "mode": "data_retrieval",
                "tools_used": tools_used,
                "raw_tool_results": raw_results,
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            logger.error(f"❌ 数据检索失败: {e}")
            return {
                "success": False,
                "error": f"数据检索失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    async def handle_clinical_reasoning(self, message: str, session_id: str) -> Dict[str, Any]:
        """处理临床推理请求"""
        logger.info(f"🧪 处理临床推理: {message[:50]}...")
        
        try:
            # 使用思维链进行临床推理
            reasoning_prompt = f"""
            <clinical_reasoning>
            请对以下临床问题进行专业推理：

            问题：{message}

            推理步骤：
            1. 信息提取：识别关键症状、体征、病史信息
            2. 病理生理：分析可能的病理生理机制
            3. 鉴别诊断：列出可能的诊断（从常见到罕见）
            4. 风险评估：评估严重程度和紧急程度
            5. 检查建议：推荐合适的检查项目
            6. 治疗建议：提供初步治疗和管理建议
            7. 患者教育：提供相关的健康指导

            请详细描述你的推理过程。
            </clinical_reasoning>
            """
            
            response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=[
                    {"role": "system", "content": config.SYSTEM_PROMPT},
                    {"role": "user", "content": reasoning_prompt}
                ],
                temperature=0.3
            )
            
            return {
                "success": True,
                "response": response.choices[0].message.content,
                "session_id": session_id,
                "mode": "clinical_reasoning",
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            logger.error(f"❌ 临床推理失败: {e}")
            return {
                "success": False,
                "error": f"临床推理失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    async def handle_simple_command(self, message: str, session_id: str) -> Dict[str, Any]:
        """处理简单指令"""
        logger.info(f"⚡ 处理简单指令: {message[:50]}...")
        
        try:
            response = await self.deepseek_client.chat.completions.create(
                model=config.AGENT_MODEL,
                messages=[{"role": "user", "content": message}],
                temperature=0.1
            )
            
            return {
                "success": True,
                "response": response.choices[0].message.content,
                "session_id": session_id,
                "mode": "simple_command",
                "timestamp": self._get_timestamp()
            }
            
        except Exception as e:
            logger.error(f"❌ 简单指令处理失败: {e}")
            return {
                "success": False,
                "error": f"简单指令处理失败: {e}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        return datetime.now().isoformat()


class EnhancedClinicalAgent:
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
        
        # 初始化临床推理引擎
        self.reasoning_engine = ClinicalReasoningEngine(self.deepseek_client, self.emr_client)
        
        # 会话管理
        self.sessions = {}
        
        logger.info("✅ 增强版临床智能体初始化完成")
    
    def _initialize_deepseek_client(self):
        """初始化 DeepSeek 客户端"""
        from openai import AsyncOpenAI
        return AsyncOpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL
        )

    @time_operation("clinical_chat")
    async def chat(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        与增强版临床智能体进行对话
        
        Args:
            message: 用户输入的消息内容
            session_id: 会话标识符
            
        Returns:
            包含临床推理过程和结果的响应
        """
        logger.info(f"💬 处理临床对话 [{session_id}]: {message[:50]}...")
        
        try:
            # 使用临床推理引擎处理对话
            result = await self.reasoning_engine.execute_clinical_dialogue(message, session_id)
            
            # 记录会话历史
            if session_id not in self.sessions:
                self.sessions[session_id] = []
            
            self.sessions[session_id].append({
                "timestamp": self._get_timestamp(),
                "user_message": message,
                "agent_response": result.get("response", ""),
                "mode": result.get("mode", "unknown")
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
enhanced_agent_instance = EnhancedClinicalAgent()


async def test_enhanced_clinical_agent():
    """测试增强版临床智能体功能"""
    print("🧪 开始测试增强版临床智能体...")
    
    try:
        # 初始化智能体
        agent = EnhancedClinicalAgent()
        print("✅ 增强版临床智能体初始化成功")
        
        # 测试用例
        test_cases = [
            {
                "name": "简单命令 - 查看患者信息",
                "query": "打开曾丽，最近的血常规",
                "expected_mode": "data_retrieval"
            },
            {
                "name": "需要推理的命令 - 可能的诊断",
                "query": "患者发热、咳嗽、乏力，可能的诊断是什么？",
                "expected_mode": "clinical_reasoning"
            },
            {
                "name": "复杂命令 - 肺癌风险评估",
                "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
                "expected_mode": "complex_scenario"
            },
            {
                "name": "复杂命令 - 心电图分析",
                "query": "患者男性，55岁，有高血压病史，近期出现胸痛症状，心电图显示窦性心动过速，ST段压低，T波倒置，请分析心电图结果并建议进一步检查",
                "expected_mode": "complex_scenario"
            },
            {
                "name": "紧急情况评估",
                "query": "患者突然胸痛、呼吸困难，感觉快要晕倒了，怎么办？",
                "expected_mode": "emergency_assessment"
            },
            {
                "name": "简单临床推理",
                "query": "头痛应该怎么办？",
                "expected_mode": "clinical_reasoning"
            }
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
        print(f"   成功率: {success_count/total_tests*100:.1f}%")
        print(f"   模式匹配率: {mode_match_count/total_tests*100:.1f}%")
        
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
            print(f"   {i}. [{msg['mode']}] {msg['user_message'][:40]}...")
        
        print(f"\n🎉 增强版临床智能体测试完成!")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import asyncio
    
    # 运行测试
    asyncio.run(test_enhanced_clinical_agent())
