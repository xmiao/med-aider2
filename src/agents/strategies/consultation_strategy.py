"""
会诊申请策略
处理会诊申请相关的查询，包括获取模版和填写申请单
"""
import datetime
import json
import logging
import os
from typing import Dict, Any, List
from .base_strategy import BaseStrategy, StrategyResult

logger = logging.getLogger(__name__)


class ConsultationStrategy(BaseStrategy):
    """
    会诊申请策略类
    
    处理会诊申请相关的查询，优先级中等
    """

    def __init__(self, name: str = "consultation", emr_client=None, patient_workspace=None):
        """初始化会诊申请策略"""
        super().__init__(name, emr_client, patient_workspace)
        
        # 会诊申请关键词
        self.consultation_keywords = [
            "会诊", "转诊", "申请", "consultation", "referral", 
            "多科室", "专家", "专科"
        ]
        
        # 科室关键词映射
        self.department_keywords = {
            "心内科": ["心内科", "心脏", "心血管"],
            "神经内科": ["神经内科", "神经", "头痛", "头晕"],
            "呼吸科": ["呼吸科", "呼吸", "肺部", "咳嗽"],
            "消化科": ["消化科", "消化", "胃肠", "腹痛"],
            "内分泌科": ["内分泌科", "内分泌", "糖尿病", "甲状腺"],
            "血液科": ["血液科", "血液", "贫血"],
            "肾内科": ["肾内科", "肾脏", "肾"],
            "风湿免疫科": ["风湿免疫科", "风湿", "免疫"],
            "感染科": ["感染科", "感染", "发热"],
            "肿瘤科": ["肿瘤科", "肿瘤", "癌症"],
            "外科": ["外科", "手术"],
            "骨科": ["骨科", "骨折", "关节"],
            "妇产科": ["妇产科", "妇科", "产科"],
            "儿科": ["儿科", "小儿", "儿童"],
            "眼科": ["眼科", "眼睛", "视力"],
            "耳鼻喉科": ["耳鼻喉科", "耳", "鼻", "喉"],
            "皮肤科": ["皮肤科", "皮肤"],
            "精神科": ["精神科", "心理", "抑郁"],
            "中医科": ["中医科", "中医", "中药"]
        }

    def get_priority(self) -> int:
        """获取优先级，会诊申请优先级中等"""
        return 40

    def get_description(self) -> str:
        """获取策略描述"""
        return "处理会诊申请相关查询，包括获取模版、填写申请单、多科室协作等"

    def get_supported_commands(self) -> List[str]:
        """获取支持的命令列表"""
        return [
            "会诊", "转诊", "申请", "consultation", "referral",
            "多科室", "专家", "专科"
        ]

    def can_handle(self, query: str) -> bool:
        """
        判断是否能处理该查询
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        query_lower = query.lower().strip()
        
        # 检查是否包含会诊申请关键词
        has_consultation_keyword = any(keyword in query_lower for keyword in self.consultation_keywords)
        
        # 检查是否包含科室关键词
        has_department_keyword = any(
            dept_keyword in query_lower 
            for dept_keywords in self.department_keywords.values() 
            for dept_keyword in dept_keywords
        )
        
        # 检查是否是复杂的医疗场景（可能需要会诊）
        is_complex_medical = (
            len(query) > 50 and
            any(keyword in query_lower for keyword in ["建议", "检查", "治疗", "诊断", "分析"]) and
            any(keyword in query_lower for keyword in ["患者", "病人", "症状"])
        )
        
        return has_consultation_keyword or (has_department_keyword and is_complex_medical)

    async def execute(self, query: str, session_id: str, context_messages: List[Dict] = None, **kwargs) -> StrategyResult:
        """
        执行会诊申请策略
        
        Args:
            query: 用户查询
            session_id: 会话ID
            context_messages: 上下文消息列表
            **kwargs: 其他参数
            
        Returns:
            策略执行结果
        """
        try:
            self.logger.info(f"📋 执行会诊申请策略: {query}")
            
            # 获取患者上下文
            patient_context = await self._get_patient_context(session_id)
            
            # 解析会诊需求
            consultation_info = self._parse_consultation_request(query)
            
            # 执行会诊申请流程
            result = await self._execute_consultation_process(
                query, session_id, patient_context, consultation_info, context_messages
            )
            
            # 记录执行日志
            self._log_execution(query, session_id, result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 会诊申请策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="会诊申请执行失败",
                session_id=session_id,
                error=f"会诊申请执行失败: {e}"
            )

    def _parse_consultation_request(self, query: str) -> Dict[str, Any]:
        """
        解析会诊申请请求
        
        Args:
            query: 用户查询
            
        Returns:
            解析后的会诊信息
        """
        query_lower = query.lower().strip()
        
        consultation_info = {
            "target_department": None,
            "consultation_type": "general",
            "urgency": "normal",
            "reason": query,
            "requires_template": True
        }
        
        # 识别目标科室
        for department, keywords in self.department_keywords.items():
            if any(keyword in query_lower for keyword in keywords):
                consultation_info["target_department"] = department
                break
        
        # 识别紧急程度
        if any(keyword in query_lower for keyword in ["紧急", "急", "急诊", "urgent"]):
            consultation_info["urgency"] = "urgent"
        elif any(keyword in query_lower for keyword in ["普通", "常规", "normal"]):
            consultation_info["urgency"] = "normal"
        
        # 识别会诊类型
        if any(keyword in query_lower for keyword in ["多科室", "联合会诊", "多学科"]):
            consultation_info["consultation_type"] = "multidisciplinary"
        elif any(keyword in query_lower for keyword in ["床旁", "床边", "bedside"]):
            consultation_info["consultation_type"] = "bedside"
        elif any(keyword in query_lower for keyword in ["远程", "telemedicine"]):
            consultation_info["consultation_type"] = "remote"
        
        return consultation_info

    async def _execute_consultation_process(self, query: str, session_id: str,
                                        patient_context: Dict[str, Any],
                                        consultation_info: Dict[str, Any],
                                        context_messages: List[Dict]) -> StrategyResult:
        """
        执行会诊申请流程
        
        Args:
            query: 用户查询
            session_id: 会话ID
            patient_context: 患者上下文
            consultation_info: 会诊信息
            context_messages: 上下文消息列表
            
        Returns:
            执行结果
        """
        try:
            # 步骤1: 验证患者上下文
            validation_result = await self._validate_patient_context_for_consultation(patient_context)
            if not validation_result["valid"]:
                return self._create_result(
                    success=False,
                    response=f"❌ 会诊申请失败：{validation_result['error']}",
                    session_id=session_id,
                    error=validation_result["error"]
                )
            
            # 步骤2: 获取会诊申请单模版
            template_result = await self._get_consultation_template()
            
            if not template_result["success"]:
                return template_result
            
            template = template_result["template"]
            
            # 步骤3: 增强会诊信息，基于患者工作空间数据
            enhanced_consultation_info = await self._enhance_consultation_info(
                consultation_info, patient_context, query
            )
            
            # 步骤4: 基于患者上下文和查询信息填写模版
            filled_template = await self._fill_consultation_template(
                template, query, patient_context, enhanced_consultation_info, context_messages
            )
            
            # 步骤5: 更新患者工作空间，记录会诊申请
            await self._update_workspace_with_consultation(
                session_id, enhanced_consultation_info, filled_template
            )
            
            # 步骤6: 生成会诊申请响应
            response = await self._generate_consultation_response(
                filled_template, enhanced_consultation_info, patient_context
            )
            
            return self._create_result(
                success=True,
                response=response,
                session_id=session_id,
                data={
                    "consultation_info": enhanced_consultation_info,
                    "filled_template": filled_template,
                    "template_used": template_result["template_name"],
                    "patient_context_valid": True,
                    "workspace_updated": True
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ 会诊申请流程执行失败: {e}")
            return self._create_result(
                success=False,
                response="会诊申请流程执行失败",
                session_id=session_id,
                error=f"会诊申请流程执行失败: {e}"
            )


    async def _get_consultation_template(self) -> Dict[str, Any]:
        """
        获取会诊申请单模版
        
        Returns:
            模版获取结果
        """
        try:
            # 尝试从EMR系统获取模版
            if self.emr_client:
                try:
                    emr_result = await self.emr_client.call_tool("get_consultation_template", {})
                    if emr_result.get("success"):
                        return {
                            "success": True,
                            "template": emr_result.get("template"),
                            "template_name": "emr_template"
                        }
                except Exception as e:
                    self.logger.warning(f"⚠️ 从EMR获取模版失败，使用本地模版: {e}")
            
            # 从本地文件获取模版
            template_path = "emr_sys/data/templates/会诊申请单模版.md"
            
            # 尝试多种可能的路径
            possible_paths = [
                template_path,
                f"./{template_path}",
                f"../{template_path}",
                f"../../{template_path}"
            ]
            
            for path in possible_paths:
                if os.path.exists(path):
                    with open(path, 'r', encoding='utf-8') as f:
                        template_content = f.read()
                        self.logger.info(f"✅ 从本地文件加载会诊申请单模版: {path}")
                        return {
                            "success": True,
                            "template": template_content,
                            "template_name": "local_template"
                        }
            
            # 如果找不到模版文件，使用默认模版
            default_template = self._get_default_template()
            self.logger.warning("⚠️ 使用默认会诊申请单模版")
            
            return {
                "success": True,
                "template": default_template,
                "template_name": "default_template"
            }
            
        except Exception as e:
            self.logger.error(f"❌ 获取会诊申请单模版失败: {e}")
            return {
                "success": False,
                "error": f"获取会诊申请单模版失败: {e}"
            }

    def _get_default_template(self) -> str:
        """获取默认会诊申请单模版"""
        return """
# 会诊申请单

## 基本信息
- **申请科室**: [待填写]
- **申请医生**: [待填写]
- **申请时间**: [待填写]
- **患者信息**: [待填写]

## 会诊目的
- [ ] 明确诊断
- [ ] 制定治疗方案
- [ ] 手术评估
- [ ] 特殊检查指导
- [ ] 其他: [请说明]

## 病情摘要

### 主诉
[待填写]

### 现病史
[待填写]

### 既往史
[待填写]

### 体格检查
[待填写]

### 辅助检查
[待填写]

## 初步诊断
[待填写]

## 会诊要求
- **会诊科室**: [待填写]
- **会诊目的**: [待填写]
- **期望会诊时间**: [待填写]

## 特殊要求
- [ ] 需要床旁会诊
- [ ] 需要多科室联合会诊
- [ ] 需要远程会诊
- [ ] 其他特殊要求: [请说明]

## 联系方式
- **申请医生电话**: [待填写]
- **科室电话**: [待填写]
        """.strip()

    async def _fill_consultation_template(self, template: str, query: str,
                                      patient_context: Dict[str, Any],
                                      consultation_info: Dict[str, Any],
                                      context_messages: List[Dict]) -> str:
        """
        填写会诊申请单模版
        
        Args:
            template: 模版内容
            query: 用户查询
            patient_context: 患者上下文
            consultation_info: 会诊信息
            context_messages: 上下文消息列表
            
        Returns:
            填写后的模版
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 首先尝试智能填写
            smart_filled = await self._smart_fill_template(template, query, patient_context, consultation_info)
            
            # 如果智能填写成功，返回结果
            if smart_filled and len(smart_filled) > len(template) * 0.8:  # 填写内容超过80%
                self.logger.info("✅ 智能填写会诊申请单模版成功")
                return smart_filled
            
            # 如果智能填写不充分，使用LLM增强填写
            fill_prompt = f"""
请根据以下信息完善会诊申请单模版：

用户查询：{query}

会诊信息：
{json.dumps(consultation_info, ensure_ascii=False, indent=2)}

患者上下文：
{json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

当前部分填写的模版：
{smart_filled if smart_filled else template}

请按照以下要求完善模版：
1. 补充所有缺失的关键信息
2. 确保医疗术语准确专业
3. 基于患者临床数据生成合理的病情摘要
4. 明确会诊目的和要求
5. 如果某些信息确实缺失，请用[待确认]标记
6. 保持模版格式不变

请直接返回完整的填写后模版，不要添加额外说明。
            """
            
            # 调用LLM完善模版
            response = await call_llm_with_response(
                user_prompt=fill_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1
            )
            
            filled_template = response.choices[0].message.content
            
            self.logger.info("✅ LLM增强填写会诊申请单模版成功")
            
            return filled_template
            
        except Exception as e:
            self.logger.error(f"❌ 填写会诊申请单模版失败: {e}")
            # 如果填写失败，返回智能填写的结果或原始模版
            if smart_filled:
                return f"{smart_filled}\n\n⚠️ 模版填写过程中遇到问题，部分信息可能需要手动确认: {e}"
            else:
                return f"{template}\n\n⚠️ 模版填写失败: {e}\n\n原始查询: {query}"

    async def _smart_fill_template(self, template: str, query: str,
                                 patient_context: Dict[str, Any],
                                 consultation_info: Dict[str, Any]) -> str:
        """
        智能填写模版（基于规则和数据）
        
        Args:
            template: 模版内容
            query: 用户查询
            patient_context: 患者上下文
            consultation_info: 会诊信息
            
        Returns:
            智能填写后的模版
        """
        try:
            filled_template = template
            
            # 获取当前时间
            current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            
            # 基础信息替换
            filled_template = filled_template.replace("[待填写]", "")
            filled_template = filled_template.replace("[申请时间]", current_time)
            
            # 如果有患者上下文，填写患者信息
            if patient_context and patient_context.get("success"):
                data_source = patient_context["data_source"]
                
                # 患者基本信息
                patient_id = data_source.get("patient_id", "")
                patient_name = data_source.get("patient_name", "")
                age = data_source.get("basic_info", {}).get("age", "")
                gender = data_source.get("basic_info", {}).get("gender", "")
                
                patient_info = f"{patient_name}，{age}岁{gender}性，ID: {patient_id}"
                filled_template = filled_template.replace("[患者信息]", patient_info)
                
                # 临床数据
                clinical_data = data_source.get("clinical_data", {})
                current_status = data_source.get("current_status", {})
                
                # 主诉
                chief_complaint = current_status.get("current_visit", {}).get("chief_complaint", "")
                if chief_complaint:
                    filled_template = filled_template.replace("[主诉]", chief_complaint)
                
                # 现病史
                symptoms = current_status.get("current_visit", {}).get("symptoms", [])
                if symptoms:
                    symptoms_text = "；".join(symptoms[:3])  # 最多显示3个症状
                    filled_template = filled_template.replace("[现病史]", f"患者主要症状包括：{symptoms_text}")
                
                # 既往史
                medical_history = clinical_data.get("medical_history", {})
                chronic_conditions = medical_history.get("chronic_conditions", [])
                if chronic_conditions:
                    history_text = "；".join(chronic_conditions)
                    filled_template = filled_template.replace("[既往史]", f"既往患有：{history_text}")
                
                # 初步诊断
                primary_diagnosis = clinical_data.get("assessment", {}).get("primary_diagnosis", "")
                if primary_diagnosis:
                    filled_template = filled_template.replace("[初步诊断]", primary_diagnosis)
                
                # 体格检查
                physical_exam = current_status.get("current_visit", {}).get("physical_exam", {})
                if physical_exam:
                    exam_findings = []
                    for location, finding in physical_exam.items():
                        exam_findings.append(f"{location}：{finding}")
                    if exam_findings:
                        exam_text = "；".join(exam_findings)
                        filled_template = filled_template.replace("[体格检查]", exam_text)
                
                # 辅助检查
                lab_results = current_status.get("current_visit", {}).get("lab_results", {})
                if lab_results:
                    lab_findings = []
                    for exam_type, result in lab_results.items():
                        if isinstance(result, str):
                            lab_findings.append(f"{exam_type}：{result}")
                    if lab_findings:
                        lab_text = "；".join(lab_findings[:3])  # 最多显示3个检查
                        filled_template = filled_template.replace("[辅助检查]", lab_text)
            
            # 基于会诊信息填写
            if consultation_info:
                # 目标科室
                target_dept = consultation_info.get("target_department", "")
                if target_dept:
                    filled_template = filled_template.replace("[会诊科室]", target_dept)
                
                # 会诊目的
                consultation_reason = consultation_info.get("consultation_reason", "")
                if consultation_reason:
                    filled_template = filled_template.replace("[会诊目的]", consultation_reason)
                
                # 紧急程度
                urgency = consultation_info.get("urgency", "normal")
                if urgency == "urgent":
                    filled_template = filled_template.replace("[期望会诊时间]", "尽快安排")
                else:
                    filled_template = filled_template.replace("[期望会诊时间]", "常规安排")
                
                # 会诊类型
                consultation_type = consultation_info.get("consultation_type", "general")
                if consultation_type == "multidisciplinary":
                    filled_template = filled_template.replace("[需要多科室联合会诊]", "✓")
                elif consultation_type == "bedside":
                    filled_template = filled_template.replace("[需要床旁会诊]", "✓")
                elif consultation_type == "remote":
                    filled_template = filled_template.replace("[需要远程会诊]", "✓")
            
            # 基于查询信息补充
            if "冠心病" in query:
                filled_template = filled_template.replace("[申请科室]", "心内科")
            elif "肿瘤" in query or "癌症" in query:
                filled_template = filled_template.replace("[申请科室]", "肿瘤科")
            elif "神经" in query:
                filled_template = filled_template.replace("[申请科室]", "神经内科")
            else:
                filled_template = filled_template.replace("[申请科室]", "内科")
            
            # 申请医生（使用默认值）
            filled_template = filled_template.replace("[申请医生]", "主治医师")
            filled_template = filled_template.replace("[申请医生电话]", "待确认")
            filled_template = filled_template.replace("[科室电话]", "待确认")
            
            return filled_template
            
        except Exception as e:
            self.logger.error(f"❌ 智能填写模版失败: {e}")
            return template  # 返回原始模版

    async def _generate_consultation_response(self, filled_template: str,
                                          consultation_info: Dict[str, Any],
                                          patient_context: Dict[str, Any]) -> str:
        """
        生成会诊申请响应
        
        Args:
            filled_template: 填写后的模版
            consultation_info: 会诊信息
            patient_context: 患者上下文
            
        Returns:
            响应内容
        """
        try:
            # 构建响应
            response_lines = [
                "📋 会诊申请单已生成",
                ""
            ]
            
            # 添加会诊信息摘要
            if consultation_info["target_department"]:
                response_lines.append(f"🏥 目标科室: {consultation_info['target_department']}")
            
            if consultation_info["urgency"] == "urgent":
                response_lines.append("🚨 紧急程度: 紧急")
            else:
                response_lines.append("⏰ 紧急程度: 普通")
            
            response_lines.extend([
                f"📝 会诊类型: {consultation_info['consultation_type']}",
                ""
            ])
            
            # 添加患者信息
            if patient_context and patient_context.get("success"):
                patient_data = patient_context["data_source"]
                response_lines.extend([
                    "👤 患者信息:",
                    f"  • ID: {patient_data.get('patient_id', '未知')}",
                    f"  • 姓名: {patient_data.get('patient_name', '未知')}",
                    ""
                ])
            
            # 添加填写好的模版
            response_lines.extend([
                "📄 填写好的会诊申请单:",
                "",
                "```",
                filled_template,
                "```",
                ""
            ])
            
            # 添加后续操作建议
            response_lines.extend([
                "💡 后续操作建议:",
                "  1. 请仔细核对申请单信息",
                "  2. 确认无误后提交给相关部门",
                "  3. 跟进会诊安排情况",
                "",
                "✅ 会诊申请准备完成"
            ])
            
            return "\n".join(response_lines)
            
        except Exception as e:
            self.logger.error(f"❌ 生成会诊申请响应失败: {e}")
            return f"❌ 生成会诊申请响应失败: {e}"

    async def _validate_patient_context_for_consultation(self, patient_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        验证患者上下文是否适合会诊申请
        
        Args:
            patient_context: 患者上下文
            
        Returns:
            验证结果
        """
        try:
            if not patient_context or not patient_context.get("success"):
                return {
                    "valid": False,
                    "error": "未找到患者上下文，请先打开患者记录"
                }
            
            data_source = patient_context.get("data_source", {})
            
            # 检查必要的基础信息
            if not data_source.get("patient_id"):
                return {
                    "valid": False,
                    "error": "患者ID缺失，无法进行会诊申请"
                }
            
            if not data_source.get("patient_name"):
                return {
                    "valid": False,
                    "error": "患者姓名缺失，无法进行会诊申请"
                }
            
            # 检查临床数据
            clinical_data = data_source.get("clinical_data", {})
            if not clinical_data:
                return {
                    "valid": False,
                    "error": "患者临床数据缺失，请确保患者记录完整"
                }
            
            return {"valid": True}
            
        except Exception as e:
            self.logger.error(f"❌ 验证患者上下文失败: {e}")
            return {
                "valid": False,
                "error": f"验证患者上下文失败: {e}"
            }

    async def _enhance_consultation_info(self, consultation_info: Dict[str, Any],
                                      patient_context: Dict[str, Any], query: str) -> Dict[str, Any]:
        """
        基于患者上下文增强会诊信息
        
        Args:
            consultation_info: 原始会诊信息
            patient_context: 患者上下文
            query: 用户查询
            
        Returns:
            增强后的会诊信息
        """
        try:
            enhanced_info = consultation_info.copy()
            
            if patient_context and patient_context.get("success"):
                data_source = patient_context["data_source"]
                
                # 添加患者基本信息
                enhanced_info["patient_info"] = {
                    "patient_id": data_source.get("patient_id"),
                    "patient_name": data_source.get("patient_name"),
                    "age": data_source.get("basic_info", {}).get("age"),
                    "gender": data_source.get("basic_info", {}).get("gender")
                }
                
                # 添加临床摘要
                clinical_data = data_source.get("clinical_data", {})
                enhanced_info["clinical_summary"] = {
                    "primary_diagnosis": clinical_data.get("assessment", {}).get("primary_diagnosis"),
                    "chief_complaint": data_source.get("current_status", {}).get("current_visit", {}).get("chief_complaint"),
                    "symptoms": data_source.get("current_status", {}).get("current_visit", {}).get("symptoms", []),
                    "treatment_plan": clinical_data.get("treatment_plan", {})
                }
                
                # 基于患者数据推断会诊科室（如果未指定）
                if not enhanced_info.get("target_department"):
                    primary_diagnosis = clinical_data.get("assessment", {}).get("primary_diagnosis", "").lower()
                    
                    if "心脏" in primary_diagnosis or "心血管" in primary_diagnosis:
                        enhanced_info["target_department"] = "心内科"
                    elif "肿瘤" in primary_diagnosis or "癌症" in primary_diagnosis:
                        enhanced_info["target_department"] = "肿瘤科"
                    elif "神经" in primary_diagnosis:
                        enhanced_info["target_department"] = "神经内科"
                    elif "呼吸" in primary_diagnosis or "肺部" in primary_diagnosis:
                        enhanced_info["target_department"] = "呼吸科"
                
                # 基于病情严重性调整紧急程度
                severity = clinical_data.get("assessment", {}).get("severity", "").lower()
                if "晚期" in severity or "严重" in severity:
                    enhanced_info["urgency"] = "urgent"
                
                # 添加会诊理由
                enhanced_info["consultation_reason"] = self._generate_consultation_reason(
                    query, enhanced_info["clinical_summary"]
                )
            
            return enhanced_info
            
        except Exception as e:
            self.logger.error(f"❌ 增强会诊信息失败: {e}")
            return consultation_info

    def _generate_consultation_reason(self, query: str, clinical_summary: Dict[str, Any]) -> str:
        """
        生成会诊理由
        
        Args:
            query: 用户查询
            clinical_summary: 临床摘要
            
        Returns:
            会诊理由
        """
        try:
            reason_parts = []
            
            # 从用户查询中提取理由
            if "诊断" in query:
                reason_parts.append("明确诊断")
            if "治疗" in query:
                reason_parts.append("制定治疗方案")
            if "手术" in query:
                reason_parts.append("手术评估")
            if "检查" in query:
                reason_parts.append("特殊检查指导")
            
            # 基于临床摘要添加理由
            primary_diagnosis = clinical_summary.get("primary_diagnosis", "")
            if primary_diagnosis:
                if "晚期" in primary_diagnosis or "转移" in primary_diagnosis:
                    reason_parts.append("病情复杂，需要多学科协作")
                elif "不明" in primary_diagnosis or "待查" in primary_diagnosis:
                    reason_parts.append("诊断不明确，需要专科意见")
            
            # 如果没有特定理由，使用默认理由
            if not reason_parts:
                reason_parts.append("进一步诊疗建议")
            
            return "；".join(reason_parts)
            
        except Exception as e:
            self.logger.error(f"❌ 生成会诊理由失败: {e}")
            return "进一步诊疗建议"

    async def _update_workspace_with_consultation(self, session_id: str,
                                            consultation_info: Dict[str, Any],
                                            filled_template: str) -> bool:
        """
        更新患者工作空间，记录会诊申请
        
        Args:
            session_id: 会话ID
            consultation_info: 会诊信息
            filled_template: 填写后的模版
            
        Returns:
            是否更新成功
        """
        try:
            if self.patient_workspace:
                # 创建会诊申请记录
                consultation_record = {
                    "timestamp": datetime.now().isoformat(),
                    "consultation_info": consultation_info,
                    "filled_template": filled_template,
                    "status": "pending"
                }
                
                # 获取当前患者ID
                session_data_source = self.patient_workspace.get_session_data_source(session_id)
                if session_data_source.get("success"):
                    patient_id = session_data_source["data_source"]["patient_id"]
                    
                    # 更新患者数据，添加会诊申请记录
                    update_data = {
                        "consultation_requests": consultation_record
                    }
                    
                    update_result = await self.patient_workspace.update_patient_data(
                        patient_id, "treatment", update_data, session_id
                    )
                    
                    if update_result["success"]:
                        self.logger.info(f"✅ 已更新患者 {patient_id} 的会诊申请记录")
                        return True
                    else:
                        self.logger.warning(f"⚠️ 更新患者会诊记录失败: {update_result.get('error')}")
                        return False
                else:
                    self.logger.warning("⚠️ 无法获取会话数据源，跳过工作空间更新")
                    return False
            else:
                self.logger.warning("⚠️ 患者工作空间未初始化，跳过更新")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ 更新工作空间失败: {e}")
            return False
