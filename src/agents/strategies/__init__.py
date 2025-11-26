"""
推理策略模块
使用策略模式实现不同类型的临床推理策略
"""

from .base_strategy import BaseStrategy, StrategyResult
from .strategy_factory import StrategyFactory
from .simple_command_strategy import SimpleCommandStrategy
from .tool_call_strategy import ToolCallStrategy
from .recursive_analysis_strategy import RecursiveAnalysisStrategy
from .standard_reasoning_strategy import StandardReasoningStrategy
from .consultation_strategy import ConsultationStrategy
from .workspace_operation_strategy import WorkspaceOperationStrategy

__all__ = [
    'BaseStrategy',
    'StrategyResult', 
    'StrategyFactory',
    'SimpleCommandStrategy',
    'ToolCallStrategy',
    'RecursiveAnalysisStrategy',
    'StandardReasoningStrategy',
    'ConsultationStrategy',
    'WorkspaceOperationStrategy'
]
