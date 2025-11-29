"""
推理链测试用例
包含各种临床对话测试用例，用于验证推理链功能
"""

import asyncio
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.reasoning_chain import ReasoningChain
from src.agents.emr_client import EMRHTTPClient


async def test_reasoning_chain():
    """测试推理链功能"""
    print("🧪 开始测试推理链...")
    
    # 创建推理链实例
    emr_client = EMRHTTPClient()
    reasoning_chain = ReasoningChain(emr_client=emr_client)
    
    # 测试用例列表
    test_cases = [
        {
            "name": "简单命令 - 打开患者",
            "query": "打开患者 P001",
            "description": "测试基本的患者记录获取功能"
        },
        {
            "name": "简单命令 - 查看检验结果",
            "query": "打开患者 P005， 查看最近的血常规",
            "description": "测试检验结果查询功能"
        },
        {
            "name": "推理命令 - 可能的诊断",
            "query": "患者 P001 可能的诊断是什么？",
            "description": "测试诊断推理功能"
        },
        {
            "name": "复杂命令 - 影像学检查建议",
            "query": "患者男性，65岁，吸烟史40年，近期出现持续性咳嗽伴血丝痰2周，体重下降5kg，请建议合适的影像学检查",
            "description": "测试复杂临床推理和检查建议"
        },
        {
            "name": "复杂命令 - 心电图分析",
            "query": "分析心电图：窦性心动过速，ST段压低，T波倒置，患者有胸痛症状",
            "description": "测试心电图分析和临床推理"
        },
        {
            "name": "递归命令 - 会诊申请",
            "query": "打开患者 P005，向心内科申请会诊",
            "description": "测试递归任务分解和会诊申请流程"
        },
        {
            "name": "多步骤命令 - 完整患者评估",
            "query": "患者 P002 的完整评估，包括病史、检验结果和治疗建议",
            "description": "测试多步骤综合评估功能"
        },
        {
            "name": "症状分析 - 呼吸困难",
            "query": "患者女性，58岁，主诉活动后呼吸困难2个月，既往有高血压病史，请分析可能原因",
            "description": "测试症状分析和鉴别诊断"
        },
        {
            "name": "药物咨询 - 用药建议",
            "query": "患者 P003 目前使用阿司匹林和氯吡格雷，是否需要调整用药？",
            "description": "测试药物咨询和用药建议"
        },
        {
            "name": "紧急情况 - 胸痛处理",
            "query": "患者突发剧烈胸痛，放射至左肩，伴大汗，血压90/60mmHg，如何处理？",
            "description": "测试紧急情况处理建议"
        }
    ]
    
    # 执行测试用例
    results = []
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"📋 测试用例 {i}/{len(test_cases)}: {test_case['name']}")
        print(f"📝 描述: {test_case['description']}")
        print(f"💬 查询: {test_case['query']}")
        print(f"{'='*60}")
        
        try:
            # 执行推理链
            start_time = asyncio.get_event_loop().time()
            result = await reasoning_chain.execute_user_query(test_case['query'])
            end_time = asyncio.get_event_loop().time()
            execution_time = end_time - start_time
            
            # 记录结果
            test_result = {
                "test_case": test_case['name'],
                "query": test_case['query'],
                "success": result.get("success", False),
                "response": result.get("response", ""),
                "execution_time": execution_time,
                "steps_count": result.get("steps_count", 0),
                "mode": result.get("mode", "unknown"),
                "error": result.get("error", None)
            }
            
            results.append(test_result)
            
            # 输出结果摘要
            if test_result["success"]:
                print(f"✅ 测试通过")
                print(f"⏱️  执行时间: {execution_time:.2f}秒")
                print(f"🔢 步骤数量: {test_result['steps_count']}")
                print(f"🎯 处理模式: {test_result['mode']}")
                print(f"📄 响应摘要: {test_result['response'][:200]}...")
            else:
                print(f"❌ 测试失败")
                print(f"💥 错误信息: {test_result['error']}")
                
        except Exception as e:
            print(f"❌ 测试执行异常: {e}")
            results.append({
                "test_case": test_case['name'],
                "query": test_case['query'],
                "success": False,
                "error": str(e),
                "execution_time": 0,
                "steps_count": 0,
                "mode": "error"
            })
    
    # 输出测试总结
    print(f"\n{'='*60}")
    print("📊 测试总结")
    print(f"{'='*60}")
    
    passed_tests = [r for r in results if r["success"]]
    failed_tests = [r for r in results if not r["success"]]
    
    print(f"✅ 通过测试: {len(passed_tests)}/{len(test_cases)}")
    print(f"❌ 失败测试: {len(failed_tests)}/{len(test_cases)}")
    
    if passed_tests:
        avg_time = sum(r["execution_time"] for r in passed_tests) / len(passed_tests)
        print(f"⏱️  平均执行时间: {avg_time:.2f}秒")
        
        # 按模式统计
        modes = {}
        for result in passed_tests:
            mode = result["mode"]
            modes[mode] = modes.get(mode, 0) + 1
        
        print(f"🎯 处理模式分布:")
        for mode, count in modes.items():
            print(f"   - {mode}: {count}个测试用例")
    
    if failed_tests:
        print(f"\n📋 失败测试详情:")
        for failed in failed_tests:
            print(f"   - {failed['test_case']}: {failed.get('error', '未知错误')}")
    
    return results


async def run_specific_test(test_query: str):
    """运行特定测试查询"""
    print(f"🧪 运行特定测试: {test_query}")
    
    emr_client = EMRHTTPClient()
    reasoning_chain = ReasoningChain(emr_client=emr_client)
    
    try:
        result = await reasoning_chain.execute_user_query(test_query)
        
        print(f"\n📊 测试结果:")
        print(f"✅ 成功: {result.get('success', False)}")
        print(f"🔢 步骤数量: {result.get('steps_count', 0)}")
        print(f"🎯 处理模式: {result.get('mode', 'unknown')}")
        print(f"\n📄 完整响应:")
        print(result.get('response', '无响应'))
        
        if not result.get('success'):
            print(f"💥 错误: {result.get('error', '未知错误')}")
            
    except Exception as e:
        print(f"❌ 测试执行异常: {e}")


if __name__ == "__main__":
    """主函数 - 用于测试"""
    import argparse
    
    parser = argparse.ArgumentParser(description="推理链测试工具")
    parser.add_argument("--test-all", action="store_true", help="运行所有测试用例")
    parser.add_argument("--test-query", type=str, help="运行特定查询测试")
    
    args = parser.parse_args()
    
    if args.test_all:
        # 运行所有测试
        asyncio.run(test_reasoning_chain())
    elif args.test_query:
        # 运行特定查询测试
        asyncio.run(run_specific_test(args.test_query))
    else:
        # 默认运行所有测试
        print("🔧 推理链测试工具")
        print("使用方法:")
        print("  python test_reasoning_chain.py --test-all     # 运行所有测试")
        print("  python test_reasoning_chain.py --test-query \"打开患者 P001\"  # 运行特定查询")
        print("\n运行示例:")
        asyncio.run(run_specific_test("打开患者 P001"))
