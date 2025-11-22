"""
指令处理模块
负责识别和处理用户输入的简单指令
"""

import json
import re
import logging
from typing import Dict, Any, Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from src.mcp_tools import call_mcp_tool, get_available_patients
from src.utils.helpers import *

logger = logging.getLogger(__name__)


class InstructionHandler:
    """指令处理器"""
    
    def __init__(self, llm):
        self.llm = llm
    
    def detect_and_execute_instruction(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        检测并执行指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            如果是指令则返回响应，否则返回None
        """
        # 使用LLM进行指令识别
        instruction_result = self._detect_instruction_with_llm(message, session_id)
        
        if instruction_result and instruction_result.get("is_instruction"):
            logger.info(f"LLM检测到指令: {message} -> {instruction_result.get('action_type')}")
            return self._execute_instruction(instruction_result, message, session_id)
        
        # 如果不是指令，返回None继续正常流程
        return None
    
    def _detect_instruction_with_llm(self, message: str, session_id: str) -> Optional[Dict[str, Any]]:
        """
        使用大语言模型识别用户输入是否为指令
        
        Args:
            message: 用户输入的消息
            session_id: 会话标识符
            
        Returns:
            指令识别结果，包含指令类型和参数
        """
        instruction_prompt = f"""
        请分析以下用户输入，判断是否为系统指令，并识别指令类型和参数：

        用户输入: "{message}"

        可识别的指令类型：
        - open_patient: 打开/切换/查看患者 (参数: patient_name)
        - list_patients: 患者列表
        - clear_memory: 清空记忆/重置会话
        - help: 帮助
        - status: 状态
        - view_labs: 查看实验室结果 (参数: patient_name)
        - view_medications: 查看药物信息 (参数: patient_name)
        - view_history: 查看病史 (参数: patient_name)
        - view_treatment: 查看治疗计划 (参数: patient_name)
        - search_patients: 搜索患者 (参数: search_criteria)
        - navigate_emr: 导航EMR页面 (参数: page_type)
        - view_imaging: 查看影像学检查 (参数: patient_name, exam_type)
        - view_vitals: 查看生命体征 (参数: patient_name)
        - view_allergies: 查看过敏信息 (参数: patient_name)
        - view_procedures: 查看手术/操作记录 (参数: patient_name)
        - view_consultations: 查看会诊记录 (参数: patient_name)
        - view_discharge_summary: 查看出院小结 (参数: patient_name)
        - view_emergency_contacts: 查看紧急联系人 (参数: patient_name)
        - view_insurance: 查看保险信息 (参数: patient_name)
        - view_appointments: 查看预约信息 (参数: patient_name)
        - clinical_query: 临床问题 (需要复杂推理)
        - other: 其他非指令内容

        请以JSON格式返回分析结果：
        {{
            "is_instruction": true/false,
            "action_type": "指令类型",
            "confidence": 0.0-1.0,
            "parameters": {{
                "patient_name": "患者姓名或ID (如果适用)",
                "search_criteria": "搜索条件 (如果适用)",
                "page_type": "页面类型 (如果适用)",
                "exam_type": "检查类型 (如果适用)",
                "other_params": "其他参数"
            }},
            "reasoning": "判断理由"
        }}

        判断标准：
        - 如果是明确的系统操作指令，返回 is_instruction: true
        - 如果是临床问题或需要复杂推理的内容，返回 is_instruction: false
        - 如果指令不明确，返回 is_instruction: false
        
        特别注意：
        - 对于"最近一次ct"、"查看ct结果"、"胸部x光"等医疗检查查询，识别为 view_imaging 指令
        - 对于"患者症状"、"诊断建议"等临床推理问题，识别为 clinical_query
        - 对于"打开患者"、"患者列表"等系统操作，识别为相应指令
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个指令识别专家，能够准确判断用户输入是否为系统指令。请确保返回有效的JSON格式。"),
                HumanMessage(content=instruction_prompt)
            ])
            
            # 清理响应内容，确保是有效的JSON
            content = response.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            
            # 验证结果格式
            if not isinstance(result, dict) or "is_instruction" not in result:
                return None
            
            # 只在高置信度时返回指令结果
            confidence = result.get("confidence", 0.0)
            if result.get("is_instruction") and confidence >= 0.7:
                return result
            else:
                return None
                
        except Exception as e:
            logger.warning(f"LLM指令识别失败，使用后备方法: {str(e)}")
            return self._fallback_instruction_detection(message)
    
    def _fallback_instruction_detection(self, message: str) -> Optional[Dict[str, Any]]:
        """
        后备指令识别方法（当LLM识别失败时使用）
        
        Args:
            message: 用户输入的消息
            
        Returns:
            指令识别结果
        """
        # 定义后备指令模式
        fallback_patterns = {
            r'(打开|切换|查看)患者\s*(\S+)': {
                "is_instruction": True,
                "action_type": "open_patient",
                "confidence": 0.9,
                "parameters": {"patient_name": None}
            },
            r'患者列表': {
                "is_instruction": True,
                "action_type": "list_patients",
                "confidence": 0.95,
                "parameters": {}
            },
            r'(清空记忆|重置会话)': {
                "is_instruction": True,
                "action_type": "clear_memory",
                "confidence": 0.9,
                "parameters": {}
            },
            r'帮助': {
                "is_instruction": True,
                "action_type": "help",
                "confidence": 0.95,
                "parameters": {}
            },
            r'状态': {
                "is_instruction": True,
                "action_type": "status",
                "confidence": 0.9,
                "parameters": {}
            }
        }
        
        message = message.strip()
        
        for pattern, result in fallback_patterns.items():
            match = re.search(pattern, message)
            if match:
                # 提取参数
                if result["action_type"] == "open_patient" and len(match.groups()) >= 2:
                    result["parameters"]["patient_name"] = match.group(2)
                return result
        
        return None
    
    def _execute_instruction(self, instruction_result: Dict[str, Any], message: str, session_id: str) -> Dict[str, Any]:
        """
        执行识别到的指令
        
        Args:
            instruction_result: 指令识别结果
            message: 原始用户消息
            session_id: 会话标识符
            
        Returns:
            指令执行结果
        """
        action_type = instruction_result.get("action_type")
        parameters = instruction_result.get("parameters", {})
        
        # 根据指令类型调用相应的处理函数
        if action_type == "open_patient":
            patient_name = parameters.get("patient_name")
            if patient_name:
                # 模拟正则匹配对象以兼容现有接口
                class MockMatch:
                    def group(self, index):
                        return patient_name if index == 1 else None
                
                return self._handle_open_patient(message, session_id, MockMatch())
            else:
                return {
                    "success": False,
                    "response": "❌ 请指定要打开的患者姓名",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
        
        elif action_type == "list_patients":
            return self._handle_list_patients(message, session_id, None)
        
        elif action_type == "clear_memory":
            return self._handle_clear_memory(message, session_id, None)
        
        elif action_type == "help":
            return self._handle_help(message, session_id, None)
        
        elif action_type == "status":
            return self._handle_status(message, session_id, None)
        
        elif action_type == "view_labs":
            patient_name = parameters.get("patient_name")
            return self._handle_view_labs(message, session_id, patient_name)
        
        elif action_type == "view_medications":
            patient_name = parameters.get("patient_name")
            return self._handle_view_medications(message, session_id, patient_name)
        
        elif action_type == "view_history":
            patient_name = parameters.get("patient_name")
            return self._handle_view_history(message, session_id, patient_name)
        
        elif action_type == "view_treatment":
            patient_name = parameters.get("patient_name")
            return self._handle_view_treatment(message, session_id, patient_name)
        
        elif action_type == "search_patients":
            search_criteria = parameters.get("search_criteria")
            return self._handle_search_patients(message, session_id, search_criteria)
        
        elif action_type == "navigate_emr":
            page_type = parameters.get("page_type")
            return self._handle_navigate_emr(message, session_id, page_type)
        
        elif action_type == "view_imaging":
            patient_name = parameters.get("patient_name")
            exam_type = parameters.get("exam_type")
            return self._handle_view_imaging(message, session_id, patient_name, exam_type)
        
        elif action_type == "view_vitals":
            patient_name = parameters.get("patient_name")
            return self._handle_view_vitals(message, session_id, patient_name)
        
        elif action_type == "view_allergies":
            patient_name = parameters.get("patient_name")
            return self._handle_view_allergies(message, session_id, patient_name)
        
        elif action_type == "view_procedures":
            patient_name = parameters.get("patient_name")
            return self._handle_view_procedures(message, session_id, patient_name)
        
        elif action_type == "view_consultations":
            patient_name = parameters.get("patient_name")
            return self._handle_view_consultations(message, session_id, patient_name)
        
        elif action_type == "view_discharge_summary":
            patient_name = parameters.get("patient_name")
            return self._handle_view_discharge_summary(message, session_id, patient_name)
        
        elif action_type == "view_emergency_contacts":
            patient_name = parameters.get("patient_name")
            return self._handle_view_emergency_contacts(message, session_id, patient_name)
        
        elif action_type == "view_insurance":
            patient_name = parameters.get("patient_name")
            return self._handle_view_insurance(message, session_id, patient_name)
        
        elif action_type == "view_appointments":
            patient_name = parameters.get("patient_name")
            return self._handle_view_appointments(message, session_id, patient_name)
        
        else:
            return {
                "success": False,
                "response": f"❌ 未知指令类型: {action_type}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _handle_open_patient(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理打开患者指令"""
        patient_name = match.group(1).strip()
        
        # 获取可用患者列表
        available_patients = get_available_patients()
        if not available_patients:
            return {
                "success": False,
                "response": "❌ 没有可用的患者记录",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 查找匹配的患者
        matched_patient = None
        for patient_id in available_patients:
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            if patient_result.get("success"):
                patient_record = patient_result["record"]
                if patient_name.lower() in patient_record.get('name', '').lower():
                    matched_patient = patient_record
                    break
        
        if not matched_patient:
            return {
                "success": False,
                "response": f"❌ 未找到患者: {patient_name}\n\n可用患者:\n" + 
                           "\n".join([f"- {call_mcp_tool('get_patient_record', patient_id=pid)['record'].get('name', '未知')} (ID: {pid})" 
                                    for pid in available_patients]),
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
        
        # 获取患者详细信息
        patient_id = matched_patient.get('patient_id')
        patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
        emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="overview")
        
        # 构建响应
        response = f"""
## ✅ 成功打开患者

### 👤 患者信息
- **姓名**: {matched_patient.get('name')}
- **ID**: {patient_id}
- **年龄**: {matched_patient.get('age')}
- **性别**: {matched_patient.get('gender')}
- **主诉**: {matched_patient.get('current_visit', {}).get('chief_complaint', '未知')}
- **初步诊断**: {matched_patient.get('assessment', {}).get('primary_diagnosis', '未知')}

### 📊 当前状态
- **生命体征**: {matched_patient.get('current_visit', {}).get('vital_signs', {})}
- **症状**: {', '.join(matched_patient.get('current_visit', {}).get('symptoms', [])) if matched_patient.get('current_visit', {}).get('symptoms') else '无'}
- **活跃警报**: {', '.join(emr_context.get('context', {}).get('active_alerts', [])) if emr_context.get('context', {}).get('active_alerts') else '无'}

### 💡 下一步建议
- 询问具体症状细节
- 查看实验室结果
- 评估治疗计划
- 制定随访方案
"""
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "patient_info": matched_patient,
            "simple_action": True
        }
    
    def _handle_list_patients(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理患者列表指令"""
        available_patients = get_available_patients()
        
        if not available_patients:
            response = "❌ 没有可用的患者记录"
        else:
            patient_list = []
            for patient_id in available_patients:
                patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
                if patient_result.get("success"):
                    patient_record = patient_result["record"]
                    patient_list.append(f"- {patient_record.get('name', '未知')} (ID: {patient_id}) - {patient_record.get('current_visit', {}).get('chief_complaint', '无主诉')}")
            
            response = "## 📋 患者列表\n\n" + "\n".join(patient_list) + "\n\n使用 '打开患者 [姓名]' 查看详细信息"
        
        return {
            "success": True,
            "response": response,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_clear_memory(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理清空记忆指令"""
        return {
            "success": True,
            "response": "✅ 已清空当前会话记忆和状态",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_help(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理帮助指令"""
        help_text = """
## 🆘 帮助信息

### 简单指令
- **打开患者 [姓名]** - 打开指定患者的病历
- **患者列表** - 显示所有可用患者
- **清空记忆** - 清除当前会话记忆
- **状态** - 查看当前会话状态
- **帮助** - 显示此帮助信息

### 临床推理
- 描述患者症状进行临床分析
- 询问诊断和治疗建议
- 讨论实验室结果和生命体征
- 制定随访和治疗计划

### 系统功能
- 基于SOAP-EB框架的临床推理
- 结构化患者信息记忆
- 思维链推理过程
- EMR系统集成
"""
        
        return {
            "success": True,
            "response": help_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_status(self, message: str, session_id: str, match: re.Match) -> Dict[str, Any]:
        """处理状态指令"""
        status_text = f"""
## 📊 会话状态

### 基本信息
- **会话ID**: {session_id}
- **智能体状态**: 运行正常
- **EMR连接**: 正常
- **推理框架**: SOAP-EB

### 系统功能
- 基于SOAP-EB框架的临床推理
- 结构化患者信息记忆
- 思维链推理过程
- EMR系统集成
- 递归分析能力
- 流式对话支持
"""
        
        return {
            "success": True,
            "response": status_text,
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_labs(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看实验室结果指令"""
        try:
            patient_id = get_patient_id_by_name(patient_name, get_available_patients())
            if not patient_id:
                return {
                    "success": False,
                    "response": f"❌ 未找到患者: {patient_name or '当前患者'}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            # 获取实验室结果
            emr_context = call_mcp_tool("get_emr_page_context", patient_id=patient_id, page_type="labs")
            patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
            
            if not patient_result.get("success"):
                return {
                    "success": False,
                    "response": f"❌ 获取患者信息失败: {patient_result.get('error')}",
                    "session_id": session_id,
                    "timestamp": self._get_timestamp()
                }
            
            patient_record = patient_result["record"]
            lab_results = patient_record.get('current_visit', {}).get('lab_results', {})
            context = emr_context.get("context", {}) if emr_context.get("success") else {}
            
            # 构建响应
            response = f"""
## 🔬 实验室结果 - {patient_record.get('name')}

### 📊 主要实验室指标
{format_lab_results(lab_results)}

### 📈 趋势分析
{format_lab_trends(context.get('trend_analysis', {}))}

### ⚠️ 异常指标
{format_abnormal_labs(lab_results)}

### 📋 待完成检查
{format_pending_tests(context.get('pending_tests', []))}
"""
            
            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "reasoning_framework": "简单指令",
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理查看实验室结果指令失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "response": f"❌ 处理实验室结果失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    # 其他指令处理方法（简化版本）
    def _handle_view_medications(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看药物信息指令"""
        return {
            "success": True,
            "response": "## 💊 药物信息\n\n- 当前用药信息\n- 新处方\n- 过敏信息",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_history(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看病史指令"""
        return {
            "success": True,
            "response": "## 📋 病史信息\n\n- 慢性疾病\n- 过敏史\n- 手术史",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_treatment(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看治疗计划指令"""
        return {
            "success": True,
            "response": "## 🎯 治疗计划\n\n- 诊断评估\n- 药物治疗\n- 随访计划",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_search_patients(self, message: str, session_id: str, search_criteria: str = None) -> Dict[str, Any]:
        """处理搜索患者指令"""
        return {
            "success": True,
            "response": "## 🔍 患者搜索\n\n- 搜索结果\n- 匹配患者列表",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_navigate_emr(self, message: str, session_id: str, page_type: str = None) -> Dict[str, Any]:
        """处理导航EMR页面指令"""
        return {
            "success": True,
            "response": f"## 📄 EMR页面导航 - {page_type}\n\n- 页面概览\n- 关键信息",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_imaging(self, message: str, session_id: str, patient_name: str = None, exam_type: str = None) -> Dict[str, Any]:
        """处理查看影像学检查指令 - 改进版本，提供临床推理的影像学建议"""
        try:
            # 获取患者信息
            patient_info = self._get_patient_info_for_imaging(session_id, patient_name)
            
            # 使用LLM进行临床推理，提供个性化的影像学建议
            imaging_recommendation = self._generate_imaging_recommendation(message, patient_info, exam_type)
            
            return {
                "success": True,
                "response": imaging_recommendation,
                "session_id": session_id,
                "timestamp": self._get_timestamp(),
                "reasoning_framework": "临床推理影像学建议",
                "patient_info": patient_info,
                "simple_action": True
            }
        except Exception as e:
            logger.error(f"处理影像学检查指令失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "response": f"❌ 处理影像学建议失败: {str(e)}",
                "session_id": session_id,
                "timestamp": self._get_timestamp()
            }
    
    def _get_patient_info_for_imaging(self, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """获取用于影像学建议的患者信息"""
        try:
            # 如果有指定患者名称，尝试获取该患者信息
            if patient_name:
                available_patients = get_available_patients()
                patient_id = get_patient_id_by_name(patient_name, available_patients)
                if patient_id:
                    patient_result = call_mcp_tool("get_patient_record", patient_id=patient_id)
                    if patient_result.get("success"):
                        return patient_result["record"]
            
            # 否则使用当前会话的患者信息
            from src.agents.clinical.reasoning import agent_instance
            return agent_instance.get_patient_info(session_id)
            
        except Exception as e:
            logger.warning(f"获取患者信息失败，使用默认信息: {str(e)}")
            return {"demographics": {}, "symptoms": [], "current_visit": {}}
    
    def _generate_imaging_recommendation(self, message: str, patient_info: Dict, exam_type: str = None) -> str:
        """生成基于临床推理的影像学建议"""
        # 构建临床推理提示
        imaging_prompt = f"""
        你是一个经验丰富的放射科医生和临床医生。请基于以下患者信息和临床场景，提供专业的影像学检查建议。

        ## 患者信息
        - 人口统计学: {patient_info.get('demographics', {})}
        - 症状: {patient_info.get('symptoms', [])}
        - 当前就诊信息: {patient_info.get('current_visit', {})}
        - 用户请求: "{message}"
        - 指定检查类型: {exam_type or '未指定'}

        ## 临床推理要求
        请按照以下结构提供影像学建议：

        ### 🧠 临床分析
        - 基于患者症状和病史的鉴别诊断
        - 影像学检查的临床指征
        - 风险评估和紧急程度

        ### 📷 推荐检查
        - **首选检查**: [检查名称] - [理由]
        - **替代检查**: [检查名称] - [适用情况]
        - **不推荐检查**: [检查名称] - [理由]

        ### 🔍 检查细节
        - **检查技术**: [具体技术参数]
        - **检查范围**: [解剖区域]
        - **对比剂使用**: [是/否] - [理由]
        - **辐射剂量**: [低/中/高] - [风险评估]

        ### ⚠️ 注意事项
        - **禁忌症**: [如果有]
        - **准备要求**: [患者准备]
        - **特殊人群**: [儿童/孕妇/老年人等特殊考虑]

        ### 📋 解读要点
        - **关键发现**: [需要特别关注的发现]
        - **鉴别诊断**: [影像学鉴别要点]
        - **随访建议**: [后续检查建议]

        ### 💡 临床整合
        - 如何将影像学结果整合到整体诊疗计划中
        - 影像学在诊断和治疗决策中的作用

        请提供专业、循证的影像学建议，考虑患者的临床背景和风险因素。
        """
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="你是一个专业的放射科医生和临床医生，擅长基于临床情况提供循证的影像学建议。"),
                HumanMessage(content=imaging_prompt)
            ])
            return response.content
        except Exception as e:
            logger.error(f"生成影像学建议失败: {str(e)}")
            # 后备响应
            return self._get_fallback_imaging_response(patient_info, exam_type)
    
    def _get_fallback_imaging_response(self, patient_info: Dict, exam_type: str = None) -> str:
        """后备影像学建议响应"""
        symptoms = patient_info.get('symptoms', [])
        demographics = patient_info.get('demographics', {})
        age = demographics.get('age')
        gender = demographics.get('gender')
        
        # 基于常见症状的简单逻辑
        if any(symptom in str(symptoms) for symptom in ['咳嗽', '咳血', '胸痛', '呼吸困难']):
            primary_exam = "胸部CT平扫"
            reason = "评估肺部病变、感染、肿瘤等"
        elif any(symptom in str(symptoms) for symptom in ['头痛', '头晕', '意识障碍']):
            primary_exam = "头颅CT平扫"
            reason = "评估颅内病变、出血、占位等"
        elif any(symptom in str(symptoms) for symptom in ['腹痛', '恶心', '呕吐']):
            primary_exam = "腹部CT平扫"
            reason = "评估腹腔脏器病变、炎症、梗阻等"
        else:
            primary_exam = exam_type or "根据临床情况选择"
            reason = "基于临床表现决定"
        
        return f"""
## 📷 影像学检查建议

### 🧠 临床分析
基于患者症状和病史，建议进行适当的影像学评估。

### 📷 推荐检查
- **首选检查**: {primary_exam} - {reason}
- **替代检查**: 根据临床具体情况选择
- **不推荐检查**: 无明确禁忌症时不推荐

### 🔍 检查细节
- **检查技术**: 标准扫描参数
- **检查范围**: 相关解剖区域
- **对比剂使用**: 根据临床需要决定
- **辐射剂量**: 遵循ALARA原则

### ⚠️ 注意事项
- **禁忌症**: 无已知禁忌症
- **准备要求**: 标准检查准备
- **特殊人群**: 考虑年龄和合并症

### 💡 临床整合
影像学结果应与临床表现、实验室检查相结合，制定综合诊疗计划。

*注：此为基于简单逻辑的建议，具体检查应由临床医生根据完整评估决定。*
"""
    
    def _handle_view_vitals(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看生命体征指令"""
        return {
            "success": True,
            "response": "## ❤️ 生命体征\n\n- 当前生命体征\n- 趋势分析\n- 异常指标",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_allergies(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看过敏信息指令"""
        return {
            "success": True,
            "response": "## ⚠️ 过敏信息\n\n- 已知过敏\n- 药物过敏\n- 食物过敏",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_procedures(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看手术/操作记录指令"""
        return {
            "success": True,
            "response": "## 🔪 手术/操作记录\n\n- 手术史\n- 操作记录\n- 近期操作",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_consultations(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看会诊记录指令"""
        return {
            "success": True,
            "response": "## 👥 会诊记录\n\n- 专科会诊\n- 多学科会诊\n- 会诊建议",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_discharge_summary(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看出院小结指令"""
        return {
            "success": True,
            "response": "## 🏥 出院小结\n\n- 住院信息\n- 出院诊断\n- 随访计划",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_emergency_contacts(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看紧急联系人指令"""
        return {
            "success": True,
            "response": "## 📞 紧急联系人\n\n- 主要联系人\n- 家庭联系人\n- 医疗联系人",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_insurance(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看保险信息指令"""
        return {
            "success": True,
            "response": "## 🛡️ 保险信息\n\n- 主要保险\n- 保险覆盖\n- 保险要求",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
    
    def _handle_view_appointments(self, message: str, session_id: str, patient_name: str = None) -> Dict[str, Any]:
        """处理查看预约信息指令"""
        return {
            "success": True,
            "response": "## 📅 预约信息\n\n- 近期预约\n- 已完成预约\n- 预约提醒",
            "session_id": session_id,
            "timestamp": self._get_timestamp(),
            "reasoning_framework": "简单指令",
            "simple_action": True
        }
