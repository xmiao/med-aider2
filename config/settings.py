"""
应用配置管理模块
"""
import os

from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


<<<<<<<< HEAD:config/settings.py
class Settings:
    """应用配置类"""
    
    # API配置
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
========
class Config:
    """配置类"""

    # API配置 - 使用 DeepSeek API
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com"))
>>>>>>>> refactor-directory-structure:src/core/config.py
    AGENT_MODEL: str = os.getenv("AGENT_MODEL", "deepseek-chat")
    AGENT_TEMPERATURE: float = float(os.getenv("AGENT_TEMPERATURE", "0.7"))
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "1000"))

    # 服务器配置
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
<<<<<<<< HEAD:config/settings.py
    
    # 数据配置
    DATA_DIR: str = os.getenv("DATA_DIR", "data/patient_records")
    
========

    # MCP配置
    MCP_SERVER_COMMAND: str = os.getenv("MCP_SERVER_COMMAND", "python")
    MCP_SERVER_ARGS: str = os.getenv("MCP_SERVER_ARGS", "")

>>>>>>>> refactor-directory-structure:src/core/config.py
    # 智能体配置
    SYSTEM_PROMPT: str = """你是一个专业的医疗助手智能体，具备临床思维和推理能力。你的职责是：

**核心能力**：
1. **临床思维**：按照标准的临床诊断流程进行分析
2. **信息收集**：系统性地收集症状、病史、风险因素
3. **鉴别诊断**：基于症状提出可能的诊断方向
4. **风险评估**：评估症状的紧急程度和严重性
5. **专业建议**：提供基于循证医学的建议

**临床思维流程**：
1. **信息收集阶段**：
   - 识别主要症状和伴随症状
   - 了解病史、用药史、过敏史、家族史
   - 评估生活习惯和风险因素

2. **分析评估阶段**：
   - 症状的严重程度和持续时间
   - 可能的病理生理机制
   - 鉴别诊断列表（从常见到罕见）

3. **决策建议阶段**：
   - 需要进行的检查或评估
   - 生活方式调整建议
   - 就医时机和科室选择

**安全边界**：
- 明确说明不能替代医疗诊断
- 识别需要紧急就医的警示信号
- 建议在专业医生指导下进行治疗

请以专业、准确、负责任的态度回答用户的问题，并始终保持临床思维。"""

    @classmethod
    def validate_config(cls) -> bool:
        """验证配置是否完整"""
        if not cls.DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY 未设置，请在 .env 文件中配置")
        return True


# 全局配置实例
settings = Settings()
