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


async def call_llm(user_prompt: str, system_prompt: str = None, model: str = "deepseek-chat",
                   messages: list = None, tools: list = None, tool_choice: str = None,
                   response_format_type: str = None,
                   temperature: float = 0.7, max_tokens: int = 2048) -> str:
    """
    调用 LLM 的主函数
    
    Args:
        user_prompt: 用户输入的提示
        system_prompt: 系统提示（可选）
        model: 使用的模型名称，默认为 deepseek-chat
        messages: 消息列表（如果提供，将忽略 user_prompt 和 system_prompt）
        tools: 工具列表
        tool_choice: 工具选择策略
        temperature: 温度参数
        max_tokens: 最大令牌数
    
    Returns:
        LLM 的响应文本
        :param response_format_type:
    """
    try:
        # 构建消息列表
        if messages is None:
            messages = []

            # 添加系统提示（如果有）
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            # 添加用户提示
            messages.append({"role": "user", "content": user_prompt})

        # 构建调用参数
        call_params = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        # 添加工具参数（如果有）
        if tools:
            call_params["tools"] = tools
        if tool_choice:
            call_params["tool_choice"] = tool_choice
        if response_format_type:
            call_params["response_format"] = {"type": response_format_type}

        # 调用 DeepSeek API
        response = await deepseek_client.chat.completions.create(**call_params)

        # 返回响应内容
        return response.choices[0].message.content

    except Exception as e:
        return f"调用 LLM 时出错: {str(e)}"


async def call_llm_with_response(user_prompt: str, system_prompt: str = None, model: str = "deepseek-chat",
                                 messages: list = None, tools: list = None, tool_choice: str = None,
                                 response_format_type: str = None,
                                 temperature: float = 0.7, max_tokens: int = 2048):
    """
    调用 LLM 并返回完整响应对象
    
    Args:
        user_prompt: 用户输入的提示
        system_prompt: 系统提示（可选）
        model: 使用的模型名称，默认为 deepseek-chat
        messages: 消息列表（如果提供，将忽略 user_prompt 和 system_prompt）
        tools: 工具列表
        tool_choice: 工具选择策略
        temperature: 温度参数
        max_tokens: 最大令牌数
    
    Returns:
        完整的响应对象
    """
    try:
        # 构建消息列表
        if messages is None:
            messages = []

            # 添加系统提示（如果有）
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            # 添加用户提示
            messages.append({"role": "user", "content": user_prompt})

        # 构建调用参数
        call_params = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        # 添加工具参数（如果有）
        if tools:
            call_params["tools"] = tools
        if tool_choice:
            call_params["tool_choice"] = tool_choice
        if response_format_type:
            call_params["response_format"] = {"type": response_format_type}

        # 调用 DeepSeek API
        response = await deepseek_client.chat.completions.create(**call_params)

        # 返回完整响应
        return response

    except Exception as e:
        # 处理编码错误，确保错误信息是有效的UTF-8
        error_msg = str(e)
        try:
            # 尝试将错误信息编码为UTF-8，如果失败则使用替代表示
            error_msg.encode('utf-8')
        except UnicodeEncodeError:
            # 如果包含无法编码的字符，使用repr表示
            error_msg = repr(error_msg)
        raise Exception(f"调用 LLM 时出错: {error_msg}")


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
