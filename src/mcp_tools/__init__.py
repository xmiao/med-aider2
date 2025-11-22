"""
MCP工具模块 - 提供对EMR系统MCP工具的访问

此模块通过统一的EMR服务调用独立的EMR服务，
以保持与现有代码的兼容性。
"""

def call_mcp_tool(tool_name: str, **kwargs):
    """
    调用MCP工具（兼容现有接口）
    
    Args:
        tool_name: 工具名称
        **kwargs: 工具参数
        
    Returns:
        工具调用结果
    """
    from src.services.emr.emr_service import get_emr_service
    emr_service = get_emr_service()
    
    try:
        if tool_name == "get_patient_record":
            return emr_service.get_patient_record(kwargs.get('patient_id'))
        elif tool_name == "get_emr_page_context":
            return emr_service.get_emr_context(
                kwargs.get('patient_id'),
                kwargs.get('page_type', 'overview')
            )
        elif tool_name == "search_patients_by_symptoms":
            return emr_service.search_patients_by_symptoms(kwargs.get('symptoms', []))
        elif tool_name == "get_medical_history":
            return emr_service.get_medical_history(kwargs.get('patient_id'))
        elif tool_name == "get_treatment_plan":
            return emr_service.get_treatment_plan(kwargs.get('patient_id'))
        else:
            return {
                "success": False,
                "error": f"未知工具: {tool_name}",
                "available_tools": [
                    "get_patient_record",
                    "get_emr_page_context",
                    "search_patients_by_symptoms",
                    "get_medical_history",
                    "get_treatment_plan"
                ]
            }
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"调用EMR工具失败 {tool_name}: {str(e)}")
        return {
            "success": False,
            "error": f"工具调用异常: {str(e)}"
        }


def get_available_patients():
    """获取可用患者列表（兼容现有接口）"""
    from src.services.emr.emr_service import get_emr_service
    emr_service = get_emr_service()
    result = emr_service.get_available_patients()
    
    if isinstance(result, list):
        return result
    elif isinstance(result, dict) and result.get('success'):
        return result.get('patients', [])
    else:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"获取患者列表失败: {result.get('error') if isinstance(result, dict) else '未知错误'}")
        return []


__all__ = ["call_mcp_tool", "get_available_patients"]
