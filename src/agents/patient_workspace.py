"""
患者工作空间模块
提供灵活的患者数据管理，支持完整的数据空间更新和会话数据源集成
"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class PatientData:
    """患者数据结构"""
    patient_id: str
    name: str
    age: int
    gender: str
    medical_history: Dict[str, Any]
    current_visit: Dict[str, Any]
    assessment: Dict[str, Any]
    treatment_plan: Dict[str, Any]
    emr_context: Dict[str, Any]
    last_updated: str
    data_sources: List[str]


class PatientWorkspace:
    """
    患者工作空间管理类
    
    功能：
    - 在打开患者时，完整更新患者的数据空间
    - 在增加患者数据时，可以更新这个空间
    - 在会话时，患者的数据空间作为数据源来进行
    - 配合 langchain 使用，增强 reasoning_chain
    """

    def __init__(self, emr_client=None):
        """初始化患者工作空间"""
        self.emr_client = emr_client
        self.current_patient: Optional[PatientData] = None
        self.patient_cache: Dict[str, PatientData] = {}
        self.session_contexts: Dict[str, Dict[str, Any]] = {}
        
        # 数据源类型映射
        self.data_source_mapping = {
            "basic_info": ["patient_id", "name", "age", "gender"],
            "medical_history": ["medical_history"],
            "current_status": ["current_visit"],
            "assessment": ["assessment"],
            "treatment": ["treatment_plan"],
            "emr_context": ["emr_context"]
        }

    async def open_patient(self, patient_id: str, session_id: str = "default") -> Dict[str, Any]:
        """
        打开患者，完整更新患者的数据空间
        
        Args:
            patient_id: 患者ID
            session_id: 会话ID
            
        Returns:
            包含患者数据和操作结果的字典
        """
        logger.info(f"🔄 打开患者 {patient_id}，更新数据空间...")

        try:
            # 1. 从EMR获取患者记录
            patient_record = await self._fetch_patient_record(patient_id)
            if not patient_record:
                return {
                    "success": False,
                    "error": f"无法获取患者 {patient_id} 的记录",
                    "session_id": session_id
                }

            # 2. 构建患者数据结构
            patient_data = self._build_patient_data(patient_record)
            
            # 3. 更新当前患者和工作空间
            self.current_patient = patient_data
            self.patient_cache[patient_id] = patient_data
            
            # 4. 初始化会话上下文
            self._initialize_session_context(session_id, patient_data)
            
            # 5. 记录数据源
            data_sources = self._extract_data_sources(patient_data)
            
            # 6. 增强患者数据，添加临床推理支持
            await self._enhance_patient_data_for_clinical_reasoning(patient_data)
            
            logger.info(f"✅ 成功打开患者 {patient_id}，加载 {len(data_sources)} 个数据源")
            
            return {
                "success": True,
                "patient_id": patient_id,
                "patient_name": patient_data.name,
                "data_sources": data_sources,
                "last_updated": patient_data.last_updated,
                "session_id": session_id,
                "message": f"已成功打开患者 {patient_data.name} 的数据空间",
                "clinical_context": self._get_clinical_context_summary(patient_data)
            }

        except Exception as e:
            logger.error(f"❌ 打开患者 {patient_id} 失败: {e}")
            return {
                "success": False,
                "error": f"打开患者失败: {e}",
                "session_id": session_id
            }

    async def update_patient_data(self, patient_id: str, data_type: str, 
                                new_data: Dict[str, Any], session_id: str = "default") -> Dict[str, Any]:
        """
        更新患者数据，动态更新工作空间
        
        Args:
            patient_id: 患者ID
            data_type: 数据类型 (basic_info, medical_history, current_status, etc.)
            new_data: 新数据
            session_id: 会话ID
            
        Returns:
            更新结果
        """
        logger.info(f"🔄 更新患者 {patient_id} 的 {data_type} 数据...")

        try:
            # 检查患者是否已打开
            if patient_id not in self.patient_cache:
                return {
                    "success": False,
                    "error": f"患者 {patient_id} 未打开，请先打开患者",
                    "session_id": session_id
                }

            # 获取当前患者数据
            patient_data = self.patient_cache[patient_id]
            
            # 根据数据类型更新相应字段
            self._update_patient_field(patient_data, data_type, new_data)
            
            # 更新最后修改时间
            patient_data.last_updated = datetime.now().isoformat()
            
            # 如果是当前患者，也更新当前患者数据
            if self.current_patient and self.current_patient.patient_id == patient_id:
                self.current_patient = patient_data
            
            # 更新会话上下文
            self._update_session_context(session_id, data_type, new_data)
            
            logger.info(f"✅ 成功更新患者 {patient_id} 的 {data_type} 数据")
            
            return {
                "success": True,
                "patient_id": patient_id,
                "data_type": data_type,
                "last_updated": patient_data.last_updated,
                "session_id": session_id,
                "message": f"已成功更新患者 {patient_data.name} 的 {data_type} 数据"
            }

        except Exception as e:
            logger.error(f"❌ 更新患者 {patient_id} 的 {data_type} 数据失败: {e}")
            return {
                "success": False,
                "error": f"更新患者数据失败: {e}",
                "session_id": session_id
            }

    def get_patient_context(self, patient_id: str, context_type: str = "full") -> Dict[str, Any]:
        """
        获取患者上下文数据，用于会话数据源
        
        Args:
            patient_id: 患者ID
            context_type: 上下文类型 (full, basic, clinical, current)
            
        Returns:
            患者上下文数据
        """
        if patient_id not in self.patient_cache:
            return {"success": False, "error": f"患者 {patient_id} 未打开"}

        patient_data = self.patient_cache[patient_id]
        
        # 根据上下文类型返回不同的数据子集
        if context_type == "basic":
            return self._extract_basic_context(patient_data)
        elif context_type == "clinical":
            return self._extract_clinical_context(patient_data)
        elif context_type == "current":
            return self._extract_current_context(patient_data)
        else:  # full
            return self._extract_full_context(patient_data)

    def get_session_data_source(self, session_id: str = "default") -> Dict[str, Any]:
        """
        获取会话数据源，用于 reasoning_chain 集成
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话数据源
        """
        if session_id not in self.session_contexts:
            return {"success": False, "error": f"会话 {session_id} 未初始化"}

        session_context = self.session_contexts[session_id]
        current_patient = session_context.get("current_patient")
        
        if not current_patient:
            return {"success": False, "error": "当前会话没有打开的患者"}
        
        # 构建数据源格式，适合 langchain 使用
        data_source = {
            "patient_id": current_patient.patient_id,
            "patient_name": current_patient.name,
            "basic_info": self._extract_basic_context(current_patient),
            "clinical_data": self._extract_clinical_context(current_patient),
            "current_status": self._extract_current_context(current_patient),
            "data_sources": current_patient.data_sources,
            "last_updated": current_patient.last_updated
        }
        
        return {
            "success": True,
            "data_source": data_source,
            "session_id": session_id
        }

    def close_patient(self, patient_id: str, session_id: str = "default") -> Dict[str, Any]:
        """
        关闭患者，清理工作空间
        
        Args:
            patient_id: 患者ID
            session_id: 会话ID
            
        Returns:
            关闭结果
        """
        logger.info(f"🔒 关闭患者 {patient_id}...")

        try:
            if patient_id in self.patient_cache:
                patient_name = self.patient_cache[patient_id].name
                del self.patient_cache[patient_id]
                
                # 如果是当前患者，清空当前患者
                if self.current_patient and self.current_patient.patient_id == patient_id:
                    self.current_patient = None
                
                # 清理会话上下文
                if session_id in self.session_contexts:
                    session_context = self.session_contexts[session_id]
                    if session_context.get("current_patient_id") == patient_id:
                        session_context["current_patient"] = None
                        session_context["current_patient_id"] = None
                
                logger.info(f"✅ 成功关闭患者 {patient_id}")
                
                return {
                    "success": True,
                    "patient_id": patient_id,
                    "patient_name": patient_name,
                    "session_id": session_id,
                    "message": f"已关闭患者 {patient_name}"
                }
            else:
                return {
                    "success": False,
                    "error": f"患者 {patient_id} 未打开",
                    "session_id": session_id
                }

        except Exception as e:
            logger.error(f"❌ 关闭患者 {patient_id} 失败: {e}")
            return {
                "success": False,
                "error": f"关闭患者失败: {e}",
                "session_id": session_id
            }

    async def _fetch_patient_record(self, patient_id: str) -> Optional[Dict[str, Any]]:
        """从EMR获取患者记录"""
        if self.emr_client:
            try:
                result = await self.emr_client.get_patient_record(patient_id)
                if result.get("success"):
                    return result.get("record")
            except Exception as e:
                logger.error(f"❌ 从EMR获取患者 {patient_id} 记录失败: {e}")
        
        # 如果EMR客户端不可用或获取失败，尝试从本地文件加载
        return await self._load_patient_from_file(patient_id)

    async def _load_patient_from_file(self, patient_id: str) -> Optional[Dict[str, Any]]:
        """从本地文件加载患者记录"""
        try:
            # 尝试多种可能的文件路径
            possible_paths = [
                f"emr_sys/data/patient_records/patient_{patient_id[1:]}.json",  # P001 -> patient_001.json
                f"emr_sys/data/patient_records/{patient_id}.json",
                f"./emr_sys/data/patient_records/patient_{patient_id[1:]}.json",
                f"./emr_sys/data/patient_records/{patient_id}.json",
                f"../emr_sys/data/patient_records/patient_{patient_id[1:]}.json",
                f"../emr_sys/data/patient_records/{patient_id}.json",
                f"../../emr_sys/data/patient_records/patient_{patient_id[1:]}.json",
                f"../../emr_sys/data/patient_records/{patient_id}.json"
            ]
            
            for file_path in possible_paths:
                if os.path.exists(file_path):
                    with open(file_path, 'r', encoding='utf-8') as f:
                        logger.info(f"✅ 从文件加载患者记录: {file_path}")
                        return json.load(f)
            
            logger.warning(f"⚠️ 未找到患者 {patient_id} 的记录文件")
            return None
            
        except Exception as e:
            logger.error(f"❌ 从文件加载患者 {patient_id} 记录失败: {e}")
            return None

    def _build_patient_data(self, patient_record: Dict[str, Any]) -> PatientData:
        """构建患者数据结构"""
        return PatientData(
            patient_id=patient_record.get("patient_id", ""),
            name=patient_record.get("name", ""),
            age=patient_record.get("age", 0),
            gender=patient_record.get("gender", ""),
            medical_history=patient_record.get("medical_history", {}),
            current_visit=patient_record.get("current_visit", {}),
            assessment=patient_record.get("assessment", {}),
            treatment_plan=patient_record.get("treatment_plan", {}),
            emr_context=patient_record.get("emr_context", {}),
            last_updated=datetime.now().isoformat(),
            data_sources=self._extract_data_sources_from_record(patient_record)
        )

    def _extract_data_sources_from_record(self, patient_record: Dict[str, Any]) -> List[str]:
        """从患者记录中提取数据源"""
        data_sources = []
        
        if patient_record.get("patient_id"):
            data_sources.append("basic_info")
        if patient_record.get("medical_history"):
            data_sources.append("medical_history")
        if patient_record.get("current_visit"):
            data_sources.append("current_status")
        if patient_record.get("assessment"):
            data_sources.append("assessment")
        if patient_record.get("treatment_plan"):
            data_sources.append("treatment")
        if patient_record.get("emr_context"):
            data_sources.append("emr_context")
            
        return data_sources

    def _extract_data_sources(self, patient_data: PatientData) -> List[str]:
        """从患者数据中提取数据源"""
        return patient_data.data_sources

    def _initialize_session_context(self, session_id: str, patient_data: PatientData):
        """初始化会话上下文"""
        if session_id not in self.session_contexts:
            self.session_contexts[session_id] = {}
        
        self.session_contexts[session_id].update({
            "current_patient": patient_data,
            "current_patient_id": patient_data.patient_id,
            "last_accessed": datetime.now().isoformat(),
            "data_updates": []
        })

    def _update_session_context(self, session_id: str, data_type: str, new_data: Dict[str, Any]):
        """更新会话上下文"""
        if session_id in self.session_contexts:
            update_record = {
                "timestamp": datetime.now().isoformat(),
                "data_type": data_type,
                "new_data": new_data
            }
            self.session_contexts[session_id]["data_updates"].append(update_record)
            self.session_contexts[session_id]["last_accessed"] = datetime.now().isoformat()

    def _update_patient_field(self, patient_data: PatientData, data_type: str, new_data: Dict[str, Any]):
        """更新患者字段"""
        if data_type == "basic_info":
            patient_data.name = new_data.get("name", patient_data.name)
            patient_data.age = new_data.get("age", patient_data.age)
            patient_data.gender = new_data.get("gender", patient_data.gender)
        elif data_type == "medical_history":
            patient_data.medical_history.update(new_data)
        elif data_type == "current_status":
            patient_data.current_visit.update(new_data)
        elif data_type == "assessment":
            patient_data.assessment.update(new_data)
        elif data_type == "treatment":
            patient_data.treatment_plan.update(new_data)
        elif data_type == "emr_context":
            patient_data.emr_context.update(new_data)

    def _extract_basic_context(self, patient_data: PatientData) -> Dict[str, Any]:
        """提取基础上下文"""
        return {
            "patient_id": patient_data.patient_id,
            "name": patient_data.name,
            "age": patient_data.age,
            "gender": patient_data.gender
        }

    def _extract_clinical_context(self, patient_data: PatientData) -> Dict[str, Any]:
        """提取临床上下文"""
        return {
            "medical_history": patient_data.medical_history,
            "assessment": patient_data.assessment,
            "treatment_plan": patient_data.treatment_plan
        }

    def _extract_current_context(self, patient_data: PatientData) -> Dict[str, Any]:
        """提取当前状态上下文"""
        return {
            "current_visit": patient_data.current_visit,
            "emr_context": patient_data.emr_context
        }

    def _extract_full_context(self, patient_data: PatientData) -> Dict[str, Any]:
        """提取完整上下文"""
        return asdict(patient_data)

    def get_workspace_status(self) -> Dict[str, Any]:
        """获取工作空间状态"""
        return {
            "current_patient": self.current_patient.patient_id if self.current_patient else None,
            "cached_patients": list(self.patient_cache.keys()),
            "active_sessions": list(self.session_contexts.keys()),
            "total_patients": len(self.patient_cache)
        }

    async def _enhance_patient_data_for_clinical_reasoning(self, patient_data: PatientData):
        """
        为临床推理增强患者数据
        
        Args:
            patient_data: 患者数据
        """
        try:
            # 添加临床推理所需的增强信息
            enhanced_data = {
                "clinical_summary": self._generate_clinical_summary(patient_data),
                "risk_factors": self._extract_risk_factors(patient_data),
                "key_findings": self._extract_key_findings(patient_data),
                "consultation_needs": self._assess_consultation_needs(patient_data),
                "urgency_level": self._assess_urgency_level(patient_data),
                "diagnostic_suggestions": self._generate_diagnostic_suggestions(patient_data),
                "treatment_recommendations": self._generate_treatment_recommendations(patient_data),
                "follow_up_plan": self._generate_follow_up_plan(patient_data),
                "clinical_alerts": self._generate_clinical_alerts(patient_data)
            }
            
            # 将增强数据添加到EMR上下文中
            if not hasattr(patient_data, 'enhanced_context'):
                patient_data.enhanced_context = {}
            patient_data.enhanced_context.update(enhanced_data)
            
            logger.info(f"✅ 已为患者 {patient_data.patient_id} 增强临床推理数据")
            
        except Exception as e:
            logger.error(f"❌ 增强患者数据失败: {e}")

    def _generate_clinical_summary(self, patient_data: PatientData) -> str:
        """
        生成临床摘要
        
        Args:
            patient_data: 患者数据
            
        Returns:
            临床摘要字符串
        """
        try:
            summary_parts = []
            
            # 基础信息
            summary_parts.append(f"患者{patient_data.name}，{patient_data.age}岁，{patient_data.gender}性")
            
            # 主诉
            chief_complaint = patient_data.current_visit.get("chief_complaint", "")
            if chief_complaint:
                summary_parts.append(f"主诉：{chief_complaint}")
            
            # 主要诊断
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "")
            if primary_diagnosis:
                summary_parts.append(f"诊断：{primary_diagnosis}")
            
            # 关键症状
            symptoms = patient_data.current_visit.get("symptoms", [])
            if symptoms:
                summary_parts.append(f"症状：{', '.join(symptoms[:3])}")  # 只显示前3个症状
            
            # 治疗计划要点
            procedures = patient_data.treatment_plan.get("procedures", [])
            if procedures:
                summary_parts.append(f"治疗：{', '.join(procedures[:2])}")  # 只显示前2个治疗
            
            return "；".join(summary_parts)
            
        except Exception as e:
            logger.error(f"❌ 生成临床摘要失败: {e}")
            return f"患者{patient_data.name}的临床信息"

    def _extract_risk_factors(self, patient_data: PatientData) -> List[str]:
        """
        提取风险因素
        
        Args:
            patient_data: 患者数据
            
        Returns:
            风险因素列表
        """
        risk_factors = []
        
        try:
            # 年龄相关风险
            if patient_data.age >= 65:
                risk_factors.append("高龄患者")
            elif patient_data.age >= 45:
                risk_factors.append("中年患者")
            
            # 慢性疾病风险
            chronic_conditions = patient_data.medical_history.get("chronic_conditions", [])
            if chronic_conditions:
                risk_factors.extend([f"慢性疾病：{cond}" for cond in chronic_conditions])
            
            # 手术史风险
            surgeries = patient_data.medical_history.get("surgeries", [])
            if surgeries:
                risk_factors.append("有手术史")
            
            # 诊断严重性
            severity = patient_data.assessment.get("severity", "")
            if "晚期" in severity or "严重" in severity:
                risk_factors.append("病情严重")
            
            # 淋巴结转移
            current_visit = patient_data.current_visit
            if "淋巴结转移" in str(current_visit):
                risk_factors.append("淋巴结转移")
            
            return list(set(risk_factors))  # 去重
            
        except Exception as e:
            logger.error(f"❌ 提取风险因素失败: {e}")
            return []

    def _extract_key_findings(self, patient_data: PatientData) -> List[str]:
        """
        提取关键发现
        
        Args:
            patient_data: 患者数据
            
        Returns:
            关键发现列表
        """
        key_findings = []
        
        try:
            # 体格检查发现
            physical_exam = patient_data.current_visit.get("physical_exam", {})
            for location, finding in physical_exam.items():
                if "肿物" in finding or "肿块" in finding:
                    key_findings.append(f"{location}：{finding}")
            
            # 影像学发现
            lab_results = patient_data.current_visit.get("lab_results", {})
            for exam_type, result in lab_results.items():
                if isinstance(result, str) and ("肿物" in result or "转移" in result):
                    key_findings.append(f"{exam_type}：发现异常")
            
            # 生命体征异常
            vital_signs = patient_data.current_visit.get("vital_signs", {})
            for sign, value in vital_signs.items():
                if sign == "blood_pressure" and value:
                    try:
                        # 解析血压值
                        if "/" in value:
                            systolic = int(value.split("/")[0].split()[0])
                            if systolic >= 140:
                                key_findings.append(f"血压偏高：{value}")
                    except:
                        pass
            
            return key_findings[:5]  # 最多返回5个关键发现
            
        except Exception as e:
            logger.error(f"❌ 提取关键发现失败: {e}")
            return []

    def _assess_consultation_needs(self, patient_data: PatientData) -> List[str]:
        """
        评估会诊需求
        
        Args:
            patient_data: 患者数据
            
        Returns:
            会诊需求列表
        """
        consultation_needs = []
        
        try:
            # 基于诊断评估会诊需求
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "").lower()
            
            if "黑色素瘤" in primary_diagnosis or "肿瘤" in primary_diagnosis:
                consultation_needs.append("肿瘤科会诊")
            
            if "转移" in primary_diagnosis:
                consultation_needs.append("多学科会诊")
            
            # 基于治疗计划评估
            consultations = patient_data.treatment_plan.get("consultations", [])
            consultation_needs.extend(consultations)
            
            # 基于症状评估
            symptoms = patient_data.current_visit.get("symptoms", [])
            if any("吞咽" in symptom for symptom in symptoms):
                consultation_needs.append("耳鼻喉科会诊")
            
            return list(set(consultation_needs))  # 去重
            
        except Exception as e:
            logger.error(f"❌ 评估会诊需求失败: {e}")
            return []

    def _assess_urgency_level(self, patient_data: PatientData) -> str:
        """
        评估紧急程度
        
        Args:
            patient_data: 患者数据
            
        Returns:
            紧急程度 (high/medium/low)
        """
        try:
            # 基于诊断严重性
            severity = patient_data.assessment.get("severity", "").lower()
            if "晚期" in severity or "严重" in severity:
                return "high"
            
            # 基于症状
            symptoms = patient_data.current_visit.get("symptoms", [])
            severe_symptoms = ["呼吸困难", "胸痛", "剧烈疼痛", "出血"]
            if any(symptom in " ".join(symptoms) for symptom in severe_symptoms):
                return "high"
            
            # 基于生命体征
            vital_signs = patient_data.current_visit.get("vital_signs", {})
            if vital_signs.get("temperature"):
                try:
                    temp = float(vital_signs["temperature"].replace("°C", ""))
                    if temp >= 38.5:
                        return "high"
                except:
                    pass
            
            # 基于诊断
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "").lower()
            if "转移" in primary_diagnosis:
                return "medium"
            
            return "low"
            
        except Exception as e:
            logger.error(f"❌ 评估紧急程度失败: {e}")
            return "low"

    def _get_clinical_context_summary(self, patient_data: PatientData) -> Dict[str, Any]:
        """
        获取临床上下文摘要
        
        Args:
            patient_data: 患者数据
            
        Returns:
            临床上下文摘要
        """
        try:
            summary = {
                "patient_overview": self._generate_clinical_summary(patient_data),
                "risk_factors": self._extract_risk_factors(patient_data),
                "key_findings": self._extract_key_findings(patient_data),
                "consultation_needs": self._assess_consultation_needs(patient_data),
                "urgency_level": self._assess_urgency_level(patient_data)
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"❌ 获取临床上下文摘要失败: {e}")
            return {}

    def _generate_diagnostic_suggestions(self, patient_data: PatientData) -> List[str]:
        """
        生成诊断建议
        
        Args:
            patient_data: 患者数据
            
        Returns:
            诊断建议列表
        """
        suggestions = []
        
        try:
            # 基于症状生成诊断建议
            symptoms = patient_data.current_visit.get("symptoms", [])
            chief_complaint = patient_data.current_visit.get("chief_complaint", "")
            
            # 基于主诉的建议
            if "胸痛" in chief_complaint or any("胸痛" in s for s in symptoms):
                suggestions.extend([
                    "心电图检查排除心肌缺血",
                    "胸部X线或CT检查排除肺部疾病",
                    "心肌酶学检查排除心肌损伤"
                ])
            
            if "咳嗽" in chief_complaint or any("咳嗽" in s for s in symptoms):
                suggestions.extend([
                    "胸部影像学检查",
                    "肺功能测试",
                    "痰液检查"
                ])
            
            # 基于体格检查发现的建议
            physical_exam = patient_data.current_visit.get("physical_exam", {})
            for location, finding in physical_exam.items():
                if "肿物" in finding:
                    suggestions.append(f"{location}影像学检查明确肿物性质")
                    suggestions.append("组织病理学检查")
            
            # 基于实验室结果的建议
            lab_results = patient_data.current_visit.get("lab_results", {})
            if lab_results:
                suggestions.append("完善相关实验室检查")
                suggestions.append("定期复查异常指标")
            
            # 基于年龄的常规建议
            if patient_data.age >= 50:
                suggestions.extend([
                    "肿瘤标志物筛查",
                    "定期体检随访"
                ])
            
            return list(set(suggestions))[:5]  # 去重并限制数量
            
        except Exception as e:
            logger.error(f"❌ 生成诊断建议失败: {e}")
            return []

    def _generate_treatment_recommendations(self, patient_data: PatientData) -> List[str]:
        """
        生成治疗建议
        
        Args:
            patient_data: 患者数据
            
        Returns:
            治疗建议列表
        """
        recommendations = []
        
        try:
            # 基于诊断的治疗建议
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "").lower()
            
            if "黑色素瘤" in primary_diagnosis:
                recommendations.extend([
                    "外科手术切除",
                    "淋巴结清扫",
                    "免疫治疗考虑",
                    "定期皮肤检查"
                ])
            
            if "高血压" in primary_diagnosis:
                recommendations.extend([
                    "降压药物治疗",
                    "生活方式干预",
                    "定期血压监测"
                ])
            
            if "糖尿病" in primary_diagnosis:
                recommendations.extend([
                    "血糖控制治疗",
                    "饮食管理",
                    "运动疗法",
                    "定期血糖监测"
                ])
            
            # 基于症状的对症治疗
            symptoms = patient_data.current_visit.get("symptoms", [])
            if any("疼痛" in s for s in symptoms):
                recommendations.append("疼痛评估和对症治疗")
            
            if any("发热" in s for s in symptoms):
                recommendations.append("退热治疗和病因查找")
            
            # 基于现有治疗计划的补充
            current_medications = patient_data.treatment_plan.get("medications", [])
            if current_medications:
                recommendations.append("药物治疗效果监测")
                recommendations.append("药物不良反应监测")
            
            return list(set(recommendations))[:6]  # 去重并限制数量
            
        except Exception as e:
            logger.error(f"❌ 生成治疗建议失败: {e}")
            return []

    def _generate_follow_up_plan(self, patient_data: PatientData) -> List[str]:
        """
        生成随访计划
        
        Args:
            patient_data: 患者数据
            
        Returns:
            随访计划列表
        """
        follow_up = []
        
        try:
            # 基于诊断的随访计划
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "").lower()
            severity = patient_data.assessment.get("severity", "").lower()
            
            if "黑色素瘤" in primary_diagnosis:
                follow_up.extend([
                    "术后1个月复查",
                    "每3个月影像学检查",
                    "每6个月全身检查",
                    "终身皮肤科随访"
                ])
            
            if "高血压" in primary_diagnosis:
                follow_up.extend([
                    "每周血压自测",
                    "每月门诊随访",
                    "每年心血管评估"
                ])
            
            if "糖尿病" in primary_diagnosis:
                follow_up.extend([
                    "每日血糖监测",
                    "每3个月糖化血红蛋白检查",
                    "每年并发症筛查"
                ])
            
            # 基于病情严重性的随访频率
            if "晚期" in severity or "严重" in severity:
                follow_up.append("密切随访，必要时住院治疗")
            else:
                follow_up.append("定期门诊随访")
            
            # 基于年龄的常规随访
            if patient_data.age >= 65:
                follow_up.extend([
                    "年度体检",
                    "认知功能评估",
                    "用药安全评估"
                ])
            
            return list(set(follow_up))[:5]  # 去重并限制数量
            
        except Exception as e:
            logger.error(f"❌ 生成随访计划失败: {e}")
            return []

    def _generate_clinical_alerts(self, patient_data: PatientData) -> List[str]:
        """
        生成临床警报
        
        Args:
            patient_data: 患者数据
            
        Returns:
            临床警报列表
        """
        alerts = []
        
        try:
            # 生命体征异常警报
            vital_signs = patient_data.current_visit.get("vital_signs", {})
            
            # 血压警报
            if vital_signs.get("blood_pressure"):
                try:
                    bp = vital_signs["blood_pressure"]
                    if "/" in bp:
                        systolic = int(bp.split("/")[0].split()[0])
                        diastolic = int(bp.split("/")[1].split()[0])
                        
                        if systolic >= 180 or diastolic >= 110:
                            alerts.append("🚨 血压危象警报")
                        elif systolic >= 140 or diastolic >= 90:
                            alerts.append("⚠️ 高血压警报")
                except:
                    pass
            
            # 体温警报
            if vital_signs.get("temperature"):
                try:
                    temp = float(vital_signs["temperature"].replace("°C", ""))
                    if temp >= 39.0:
                        alerts.append("🚨 高热警报")
                    elif temp >= 38.5:
                        alerts.append("⚠️ 发热警报")
                except:
                    pass
            
            # 实验室异常警报
            lab_results = patient_data.current_visit.get("lab_results", {})
            
            # 白细胞异常
            if lab_results.get("cbc", {}).get("wbc"):
                try:
                    wbc = float(lab_results["cbc"]["wbc"].split()[0])
                    if wbc > 15.0:
                        alerts.append("🚨 白细胞显著升高")
                    elif wbc < 2.0:
                        alerts.append("🚨 白细胞严重减少")
                except:
                    pass
            
            # 基于诊断的警报
            primary_diagnosis = patient_data.assessment.get("primary_diagnosis", "").lower()
            
            if "转移" in primary_diagnosis:
                alerts.append("🚨 肿瘤转移警报")
            
            if "晚期" in primary_diagnosis:
                alerts.append("⚠️ 晚期疾病警报")
            
            # 基于年龄的高危警报
            if patient_data.age >= 80:
                alerts.append("⚠️ 高龄患者风险")
            
            # 基于症状的紧急警报
            symptoms = patient_data.current_visit.get("symptoms", [])
            emergency_symptoms = ["呼吸困难", "胸痛", "意识改变", "严重出血"]
            
            for symptom in symptoms:
                if any(emergency in symptom for emergency in emergency_symptoms):
                    alerts.append(f"🚨 紧急症状: {symptom}")
                    break  # 只添加一次紧急警报
            
            return alerts[:5]  # 限制警报数量
            
        except Exception as e:
            logger.error(f"❌ 生成临床警报失败: {e}")
            return []


# 全局患者工作空间实例
patient_workspace_instance = PatientWorkspace()

# 延迟导入操作工具以避免循环依赖
def get_patient_workspace_tools():
    """获取患者工作空间工具实例"""
    from .patient_workspace_tools import PatientWorkspaceTools
    return PatientWorkspaceTools(patient_workspace_instance)


async def test_patient_workspace():
    """测试患者工作空间功能"""
    print("🧪 开始测试 PatientWorkspace...")
    
    # 创建测试实例
    workspace = PatientWorkspace()
    
    try:
        # 测试用例1: 打开患者
        print("\n1️⃣ 测试打开患者...")
        result = await workspace.open_patient("P001")
        if result["success"]:
            print(f"   ✅ 成功打开患者: {result['patient_name']}")
            print(f"   数据源: {result['data_sources']}")
        else:
            print(f"   ❌ 打开患者失败: {result['error']}")
        
        # 测试用例2: 获取患者上下文
        print("\n2️⃣ 测试获取患者上下文...")
        context = workspace.get_patient_context("P001", "basic")
        if context["success"]:
            print(f"   ✅ 基础上下文: {context}")
        else:
            print(f"   ❌ 获取上下文失败: {context['error']}")
        
        # 测试用例3: 获取会话数据源
        print("\n3️⃣ 测试获取会话数据源...")
        data_source = workspace.get_session_data_source()
        if data_source["success"]:
            print(f"   ✅ 会话数据源获取成功")
            print(f"   患者: {data_source['data_source']['patient_name']}")
        else:
            print(f"   ❌ 获取数据源失败: {data_source['error']}")
        
        # 测试用例4: 更新患者数据
        print("\n4️⃣ 测试更新患者数据...")
        update_result = await workspace.update_patient_data(
            "P001", 
            "current_status", 
            {"vital_signs": {"temperature": "37.8°C"}}
        )
        if update_result["success"]:
            print(f"   ✅ 数据更新成功")
        else:
            print(f"   ❌ 数据更新失败: {update_result['error']}")
        
        # 测试用例5: 关闭患者
        print("\n5️⃣ 测试关闭患者...")
        close_result = workspace.close_patient("P001")
        if close_result["success"]:
            print(f"   ✅ 成功关闭患者: {close_result['patient_name']}")
        else:
            print(f"   ❌ 关闭患者失败: {close_result['error']}")
        
        # 测试用例6: 工作空间状态
        print("\n6️⃣ 测试工作空间状态...")
        status = workspace.get_workspace_status()
        print(f"   ✅ 工作空间状态: {status}")
        
        print(f"\n🎉 PatientWorkspace 测试完成!")

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import asyncio
    
    # 运行测试
    asyncio.run(test_patient_workspace())
