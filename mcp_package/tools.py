"""
MCP工具定义
符合Model Context Protocol标准的工具接口
"""

import logging
from typing import Dict, Any, List
from .emr_server import EMRServer

logger = logging.getLogger(__name__)

# 全局EMR服务器实例
_emr_server_instance = None

def get_emr_server() -> EMRServer:
    """获取EMR服务器实例（单例模式）"""
    global _emr_server_instance
    if _emr_server_instance is None:
        _emr_server_instance = EMRServer()
    return _emr_server_instance

# MCP兼容的工具定义
MCP_TOOLS = [
    {
        "name": "get_patient_record",
        "description": "获取患者完整病历信息",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID (例如: P001, P002)"
                }
            },
            "required": ["patient_id"]
        }
    },
    {
        "name": "get_emr_page_context",
        "description": "获取EMR页面上下文信息",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                },
                "page_type": {
                    "type": "string",
                    "description": "页面类型: current, overview, labs, medications",
                    "default": "current"
                }
            },
            "required": ["patient_id"]
        }
    },
    {
        "name": "search_patients_by_symptoms",
        "description": "根据症状搜索匹配的患者",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symptoms": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "症状列表"
                }
            },
            "required": ["symptoms"]
        }
    },
    {
        "name": "get_medical_history",
        "description": "获取患者详细病史信息",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                }
            },
            "required": ["patient_id"]
        }
    },
    {
        "name": "get_treatment_plan",
        "description": "获取患者治疗计划",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                }
            },
            "required": ["patient_id"]
        }
    },
    {
        "name": "get_available_patients",
        "description": "获取可用的患者列表",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    }
]


def call_tool(tool_name: str, **kwargs) -> Dict[str, Any]:
    """
    调用MCP工具
    
    Args:
        tool_name: 工具名称
        **kwargs: 工具参数
        
    Returns:
        工具调用结果
    """
    emr_server = get_emr_server()
    
    try:
        if tool_name == "get_patient_record":
            patient_id = kwargs.get("patient_id")
            return emr_server.get_patient_record(patient_id)
        
        elif tool_name == "get_emr_page_context":
            patient_id = kwargs.get("patient_id")
            page_type = kwargs.get("page_type", "current")
            return emr_server.get_emr_page_context(patient_id, page_type)
        
        elif tool_name == "search_patients_by_symptoms":
            symptoms = kwargs.get("symptoms", [])
            return emr_server.search_patients_by_symptoms(symptoms)
        
        elif tool_name == "get_medical_history":
            patient_id = kwargs.get("patient_id")
            return emr_server.get_medical_history(patient_id)
        
        elif tool_name == "get_treatment_plan":
            patient_id = kwargs.get("patient_id")
            return emr_server.get_treatment_plan(patient_id)
        
        elif tool_name == "get_available_patients":
            patients = emr_server.get_available_patients()
            return {"success": True, "available_patients": patients}
        
        else:
            return {
                "success": False,
                "error": f"未知工具: {tool_name}",
                "available_tools": [tool["name"] for tool in MCP_TOOLS]
            }
            
    except Exception as e:
        logger.error(f"MCP工具调用失败 {tool_name}: {str(e)}")
        return {
            "success": False,
            "error": f"工具调用异常: {str(e)}"
        }


def list_tools() -> List[Dict]:
    """列出可用的MCP工具"""
    return MCP_TOOLS


def get_tool_schema(tool_name: str) -> Dict[str, Any]:
    """获取指定工具的输入模式"""
    for tool in MCP_TOOLS:
        if tool["name"] == tool_name:
            return tool["inputSchema"]
    return None


def validate_tool_input(tool_name: str, input_data: Dict) -> Dict[str, Any]:
    """验证工具输入数据"""
    schema = get_tool_schema(tool_name)
    if not schema:
        return {
            "valid": False,
            "error": f"未知工具: {tool_name}"
        }
    
    # 检查必需参数
    required_params = schema.get("required", [])
    for param in required_params:
        if param not in input_data:
            return {
                "valid": False,
                "error": f"缺少必需参数: {param}",
                "required": required_params
            }
    
    # 检查参数类型
    properties = schema.get("properties", {})
    for param_name, param_value in input_data.items():
        if param_name in properties:
            param_schema = properties[param_name]
            expected_type = param_schema.get("type")
            
            if expected_type == "string" and not isinstance(param_value, str):
                return {
                    "valid": False,
                    "error": f"参数 {param_name} 应为字符串类型"
                }
            elif expected_type == "array" and not isinstance(param_value, list):
                return {
                    "valid": False,
                    "error": f"参数 {param_name} 应为数组类型"
                }
    
    return {
        "valid": True,
        "message": "输入数据验证通过"
    }
