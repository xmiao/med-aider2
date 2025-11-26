"""
基础策略接口
定义所有推理策略的通用接口和数据结构
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class StrategyResult:
    """策略执行结果"""
    success: bool
    response: str
    strategy_name: str
    session_id: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None


class BaseStrategy(ABC):
    """
    基础策略抽象类
    
    所有具体的推理策略都必须继承此类并实现相应方法
    """

    def __init__(self, name: str, emr_client=None, patient_workspace=None):
        """
        初始化策略
        
        Args:
            name: 策略名称
            emr_client: EMR客户端
            patient_workspace: 患者工作空间
        """
        self.name = name
        self.emr_client = emr_client
        self.patient_workspace = patient_workspace
        self.logger = logging.getLogger(f"{__name__}.{name}")

    @abstractmethod
    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        pass

    @abstractmethod
    def can_handle(self, query: str) -> bool:
        """
        判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        pass

    def get_priority(self) -> int:
        """
        获取策略优先级，数值越小优先级越高
        
        Returns:
            优先级数值
        """
        return 100

    def get_description(self) -> str:
        """
        获取策略描述
        
        Returns:
            策略描述
        """
        return f"{self.name}策略"

    async def _get_patient_context(self, session_id: str) -> Dict[str, Any]:
        """
        获取患者上下文
        
        Args:
            session_id: 会话ID
            
        Returns:
            患者上下文数据
        """
        if self.patient_workspace:
            try:
                return self.patient_workspace.get_session_data_source(session_id)
            except Exception as e:
                self.logger.error(f"获取患者上下文失败: {e}")
                return {"success": False, "error": f"获取患者上下文失败: {e}"}
        return {"success": False, "error": "患者工作空间未初始化"}

    def _create_result(self, success: bool, response: str, session_id: str, 
                       data: Dict[str, Any] = None, error: str = None, 
                       metadata: Dict[str, Any] = None) -> StrategyResult:
        """
        创建策略结果
        
        Args:
            success: 是否成功
            response: 响应内容
            session_id: 会话ID
            data: 附加数据
            error: 错误信息
            metadata: 元数据
            
        Returns:
            策略结果
        """
        return StrategyResult(
            success=success,
            response=response,
            strategy_name=self.name,
            session_id=session_id,
            data=data,
            error=error,
            metadata=metadata
        )

    def _log_execution(self, query: str, session_id: str, result: StrategyResult):
        """
        记录执行日志
        
        Args:
            query: 查询内容
            session_id: 会话ID
            result: 执行结果
        """
        if result.success:
            self.logger.info(f"✅ {self.name}策略执行成功 - 会话: {session_id}, 查询: {query[:50]}...")
        else:
            self.logger.error(f"❌ {self.name}策略执行失败 - 会话: {session_id}, 错误: {result.error}")

    async def validate_prerequisites(self, query: str, session_id: str) -> bool:
        """
        验证执行前置条件
        
        Args:
            query: 查询内容
            session_id: 会话ID
            
        Returns:
            是否满足前置条件
        """
        # 默认实现，子类可以重写
        return True

    def get_required_context(self) -> List[str]:
        """
        获取策略所需的上下文类型
        
        Returns:
            上下文类型列表
        """
        return ["patient_context", "emr_tools"]

    def get_supported_commands(self) -> List[str]:
        """
        获取策略支持的命令列表
        
        Returns:
            支持的命令列表
        """
        return []
