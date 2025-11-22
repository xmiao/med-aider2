"""
MCP工具模块 - 支持EMR系统数据访问

提供模拟的EMR系统API调用，包括：
- 患者病历查询
- EMR页面状态获取
- 实验室结果查询
- 药物信息查询

此模块遵循MCP (Model Context Protocol) 标准，提供标准化的工具接口，
支持与MCP客户端和服务器进行交互。

版本: 1.0.0
作者: EMR系统开发团队
创建时间: 2025-11-22
"""

import json
import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

# 导入MCP相关模块
from mcp.server import Server, NotificationOptions
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server

# 配置日志记录器
logger = logging.getLogger(__name__)

# 创建MCP服务器实例
app = Server("emr_sys")


class EMRTools:
    """
    EMR系统工具类
    
    提供EMR系统相关的数据访问和操作工具，遵循MCP协议标准。
    支持患者记录管理、页面上下文获取、症状搜索等功能。
    
    Attributes:
        data_dir (str): 患者数据文件目录路径
        patient_records (Dict[str, Any]): 患者记录缓存字典
    """
    
    def __init__(self, data_dir: str = "emr_sys/data/patient_records"):
        """
        初始化EMR工具实例
        
        Args:
            data_dir: 患者数据文件目录路径，默认为 'emr_sys/data/patient_records'
        """
        self.data_dir = data_dir
        self.patient_records: Dict[str, Any] = {}
        self._load_patient_records()

    @app.call_tool()
    def _load_patient_records(self) -> None:
        """
        加载患者病历数据
        
        从指定目录加载所有JSON格式的患者记录文件，
        并将数据缓存到内存中供后续查询使用。
        
        Raises:
            FileNotFoundError: 当数据目录不存在时
            JSONDecodeError: 当JSON文件格式错误时
            Exception: 其他文件读取或解析错误
        """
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

    @app.call_tool()
    def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者完整病历
        
        根据患者ID查询完整的病历信息，包括基本信息、当前就诊情况、
        病史、评估和治疗计划等。
        
        Args:
            patient_id: 患者唯一标识符，字符串类型
            
        Returns:
            Dict[str, Any]: 包含以下字段的字典：
                - success (bool): 操作是否成功
                - patient_id (str): 患者ID
                - record (Dict): 患者完整病历数据
                - timestamp (str): 查询时间戳
                - source (str): 数据来源标识
                - error (str, optional): 错误信息（仅当success为False时）
                - available_patients (List[str], optional): 可用患者列表（仅当success为False时）
                
        Example:
            >>> result = get_patient_record("P001")
            >>> print(result["success"])
            True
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

    @app.call_tool()
    def get_emr_page_context(self, patient_id: str, page_type: str = "current") -> Dict[str, Any]:
        """
        获取EMR页面上下文信息
        
        根据页面类型返回不同的EMR页面上下文信息，支持概览、实验室、
        药物管理等不同页面的数据获取。
        
        Args:
            patient_id: 患者唯一标识符，字符串类型
            page_type: 页面类型，可选值：
                - "current": 当前页面（默认）
                - "overview": 患者概览页面
                - "labs": 实验室结果页面
                - "medications": 药物管理页面
            
        Returns:
            Dict[str, Any]: 包含以下字段的字典：
                - success (bool): 操作是否成功
                - patient_id (str): 患者ID
                - page_type (str): 请求的页面类型
                - context (Dict): 页面上下文信息
                - timestamp (str): 查询时间戳
                - source (str): 数据来源标识
                - error (str, optional): 错误信息（仅当success为False时）
                - available_patients (List[str], optional): 可用患者列表（仅当success为False时）
                
        Raises:
            ValueError: 当page_type参数无效时
            
        Example:
            >>> result = get_emr_page_context("P001", "overview")
            >>> print(result["context"]["current_page"])
            "患者概览"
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

    @app.call_tool()
    def search_patients_by_symptoms(self, symptoms: List[str]) -> Dict[str, Any]:
        """
        根据症状搜索患者
        
        在患者记录中搜索包含指定症状的患者，返回匹配的患者列表。
        支持模糊匹配和多个症状同时搜索。
        
        Args:
            symptoms: 症状列表，每个症状为字符串类型
            
        Returns:
            Dict[str, Any]: 包含以下字段的字典：
                - success (bool): 操作是否成功
                - search_symptoms (List[str]): 搜索的症状列表
                - matched_patients (List[Dict]): 匹配的患者列表，每个患者包含：
                    - patient_id (str): 患者ID
                    - name (str): 患者姓名
                    - age (int): 患者年龄
                    - gender (str): 患者性别
                    - chief_complaint (str): 主诉
                    - matched_symptoms (List[str]): 匹配的症状列表
                    - primary_diagnosis (str): 主要诊断
                - total_matches (int): 匹配患者总数
                - timestamp (str): 搜索时间戳
                
        Example:
            >>> result = search_patients_by_symptoms(["咳嗽", "发热"])
            >>> print(result["total_matches"])
            2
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

    @app.call_tool()
    def get_medical_history(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者详细病史
        
        查询患者的详细病史信息，包括慢性疾病、过敏史、手术史、
        长期用药等医疗历史记录。
        
        Args:
            patient_id: 患者唯一标识符，字符串类型
            
        Returns:
            Dict[str, Any]: 包含以下字段的字典：
                - success (bool): 操作是否成功
                - patient_id (str): 患者ID
                - medical_history (Dict): 详细病史信息
                - summary (str): 病史摘要
                - timestamp (str): 查询时间戳
                - error (str, optional): 错误信息（仅当success为False时）
                - available_patients (List[str], optional): 可用患者列表（仅当success为False时）
                
        Example:
            >>> result = get_medical_history("P001")
            >>> print(result["summary"])
            "慢性疾病: 高血压, 糖尿病; 过敏史: 青霉素"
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

    @app.call_tool()
    def get_treatment_plan(self, patient_id: str) -> Dict[str, Any]:
        """
        获取患者治疗计划
        
        查询患者的治疗计划和评估信息，包括药物治疗方案、
        治疗程序和治疗依从性风险评估。
        
        Args:
            patient_id: 患者唯一标识符，字符串类型
            
        Returns:
            Dict[str, Any]: 包含以下字段的字典：
                - success (bool): 操作是否成功
                - patient_id (str): 患者ID
                - treatment_plan (Dict): 治疗计划信息
                - assessment (Dict): 评估信息
                - compliance_risk (str): 依从性风险评估
                - timestamp (str): 查询时间戳
                - error (str, optional): 错误信息（仅当success为False时）
                - available_patients (List[str], optional): 可用患者列表（仅当success为False时）
                
        Example:
            >>> result = get_treatment_plan("P001")
            >>> print(result["compliance_risk"])
            "中等风险"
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
        """
        获取活跃警报
        
        分析患者记录中的生命体征和实验室结果，识别需要关注的异常情况，
        生成相应的医疗警报。
        
        Args:
            patient_record: 患者记录字典
            
        Returns:
            List[str]: 活跃警报列表，每个警报为描述性字符串
            
        Example:
            >>> alerts = _get_active_alerts(patient_record)
            >>> print(alerts)
            ["高血压警报", "心动过速警报"]
        """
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
        """
        获取待完成的检查
        
        检查患者记录中标记为待报告或待完成的实验室检查项目。
        
        Args:
            patient_record: 患者记录字典
            
        Returns:
            List[str]: 待完成检查项目名称列表
            
        Example:
            >>> pending = _get_pending_tests(patient_record)
            >>> print(pending)
            ["血常规", "肝功能"]
        """
        pending_tests = []
        lab_results = patient_record.get('current_visit', {}).get('lab_results', {})

        # 检查是否有待报告的检查
        for test_name, test_result in lab_results.items():
            if test_result == "待报告" or "pending" in str(test_result).lower():
                pending_tests.append(test_name)

        return pending_tests

    def _analyze_lab_trends(self, patient_record: Dict) -> Dict[str, Any]:
        """
        分析实验室趋势
        
        分析患者实验室结果的趋势变化，识别异常模式和潜在问题。
        
        Args:
            patient_record: 患者记录字典
            
        Returns:
            Dict[str, Any]: 实验室趋势分析结果，键为检查项目，值为趋势描述
            
        Example:
            >>> trends = _analyze_lab_trends(patient_record)
            >>> print(trends["wbc"])
            "升高(可能感染)"
        """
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
        """
        总结病史信息
        
        将详细的病史信息转换为简洁的文本摘要，便于快速了解患者病史。
        
        Args:
            medical_history: 病史信息字典
            
        Returns:
            str: 病史摘要文本
            
        Example:
            >>> summary = _summarize_medical_history(medical_history)
            >>> print(summary)
            "慢性疾病: 高血压, 糖尿病; 过敏史: 青霉素; 手术史: 阑尾切除术"
        """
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
        """
        评估治疗依从性风险
        
        根据治疗计划的复杂程度评估患者依从性风险，
        考虑药物数量和治疗程序的复杂度。
        
        Args:
            treatment_plan: 治疗计划字典
            
        Returns:
            str: 依从性风险评估结果，可能值为：
                - "低风险": 简单治疗方案
                - "中等风险": 中等复杂度治疗方案
                - "高风险(复杂治疗方案)": 复杂治疗方案
                
        Example:
            >>> risk = _assess_compliance_risk(treatment_plan)
            >>> print(risk)
            "中等风险"
        """
        medications = treatment_plan.get('medications', [])
        procedures = treatment_plan.get('procedures', [])

        complexity_score = len(medications) + len(procedures)

        if complexity_score >= 5:
            return "高风险(复杂治疗方案)"
        elif complexity_score >= 3:
            return "中等风险"
        else:
            return "低风险"

    def get_available_patients(self) -> List[str]:
        """
        获取可用的患者列表
        
        返回当前已加载的所有患者ID列表，用于客户端选择患者。
        
        Returns:
            List[str]: 可用患者ID列表
            
        Example:
            >>> patients = get_available_patients()
            >>> print(patients)
            ["P001", "P002", "P003"]
        """
        return list(self.patient_records.keys())


# 创建全局EMR工具实例
mcp_tools = EMRTools()


def call_mcp_tool(tool_name: str, **kwargs) -> Dict[str, Any]:
    """
    调用MCP工具
    
    此函数模拟 @app.call_tool() 装饰器的功能，提供统一的工具调用接口。
    支持所有在 @app.list_tools() 中定义的工具。
    
    Args:
        tool_name: 工具名称，支持的工具有：
            - "get_patient_record": 获取患者完整病历
            - "get_emr_page_context": 获取EMR页面上下文信息
            - "search_patients_by_symptoms": 根据症状搜索患者
            - "get_medical_history": 获取患者详细病史
            - "get_treatment_plan": 获取患者治疗计划
        **kwargs: 工具参数，具体参数取决于调用的工具
        
    Returns:
        Dict[str, Any]: 工具调用结果，包含success字段表示操作是否成功
        
    Raises:
        ValueError: 当tool_name参数无效时
        
    Example:
        >>> result = call_mcp_tool("get_patient_record", patient_id="P001")
        >>> print(result["success"])
        True
        
        >>> result = call_mcp_tool("search_patients_by_symptoms", symptoms=["咳嗽", "发热"])
        >>> print(result["total_matches"])
        2
    """
    try:
        if tool_name == "get_patient_record":
            return mcp_tools.get_patient_record(kwargs.get('patient_id'))
        elif tool_name == "get_emr_page_context":
            return mcp_tools.get_emr_page_context(
                kwargs.get('patient_id'),
                kwargs.get('page_type', 'current')
            )
        elif tool_name == "search_patients_by_symptoms":
            return mcp_tools.search_patients_by_symptoms(kwargs.get('symptoms', []))
        elif tool_name == "get_medical_history":
            return mcp_tools.get_medical_history(kwargs.get('patient_id'))
        elif tool_name == "get_treatment_plan":
            return mcp_tools.get_treatment_plan(kwargs.get('patient_id'))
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
        logger.error(f"MCP工具调用失败 {tool_name}: {str(e)}")
        return {
            "success": False,
            "error": f"工具调用异常: {str(e)}"
        }


# 导出工具列表函数，供MCP服务器使用
@app.list_tools()
async def list_tools() -> List[Tool]:
    """
    列出所有可用的MCP工具
    
    返回EMR系统提供的所有工具列表，供MCP客户端发现和使用。
    
    Returns:
        List[Tool]: MCP工具列表，每个工具包含名称、描述和输入模式
        
    Example:
        >>> tools = await list_tools()
        >>> print([tool.name for tool in tools])
        ['get_patient_record', 'get_emr_page_context', ...]
    """
    return [
        Tool(
            name="get_patient_record",
            description="获取患者完整病历信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者唯一标识符"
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
                        "description": "患者唯一标识符"
                    },
                    "page_type": {
                        "type": "string",
                        "description": "页面类型 (current, overview, labs, medications)",
                        "enum": ["current", "overview", "labs", "medications"],
                        "default": "current"
                    }
                },
                "required": ["patient_id"]
            }
        ),
        Tool(
            name="search_patients_by_symptoms",
            description="根据症状搜索患者",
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
            description="获取患者详细病史",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_id": {
                        "type": "string",
                        "description": "患者唯一标识符"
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
                        "description": "患者唯一标识符"
                    }
                },
                "required": ["patient_id"]
            }
        )
    ]


if __name__ == "__main__":
    """
    模块测试入口点
    
    当直接运行此模块时，会执行简单的功能测试，
    验证工具的基本功能是否正常。
    """
    import asyncio
    
    async def test_tools():
        """测试所有工具功能"""
        print("=== EMR MCP工具模块测试 ===")
        
        # 测试工具列表
        tools = await list_tools()
        print(f"可用工具数量: {len(tools)}")
        for tool in tools:
            print(f"  - {tool.name}: {tool.description}")
        
        # 测试患者记录加载
        print(f"\n已加载患者数量: {len(mcp_tools.patient_records)}")
        available_patients = mcp_tools.get_available_patients()
        print(f"可用患者: {available_patients}")
        
        if available_patients:
            # 测试获取患者记录
            patient_id = available_patients[0]
            result = mcp_tools.get_patient_record(patient_id)
            print(f"\n获取患者记录测试: {result['success']}")
            
            # 测试获取EMR页面上下文
            context_result = mcp_tools.get_emr_page_context(patient_id, "overview")
            print(f"获取页面上下文测试: {context_result['success']}")
    
    # 运行测试
    asyncio.run(test_tools())
