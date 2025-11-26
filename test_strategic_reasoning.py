#!/usr/bin/env python3
"""
策略模式推理链测试脚本
测试所有策略的功能和集成
"""

import asyncio
import json
import logging
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.agents.strategic_reasoning_chain import StrategicReasoningChain
from src.agents.emr_client import EMRHTTPClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


class StrategicReasoningTester:
    """策略推理链测试器"""
    
    def __init__(self):
        """初始化测试器"""
        self.emr_client = None
        self.reasoning_chain = None
        self.test_results = []
    
    async def setup(self):
        """设置测试环境"""
        print("🔧 设置测试环境...")
        
        try:
            # 初始化EMR客户端
            self.emr_client = EMRHTTPClient(base_url="http://localhost:8001")
            print("✅ EMR客户端初始化成功")
        except Exception as e:
            print(f"⚠️ EMR客户端初始化失败: {e}")
            self.emr_client = None
        
        try:
            # 初始化策略推理链
            self.reasoning_chain = StrategicReasoningChain(self.emr_client)
            print("✅ 策略推理链初始化成功")
        except Exception as e:
            print(f"❌ 策略推理链初始化失败: {e}")
            raise
    
    async def test_system_validation(self):
        """测试系统验证"""
        print("\n🔍 测试系统验证...")
        
        try:
            validation = self.reasoning_chain.validate_system()
            
            print(f"系统整体状态: {'✅ 有效' if validation['overall_valid'] else '❌ 无效'}")
            print(f"策略验证: {validation['summary']['valid_strategies']}/{validation['summary']['total_strategies']} 有效")
            print(f"EMR客户端: {'✅ 可用' if validation['emr_client'] else '❌ 不可用'}")
            print(f"患者工作空间: {'✅ 可用' if validation['patient_workspace'] else '❌ 不可用'}")
            print(f"策略工厂: {'✅ 已注册' if validation['factory_registered'] else '❌ 未注册'}")
            
            # 显示策略详情
            for strategy_name, is_valid in validation['strategies'].items():
                status = "✅" if is_valid else "❌"
                print(f"  {status} {strategy_name}")
            
            self.test_results.append({
                "test_name": "system_validation",
                "success": validation['overall_valid'],
                "details": validation
            })
            
            return validation['overall_valid']
            
        except Exception as e:
            print(f"❌ 系统验证测试失败: {e}")
            self.test_results.append({
                "test_name": "system_validation",
                "success": False,
                "error": str(e)
            })
            return False
    
    async def test_strategy_selection(self):
        """测试策略选择"""
        print("\n🎯 测试策略选择...")
        
        test_cases = [
            {
                "query": "清除记忆",
                "expected_strategy": "simple_command",
                "description": "简单命令测试"
            },
            {
                "query": "打开 P001",
                "expected_strategy": "tool_call",
                "description": "工具调用测试"
            },
            {
                "query": "ps",
                "expected_strategy": "workspace_operation",
                "description": "工作空间操作测试"
            },
            {
                "query": "向心内科申请会诊",
                "expected_strategy": "consultation",
                "description": "会诊申请测试"
            },
            {
                "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
                "expected_strategy": "recursive",
                "description": "递归分析测试"
            },
            {
                "query": "头痛应该怎么办",
                "expected_strategy": "standard",
                "description": "标准推理测试"
            }
        ]
        
        success_count = 0
        
        for i, test_case in enumerate(test_cases):
            print(f"\n  测试 {i+1}: {test_case['description']}")
            print(f"    查询: {test_case['query'][:50]}...")
            
            try:
                analysis = await self.reasoning_chain.analyze_query_strategy(test_case['query'])
                
                if analysis['success']:
                    selected = analysis.get('selected_strategy', {})
                    selected_name = selected.get('name', 'unknown')
                    expected_name = test_case['expected_strategy']
                    
                    is_correct = selected_name == expected_name
                    status = "✅" if is_correct else "❌"
                    
                    print(f"    {status} 期望: {expected_name}, 实际: {selected_name}")
                    
                    if not is_correct:
                        print(f"    📋 可用策略: {[s['name'] for s in analysis['suitable_strategies']]}")
                    
                    if is_correct:
                        success_count += 1
                    
                    self.test_results.append({
                        "test_name": f"strategy_selection_{i+1}",
                        "success": is_correct,
                        "query": test_case['query'],
                        "expected": expected_name,
                        "actual": selected_name,
                        "analysis": analysis
                    })
                else:
                    print(f"    ❌ 策略分析失败: {analysis.get('error')}")
                    self.test_results.append({
                        "test_name": f"strategy_selection_{i+1}",
                        "success": False,
                        "query": test_case['query'],
                        "error": analysis.get('error')
                    })
                    
            except Exception as e:
                print(f"    ❌ 测试异常: {e}")
                self.test_results.append({
                    "test_name": f"strategy_selection_{i+1}",
                    "success": False,
                    "query": test_case['query'],
                    "error": str(e)
                })
        
        success_rate = success_count / len(test_cases) * 100
        print(f"\n  策略选择测试结果: {success_count}/{len(test_cases)} ({success_rate:.1f}%)")
        
        return success_rate >= 80  # 80%以上成功率视为通过
    
    async def test_dialogue_execution(self):
        """测试对话执行"""
        print("\n💬 测试对话执行...")
        
        test_queries = [
            "清除记忆",
            "打开 P001",
            "ps",
            "向心内科申请会诊",
            "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg",
            "头痛应该怎么办"
        ]
        
        success_count = 0
        
        for i, query in enumerate(test_queries):
            print(f"\n  测试 {i+1}: {query[:30]}...")
            
            try:
                result = await self.reasoning_chain.execute_clinical_dialogue(query, f"test_session_{i}")
                
                if result['success']:
                    print(f"    ✅ 执行成功")
                    print(f"    🎯 策略: {result.get('strategy_used', 'unknown')}")
                    print(f"    📝 响应: {result.get('response', '')[:100]}...")
                    success_count += 1
                else:
                    print(f"    ❌ 执行失败: {result.get('error')}")
                    print(f"    🔄 后备响应: {result.get('fallback_response', '')[:100]}...")
                
                self.test_results.append({
                    "test_name": f"dialogue_execution_{i+1}",
                    "success": result['success'],
                    "query": query,
                    "strategy_used": result.get('strategy_used'),
                    "result": result
                })
                
            except Exception as e:
                print(f"    ❌ 执行异常: {e}")
                self.test_results.append({
                    "test_name": f"dialogue_execution_{i+1}",
                    "success": False,
                    "query": query,
                    "error": str(e)
                })
        
        success_rate = success_count / len(test_queries) * 100
        print(f"\n  对话执行测试结果: {success_count}/{len(test_queries)} ({success_rate:.1f}%)")
        
        return success_rate >= 70  # 70%以上成功率视为通过
    
    async def test_comprehensive_functionality(self):
        """测试综合功能"""
        print("\n🧪 测试综合功能...")
        
        try:
            # 使用内置的测试方法
            test_results = await self.reasoning_chain.test_strategies()
            
            print(f"\n  📊 综合测试报告:")
            print(f"    总测试数: {test_results['total_tests']}")
            print(f"    成功数: {test_results['successful_tests']}")
            print(f"    失败数: {test_results['failed_tests']}")
            print(f"    成功率: {test_results['success_rate']:.1f}%")
            
            # 显示详细结果
            for test_name, result in test_results['detailed_results'].items():
                status = "✅" if result['success'] else "❌"
                query = result['query'][:40] + "..." if len(result['query']) > 40 else result['query']
                print(f"    {status} {query}")
            
            self.test_results.append({
                "test_name": "comprehensive_functionality",
                "success": test_results['success_rate'] >= 70,
                "details": test_results
            })
            
            return test_results['success_rate'] >= 70
            
        except Exception as e:
            print(f"❌ 综合功能测试失败: {e}")
            self.test_results.append({
                "test_name": "comprehensive_functionality",
                "success": False,
                "error": str(e)
            })
            return False
    
    async def run_all_tests(self):
        """运行所有测试"""
        print("🚀 开始策略模式推理链全面测试\n")
        
        try:
            await self.setup()
            
            # 运行各项测试
            test_results = {
                "system_validation": await self.test_system_validation(),
                "strategy_selection": await self.test_strategy_selection(),
                "dialogue_execution": await self.test_dialogue_execution(),
                "comprehensive_functionality": await self.test_comprehensive_functionality()
            }
            
            # 生成最终报告
            self.generate_final_report(test_results)
            
            return test_results
            
        except Exception as e:
            print(f"❌ 测试运行失败: {e}")
            return {"error": str(e)}
    
    def generate_final_report(self, test_results):
        """生成最终测试报告"""
        print("\n" + "="*60)
        print("📋 最终测试报告")
        print("="*60)
        
        total_tests = len(test_results)
        passed_tests = sum(1 for result in test_results.values() if result is True)
        
        print(f"\n📊 测试概览:")
        print(f"  总测试项: {total_tests}")
        print(f"  通过项: {passed_tests}")
        print(f"  失败项: {total_tests - passed_tests}")
        print(f"  通过率: {passed_tests/total_tests*100:.1f}%")
        
        print(f"\n📋 详细结果:")
        for test_name, result in test_results.items():
            if isinstance(result, bool):
                status = "✅ 通过" if result else "❌ 失败"
                print(f"  {test_name}: {status}")
            else:
                print(f"  {test_name}: ❌ 异常 - {result}")
        
        # 系统状态
        print(f"\n🔧 系统状态:")
        if self.reasoning_chain:
            system_status = self.reasoning_chain.get_system_status()
            print(f"  推理链类型: {system_status['reasoning_chain_type']}")
            print(f"  注册策略数: {system_status['strategies_count']}")
            print(f"  策略列表: {', '.join(system_status['strategies'])}")
            print(f"  EMR客户端: {'✅ 可用' if system_status['emr_client_available'] else '❌ 不可用'}")
            print(f"  患者工作空间: {'✅ 可用' if system_status['patient_workspace_available'] else '❌ 不可用'}")
        
        # 结论
        overall_success = passed_tests >= total_tests * 0.75  # 75%以上通过率
        print(f"\n🎯 测试结论: {'✅ 系统运行良好' if overall_success else '⚠️ 系统需要改进'}")
        
        if overall_success:
            print("🎉 策略模式推理链重构成功！")
        else:
            print("🔧 建议检查失败的测试项并进行相应改进。")
        
        print("="*60)


async def main():
    """主函数"""
    tester = StrategicReasoningTester()
    await tester.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
