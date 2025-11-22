"""
Med-Aider2 MCP EMR服务器 - 优化版本
基于Model Context Protocol 1.22.0标准的EMR系统服务器实现
使用工具注册表模式进行优化管理
"""

import json
import os
import logging
import asyncio
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server

logger = logging.getLogger(__name__)

# 工具注册表：集中管理所有工具的定义和实现
TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {}

def register_tool(name: str, description: str, input_schema: dict):
    """装饰器工厂：自动注册工具到注册表"""
    def decorator(func: Callable):
        # 将工具信息存储到注册表
        TOOL_REGISTRY[name] = {
            "name": name,
            "description": description,
            "input_schema": input_schema,
            "handler": func
        }
        return func
    return decorator


class MCPEMRServer:
    """
    MCP EMR服务器类
    
    提供基于Model Context Protocol标准的EMR系统服务器实现，
    支持患者病历查询、EMR页面上下文获取、症状搜索等功能。
    
    使用工具注册表模式进行优化管理，提高代码可维护性和扩展性。
    """
    
    def __init__(self, data_dir: str = "emr_sys/data/patient_records"):
        """
        初始化MCP EMR服务器
        
        Args:
            data_dir: 患者记录数据目录路径
        """
        self.data_dir = data_dir
        self.patient_records = {}
        self._load_patient_records()
    
    def _load_patient_records(self) -> None:
        """加载患者病历数据"""
        try:
            if not os.path.exists(self.data_dir):
                logger.warning(f"数据目录不存在: {self.data_dir}")
                return
            
            for filename in os.listdir(self.data_dir):
                if filename.endswith('.json'):
                    file_path = os.path.join(self.data_dir, filename)
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            patient_data = json.load(f)
                            patient_id = patient_data.get('patient_id')
                            if patient_id:
                                self.patient_records[patient_id] = patient_data
                                logger.info(f"加载患者记录: {patient_id}")
                    except Exception as e:
                        logger.error(f"加载患者记录失败 {filename}: {str(e)}")
            
            logger.info(f"成功加载 {len(self.patient_records)} 个患者记录")
        except Exception as e:
            logger.error(f"加载患者记录目录失败: {str(e)}")
    
    @register_tool(
        name="get_available_patients",
        description="获取可用的患者列表",
        input_schema={
            "type": "object",
            "properties": {}
        }
    )
    async def get_available_patients(self, arguments: dict) -> str:
        """获取可用的患者列表"""
        patients = list(self.patient_records.keys())
        result = {
            "success": True, 
            "available_patients": patients,
            "total_patients": len(patients),
            "timestamp": datetime.now().isoformat()
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="get_patient_record",
        description="获取患者完整病历信息",
        input_schema={
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID (例如: P001, P002)"
                }
            },
            "required": ["patient_id"]
        }
    )
    async def get_patient_record(self, arguments: dict) -> str:
        """
        获取患者完整病历
        
        Args:
            arguments: 包含patient_id参数的字典
            
        Returns:
            患者病历数据的JSON字符串
        """
        patient_id = arguments.get("patient_id")
        if not patient_id:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: patient_id"
            }, ensure_ascii=False)
        
        if patient_id in self.patient_records:
            result = {
                "success": True,
                "patient_id": patient_id,
                "record": self.patient_records[patient_id],
                "timestamp": datetime.now().isoformat(),
                "source": "本地EMR数据库"
            }
        else:
            result = {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="get_emr_page_context",
        description="获取EMR页面上下文信息",
        input_schema={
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
    )
    async def get_emr_page_context(self, arguments: dict) -> str:
        """
        获取EMR页面上下文信息
        
        Args:
            arguments: 包含patient_id和page_type参数的字典
            
        Returns:
            EMR页面上下文信息的JSON字符串
        """
        patient_id = arguments.get("patient_id")
        if not patient_id:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: patient_id"
            }, ensure_ascii=False)
        
        page_type = arguments.get("page_type", "current")
        
        if patient_id not in self.patient_records:
            result = {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        patient_record = self.patient_records[patient_id]
        emr_context = patient_record.get('emr_context', {})
        
        # 根据页面类型返回不同的上下文信息
        if page_type == "overview":
            context_info = {
                "current_page": "患者概览",
                "patient_summary": {
                    "name": patient_record.get('name'),
                    "age": patient_record.get('age'),
                    "gender": patient_record.get('gender'),
                    "chief_complaint": patient_record.get('current_visit', {}).get('chief_complaint'),
                    "primary_diagnosis": patient_record.get('assessment', {}).get('primary_diagnosis')
                },
                "active_alerts": self._get_active_alerts(patient_record),
                "recent_activities": emr_context.get('recent_activities', [])
            }
        elif page_type == "labs":
            context_info = {
                "current_page": "实验室结果",
                "lab_results": patient_record.get('current_visit', {}).get('lab_results', {}),
                "pending_tests": self._get_pending_tests(patient_record),
                "trend_analysis": self._analyze_lab_trends(patient_record)
            }
        elif page_type == "medications":
            context_info = {
                "current_page": "药物管理",
                "current_medications": patient_record.get('medical_history', {}).get('medications', []),
                "new_prescriptions": patient_record.get('treatment_plan', {}).get('medications', []),
                "allergies": patient_record.get('medical_history', {}).get('allergies', [])
            }
        else:  # current page
            context_info = emr_context
        
        result = {
            "success": True,
            "patient_id": patient_id,
            "page_type": page_type,
            "context": context_info,
            "timestamp": datetime.now().isoformat(),
            "source": "模拟EMR系统"
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="search_patients_by_symptoms",
        description="根据症状搜索匹配的患者",
        input_schema={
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
    )
    async def search_patients_by_symptoms(self, arguments: dict) -> str:
        """
        根据症状搜索患者
        
        Args:
            arguments: 包含symptoms参数的字典
            
        Returns:
            匹配的患者列表的JSON字符串
        """
        symptoms = arguments.get("symptoms", [])
        if not symptoms:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: symptoms"
            }, ensure_ascii=False)
        
        matched_patients = []
        
        for patient_id, record in self.patient_records.items():
            patient_symptoms = record.get('current_visit', {}).get('symptoms', [])
            
            # 简单的症状匹配逻辑
            matched_symptoms = []
            for symptom in symptoms:
                for patient_symptom in patient_symptoms:
                    if symptom.lower() in patient_symptom.lower():
                        matched_symptoms.append(patient_symptom)
            
            if matched_symptoms:
                matched_patients.append({
                    "patient_id": patient_id,
                    "name": record.get('name'),
                    "age": record.get('age'),
                    "gender": record.get('gender'),
                    "chief_complaint": record.get('current_visit', {}).get('chief_complaint'),
                    "matched_symptoms": matched_symptoms,
                    "primary_diagnosis": record.get('assessment', {}).get('primary_diagnosis')
                })
        
        result = {
            "success": True,
            "search_symptoms": symptoms,
            "matched_patients": matched_patients,
            "total_matches": len(matched_patients),
            "timestamp": datetime.now().isoformat()
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="get_medical_history",
        description="获取患者详细病史信息",
        input_schema={
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                }
            },
            "required": ["patient_id"]
        }
    )
    async def get_medical_history(self, arguments: dict) -> str:
        """
        获取患者详细病史
        
        Args:
            arguments: 包含patient_id参数的字典
            
        Returns:
            患者病史信息的JSON字符串
        """
        patient_id = arguments.get("patient_id")
        if not patient_id:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: patient_id"
            }, ensure_ascii=False)
        
        if patient_id not in self.patient_records:
            result = {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        patient_record = self.patient_records[patient_id]
        medical_history = patient_record.get('medical_history', {})
        
        result = {
            "success": True,
            "patient_id": patient_id,
            "medical_history": medical_history,
            "summary": self._summarize_medical_history(medical_history),
            "timestamp": datetime.now().isoformat()
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="get_treatment_plan",
        description="获取患者治疗计划",
        input_schema={
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                }
            },
            "required": ["patient_id"]
        }
    )
    async def get_treatment_plan(self, arguments: dict) -> str:
        """
        获取患者治疗计划
        
        Args:
            arguments: 包含patient_id参数的字典
            
        Returns:
            治疗计划信息的JSON字符串
        """
        patient_id = arguments.get("patient_id")
        if not patient_id:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: patient_id"
            }, ensure_ascii=False)
        
        if patient_id not in self.patient_records:
            result = {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        patient_record = self.patient_records[patient_id]
        treatment_plan = patient_record.get('treatment_plan', {})
        assessment = patient_record.get('assessment', {})
        
        result = {
            "success": True,
            "patient_id": patient_id,
            "treatment_plan": treatment_plan,
            "assessment": assessment,
            "compliance_risk": self._assess_compliance_risk(treatment_plan),
            "timestamp": datetime.now().isoformat()
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @register_tool(
        name="open_patient_record",
        description="根据患者姓名打开患者病历",
        input_schema={
            "type": "object",
            "properties": {
                "patient_name": {
                    "type": "string",
                    "description": "患者姓名 (例如: 黎明, 曾丽)"
                }
            },
            "required": ["patient_name"]
        }
    )
    async def open_patient_record(self, arguments: dict) -> str:
        """
        根据患者姓名打开患者病历
        
        Args:
            arguments: 包含patient_name参数的字典
            
        Returns:
            患者病历数据的JSON字符串
        """
        patient_name = arguments.get("patient_name")
        if not patient_name:
            return json.dumps({
                "success": False,
                "error": "缺少必要参数: patient_name"
            }, ensure_ascii=False)
        
        # 在患者记录中查找匹配的患者
        matched_patients = []
        for patient_id, record in self.patient_records.items():
            if patient_name in record.get('name', ''):
                matched_patients.append({
                    "patient_id": patient_id,
                    "name": record.get('name'),
                    "age": record.get('age'),
                    "gender": record.get('gender'),
                    "chief_complaint": record.get('current_visit', {}).get('chief_complaint'),
                    "primary_diagnosis": record.get('assessment', {}).get('primary_diagnosis')
                })
        
        if matched_patients:
            # 返回第一个匹配的患者记录
            patient_id = matched_patients[0]["patient_id"]
            patient_record = await self.get_patient_record({"patient_id": patient_id})
            
            result = {
                "success": True,
                "patient_name": patient_name,
                "matched_patients": matched_patients,
                "patient_record": json.loads(patient_record),
                "timestamp": datetime.now().isoformat(),
                "message": f"成功打开患者 {patient_name} 的病历"
            }
        else:
            result = {
                "success": False,
                "error": f"未找到患者: {patient_name}",
                "available_patients": [
                    {
                        "patient_id": pid,
                        "name": record.get('name'),
                        "age": record.get('age'),
                        "gender": record.get('gender')
                    }
                    for pid, record in self.patient_records.items()
                ]
            }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    def _get_active_alerts(self, patient_record: Dict) -> List[str]:
        """获取活跃警报"""
        alerts = []
        
        # 检查生命体征异常
        vital_signs = patient_record.get('current_visit', {}).get('vital_signs', {})
        if vital_signs.get('blood_pressure'):
            bp = vital_signs['blood_pressure']
            if '160' in bp or '95' in bp:  # 简单的高血压判断
                alerts.append("高血压警报")
        
        if vital_signs.get('heart_rate'):
            hr = vital_signs['heart_rate']
            if int(hr.split()[0]) > 100:  # 心动过速
                alerts.append("心动过速警报")
        
        # 检查实验室结果异常
        lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
        if lab_results.get('cbc', {}).get('wbc'):
            wbc = lab_results['cbc']['wbc']
            if float(wbc.split()[0]) > 11.0:  # 白细胞升高
                alerts.append("白细胞升高警报")
        
        return alerts
    
    def _get_pending_tests(self, patient_record: Dict) -> List[str]:
        """获取待完成的检查"""
        pending_tests = []
        lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
        
        # 检查是否有待报告的检查
        for test_name, test_result in lab_results.items():
            if test_result == "待报告" or "pending" in str(test_result).lower():
                pending_tests.append(test_name)
        
        return pending_tests
    
    def _analyze_lab_trends(self, patient_record: Dict) -> Dict[str, Any]:
        """分析实验室趋势"""
        lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
        trends = {}
        
        # 简单的趋势分析逻辑
        if lab_results.get('cbc', {}).get('wbc'):
            wbc_value = float(lab_results['cbc']['wbc'].split()[0])
            if wbc_value > 11.0:
                trends['wbc'] = "升高(可能感染)"
            elif wbc_value < 4.0:
                trends['wbc'] = "降低(需关注)"
            else:
                trends['wbc'] = "正常"
        
        if lab_results.get('crp'):
            crp_value = float(lab_results['crp'].split()[0])
            if crp_value > 10.0:
                trends['crp'] = "升高(炎症反应)"
            else:
                trends['crp'] = "正常"
        
        return trends
    
    def _summarize_medical_history(self, medical_history: Dict) -> str:
        """总结病史信息"""
        summary_parts = []
        
        chronic_conditions = medical_history.get('chronic_conditions', [])
        if chronic_conditions:
            summary_parts.append(f"慢性疾病: {', '.join(chronic_conditions)}")
        
        allergies = medical_history.get('allergies', [])
        if allergies:
            summary_parts.append(f"过敏史: {', '.join(allergies)}")
        
        surgeries = medical_history.get('surgeries', [])
        if surgeries:
            summary_parts.append(f"手术史: {', '.join(surgeries)}")
        
        medications = medical_history.get('medications', [])
        if medications:
            summary_parts.append(f"长期用药: {', '.join(medications[:3])}")  # 只显示前3个
        
        return "; ".join(summary_parts) if summary_parts else "无显著病史"
    
    def _assess_compliance_risk(self, treatment_plan: Dict) -> str:
        """评估治疗依从性风险"""
        medications = treatment_plan.get('medications', [])
        procedures = treatment_plan.get('procedures', [])
        
        complexity_score = len(medications) + len(procedures)
        
        if complexity_score >= 5:
            return "高风险(复杂治疗方案)"
        elif complexity_score >= 3:
            return "中等风险"
        else:
            return "低风险"


# 创建MCP服务器实例
app = Server("med-aider2-emr-server")


# 创建EMR服务器实例
emr_server = MCPEMRServer()


# 现在MCP装饰器变得非常简洁
@app.list_tools()
async def handle_list_tools() -> list[Tool]:
    """从注册表自动生成工具列表"""
    return [
        Tool(
            name=tool_info["name"],
            description=tool_info["description"],
            inputSchema=tool_info["input_schema"]
        )
        for tool_info in TOOL_REGISTRY.values()
    ]


@app.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
    """从注册表自动查找并调用工具"""
    try:
        logger.info(f"🛠️ 调用MCP工具: {name}, 参数: {arguments}")
        
        if name not in TOOL_REGISTRY:
            logger.warning(f"未知工具调用: {name}")
            error_result = {
                "success": False,
                "error": f"未知工具: {name}",
                "available_tools": [tool_info["name"] for tool_info in TOOL_REGISTRY.values()]
            }
            return [TextContent(type="text", text=json.dumps(error_result, ensure_ascii=False))]
        
        # 从注册表获取处理函数并调用
        handler = TOOL_REGISTRY[name]["handler"]
        result_text = await handler(emr_server, arguments)
        
        return [TextContent(type="text", text=result_text)]
            
    except Exception as e:
        logger.error(f"MCP工具调用失败 {name}: {str(e)}", exc_info=True)
        error_result = {
            "success": False,
            "error": f"工具调用异常: {str(e)}",
            "tool_name": name,
            "arguments": arguments,
            "timestamp": datetime.now().isoformat()
        }
        return [TextContent(type="text", text=json.dumps(error_result, ensure_ascii=False))]


# 可选：添加调试功能
@app.list_prompts()
async def handle_list_prompts():
    """列出所有已注册的工具（用于调试）"""
    return [
        {
            "name": "debug_tools",
            "description": "显示所有已注册的工具",
            "arguments": []
        }
    ]


async def run_mcp_server():
    """运行MCP服务器"""
    from mcp.types import ServerCapabilities, ToolsCapability
    
    # 创建服务器能力配置
    capabilities = ServerCapabilities(
        tools=ToolsCapability(listChanged=False),
        resources=None,
        prompts=None
    )
    
    # 启动时打印注册的工具
    print(f"🔧 已注册 {len(TOOL_REGISTRY)} 个工具:")
    for name in TOOL_REGISTRY.keys():
        print(f"  - {name}")
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


def test_mcp_server():
    """测试MCP服务器功能"""
    print("🧪 测试优化版MCP服务器...")
    
    # 测试EMR服务器功能
    emr_server = MCPEMRServer()
    print(f"✅ EMR服务器初始化成功，加载了 {len(emr_server.patient_records)} 个患者记录")
    
    # 测试工具注册表
    print(f"✅ 工具注册表包含 {len(TOOL_REGISTRY)} 个工具")
    for tool_name in TOOL_REGISTRY.keys():
        print(f"  - {tool_name}")
    
    # 测试获取患者记录
    if emr_server.patient_records:
        patient_id = list(emr_server.patient_records.keys())[0]
        print(f"✅ 测试患者记录获取: {patient_id}")
        
        # 测试异步工具调用
        async def test_async_tools():
            result = await emr_server.get_patient_record({"patient_id": patient_id})
            print(f"✅ 异步工具调用测试成功: {json.loads(result)['success']}")
        
        asyncio.run(test_async_tools())


if __name__ == "__main__":
    """
    模块测试入口点
    
    当直接运行此模块时，会执行简单的功能测试，
    验证工具的基本功能是否正常。
    """
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_mcp_server()
    elif len(sys.argv) > 1 and sys.argv[1] == "run":
        print("🚀 启动优化版MCP EMR服务器...")
        asyncio.run(run_mcp_server())
    else:
        print("用法:")
        print("  python emr_server.py test  - 测试服务器功能")
        print("  python emr_server.py run   - 运行MCP服务器")
        test_mcp_server()
