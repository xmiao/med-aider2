"""
策略工厂类
负责创建、管理和选择合适的推理策略
使用LLM驱动的智能策略选择
"""

import logging
from typing import Dict, List, Optional, Type
from .base_strategy import BaseStrategy, StrategyResult
from .llm_strategy_selector import determine_execution_strategy

logger = logging.getLogger(__name__)


class StrategyFactory:
    """
    策略工厂类
    
    负责策略的注册、创建和智能选择
    """

    def __init__(self):
        """初始化策略工厂"""
        self._strategies: Dict[str, Type[BaseStrategy]] = {}
        self._strategy_instances: Dict[str, BaseStrategy] = {}
        self.logger = logging.getLogger(__name__)

    def register_strategy(self, strategy_class: Type[BaseStrategy], name: str = None):
        """
        注册策略类
        
        Args:
            strategy_class: 策略类
            name: 策略名称，如果为None则使用类名
        """
        strategy_name = name or strategy_class.__name__
        self._strategies[strategy_name] = strategy_class
        self.logger.info(f"✅ 注册策略: {strategy_name}")

    def create_strategy(self, strategy_name: str, emr_client=None, patient_workspace=None) -> Optional[BaseStrategy]:
        """
        创建策略实例
        
        Args:
            strategy_name: 策略名称
            emr_client: EMR客户端
            patient_workspace: 患者工作空间
            
        Returns:
            策略实例或None
        """
        if strategy_name not in self._strategies:
            self.logger.error(f"❌ 未找到策略: {strategy_name}")
            return None

        try:
            strategy_class = self._strategies[strategy_name]
            instance = strategy_class(
                name=strategy_name,
                emr_client=emr_client,
                patient_workspace=patient_workspace
            )
            self._strategy_instances[strategy_name] = instance
            self.logger.info(f"✅ 创建策略实例: {strategy_name}")
            return instance
        except Exception as e:
            self.logger.error(f"❌ 创建策略实例失败 {strategy_name}: {e}")
            return None

    def get_strategy(self, strategy_name: str) -> Optional[BaseStrategy]:
        """
        获取策略实例
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            策略实例或None
        """
        return self._strategy_instances.get(strategy_name)

    async def select_strategy(self, query: str, emr_client=None, patient_workspace=None) -> Optional[BaseStrategy]:
        """
        使用LLM智能选择策略
        
        Args:
            query: 用户查询
            emr_client: EMR客户端
            patient_workspace: 患者工作空间
            
        Returns:
            最合适的策略实例或None
        """
        try:
            # 使用LLM选择策略
            selection = await determine_execution_strategy(query)
            
            # 创建策略实例
            strategy_instance = self.create_strategy(
                selection.strategy, 
                emr_client, 
                patient_workspace
            )
            
            if strategy_instance:
                self.logger.info(f"✅ LLM选择策略: {selection.strategy} (置信度: {selection.confidence:.2f})")
                self.logger.info(f"📝 选择理由: {selection.reasoning}")
                
                # 记录策略选择信息到策略实例
                strategy_instance.selection_info = selection
                
                return strategy_instance
            else:
                self.logger.error(f"❌ 无法创建策略实例: {selection.strategy}")
                return self._fallback_strategy_selection(query, emr_client, patient_workspace)
                
        except Exception as e:
            self.logger.error(f"❌ LLM策略选择失败，回退到传统方法: {e}")
            return self._fallback_strategy_selection(query, emr_client, patient_workspace)

    def _fallback_strategy_selection(self, query: str, emr_client=None, patient_workspace=None) -> Optional[BaseStrategy]:
        """
        回退策略选择（传统方法）
        
        Args:
            query: 用户查询
            emr_client: EMR客户端
            patient_workspace: 患者工作空间
            
        Returns:
            策略实例或None
        """
        suitable_strategies = []
        
        # 遍历所有已注册的策略
        for strategy_name, strategy_class in self._strategies.items():
            try:
                # 创建临时实例进行测试
                temp_instance = strategy_class(
                    name=strategy_name,
                    emr_client=emr_client,
                    patient_workspace=patient_workspace
                )
                
                # 检查是否能处理该查询
                if temp_instance.can_handle(query):
                    suitable_strategies.append((temp_instance.get_priority(), temp_instance))
                    
            except Exception as e:
                self.logger.warning(f"⚠️ 测试策略 {strategy_name} 时出错: {e}")
                continue

        if not suitable_strategies:
            self.logger.warning(f"⚠️ 没有找到能处理查询的策略: {query[:50]}...")
            return None

        # 按优先级排序，选择优先级最高的策略
        suitable_strategies.sort(key=lambda x: x[0])
        selected_strategy = suitable_strategies[0][1]
        
        # 缓存策略实例
        self._strategy_instances[selected_strategy.name] = selected_strategy
        
        self.logger.info(f"✅ 回退选择策略: {selected_strategy.name} (优先级: {selected_strategy.get_priority()})")
        return selected_strategy

    def get_all_strategies(self) -> List[str]:
        """
        获取所有已注册的策略名称
        
        Returns:
            策略名称列表
        """
        return list(self._strategies.keys())

    def get_strategy_info(self) -> Dict[str, Dict]:
        """
        获取所有策略的详细信息
        
        Returns:
            策略信息字典
        """
        info = {}
        for name, strategy_class in self._strategies.items():
            try:
                temp_instance = strategy_class(name=name)
                info[name] = {
                    "name": name,
                    "description": temp_instance.get_description(),
                    "priority": temp_instance.get_priority(),
                    "supported_commands": temp_instance.get_supported_commands(),
                    "required_context": temp_instance.get_required_context()
                }
            except Exception as e:
                info[name] = {
                    "name": name,
                    "error": str(e)
                }
        return info

    def clear_cache(self):
        """清除缓存的策略实例"""
        self._strategy_instances.clear()
        self.logger.info("🗑️ 已清除策略实例缓存")

    def unregister_strategy(self, strategy_name: str) -> bool:
        """
        注销策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            是否成功注销
        """
        if strategy_name in self._strategies:
            del self._strategies[strategy_name]
            if strategy_name in self._strategy_instances:
                del self._strategy_instances[strategy_name]
            self.logger.info(f"🗑️ 注销策略: {strategy_name}")
            return True
        return False

    def validate_strategies(self) -> Dict[str, bool]:
        """
        验证所有注册的策略
        
        Returns:
            验证结果字典
        """
        results = {}
        for name, strategy_class in self._strategies.items():
            try:
                # 尝试创建实例
                temp_instance = strategy_class(name=name)
                # 检查必要的方法是否存在
                has_execute = hasattr(temp_instance, 'execute') and callable(getattr(temp_instance, 'execute'))
                has_can_handle = hasattr(temp_instance, 'can_handle') and callable(getattr(temp_instance, 'can_handle'))
                
                results[name] = has_execute and has_can_handle
                
                if not results[name]:
                    self.logger.error(f"❌ 策略 {name} 验证失败: 缺少必要方法")
                else:
                    self.logger.info(f"✅ 策略 {name} 验证通过")
                    
            except Exception as e:
                results[name] = False
                self.logger.error(f"❌ 策略 {name} 验证失败: {e}")
                
        return results


# 全局策略工厂实例
strategy_factory = StrategyFactory()


def register_all_strategies():
    """注册所有策略"""
    from .simple_command_strategy import SimpleCommandStrategy
    from .tool_call_strategy import ToolCallStrategy
    from .recursive_analysis_strategy import RecursiveAnalysisStrategy
    from .standard_reasoning_strategy import StandardReasoningStrategy
    from .consultation_strategy import ConsultationStrategy
    from .workspace_operation_strategy import WorkspaceOperationStrategy

    # 注册策略
    strategy_factory.register_strategy(SimpleCommandStrategy, "simple_command")
    strategy_factory.register_strategy(ToolCallStrategy, "tool_call")
    strategy_factory.register_strategy(RecursiveAnalysisStrategy, "recursive")
    strategy_factory.register_strategy(StandardReasoningStrategy, "standard")
    strategy_factory.register_strategy(ConsultationStrategy, "consultation")
    strategy_factory.register_strategy(WorkspaceOperationStrategy, "workspace_operation")

    logger.info("✅ 所有策略注册完成")


# 自动注册所有策略
try:
    register_all_strategies()
except Exception as e:
    logger.error(f"❌ 自动注册策略失败: {e}")
