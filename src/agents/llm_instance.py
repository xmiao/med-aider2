import asyncio
import os
import time
from typing import Optional, Dict, Any

from dotenv import load_dotenv
from openai import AsyncOpenAI, APIError, APIConnectionError, RateLimitError

# 加载环境变量
load_dotenv()


class LLMConnectionManager:
    """LLM连接管理器，处理连接错误和重试"""
    
    def __init__(self):
        self.max_retries = 3
        self.retry_delay = 2  # 秒
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """初始化DeepSeek客户端"""
        try:
            api_key = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", ""))
            base_url = os.getenv("DEEPSEEK_BASE_URL", os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com"))
            
            if not api_key:
                raise ValueError("未找到API密钥，请检查.env文件中的DEEPSEEK_API_KEY或OPENAI_API_KEY设置")
            
            self.client = AsyncOpenAI(
                api_key=api_key,
                base_url=base_url,
                timeout=30.0,  # 设置超时时间
                max_retries=2  # 内置重试机制
            )
            print(f"✅ DeepSeek客户端初始化成功，使用模型: {os.getenv('AGENT_MODEL', 'deepseek-chat')}")
            
        except Exception as e:
            print(f"❌ 初始化DeepSeek客户端失败: {e}")
            raise
    
    async def call_with_retry(self, call_params: Dict[str, Any]) -> Any:
        """带重试机制的API调用"""
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                response = await self.client.chat.completions.create(**call_params)
                return response
                
            except APIConnectionError as e:
                last_exception = e
                print(f"⚠️ API连接错误 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))
                continue
                
            except RateLimitError as e:
                last_exception = e
                print(f"⚠️ 速率限制错误 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * 2)  # 速率限制错误等待更长时间
                continue
                
            except APIError as e:
                last_exception = e
                print(f"⚠️ API错误 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay)
                continue
                
            except Exception as e:
                last_exception = e
                print(f"⚠️ 未知错误 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay)
                continue
        
        # 所有重试都失败
        raise last_exception or Exception("LLM调用失败")


# 全局连接管理器实例
connection_manager = LLMConnectionManager()


async def call_llm(user_prompt: str, system_prompt: str = None, model: str = "deepseek-chat",
                   messages: list = None, tools: list = None, tool_choice: str = None,
                   response_format_type: str = None,
                   temperature: float = 0.7, max_tokens: int = 2048) -> str:
    """
    调用 LLM 的主函数 - 支持回退机制
    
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

        # 使用连接管理器进行带重试的调用
        response = await connection_manager.call_with_retry(call_params)

        # 返回响应内容
        return response.choices[0].message.content

    except Exception as e:
        error_msg = f"调用 LLM 时出错: {str(e)}"
        print(f"❌ {error_msg}")
        print("🔄 切换到回退模式...")
        
        # 使用回退LLM
        try:
            from src.agents.fallback_llm import call_fallback_llm
            fallback_response = await call_fallback_llm(user_prompt, system_prompt)
            return f"⚠️ **系统提示**: 由于技术原因，当前使用回退模式提供基础医疗建议。\n\n{fallback_response}"
        except Exception as fallback_error:
            return f"系统暂时无法提供服务，请稍后重试。错误详情: {str(e)}"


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

        # 使用连接管理器进行带重试的调用
        response = await connection_manager.call_with_retry(call_params)

        # 返回完整响应
        return response

    except Exception as e:
        error_msg = f"调用 LLM 时出错: {str(e)}"
        print(f"❌ {error_msg}")
        raise Exception(error_msg)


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


# 向后兼容的全局客户端
try:
    deepseek_client = connection_manager.client
except:
    deepseek_client = None


async def test_llm_connection():
    """测试LLM连接"""
    print("🧪 测试LLM连接...")
    
    try:
        # 简单的测试提示
        test_prompt = "请回复'连接测试成功'"
        
        response = await call_llm(test_prompt, model="deepseek-chat")
        
        if "连接测试成功" in response:
            print("✅ LLM连接测试成功！")
            return True
        else:
            print(f"⚠️ LLM响应异常: {response}")
            return False
            
    except Exception as e:
        print(f"❌ LLM连接测试失败: {e}")
        return False


async def main():
    """
    主函数 - 用于测试和演示
    """
    # 首先测试连接
    if not await test_llm_connection():
        print("❌ LLM连接不可用，请检查API密钥和网络连接")
        return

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
