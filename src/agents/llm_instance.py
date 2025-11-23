import asyncio
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI

# 加载环境变量
load_dotenv()

# 初始化 DeepSeek 客户端（使用 OpenAI 兼容格式）
try:
    deepseek_client = AsyncOpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com"
    )
except Exception as e:
    print(f"初始化 DeepSeek 客户端失败，请检查 API Key: {e}")
    exit()


async def call_llm(user_prompt: str, system_prompt: str = None, model: str = "deepseek-chat") -> str:
    """
    调用 LLM 的主函数
    
    Args:
        user_prompt: 用户输入的提示
        system_prompt: 系统提示（可选）
        model: 使用的模型名称，默认为 deepseek-chat
    
    Returns:
        LLM 的响应文本
    """
    try:
        # 构建消息列表
        messages = []
        
        # 添加系统提示（如果有）
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # 添加用户提示
        messages.append({"role": "user", "content": user_prompt})
        
        # 调用 DeepSeek API
        response = await deepseek_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7,
            max_tokens=2048
        )
        
        # 返回响应内容
        return response.choices[0].message.content
        
    except Exception as e:
        return f"调用 LLM 时出错: {str(e)}"


def call_llm_sync(user_prompt: str, system_prompt: str = None, model: str = "deepseek-chat") -> str:
    """
    同步版本的 LLM 调用函数
    
    Args:
        user_prompt: 用户输入的提示
        system_prompt: 系统提示（可选）
        model: 使用的模型名称，默认为 deepseek-chat
    
    Returns:
        LLM 的响应文本
    """
    return asyncio.run(call_llm(user_prompt, system_prompt, model))


async def main():
    """
    主函数 - 用于测试和演示
    """
    # 示例系统提示
    system_prompt = "你是一个专业的医疗助手，请用中文回答用户的问题。"
    
    # 示例用户提示
    user_prompt = "请解释一下高血压的常见症状和治疗方法。"
    
    print("正在调用 LLM...")
    print(f"系统提示: {system_prompt}")
    print(f"用户提示: {user_prompt}")
    print("-" * 50)
    
    # 调用 LLM
    response = await call_llm(user_prompt, system_prompt)
    
    print("LLM 响应:")
    print(response)


if __name__ == "__main__":
    # 运行主函数
    asyncio.run(main())
