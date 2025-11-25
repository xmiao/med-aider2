"""
Med-Aider2 主启动脚本
"""
import sys
import os

# 添加src目录到Python路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.core.aider2_service import app
from src.core.config import config


def main():
    """主函数"""
    print("=" * 50)
    print("Med-Aider2 智能体系统")
    print("=" * 50)
    print(f"服务器地址: http://{config.HOST}:{config.PORT}")
    print(f"API文档: http://{config.HOST}:{config.PORT}/docs")
    print("=" * 50)
    
    # 导入并运行FastAPI应用
    import uvicorn
    uvicorn.run(
        "src.core.aider2_service:app",
        host=config.HOST,
        port=8000,
        reload=True
    )


if __name__ == "__main__":
    main()
