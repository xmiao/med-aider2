"""
EMR 统一服务 - 合并版本
整合EMR HTTP服务、MCP工具和EMR业务逻辑的单一服务
"""

import argparse
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, List, Callable

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

logger = logging.getLogger(__name__)

# ==================== 配置常量 ====================

# 医学阈值配置
MEDICAL_THRESHOLDS = {
    "blood_pressure_high": 160,
    "blood_pressure_diastolic_high": 95,
    "heart_rate_tachycardia": 100,
    "wbc_high": 11.0,
    "wbc_low": 4.0,
    "crp_high": 10.0
}

# 安全配置
SECURITY_CONFIG = {
    "allowed_origins": [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ],
    "allowed_headers": ["Content-Type", "Authorization"],
    "allowed_methods": ["GET", "POST", "PUT", "DELETE"]
}

# ==================== 工具注册表系统 ====================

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


# ==================== EMR 业务逻辑类 ====================

class EMRService:
    """
    EMR业务逻辑类
    
    提供患者病历查询、EMR页面上下文获取、症状搜索等核心功能。
    使用工具注册表模式进行优化管理，提高代码可维护性和扩展性。
    """

    def __init__(self, data_dir: str = "emr_sys/data/patient_records"):
        """
        初始化EMR服务
        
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
        description="""根据患者ID获取患者完整病历信息。
        支持通过患者ID（如P001, P002, P005等）获取患者的信息。
        """,
        input_schema={
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID (例如: P001, P002, P005)。当用户说'打开 P005'或类似表达时，应该提取P005作为patient_id参数"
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
        description="在需要操作EMR时，获取EMR页面上下文信息。",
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

    @register_tool(
        name="get_consultation_template",
        description="获取会诊申请单模版",
        input_schema={
            "type": "object",
            "properties": {
                "template_type": {
                    "type": "string",
                    "description": "模版类型，目前仅支持'consultation'",
                    "default": "consultation"
                }
            },
            "required": []
        }
    )
    async def get_consultation_template(self, arguments: dict) -> str:
        """
        获取会诊申请单模版
        
        Args:
            arguments: 可包含template_type参数的字典
            
        Returns:
            会诊申请单模版的JSON字符串
        """
        template_path = "emr_sys/data/templates/会诊申请单模版.md"
        
        try:
            if not os.path.exists(template_path):
                return json.dumps({
                    "success": False,
                    "error": f"模版文件不存在: {template_path}"
                }, ensure_ascii=False)

            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()

            result = {
                "success": True,
                "template_type": "consultation",
                "template_name": "会诊申请单模版",
                "content": template_content,
                "timestamp": datetime.now().isoformat(),
                "message": "成功获取会诊申请单模版"
            }

            return json.dumps(result, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"读取会诊申请单模版失败: {str(e)}")
            return json.dumps({
                "success": False,
                "error": f"读取模版失败: {str(e)}"
            }, ensure_ascii=False)

    @register_tool(
        name="create_consultation",
        description="创建会诊申请单",
        input_schema={
            "type": "object",
            "properties": {
                "patient_id": {
                    "type": "string",
                    "description": "患者ID"
                },
                "consultation_department": {
                    "type": "string",
                    "description": "会诊科室"
                },
                "consultation_purpose": {
                    "type": "string",
                    "description": "会诊目的"
                },
                "clinical_summary": {
                    "type": "string",
                    "description": "病情摘要"
                },
                "preliminary_diagnosis": {
                    "type": "string",
                    "description": "初步诊断"
                },
                "requesting_doctor": {
                    "type": "string",
                    "description": "申请医生"
                },
                "requesting_department": {
                    "type": "string",
                    "description": "申请科室"
                }
            },
            "required": ["patient_id", "consultation_department", "consultation_purpose"]
        }
    )
    async def create_consultation(self, arguments: dict) -> str:
        """
        创建会诊申请单
        
        Args:
            arguments: 包含会诊申请单信息的字典
            
        Returns:
            会诊申请单创建结果的JSON字符串
        """
        try:
            patient_id = arguments.get("patient_id")
            consultation_department = arguments.get("consultation_department")
            consultation_purpose = arguments.get("consultation_purpose")
            clinical_summary = arguments.get("clinical_summary", "")
            preliminary_diagnosis = arguments.get("preliminary_diagnosis", "")
            requesting_doctor = arguments.get("requesting_doctor", "系统医生")
            requesting_department = arguments.get("requesting_department", "系统科室")

            # 验证患者存在
            if patient_id not in self.patient_records:
                return json.dumps({
                    "success": False,
                    "error": f"未找到患者记录: {patient_id}",
                    "available_patients": list(self.patient_records.keys())
                }, ensure_ascii=False)

            # 创建会诊申请单
            consultation_data = {
                "consultation_id": f"CONS-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "patient_id": patient_id,
                "patient_name": self.patient_records[patient_id].get("name", "未知"),
                "consultation_department": consultation_department,
                "consultation_purpose": consultation_purpose,
                "clinical_summary": clinical_summary,
                "preliminary_diagnosis": preliminary_diagnosis,
                "requesting_doctor": requesting_doctor,
                "requesting_department": requesting_department,
                "request_time": datetime.now().isoformat(),
                "status": "pending",
                "priority": "normal"
            }

            result = {
                "success": True,
                "consultation": consultation_data,
                "message": f"成功为患者 {self.patient_records[patient_id].get('name', '未知')} 创建会诊申请单",
                "consultation_id": consultation_data["consultation_id"],
                "timestamp": datetime.now().isoformat()
            }

            return json.dumps(result, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"创建会诊申请单失败: {str(e)}")
            return json.dumps({
                "success": False,
                "error": f"创建会诊申请单失败: {str(e)}"
            }, ensure_ascii=False)

    def _get_active_alerts(self, patient_record: Dict) -> List[str]:
        """获取活跃警报"""
        alerts = []

        # 检查生命体征异常
        vital_signs = patient_record.get('current_visit', {}).get('vital_signs', {})

        # 血压检查
        if vital_signs.get('blood_pressure'):
            bp = vital_signs['blood_pressure']
            try:
                # 解析血压值 (格式: "120/80 mmHg")
                if '/' in bp:
                    systolic, diastolic = bp.split('/')
                    systolic_value = int(systolic.strip().split()[0])
                    diastolic_value = int(diastolic.strip().split()[0])

                    if systolic_value >= MEDICAL_THRESHOLDS["blood_pressure_high"]:
                        alerts.append(f"高血压警报 (收缩压: {systolic_value})")
                    if diastolic_value >= MEDICAL_THRESHOLDS["blood_pressure_diastolic_high"]:
                        alerts.append(f"高血压警报 (舒张压: {diastolic_value})")
            except (ValueError, IndexError):
                logger.warning(f"无法解析血压值: {bp}")

        # 心率检查
        if vital_signs.get('heart_rate'):
            hr = vital_signs['heart_rate']
            try:
                hr_value = int(hr.split()[0])
                if hr_value > MEDICAL_THRESHOLDS["heart_rate_tachycardia"]:
                    alerts.append(f"心动过速警报 (心率: {hr_value})")
            except (ValueError, IndexError):
                logger.warning(f"无法解析心率值: {hr}")

        # 检查实验室结果异常
        lab_results = patient_record.get('current_visit', {}).get('lab_results', {})

        # 白细胞检查
        if lab_results.get('cbc', {}).get('wbc'):
            wbc = lab_results['cbc']['wbc']
            try:
                wbc_value = float(wbc.split()[0])
                if wbc_value > MEDICAL_THRESHOLDS["wbc_high"]:
                    alerts.append(f"白细胞升高警报 (WBC: {wbc_value})")
                elif wbc_value < MEDICAL_THRESHOLDS["wbc_low"]:
                    alerts.append(f"白细胞降低警报 (WBC: {wbc_value})")
            except (ValueError, IndexError):
                logger.warning(f"无法解析白细胞值: {wbc}")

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

        # 简单的趋势分析逻辑 - 使用配置常量
        if lab_results.get('cbc', {}).get('wbc'):
            wbc = lab_results['cbc']['wbc']
            try:
                wbc_value = float(wbc.split()[0])
                if wbc_value > MEDICAL_THRESHOLDS["wbc_high"]:
                    trends['wbc'] = f"升高(可能感染) - {wbc_value}"
                elif wbc_value < MEDICAL_THRESHOLDS["wbc_low"]:
                    trends['wbc'] = f"降低(需关注) - {wbc_value}"
                else:
                    trends['wbc'] = f"正常 - {wbc_value}"
            except (ValueError, IndexError):
                logger.warning(f"无法解析白细胞值: {wbc}")
                trends['wbc'] = "无法解析"

        if lab_results.get('crp'):
            crp = lab_results['crp']
            try:
                crp_value = float(crp.split()[0])
                if crp_value > MEDICAL_THRESHOLDS["crp_high"]:
                    trends['crp'] = f"升高(炎症反应) - {crp_value}"
                else:
                    trends['crp'] = f"正常 - {crp_value}"
            except (ValueError, IndexError):
                logger.warning(f"无法解析CRP值: {crp}")
                trends['crp'] = "无法解析"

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


# ==================== 请求/响应模型定义 ====================

class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str
    version: str
    patient_count: int
    mcp_connected: bool
    available_tools: int
    timestamp: str


class ToolCallRequest(BaseModel):
    """工具调用请求模型"""
    tool_name: str
    arguments: Dict[str, Any]


class ToolResponse(BaseModel):
    """工具调用响应模型"""
    success: bool
    result: str = None
    error: str = None


class ServiceInfoResponse(BaseModel):
    """服务信息响应模型"""
    service_name: str
    version: str
    endpoints: Dict[str, str]
    features: List[str]
    status: str
    timestamp: str


# ==================== 统一服务实现 ====================

class UnifiedEMRService:
    """统一的EMR服务类"""

    def __init__(self, data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0", port: int = 8001):
        """初始化统一服务"""
        self.data_dir = data_dir
        self.host = host
        self.port = port
        self.emr_service = EMRService(data_dir)
        self.app = self._create_app()

    def _create_app(self) -> FastAPI:
        """创建统一的FastAPI应用"""

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # 启动逻辑 - 在 yield 之前执行
            print("✅ EMR服务初始化完成")
            print(f"🔧 已注册 {len(TOOL_REGISTRY)} 个工具:")
            for name in TOOL_REGISTRY.keys():
                print(f"  - {name}")

            yield  # 此处应用开始运行并处理请求

            # 关闭逻辑 - 在 yield 之后执行（可选）
            print("🛑 EMR服务正在关闭...")

        app = FastAPI(
            title="EMR 统一服务",
            description="整合EMR系统和工具功能的单一服务",
            version="2.0.0",
            docs_url="/docs",
            redoc_url="/redoc",
            lifespan=lifespan
        )

        # 添加CORS中间件 - 改进安全性
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:8000",
                "http://127.0.0.1:8000"
            ],  # 限制允许的来源
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Content-Type", "Authorization"],
        )

        # 注册路由
        self._register_routes(app)

        return app

    def _register_routes(self, app: FastAPI):
        """注册API路由"""

        # ==================== 统一服务端点 ====================

        @app.get("/", response_model=ServiceInfoResponse)
        async def root():
            """统一服务根端点"""
            return ServiceInfoResponse(
                service_name="EMR 统一服务",
                version="2.0.0",
                endpoints={
                    "health": "/health",
                    "emr_patients": "/emr/patients",
                    "mcp_tools": "/mcp/tools",
                    "service_info": "/info"
                },
                features=[
                    "EMR系统管理",
                    "工具网关",
                    "患者数据查询",
                    "临床决策支持"
                ],
                status="running",
                timestamp=datetime.now().isoformat()
            )

        @app.get("/health", response_model=HealthResponse)
        async def health_check():
            """统一健康检查端点"""
            # 检查工具注册状态
            tool_count = len(TOOL_REGISTRY)
            patient_count = len(self.emr_service.patient_records)

            # 系统状态
            overall_status = "healthy" if tool_count > 0 else "degraded"

            return HealthResponse(
                status=overall_status,
                version="2.0.0",
                patient_count=patient_count,
                mcp_connected=True,  # 现在直接集成，总是连接
                available_tools=tool_count,
                timestamp=datetime.now().isoformat()
            )

        @app.get("/info")
        async def service_info():
            """获取详细服务信息"""
            emr_info = {
                "service": "EMR Service",
                "host": self.host,
                "port": self.port,
                "data_dir": self.data_dir,
                "patient_count": len(self.emr_service.patient_records)
            }

            tools_info = {
                "service": "Tool Gateway",
                "available": True,
                "tools_count": len(TOOL_REGISTRY)
            }

            return {
                "service_name": "EMR Unified Service",
                "version": "2.0.0",
                "components": {
                    "emr": emr_info,
                    "tools": tools_info
                },
                "status": "running",
                "timestamp": datetime.now().isoformat()
            }

        # ==================== 工具服务端点 ====================

        @app.get("/mcp/tools")
        async def get_tools():
            """获取所有可用工具的列表"""
            if not TOOL_REGISTRY:
                raise HTTPException(status_code=503, detail="工具注册表为空")

            return {
                "tools": [
                    {
                        "name": tool_info["name"],
                        "description": tool_info["description"],
                        "parameters": tool_info["input_schema"]
                    }
                    for tool_info in TOOL_REGISTRY.values()
                ],
                "count": len(TOOL_REGISTRY),
                "available": True
            }

        @app.post("/mcp/call_tool", response_model=ToolResponse)
        async def call_tool(request: ToolCallRequest):
            """调用指定的工具"""
            if not TOOL_REGISTRY:
                raise HTTPException(status_code=503, detail="工具注册表为空")

            # 验证工具是否存在
            if request.tool_name not in TOOL_REGISTRY:
                msg = f"工具 '{request.tool_name}' 不存在。可用工具: {list(TOOL_REGISTRY.keys())}"
                print(msg)
                raise HTTPException(
                    status_code=404,
                    detail=msg
                )

            try:
                # 调用工具处理函数 - 修复函数签名问题
                handler = TOOL_REGISTRY[request.tool_name]["handler"]
                # 检查函数签名，决定如何传递参数
                import inspect
                sig = inspect.signature(handler)
                if len(sig.parameters) == 1:
                    # 函数只需要arguments参数
                    result_text = await handler(request.arguments)
                else:
                    # 函数需要self和arguments参数
                    result_text = await handler(self.emr_service, request.arguments)

                return ToolResponse(success=True, result=result_text)

            except Exception as e:
                logger.error(f"工具调用失败 {request.tool_name}: {str(e)}")
                return ToolResponse(success=False, error=f"工具执行失败: {str(e)}")

        @app.get("/mcp/tool/{tool_name}")
        async def get_tool_info(tool_name: str):
            """获取特定工具的详细信息"""
            if not TOOL_REGISTRY:
                raise HTTPException(status_code=503, detail="工具注册表为空")

            if tool_name in TOOL_REGISTRY:
                return TOOL_REGISTRY[tool_name]

            raise HTTPException(
                status_code=404,
                detail=f"工具 '{tool_name}' 不存在"
            )

        # ==================== 集成端点 ====================

        @app.get("/integrated/patient-tools/{patient_id}")
        async def get_patient_with_tools(patient_id: str):
            """获取患者信息及可用工具"""
            try:
                # 获取患者信息
                patient_result = await self.emr_service.get_patient_record({"patient_id": patient_id})
                patient_data = json.loads(patient_result)

                # 获取可用工具
                tools_response = {
                    "tools": [
                        {
                            "name": tool_info["name"],
                            "description": tool_info["description"]
                        }
                        for tool_info in TOOL_REGISTRY.values()
                    ],
                    "available": True,
                    "tools_count": len(TOOL_REGISTRY)
                }

                return {
                    "patient": patient_data,
                    "available_tools": tools_response,
                    "integrated": True,
                    "timestamp": datetime.now().isoformat()
                }

            except Exception as e:
                raise HTTPException(status_code=500, detail=f"获取集成信息失败: {str(e)}")

    def run_sync(self):
        """同步运行统一服务"""
        logger = logging.getLogger(__name__)

        logger.info(f"🚀 启动EMR统一服务...")
        logger.info(f"🌐 服务地址: http://{self.host}:{self.port}")
        logger.info(f"📁 数据目录: {self.data_dir}")
        logger.info(f"🔧 已注册工具: {len(TOOL_REGISTRY)} 个")

        print("=" * 60)
        print("🏥 EMR 统一服务 (合并版本)")
        print("=" * 60)
        print(f"🌐 主服务地址: http://{self.host}:{self.port}")
        print(f"📁 数据目录: {self.data_dir}")
        print(f"🔧 已注册工具: {len(TOOL_REGISTRY)} 个")
        print("=" * 60)
        print("📋 主要端点:")
        print("  - GET /          - 服务信息")
        print("  - GET /health    - 健康检查")
        print("  - GET /info      - 详细服务信息")
        print("  - GET /emr/*     - EMR服务端点")
        print("  - GET /mcp/*     - 工具端点")
        print("  - GET /integrated/* - 集成端点")
        print("=" * 60)
        print("🛠️ 可用工具:")
        for name in TOOL_REGISTRY.keys():
            print(f"  - {name}")
        print("=" * 60)

        # 启动统一服务
        uvicorn.run(
            self.app,
            host=self.host,
            port=self.port,
            log_level="info"
        )


def create_unified_service(data_dir: str = "emr_sys/data/patient_records", host: str = "0.0.0.0",
                           port: int = 8001) -> UnifiedEMRService:
    """创建统一服务实例"""
    return UnifiedEMRService(data_dir=data_dir, host=host, port=port)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="EMR 服务启动器")
    parser.add_argument("--host", default="0.0.0.0", help="服务主机地址")
    parser.add_argument("--port", type=int, default=8001, help="服务端口")
    parser.add_argument("--data-dir", default="emr_sys/data/patient_records", help="患者数据目录")

    args = parser.parse_args()

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 创建并启动统一服务
    service = create_unified_service(
        data_dir=args.data_dir,
        host=args.host,
        port=args.port
    )

    service.run_sync()


if __name__ == "__main__":
    main()
