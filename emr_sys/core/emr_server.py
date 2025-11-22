"""
Med-Aider2 MCP EMR服务器 - 使用真正的mcp包实现
基于Model Context Protocol 1.22.0标准的EMR系统服务器实现
"""

import json
import os
import logging
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from mcp import ClientSession, ClientSessionGroup
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import Tool, TextContent

logger = logging.getLogger(__name__)


class MCPEMRServer:
    """
    MCP EMR服务器类
    
    提供基于Model Context Protocol标准的EMR系统服务器实现，
    支持患者病历查询、EMR页面上下文获取、症状搜索等功能。
    
    工具注解:
    - get_patient_record: 获取患者完整病历信息
    - get_emr_page_context: 获取EMR页面上下文信息
    - search_patients_by_symptoms: 根据症状搜索患者
    - get_medical_history: 获取患者详细病史
    - get_treatment_plan: 获取患者治疗计划
    - get_available_patients: 获取可用的患者列表
    - open_patient_record: 根据患者姓名打开患者病历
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
    
    def get_available_patients(self) -> List[str]:
        """获取可用的患者列表"""
        return list(self.patient_records.keys())
    
    def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者完整病历
        
        Args:
            patient_id: 患者ID
            
        Returns:
            患者病历数据
        """
        if patient_id in self.patient_records:
            return {
                "success": True,
                "patient_id": patient_id,
                "record": self.patient_records[patient_id],
                "timestamp": datetime.now().isoformat(),
                "source": "本地EMR数据库"
            }
        else:
            return {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
    
    def get_emr_page_context(self, patient_id: str, page_type: str = "current") -> Dict[str, Any]:
        """
        获取EMR页面上下文信息
        
        Args:
            patient_id: 患者ID
            page_type: 页面类型 (current, overview, labs, medications)
            
        Returns:
            EMR页面上下文信息
        """
        if patient_id not in self.patient_records:
            return {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
        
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
        
        return {
            "success": True,
            "patient_id": patient_id,
            "page_type": page_type,
            "context": context_info,
            "timestamp": datetime.now().isoformat(),
            "source": "模拟EMR系统"
        }
    
    def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """
        根据症状搜索患者
        
        Args:
            symptoms: 症状列表
            
        Returns:
            匹配的患者列表
        """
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
        
        return {
            "success": True,
            "search_symptoms": symptoms,
            "matched_patients": matched_patients,
            "total_matches": len(matched_patients),
            "timestamp": datetime.now().isoformat()
        }
    
    def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者详细病史
        
        Args:
            patient_id: 患者ID
            
        Returns:
            患者病史信息
        """
        if patient_id not in self.patient_records:
            return {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
        
        patient_record = self.patient_records[patient_id]
        medical_history = patient_record.get('medical_history', {})
        
        return {
            "success": True,
            "patient_id": patient_id,
            "medical_history": medical_history,
            "summary": self._summarize_medical_history(medical_history),
            "timestamp": datetime.now().isoformat()
        }
    
    def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者治疗计划
        
        Args:
            patient_id: 患者ID
            
        Returns:
            治疗计划信息
        """
        if patient_id not in self.patient_records:
            return {
                "success": False,
                "error": f"未找到患者记录: {patient_id}",
                "available_patients": list(self.patient_records.keys())
            }
        
        patient_record = self.patient_records[patient_id]
        treatment_plan = patient_record.get('treatment_plan', {})
        assessment = patient_record.get('assessment', {})
        
        return {
            "success": True,
            "patient_id": patient_id,
            "treatment_plan": treatment_plan,
            "assessment": assessment,
            "compliance_risk": self._assess_compliance_risk(treatment_plan),
            "timestamp": datetime.now().isoformat()
        }
    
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
    
    def open_patient_record(self, patient_name: str) -> Dict[str, Any]:
        """
        根据患者姓名打开患者病历
        
        Args:
            patient_name: 患者姓名
            
        Returns:
            患者病历数据
        """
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
            patient_record = self.get_patient_record(patient_id)
            
            return {
                "success": True,
                "patient_name": patient_name,
                "matched_patients": matched_patients,
                "patient_record": patient_record,
                "timestamp": datetime.now().isoformat(),
                "message": f"成功打开患者 {patient_name} 的病历"
            }
        else:
            return {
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


# 创建MCP服务器实例
app = Server("med-aider2-emr-server")


@app.list_tools()
async def handle_list_tools() -> list[Tool]:
    """列出可用的MCP工具"""
    return [
        Tool(
            name="get_patient_record",
            description="获取患者完整病历信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID (例如: P001, P002)"
                    }
                },
                "required": ["patient_id"]
            }
        ),
        Tool(
            name="get_emr_page_context",
            description="获取EMR页面上下文信息",
            inputSchema={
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
        ),
        Tool(
            name="search_patients_by_symptoms",
            description="根据症状搜索匹配的患者",
            inputSchema={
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
        ),
        Tool(
            name="get_medical_history",
            description="获取患者详细病史信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID"
                    }
                },
                "required": ["patient_id"]
            }
        ),
        Tool(
            name="get_treatment_plan",
            description="获取患者治疗计划",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者ID"
                    }
                },
                "required": ["patient_id"]
            }
        ),
        Tool(
            name="get_available_patients",
            description="获取可用的患者列表",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        Tool(
            name="open_patient_record",
            description="根据患者姓名打开患者病历",
            inputSchema={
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
    ]


# 创建EMR服务器实例
emr_server = MCPEMRServer()


@app.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
    """
    处理MCP工具调用
    
    根据参考文档的最佳实践，这个函数：
    1. 接收工具名称和参数
    2. 调用对应的EMR服务器方法
    3. 返回标准化的TextContent响应
    4. 包含完整的错误处理
    """
    try:
        logger.info(f"🛠️ 调用MCP工具: {name}, 参数: {arguments}")
        
        # 验证参数完整性
        if not name:
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": "工具名称不能为空"
            }, ensure_ascii=False))]
        
        # 根据工具名称路由到对应的处理方法
        if name == "get_patient_record":
            patient_id = arguments.get("patient_id")
            if not patient_id:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: patient_id"
                }, ensure_ascii=False))]
            result = emr_server.get_patient_record(patient_id)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "get_emr_page_context":
            patient_id = arguments.get("patient_id")
            if not patient_id:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: patient_id"
                }, ensure_ascii=False))]
            page_type = arguments.get("page_type", "current")
            result = emr_server.get_emr_page_context(patient_id, page_type)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "search_patients_by_symptoms":
            symptoms = arguments.get("symptoms", [])
            if not symptoms:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: symptoms"
                }, ensure_ascii=False))]
            result = emr_server.search_patients_by_symptoms(symptoms)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "get_medical_history":
            patient_id = arguments.get("patient_id")
            if not patient_id:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: patient_id"
                }, ensure_ascii=False))]
            result = emr_server.get_medical_history(patient_id)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "get_treatment_plan":
            patient_id = arguments.get("patient_id")
            if not patient_id:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: patient_id"
                }, ensure_ascii=False))]
            result = emr_server.get_treatment_plan(patient_id)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "get_available_patients":
            patients = emr_server.get_available_patients()
            result = {
                "success": True, 
                "available_patients": patients,
                "total_patients": len(patients),
                "timestamp": datetime.now().isoformat()
            }
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        elif name == "open_patient_record":
            patient_name = arguments.get("patient_name")
            if not patient_name:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "缺少必要参数: patient_name"
                }, ensure_ascii=False))]
            result = emr_server.open_patient_record(patient_name)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        
        else:
            logger.warning(f"未知工具调用: {name}")
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": f"未知工具: {name}",
                "available_tools": [tool.name for tool in await handle_list_tools()]
            }, ensure_ascii=False))]
            
    except Exception as e:
        logger.error(f"MCP工具调用失败 {name}: {str(e)}", exc_info=True)
        return [TextContent(type="text", text=json.dumps({
            "success": False,
            "error": f"工具调用异常: {str(e)}",
            "tool_name": name,
            "arguments": arguments,
            "timestamp": datetime.now().isoformat()
        }, ensure_ascii=False))]


async def run_mcp_server():
    """运行MCP服务器"""
    from mcp.server.stdio import stdio_server
    from mcp.types import ServerCapabilities, ToolsCapability
    
    # 创建服务器能力配置
    capabilities = ServerCapabilities(
        tools=ToolsCapability(listChanged=False),
        resources=None,
        prompts=None
    )
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="med-aider2-emr-server",
                server_version="1.0.0",
                capabilities=capabilities
            )
        )


def test_mcp_server():
    """测试MCP服务器功能"""
    print("🧪 测试MCP服务器...")
    
    # 测试EMR服务器功能
    emr_server = MCPEMRServer()
    print(f"✅ EMR服务器初始化成功，加载了 {len(emr_server.patient_records)} 个患者记录")
    
    # 测试获取患者记录
