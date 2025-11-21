#!/usr/bin/env python3
"""
测试大语言模型指令识别功能
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.agent import ClinicalReasoningAgent

def test_instruction_recognition():
    """测试指令识别功能"""
    print("🚀 测试大语言模型指令识别功能...")
    
    agent = ClinicalReasoningAgent()
    
    # 测试用例
    test_cases = [
        ("打开患者张三", "open_patient"),
        ("患者列表", "list_patients"), 
        ("清空记忆", "clear_memory"),
        ("帮助", "help"),
        ("状态", "status"),
        ("查看患者李四", "open_patient"),
        ("重置会话", "clear_memory"),
        ("患者发热咳嗽两天了", None),  # 应该识别为临床问题
        ("这个患者需要什么治疗", None),  # 应该识别为临床问题
    ]
    
    print("\n📋 测试结果:")
    print("-" * 50)
    
    for message, expected_action in test_cases:
        print(f"\n测试输入: '{message}'")
        
        # 使用内部方法直接测试指令识别
        instruction_result = agent._detect_instruction_with_llm(message, "test_session")
        
        if instruction_result and instruction_result.get("is_instruction"):
            actual_action = instruction_result.get("action_type")
            confidence = instruction_result.get("confidence", 0.0)
            reasoning = instruction_result.get("reasoning", "")
            
            print(f"✅ 识别为指令: {actual_action}")
            print(f"   置信度: {confidence:.2f}")
            print(f"   判断理由: {reasoning}")
            
            if expected_action and actual_action == expected_action:
                print(f"   🎯 符合预期")
            else:
                print(f"   ⚠️  预期: {expected_action}, 实际: {actual_action}")
        else:
            if expected_action is None:
                print(f"✅ 正确识别为非指令")
            else:
                print(f"❌ 未识别为指令 (预期: {expected_action})")
    
    print("\n" + "=" * 50)
    print("🎉 指令识别功能测试完成!")

if __name__ == "__main__":
    test_instruction_recognition()
