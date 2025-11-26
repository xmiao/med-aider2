"""
简化的推理链模块
完全基于LLM驱动的统一处理，移除复杂的策略模式
"""

import logging
from typing import Dict, Any, List, Optional
from src.agents.emr_client import EMRHTTPClient
from src.agents.patient_workspace import PatientWorkspace
from src.agents.strategies.unified_llm_strategy import get_unified_llm_strategy, LLMAnalysisResult

logger = logging.getLogger(__name__)


class SimplifiedReasoningChain:
    """
    简化的推理链
    
    完全基于LLM进行：
    1. 查询分析和策略选择
    2. 执行计划生成
    3. 结果处理和响应生成
    
    移除复杂的策略模式，使用统一的LLM驱动处理
    """

    def __init__(self, emr_client: Optional[EMRHTTPClient] = None):
        """初始化简化推理链"""
        self.emr_client = emr_client
        self.patient_workspace = PatientWorkspace(emr_client)
        self.unified_strategy = get_unified_llm_strategy(emr_client, self.patient_workspace)
        self.logger = logging.getLogger(__name__)
        
        self.logger.info("✅ 简化推理链初始化完成")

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
        self.logger.info(f"💬 简化推理链处理: {message[:50]}...")
        
        try:
            # 步骤1: 使用LLM分析查询
            analysis_result = await self.unified_strategy.analyze_and_plan(
                message, 
                context={"session_id": session_id, "context_messages": context_messages}
            )
            
            self.logger.info(f"🎯 LLM分析结果: {analysis_result.strategy_type} (置信度: {analysis_result.confidence:.2f})")
            
            # 步骤2: 基于分析结果执行操作
            execution_result = await self.unified_strategy.execute_with_llm(
                analysis_result,
                message,
                session_id,
                context_messages
            )
            
            # 步骤3: 处理执行结果
            if execution_result.get("success"):
                self.logger.info(f"✅ 执行成功: {analysis_result.strategy_type}")
                return {
                    "success": True,
                    "response": execution_result.get("response"),
                    "session_id": session_id,
                    "strategy_used": analysis_result.strategy_type,
                    "confidence": analysis_result.confidence,
                    "complexity_score": analysis_result.complexity_score,
                    "requires_recursion": analysis_result.requires_recursion,
                    "data": execution_result.get("data", {}),
                    "mode": execution_result.get("data", {}).get("mode", "unknown"),
                    "analysis": {
                        "intent": analysis_result.intent,
                        "key_features": analysis_result.key_features,
                        "execution_plan": analysis_result.execution_plan,
                        "reasoning": analysis_result.reasoning
                    }
                }
            else:
                self.logger.error(f"❌ 执行失败: {execution_result.get('error')}")
                
                # 尝试使用标准推理作为后备
                if analysis_result.strategy_type != "standard":
                    self.logger.info("🔄 尝试使用标准推理作为后备")
                    fallback_analysis = LLMAnalysisResult(
                        strategy_type="standard",
                        confidence=0.5,
                        reasoning="后备标准推理",
                        complexity_score=5,
                        requires_recursion=False,
                        intent="后备处理",
                        key_features=["后备"],
                        execution_plan=["标准推理"]
                    )
                    
                    fallback_result = await self.unified_strategy.execute_with_llm(
                        fallback_analysis,
                        message,
                        session_id,
                        context_messages
                    )
                    
                    if fallback_result.get("success"):
                        return {
                            "success": True,
                            "response": fallback_result.get("response"),
                            "session_id": session_id,
                            "strategy_used": "standard_fallback",
                            "fallback_from": analysis_result.strategy_type,
                            "data": fallback_result.get("data", {}),
                            "mode": "standard_reasoning"
                        }
                
                return {
                    "success": False,
                    "error": execution_result.get("error"),
                    "session_id": session_id,
                    "strategy_used": analysis_result.strategy_type,
                    "fallback_response": "抱歉，处理您的请求时遇到了问题。请稍后重试或重新描述您的问题。"
                }
                
        except Exception as e:
            self.logger.error(f"❌ 简化推理链执行失败: {e}")
            return {
                "success": False,
                "error": f"简化推理链执行失败: {e}",
                "session_id": session_id,
                "fallback_response": "系统遇到了一个错误，请稍后重试。"
            }

    async def analyze_query(self, query: str, session_id: str = "default") -> Dict[str, Any]:
        """
        分析查询（用于调试和监控）
        
        Args:
            query: 用户查询
            session_id: 会话ID
            
        Returns:
            分析结果
        """
        try:
            analysis_result = await self.unified_strategy.analyze_and_plan(
                query, 
                context={"session_id": session_id}
            )
            
            return {
                "success": True,
                "query": query,
                "session_id": session_id,
                "analysis": {
                    "strategy_type": analysis_result.strategy_type,
                    "confidence": analysis_result.confidence,
                    "complexity_score": analysis_result.complexity_score,
                    "requires_recursion": analysis_result.requires_recursion,
                    "intent": analysis_result.intent,
                    "key_features": analysis_result.key_features,
                    "execution_plan": analysis_result.execution_plan,
                    "reasoning": analysis_result.reasoning
                }
            }
            
        except Exception as e:
            self.logger.error(f"❌ 查询分析失败: {e}")
            return {
                "success": False,
                "error": f"查询分析失败: {e}",
                "query": query,
                "session_id": session_id
            }

    def get_system_status(self) -> Dict[str, Any]:
        """
        获取系统状态信息
        
        Returns:
            系统状态
        """
        return {
            "reasoning_chain_type": "SimplifiedReasoningChain",
            "emr_client_available": self.emr_client is not None,
            "patient_workspace_available": self.patient_workspace is not None,
            "unified_strategy_available": self.unified_strategy is not None,
            "workspace_status": self.patient_workspace.get_workspace_status() if self.patient_workspace else None
        }

    def validate_system(self) -> Dict[str, Any]:
        """
        验证系统
        
        Returns:
            验证结果
        """
        validation_results = {
            "emr_client": self.emr_client is not None,
            "patient_workspace": self.patient_workspace is not None,
            "unified_strategy": self.unified_strategy is not None
        }
        
        validation_results["overall_valid"] = all(validation_results.values())
        
        return validation_results

    async def test_system(self, test_queries: List[str] = None) -> Dict[str, Any]:
        """
        测试系统功能
        
        Args:
            test_queries: 测试查询列表
            
        Returns:
            测试结果
        """
        if test_queries is None:
            test_queries = [
                "清除记忆",  # 简单命令
                "打开 P001",  # 工具调用
                "向心内科申请会诊",  # 会诊申请
                "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",  # 递归分析
                "头痛应该怎么办"  # 标准推理
            ]
        
        test_results = {}
        
        for i, query in enumerate(test_queries):
            test_name = f"test_{i+1}"
            self.logger.info(f"🧪 测试查询 {i+1}: {query[:30]}...")
            
            try:
                # 分析查询
                analysis = await self.analyze_query(query, f"test_{i}")
                
                # 执行对话
                dialogue_result = await self.execute_clinical_dialogue(query, f"test_{i}")
                
                test_results[test_name] = {
                    "query": query,
                    "analysis": analysis,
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


# 为了向后兼容，保留原有的类名
StrategicReasoningChain = SimplifiedReasoningChain
ReasoningChain = SimplifiedReasoningChain


async def test_simplified_reasoning_chain():
    """测试简化推理链功能"""
    print("🧪 开始测试 SimplifiedReasoningChain...")

    # 创建模拟客户端
    try:
        emr_client_instance = EMRHTTPClient(base_url="http://localhost:8001")
        print("✅ EMR客户端初始化成功")
    except Exception as e:
        print(f"⚠️ EMR客户端初始化失败: {e}")
        emr_client_instance = None

    # 创建简化推理链实例
    reasoning_chain = SimplifiedReasoningChain(emr_client_instance)
    
    # 验证系统
    print("\n🔍 验证系统...")
    validation = reasoning_chain.validate_system()
    print(f"系统验证结果: {'✅ 通过' if validation['overall_valid'] else '❌ 失败'}")
    
    # 显示系统状态
    print("\n📋 系统状态:")
    status = reasoning_chain.get_system_status()
    for key, value in status.items():
        if key != "workspace_status":
            print(f"  {key}: {value}")
    
    # 测试查询分析
    print("\n🎯 测试查询分析...")
    test_queries = [
        "清除记忆",
        "打开 P001", 
        "向心内科申请会诊",
        "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg",
        "头痛应该怎么办"
    ]
    
    for query in test_queries:
        analysis = await reasoning_chain.analyze_query(query)
        if analysis.get("success"):
            analysis_data = analysis["analysis"]
            print(f"  查询: {query[:30]}... -> {analysis_data['strategy_type']} (置信度: {analysis_data['confidence']:.2f})")
        else:
            print(f"  查询: {query[:30]}... -> 分析失败")
    
    # 运行完整测试
    print("\n🧪 运行完整功能测试...")
    test_results = await reasoning_chain.test_system(test_queries)
    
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
    
    print(f"\n🎉 SimplifiedReasoningChain 测试完成!")


def main():
    """主函数 - 运行测试"""
    print("🚀 启动 SimplifiedReasoningChain 测试...")

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 运行异步测试
    import asyncio
    asyncio.run(test_simplified_reasoning_chain())


if __name__ == "__main__":
    main()
