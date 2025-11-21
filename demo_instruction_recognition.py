
#!/usr/bin/env python3
"""
演示新的指令识别功能
"""

import requests
import json

def test_instruction_demo():
    """演示指令识别功能"""
    base_url = "http://localhost:8001"
    
    print("🚀 演示大语言模型指令识别功能")
    print("=" * 50)
    
    # 测试用例
    test_cases = [
        {
            "message": "患者列表",
            "description": "系统指令 - 获取患者列表"
        },
        {
            "message": "打开患者张三", 
            "description": "系统指令 - 打开患者"
        },
        {
            "message": "清空记忆",
            "description": "系统指令 - 清空会话记忆"
        },
        {
            "message": "帮助",
            "description": "系统指令 - 获取帮助信息"
        },
        {
            "message": "状态",
            "description": "系统指令 - 查看系统状态"
        },
        {
            "message": "患者发热咳嗽两天了，需要什么治疗？",
            "description": "临床问题 - 应该进入临床推理"
        },
        {
            "message": "查看患者李四的信息",
            "description": "系统指令 - 查看患者信息"
        }
    ]
    
    session_id = "demo_session"
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📝 测试 {i}: {test_case['description']}")
        print(f"输入: '{test_case['message']}'")
        
        try:
            # 调用API
            response = requests.post(
                f"{base_url}/chat",
                json={
                    "message": test_case["message"],
                    "session_id": session_id
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if result.get("simple_action"):
                    print(f"✅ 识别为系统指令")
                    print(f"   指令类型: {result.get('reasoning_framework', '简单指令')}")
                    print(f"   响应: {result.get('response', '')[:100]}...")
                else:
                    print(f"🔬 进入临床推理流程")
                    print(f"   推理框架: {result.get('reasoning_framework', 'SOAP-EB')}")
                    print(f"   响应长度: {len(result.get('response', ''))} 字符")
                    
            else:
                print(f"❌ API调用失败: {response.status_code}")
                
        except requests.exceptions.Timeout:
            print(f"⏰ 请求超时")
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
    
    print("\n" + "=" * 50)
    print("🎉 演示完成!")
    print(f"系统运行在: {base_url}")
    print("您可以通过API或Web界面测试新的指令识别功能")

if __name__ == "__main__":
    test_instruction_demo()
