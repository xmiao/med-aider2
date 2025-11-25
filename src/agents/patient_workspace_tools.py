"""
患者工作空间操作工具模块
提供自然语言命令解析和患者数据操作功能
"""

import re
import json
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass

from .patient_workspace import PatientWorkspace, PatientData

logger = logging.getLogger(__name__)


@dataclass
class OperationResult:
    """操作结果"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class PatientWorkspaceTools:
    """
    患者工作空间操作工具类
    
    支持的自然语言命令：
    - 增加内容：患者发现冠心病、添加高血压病史、记录新症状等
    - 修改内容：更新血压值、修改诊断、调整治疗方案等
    - 清空内容：清空病史、重置当前就诊信息等
    """

    def __init__(self, workspace: PatientWorkspace):
        """初始化操作工具"""
        self.workspace = workspace
        
        # 命令模式映射
        self.command_patterns = {
            # 打开患者模式
            'open_patient': [
                r'打开\s*(P\d+)',
                r'打开患者\s*(P\d+)',
                r'切换到患者\s*(P\d+)',
                r'加载患者\s*(P\d+)'
            ],
            # 增加内容模式
            'add_diagnosis': [
                r'患者发现(.+)',
                r'添加(.+)诊断',
                r'添加(.+)病史',
                r'新增(.+)病史',
                r'确诊(.+)',
                r'诊断为(.+)'
            ],
            'add_symptom': [
                r'患者出现(.+)症状',
                r'患者有(.+)症状',
                r'患者主诉(.+)',
                r'患者感到(.+)',
                r'患者有(.+)',
                r'新增症状(.+)',
                r'记录(.+)症状',
                r'主诉(.+)',
                r'(.+)症状'
            ],
            'add_medication': [
                r'开药(.+)',
                r'处方(.+)',
                r'给予(.+)治疗',
                r'使用(.+)药物'
            ],
            'add_vital_signs': [
                r'血压\s*(\d+/\d+)',
                r'体温\s*([\d.]+)',
                r'心率\s*(\d+)',
                r'呼吸\s*(\d+)',
                r'呼吸频率\s*(\d+)',
                r'血氧\s*(\d+)'
            ],
            'add_exam_result': [
                r'检查结果(.+)',
                r'化验(.+)',
                r'影像学(.+)',
                r'心电图(.+)',
                r'血液检查(.+)'
            ],
            'add_treatment': [
                r'治疗方案(.+)',
                r'治疗计划(.+)',
                r'建议(.+)',
                r'处理(.+)',
                r'随访计划(.+)'
            ],
            
            # 修改内容模式
            'update_diagnosis': [
                r'修改(.+)诊断',
                r'更新(.+)为(.+)',
                r'调整(.+)诊断',
                r'更正(.+)'
            ],
            'update_medication': [
                r'调整(.+)剂量',
                r'修改(.+)用法',
                r'更换(.+)药物',
                r'停用(.+)'
            ],
            'update_vital_signs': [
                r'血压改为(.+)',
                r'体温调整为(.+)',
                r'心率更新为(.+)'
            ],
            
            # 清空内容模式
            'clear_medical_history': [
                r'清空病史',
                r'清除既往史',
                r'重置病史'
            ],
            'clear_current_visit': [
                r'清空当前就诊',
                r'重置就诊信息',
                r'清除本次记录'
            ],
            'clear_assessment': [
                r'清空评估',
                r'重置评估结果',
                r'清除诊断'
            ],
            'clear_treatment': [
                r'清空治疗方案',
                r'重置治疗计划',
                r'清除处方'
            ]
        }
        
        # 医学术语映射
        self.medical_terms_mapping = {
            # 常见疾病
            '冠心病': 'coronary_heart_disease',
            '高血压': 'hypertension',
            '糖尿病': 'diabetes_mellitus',
            '心肌梗死': 'myocardial_infarction',
            '心绞痛': 'angina_pectoris',
            '心力衰竭': 'heart_failure',
            '心律失常': 'arrhythmia',
            '脑卒中': 'stroke',
            '肺炎': 'pneumonia',
            '支气管炎': 'bronchitis',
            '哮喘': 'asthma',
            '胃炎': 'gastritis',
            '肝炎': 'hepatitis',
            '肾炎': 'nephritis',
            
            # 症状
            '胸痛': 'chest_pain',
            '胸闷': 'chest_tightness',
            '呼吸困难': 'dyspnea',
            '咳嗽': 'cough',
            '发热': 'fever',
            '头痛': 'headache',
            '头晕': 'dizziness',
            '恶心': 'nausea',
            '呕吐': 'vomiting',
            '腹痛': 'abdominal_pain',
            
            # 检查
            '血常规': 'blood_routine',
            '尿常规': 'urine_routine',
            '肝功能': 'liver_function',
            '肾功能': 'renal_function',
            '心电图': 'ecg',
            '超声心动图': 'echocardiogram',
            'CT': 'ct_scan',
            'MRI': 'mri_scan',
            'X光': 'x_ray'
        }

    async def execute_command(self, command: str, patient_id: str = None, session_id: str = "default") -> OperationResult:
        """
        执行自然语言命令
        
        Args:
            command: 自然语言命令
            patient_id: 患者ID（可选，如果未提供则使用当前患者）
            session_id: 会话ID
            
        Returns:
            操作结果
        """
        logger.info(f"🔄 执行命令: {command}")
        
        try:
            # 解析命令
            operation_type, extracted_data = self._parse_command(command)
            if not operation_type:
                return OperationResult(
                    success=False,
                    message=f"无法识别命令: {command}",
                    error="Unrecognized command"
                )
            
            # 对于打开患者命令，直接从提取的数据中获取患者ID
            target_patient_id = patient_id
            if operation_type == 'open_patient':
                target_patient_id = extracted_data.get("patient_id")
            elif not target_patient_id:
                # 对于其他命令，需要当前患者
                if self.workspace.current_patient:
                    target_patient_id = self.workspace.current_patient.patient_id
                else:
                    return OperationResult(
                        success=False,
                        message="未指定患者且当前无打开的患者",
                        error="No patient specified"
                    )
            
            # 执行相应操作
            result = await self._execute_operation(
                operation_type, 
                extracted_data, 
                target_patient_id, 
                session_id
            )
            
            logger.info(f"✅ 命令执行完成: {result.message}")
            return result
            
        except Exception as e:
            logger.error(f"❌ 命令执行失败: {e}")
            return OperationResult(
                success=False,
                message=f"命令执行失败: {e}",
                error=str(e)
            )

    def _parse_command(self, command: str) -> Tuple[Optional[str], Dict[str, Any]]:
        """
        解析自然语言命令
        
        Args:
            command: 自然语言命令
            
        Returns:
            (操作类型, 提取的数据)
        """
        command = command.strip()
        
        # 遍历所有命令模式
        for operation_type, patterns in self.command_patterns.items():
            for pattern in patterns:
                match = re.search(pattern, command, re.IGNORECASE)
                if match:
                    extracted_data = self._extract_data_from_match(operation_type, match, command)
                    return operation_type, extracted_data
        
        return None, {}

    def _extract_data_from_match(self, operation_type: str, match: re.Match, command: str) -> Dict[str, Any]:
        """从匹配结果中提取数据"""
        extracted_data = {"original_command": command}
        
        if operation_type == 'open_patient':
            # 提取患者ID
            patient_id = match.group(1).strip()
            extracted_data["patient_id"] = patient_id
            
        elif operation_type in ['add_diagnosis', 'add_symptom', 'add_medication', 'add_exam_result', 'add_treatment']:
            content = match.group(1).strip()
            extracted_data["content"] = content
            
            # 医学术语映射
            mapped_term = self.medical_terms_mapping.get(content, content)
            extracted_data["mapped_term"] = mapped_term
            
        elif operation_type in ['update_diagnosis']:
            groups = match.groups()
            if len(groups) >= 2:
                extracted_data["old_value"] = groups[0].strip()
                extracted_data["new_value"] = groups[1].strip()
            else:
                extracted_data["content"] = groups[0].strip()
                
        elif operation_type in ['update_medication']:
            extracted_data["content"] = match.group(1).strip()
        elif operation_type in ['update_vital_signs']:
            # 对于更新生命体征，需要特殊处理
            content = match.group(1).strip()
            extracted_data["content"] = content
            # 同时从原始命令中解析生命体征数据
            vital_data = self._parse_vital_signs_from_update(command)

            
        elif operation_type.startswith('add_vital_signs'):
            content = match.group(1).strip()
            extracted_data["content"] = content
            # 解析生命体征数值
            vital_data = self._parse_vital_signs(command)
            extracted_data.update(vital_data)
            
        return extracted_data

    def _parse_vital_signs(self, command: str) -> Dict[str, Any]:
        """解析生命体征数据"""
        vital_data = {}
        
        # 血压模式
        bp_match = re.search(r'血压(\d+)/(\d+)', command)
        if bp_match:
            vital_data["blood_pressure"] = {
                "systolic": int(bp_match.group(1)),
                "diastolic": int(bp_match.group(2)),
                "unit": "mmHg",
                "timestamp": datetime.now().isoformat()
            }
        
        # 体温模式
        temp_match = re.search(r'体温([\d.]+)', command)
        if temp_match:
            vital_data["temperature"] = {
                "value": float(temp_match.group(1)),
                "unit": "°C",
                "timestamp": datetime.now().isoformat()
            }
        
        # 心率模式
        hr_match = re.search(r'心率(\d+)', command)
        if hr_match:
            vital_data["heart_rate"] = {
                "value": int(hr_match.group(1)),
                "unit": "bpm",
                "timestamp": datetime.now().isoformat()
            }
        
        # 呼吸模式
        rr_match = re.search(r'呼吸(\d+)', command)
        if rr_match:
            vital_data["respiratory_rate"] = {
                "value": int(rr_match.group(1)),
                "unit": "bpm",
                "timestamp": datetime.now().isoformat()
            }
        
        # 呼吸频率模式
        rr_match2 = re.search(r'呼吸频率(\d+)', command)
        if rr_match2:
            vital_data["respiratory_rate"] = {
                "value": int(rr_match2.group(1)),
                "unit": "bpm",
                "timestamp": datetime.now().isoformat()
            }
        
        # 血氧模式
        spo2_match = re.search(r'血氧(\d+)', command)
        if spo2_match:
            vital_data["spo2"] = {
                "value": int(spo2_match.group(1)),
                "unit": "%",
                "timestamp": datetime.now().isoformat()
            }
        
        return vital_data

    def _parse_vital_signs_from_update(self, command: str) -> Dict[str, Any]:
        """从更新命令中解析生命体征数据"""
        vital_data = {}
        
        # 血压更新模式 - 匹配 "血压改为130/85"
        bp_match = re.search(r'血压改为\s*(\d+)/(\d+)', command)
        if bp_match:
            vital_data["blood_pressure"] = {
                "systolic": int(bp_match.group(1)),
                "diastolic": int(bp_match.group(2)),
                "unit": "mmHg",
                "timestamp": datetime.now().isoformat()
            }
        
        # 体温更新模式 - 匹配 "体温调整为36.8"
        temp_match = re.search(r'体温调整为\s*([\d.]+)', command)
        if temp_match:
            vital_data["temperature"] = {
                "value": float(temp_match.group(1)),
                "unit": "°C",
                "timestamp": datetime.now().isoformat()
            }
        
        # 心率更新模式 - 匹配 "心率更新为75"
        hr_match = re.search(r'心率更新为\s*(\d+)', command)
        if hr_match:
            vital_data["heart_rate"] = {
                "value": int(hr_match.group(1)),
                "unit": "bpm",
                "timestamp": datetime.now().isoformat()
            }
        
        return vital_data

    async def _execute_operation(self, operation_type: str, data: Dict[str, Any], 
                               patient_id: str, session_id: str) -> OperationResult:
        """执行具体操作"""
        
        if operation_type == 'open_patient':
            return await self._open_patient(data, patient_id, session_id)
        elif operation_type == 'add_diagnosis':
            return await self._add_diagnosis(data, patient_id, session_id)
        elif operation_type == 'add_symptom':
            return await self._add_symptom(data, patient_id, session_id)
        elif operation_type == 'add_medication':
            return await self._add_medication(data, patient_id, session_id)
        elif operation_type.startswith('add_vital_signs'):
            return await self._add_vital_signs(data, patient_id, session_id)
        elif operation_type == 'add_exam_result':
            return await self._add_exam_result(data, patient_id, session_id)
        elif operation_type == 'add_treatment':
            return await self._add_treatment(data, patient_id, session_id)
        elif operation_type == 'update_diagnosis':
            return await self._update_diagnosis(data, patient_id, session_id)
        elif operation_type == 'update_medication':
            return await self._update_medication(data, patient_id, session_id)
        elif operation_type.startswith('update_vital_signs'):
            return await self._update_vital_signs(data, patient_id, session_id)
        elif operation_type == 'clear_medical_history':
            return await self._clear_medical_history(patient_id, session_id)
        elif operation_type == 'clear_current_visit':
            return await self._clear_current_visit(patient_id, session_id)
        elif operation_type == 'clear_assessment':
            return await self._clear_assessment(patient_id, session_id)
        elif operation_type == 'clear_treatment':
            return await self._clear_treatment(patient_id, session_id)
        else:
            return OperationResult(
                success=False,
                message=f"不支持的操作类型: {operation_type}",
                error="Unsupported operation"
            )

    async def _open_patient(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """打开患者"""
        try:
            result = await self.workspace.open_patient(patient_id, session_id)
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已打开患者: {result.get('patient_name', patient_id)}",
                    data={
                        "patient_id": patient_id,
                        "patient_name": result.get('patient_name'),
                        "patient_data": result.get('patient_data')
                    }
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"打开患者失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"打开患者异常: {e}",
                error=str(e)
            )

    async def _add_diagnosis(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加诊断"""
        try:
            diagnosis = {
                "name": data["content"],
                "mapped_name": data["mapped_term"],
                "diagnosis_date": datetime.now().isoformat(),
                "status": "active",
                "source": "clinical_input"
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "medical_history", 
                {"diagnoses": [diagnosis]}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已添加诊断: {data['content']}",
                    data={"diagnosis": diagnosis}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"添加诊断失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"添加诊断异常: {e}",
                error=str(e)
            )

    async def _add_symptom(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加症状"""
        try:
            symptom = {
                "name": data["content"],
                "mapped_name": data["mapped_term"],
                "onset_date": datetime.now().isoformat(),
                "severity": "moderate",  # 默认严重程度
                "status": "active"
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "current_status", 
                {"symptoms": [symptom]}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已添加症状: {data['content']}",
                    data={"symptom": symptom}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"添加症状失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"添加症状异常: {e}",
                error=str(e)
            )

    async def _add_medication(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加药物"""
        try:
            medication = {
                "name": data["content"],
                "start_date": datetime.now().isoformat(),
                "status": "active",
                "prescribed_by": "system"
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "treatment", 
                {"medications": [medication]}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已添加药物: {data['content']}",
                    data={"medication": medication}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"添加药物失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"添加药物异常: {e}",
                error=str(e)
            )

    async def _add_vital_signs(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加生命体征"""
        try:
            vital_signs = {}
            for key, value in data.items():
                if key in ["blood_pressure", "temperature", "heart_rate", "respiratory_rate", "spo2"]:
                    vital_signs[key] = value
            
            if not vital_signs:
                return OperationResult(
                    success=False,
                    message="未识别到有效的生命体征数据",
                    error="No valid vital signs data"
                )
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "current_status", 
                {"vital_signs": vital_signs}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已更新生命体征: {', '.join(vital_signs.keys())}",
                    data={"vital_signs": vital_signs}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"更新生命体征失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"更新生命体征异常: {e}",
                error=str(e)
            )

    async def _add_exam_result(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加检查结果"""
        try:
            exam_result = {
                "name": data["content"],
                "mapped_name": data["mapped_term"],
                "result_date": datetime.now().isoformat(),
                "status": "completed"
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "current_status", 
                {"examinations": [exam_result]}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已添加检查结果: {data['content']}",
                    data={"examination": exam_result}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"添加检查结果失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"添加检查结果异常: {e}",
                error=str(e)
            )

    async def _add_treatment(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """添加治疗方案"""
        try:
            treatment = {
                "plan": data["content"],
                "start_date": datetime.now().isoformat(),
                "status": "active"
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "treatment", 
                {"treatment_plans": [treatment]}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已添加治疗方案: {data['content']}",
                    data={"treatment": treatment}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"添加治疗方案失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"添加治疗方案异常: {e}",
                error=str(e)
            )

    async def _update_diagnosis(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """更新诊断"""
        try:
            if "old_value" in data and "new_value" in data:
                update_data = {
                    "diagnosis_update": {
                        "old_diagnosis": data["old_value"],
                        "new_diagnosis": data["new_value"],
                        "update_date": datetime.now().isoformat()
                    }
                }
                message = f"已更新诊断: {data['old_value']} -> {data['new_value']}"
            else:
                update_data = {
                    "diagnosis_note": data["content"],
                    "update_date": datetime.now().isoformat()
                }
                message = f"已添加诊断备注: {data['content']}"
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "assessment", 
                update_data, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=message,
                    data=update_data
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"更新诊断失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"更新诊断异常: {e}",
                error=str(e)
            )

    async def _update_medication(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """更新药物"""
        try:
            update_data = {
                "medication_update": {
                    "content": data["content"],
                    "update_date": datetime.now().isoformat()
                }
            }
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "treatment", 
                update_data, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已更新药物信息: {data['content']}",
                    data=update_data
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"更新药物失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"更新药物异常: {e}",
                error=str(e)
            )

    async def _update_vital_signs(self, data: Dict[str, Any], patient_id: str, session_id: str) -> OperationResult:
        """更新生命体征"""
        try:
            # 从数据中提取生命体征信息
            vital_signs = {}
            for key, value in data.items():
                if key in ["blood_pressure", "temperature", "heart_rate", "respiratory_rate", "spo2"]:
                    vital_signs[key] = value
            
            # 如果没有从解析的数据中找到，尝试从content中解析
            if not vital_signs:
                content = data.get("content", "")
                if not content:
                    return OperationResult(
                        success=False,
                        message="未识别到有效的生命体征数据",
                        error="No valid vital signs data"
                    )
                
                # 使用原始命令重新解析
                original_command = data.get("original_command", "")
                if original_command:
                    vital_data = self._parse_vital_signs_from_update(original_command)
                    vital_signs.update(vital_data)
            
            if not vital_signs:
                return OperationResult(
                    success=False,
                    message="未识别到有效的生命体征数据",
                    error="No valid vital signs data"
                )
            
            result = await self.workspace.update_patient_data(
                patient_id, 
                "current_status", 
                {"vital_signs": vital_signs}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message=f"已更新生命体征: {', '.join(vital_signs.keys())}",
                    data={"vital_signs": vital_signs}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"更新生命体征失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"更新生命体征异常: {e}",
                error=str(e)
            )

    async def _clear_medical_history(self, patient_id: str, session_id: str) -> OperationResult:
        """清空病史"""
        try:
            result = await self.workspace.update_patient_data(
                patient_id, 
                "medical_history", 
                {}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message="已清空患者病史",
                    data={"cleared": "medical_history"}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"清空病史失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"清空病史异常: {e}",
                error=str(e)
            )

    async def _clear_current_visit(self, patient_id: str, session_id: str) -> OperationResult:
        """清空当前就诊信息"""
        try:
            result = await self.workspace.update_patient_data(
                patient_id, 
                "current_status", 
                {}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message="已清空当前就诊信息",
                    data={"cleared": "current_visit"}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"清空当前就诊信息失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"清空当前就诊信息异常: {e}",
                error=str(e)
            )

    async def _clear_assessment(self, patient_id: str, session_id: str) -> OperationResult:
        """清空评估"""
        try:
            result = await self.workspace.update_patient_data(
                patient_id, 
                "assessment", 
                {}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message="已清空评估结果",
                    data={"cleared": "assessment"}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"清空评估失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"清空评估异常: {e}",
                error=str(e)
            )

    async def _clear_treatment(self, patient_id: str, session_id: str) -> OperationResult:
        """清空治疗方案"""
        try:
            result = await self.workspace.update_patient_data(
                patient_id, 
                "treatment", 
                {}, 
                session_id
            )
            
            if result["success"]:
                return OperationResult(
                    success=True,
                    message="已清空治疗方案",
                    data={"cleared": "treatment"}
                )
            else:
                return OperationResult(
                    success=False,
                    message=f"清空治疗方案失败: {result['error']}",
                    error=result['error']
                )
                
        except Exception as e:
            return OperationResult(
                success=False,
                message=f"清空治疗方案异常: {e}",
                error=str(e)
            )

    def get_supported_commands(self) -> Dict[str, List[str]]:
        """获取支持的命令列表"""
        return self.command_patterns

    def get_medical_terms_mapping(self) -> Dict[str, str]:
        """获取医学术语映射"""
        return self.medical_terms_mapping


# 全局操作工具实例
patient_workspace_tools_instance = None


def get_patient_workspace_tools(workspace: PatientWorkspace = None) -> PatientWorkspaceTools:
    """获取患者工作空间工具实例"""
    global patient_workspace_tools_instance
    
    if patient_workspace_tools_instance is None:
        if workspace is None:
            from .patient_workspace import patient_workspace_instance
            workspace = patient_workspace_instance
        patient_workspace_tools_instance = PatientWorkspaceTools(workspace)
    
    return patient_workspace_tools_instance


# 创建全局实例供导入使用
patient_workspace_tools = get_patient_workspace_tools()


async def test_patient_workspace_tools():
    """测试患者工作空间工具功能"""
    print("🧪 开始测试 PatientWorkspaceTools...")
    
    from .patient_workspace import PatientWorkspace
    
    # 创建测试实例
    workspace = PatientWorkspace()
    tools = PatientWorkspaceTools(workspace)
    
    try:
        # 先打开一个患者
        print("\n📂 打开测试患者...")
        open_result = await workspace.open_patient("P001")
        if not open_result["success"]:
            print(f"❌ 无法打开测试患者: {open_result['error']}")
            return
        
        print(f"✅ 已打开患者: {open_result['patient_name']}")
        
        # 测试命令列表
        test_commands = [
            "患者发现冠心病",
            "添加高血压病史", 
            "患者出现胸痛症状",
            "血压140/90",
            "体温37.5",
            "心率85",
            "开药阿司匹林",
            "检查结果心电图异常",
            "治疗方案抗凝治疗",
            "清空病史"
        ]
        
        print(f"\n🧪 测试 {len(test_commands)} 个命令...")
        
        for i, command in enumerate(test_commands, 1):
            print(f"\n{i}. 执行命令: {command}")
            result = await tools.execute_command(command)
            
            if result.success:
                print(f"   ✅ {result.message}")
                if result.data:
                    print(f"   📊 数据: {json.dumps(result.data, ensure_ascii=False, indent=2)}")
            else:
                print(f"   ❌ {result.message}")
        
        print(f"\n🎉 PatientWorkspaceTools 测试完成!")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import asyncio
    
    # 运行测试
    asyncio.run(test_patient_workspace_tools())
