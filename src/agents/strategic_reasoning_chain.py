"""
基于策略模式的推理链管理模块
使用策略模式实现临床推理、分析和思维链功能
支持完整的、深入的临床对话，包括简单命令、推理命令和复杂临床场景
"""

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import PatientWorkspace
from src.core.config import config
from src.agents.llm_instance import call_llm_with_response
from .strategies.strategy_factory import strategy_factory

logger = logging.getLogger(__name__)


class StrategicReasoningChain:
    """
    基于策略模式的推理链管理类
    
    功能：
    - 使用策略模式实现临床推理
    - 支持多种推理策略（简单命令、工具调用、递归分析、标准推理等）
    - 集成患者工作空间作为数据源
    - 支持思维链和复杂临床场景处理
    - 高内聚低耦合的模块化设计
    """

    def __init__(self, emr_client: Optional[EMRHTTPClient] = None):
        """初始化策略推理链"""
        self.emr_client = emr_client
        self.patient_workspace = PatientWorkspace(emr_client)
        self.logger = logging.getLogger(__name__)
        
        # 初始化策略工厂
        self._ensure_strategies_registered()
        
        self.logger.info("✅ 策略推理链初始化完成")

    def _ensure_strategies_registered(self):
        """确保所有策略已注册"""
        # 策略工厂会自动注册策略，但我们可以确保这一点
        registered_strategies = strategy_factory.get_all_strategies()
        self.logger.info(f"📋 已注册策略: {registered_strategies}")
        
        if not registered_strategies:
            self.logger.warning("⚠️ 没有找到已注册的策略，尝试重新注册")
            # 强制重新注册
            from .strategies.strategy_factory import register_all_strategies
            register_all_strategies()

    async def execute_clinical_dialogue(self, message: str, session_id: str = "default",
                                     context_messages: List[Dict] = None) -> Dict[str, Any]:
        """
        执行临床对话处理
        
        Args:
            message: 用户消息
            session_id: 会话ID
            context_messages: 上下文消息列表
            
        Returns:
            处理结果
        """
        self.logger.info(f"💬 执行临床对话: {message[:50]}...")
        
        try:
            # 步骤1: 选择合适的策略
            strategy = strategy_factory.select_strategy(
                message, 
                emr_client=self.emr_client, 
                patient_workspace=self.patient_workspace
            )
            
            if not strategy:
                return {
                    "success": False,
                    "error": "没有找到合适的处理策略",
                    "session_id": session_id,
                    "fallback_response": "抱歉，我无法理解您的请求。请尝试重新描述您的问题。"
                }
            
            self.logger.info(f"🎯 选择策略: {strategy.name} (优先级: {strategy.get_priority()})")
            
            # 步骤2: 执行策略
            result = await strategy.execute(
                message, 
                session_id, 
                context_messages=context_messages
            )
            
            # 步骤3: 处理执行结果
            if result.success:
                self.logger.info(f"✅ 策略执行成功: {strategy.name}")
                return {
                    "success": True,
                    "response": result.response,
                    "session_id": session_id,
                    "strategy_used": strategy.name,
                    "strategy_priority": strategy.get_priority(),
                    "data": result.data,
                    "mode": result.data.get("strategy", "unknown") if result.data else "unknown"
                }
            else:
                self.logger.error(f"❌ 策略执行失败: {strategy.name} - {result.error}")
                
                # 尝试使用标准推理策略作为后备
                if strategy.name != "standard":
                    self.logger.info("🔄 尝试使用标准推理策略作为后备")
                    fallback_strategy = strategy_factory.create_strategy(
                        "standard", 
                        emr_client=self.emr_client, 
                        patient_workspace=self.patient_workspace
                    )
                    
                    if fallback_strategy:
                        fallback_result = await fallback_strategy.execute(
                            message, 
                            session_id, 
                            context_messages=context_messages
                        )
                        
                        if fallback_result.success:
                            return {
                                "success": True,
                                "response": fallback_result.response,
                                "session_id": session_id,
                                "strategy_used": "standard_fallback",
                                "fallback_from": strategy.name,
                                "data": fallback_result.data,
                                "mode": "standard_reasoning"
                            }
                
                return {
                    "success": False,
                    "error": result.error,
                    "session_id": session_id,
                    "strategy_used": strategy.name,
                    "fallback_response": "抱歉，处理您的请求时遇到了问题。请稍后重试或重新描述您的问题。"
                }
                
        except Exception as e:
            self.logger.error(f"❌ 临床对话执行失败: {e}")
            return {
                "success": False,
                "error": f"临床对话执行失败: {e}",
                "session_id": session_id,
                "fallback_response": "系统遇到了一个错误，请稍后重试。"
            }

    async def analyze_query_strategy(self, query: str, session_id: str = "default") -> Dict[str, Any]:
        """
        分析查询会使用哪种策略（用于调试和监控）
        
        Args:
            query: 用户查询
            session_id: 会话ID
            
        Returns:
            策略分析结果
        """
        try:
            # 获取所有能处理该查询的策略
            suitable_strategies = []
            
            for strategy_name in strategy_factory.get_all_strategies():
                strategy = strategy_factory.create_strategy(
                    strategy_name,
                    emr_client=self.emr_client,
                    patient_workspace=self.patient_workspace
                )
                
                if strategy and strategy.can_handle(query):
                    suitable_strategies.append({
                        "name": strategy.name,
                        "priority": strategy.get_priority(),
                        "description": strategy.get_description(),
                        "supported_commands": strategy.get_supported_commands()
                    })
            
            # 按优先级排序
            suitable_strategies.sort(key=lambda x: x["priority"])
            
            # 选择最佳策略
            selected_strategy = suitable_strategies[0] if suitable_strategies else None
            
            return {
                "success": True,
                "query": query,
                "session_id": session_id,
                "suitable_strategies": suitable_strategies,
                "selected_strategy": selected_strategy,
                "total_strategies": len(suitable_strategies)
            }
            
        except Exception as e:
            self.logger.error(f"❌ 策略分析失败: {e}")
            return {
                "success": False,
                "error": f"策略分析失败: {e}",
                "query": query,
                "session_id": session_id
            }

    def get_strategy_info(self) -> Dict[str, Any]:
        """
        获取所有策略的详细信息
        
        Returns:
            策略信息字典
        """
        return strategy_factory.get_strategy_info()

    def validate_system(self) -> Dict[str, Any]:
        """
        验证整个推理链系统
        
        Returns:
            验证结果
        """
        validation_results = {
            "strategies": strategy_factory.validate_strategies(),
            "emr_client": self.emr_client is not None,
            "patient_workspace": self.patient_workspace is not None,
            "factory_registered": len(strategy_factory.get_all_strategies()) > 0
        }
        
        # 计算总体状态
        strategies_valid = all(validation_results["strategies"].values())
        components_valid = (
            validation_results["emr_client"] and 
            validation_results["patient_workspace"] and 
            validation_results["factory_registered"]
        )
        
        validation_results["overall_valid"] = strategies_valid and components_valid
        validation_results["summary"] = {
            "total_strategies": len(validation_results["strategies"]),
            "valid_strategies": sum(validation_results["strategies"].values()),
            "invalid_strategies": len(validation_results["strategies"]) - sum(validation_results["strategies"].values())
        }
        
        return validation_results

    async def test_strategies(self, test_queries: List[str] = None) -> Dict[str, Any]:
        """
        测试所有策略的功能
        
        Args:
            test_queries: 测试查询列表，如果为None则使用默认测试
            
        Returns:
            测试结果
        """
        if test_queries is None:
            test_queries = [
                "清除记忆",  # 简单命令
                "打开 P001",  # 工具调用
                "ps",  # 工作空间操作
                "向心内科申请会诊",  # 会诊申请
                "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",  # 递归分析
                "头痛应该怎么办"  # 标准推理
            ]
        
        test_results = {}
        
        for i, query in enumerate(test_queries):
            test_name = f"test_{i+1}"
            self.logger.info(f"🧪 测试查询 {i+1}: {query[:30]}...")
            
            try:
                # 分析策略
                strategy_analysis = await self.analyze_query_strategy(query, f"test_{i}")
                
                # 执行对话
                dialogue_result = await self.execute_clinical_dialogue(query, f"test_{i}")
                
                test_results[test_name] = {
                    "query": query,
                    "strategy_analysis": strategy_analysis,
                    "dialogue_result": dialogue_result,
                    "success": dialogue_result.get("success", False)
                }
                
                if dialogue_result.get("success"):
                    self.logger.info(f"✅ 测试 {i+1} 成功")
                else:
                    self.logger.error(f"❌ 测试 {i+1} 失败: {dialogue_result.get('error')}")
                
            except Exception as e:
                self.logger.error(f"❌ 测试 {i+1} 异常: {e}")
                test_results[test_name] = {
                    "query": query,
                    "error": str(e),
                    "success": False
                }
        
        # 生成测试报告
        total_tests = len(test_queries)
        successful_tests = sum(1 for result in test_results.values() if result.get("success", False))
        
        return {
            "total_tests": total_tests,
            "successful_tests": successful_tests,
            "failed_tests": total_tests - successful_tests,
            "success_rate": successful_tests / total_tests * 100 if total_tests > 0 else 0,
            "detailed_results": test_results
        }

    def get_system_status(self) -> Dict[str, Any]:
        """
        获取系统状态信息
        
        Returns:
            系统状态
        """
        return {
            "reasoning_chain_type": "StrategicReasoningChain",
            "strategies_count": len(strategy_factory.get_all_strategies()),
            "strategies": list(strategy_factory.get_all_strategies()),
            "emr_client_available": self.emr_client is not None,
            "patient_workspace_available": self.patient_workspace is not None,
            "validation": self.validate_system()
        }


# 为了向后兼容，保留原有的 ReasoningChain 类名
ReasoningChain = StrategicReasoningChain


async def test_strategic_reasoning_chain():
    """测试策略推理链功能"""
    print("🧪 开始测试 StrategicReasoningChain...")

    # 创建模拟客户端
    try:
        emr_client_instance = EMRHTTPClient(base_url="http://localhost:8001")
        print("✅ EMR客户端初始化成功")
    except Exception as e:
        print(f"⚠️ EMR客户端初始化失败: {e}")
        emr_client_instance = None

    # 创建策略推理链实例
    reasoning_chain = StrategicReasoningChain(emr_client_instance)
    
    # 验证系统
    print("\n🔍 验证系统...")
    validation = reasoning_chain.validate_system()
    print(f"系统验证结果: {'✅ 通过' if validation['overall_valid'] else '❌ 失败'}")
    print(f"策略验证: {validation['summary']['valid_strategies']}/{validation['summary']['total_strategies']} 有效")
    
    # 显示策略信息
    print("\n📋 已注册策略:")
    strategy_info = reasoning_chain.get_strategy_info()
    for name, info in strategy_info.items():
        if 'error' not in info:
            print(f"  • {name}: {info['description']} (优先级: {info['priority']})")
    
    # 测试策略分析
    print("\n🎯 测试策略分析...")
    test_queries = [
        "清除记忆",
        "打开 P001", 
        "ps",
        "向心内科申请会诊",
        "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg",
        "头痛应该怎么办"
    ]
    
    for query in test_queries:
        analysis = await reasoning_chain.analyze_query_strategy(query)
        selected = analysis.get("selected_strategy", {})
        print(f"  查询: {query[:30]}... -> {selected.get('name', '未知')} (优先级: {selected.get('priority', 'N/A')})")
    
    # 运行完整测试
    print("\n🧪 运行完整功能测试...")
    test_results = await reasoning_chain.test_strategies(test_queries)
    
    print(f"\n📊 测试报告:")
    print(f"  总测试数: {test_results['total_tests']}")
    print(f"  成功数: {test_results['successful_tests']}")
    print(f"  失败数: {test_results['failed_tests']}")
    print(f"  成功率: {test_results['success_rate']:.1f}%")
    
    # 显示详细结果
    for test_name, result in test_results['detailed_results'].items():
        status = "✅" if result['success'] else "❌"
        query = result['query'][:40] + "..." if len(result['query']) > 40 else result['query']
        print(f"  {status} {query}")
    
    print(f"\n🎉 StrategicReasoningChain 测试完成!")


def main():
    """主函数 - 运行测试"""
    print("🚀 启动 StrategicReasoningChain 测试...")

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 运行异步测试
    asyncio.run(test_strategic_reasoning_chain())


if __name__ == "__main__":
    main()
