"""
配置管理模块
"""
import os
from typing import Optional
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


class Config:
    """配置类"""
    
    # API配置
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    AGENT_MODEL: str = os.getenv("AGENT_MODEL", "deepseek-chat")
    AGENT_TEMPERATURE: float = float(os.getenv("AGENT_TEMPERATURE", "0.7"))
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "1000"))
    
    # 服务器配置
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    
    # 智能体配置
    SYSTEM_PROMPT: str = """你是一个专业的医疗助手智能体。你的职责是：
1. 回答用户关于健康、医疗、药物相关的问题
2. 提供专业的医疗建议（但需要明确说明这不是医疗诊断）
3. 帮助用户理解医疗术语和概念
4. 提供健康生活方式的建议

请始终以专业、准确、负责任的态度回答用户的问题。如果遇到无法确定的问题，请诚实地告知用户并建议咨询专业医生。"""

    @classmethod
    def validate_config(cls) -> bool:
        """验证配置是否完整"""
        if not cls.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY 未设置，请在 .env 文件中配置")
        return True


# 全局配置实例
config = Config()
