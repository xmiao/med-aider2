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

    async def can_handle(self, query: str) -> bool:
        """
        使用大模型分析判断是否能处理该查询，优先支持递归分析
        
        Args:
            query: 用户查询
            
        Returns:
            是否能处理
        """
        try:
            # 导入LLM调用函数和策略选择器
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            from .llm_strategy_selector import determine_execution_strategy
            
            # 首先使用策略选择器分析查询
            strategy_selection = await determine_execution_strategy(query)
            
            # 如果策略选择器建议使用递归策略，且与会诊相关，则优先处理
            if strategy_selection.strategy == "recursive" and strategy_selection.confidence > 0.6:
                # 进一步检查是否与会诊申请相关
                consultation_analysis_prompt = f"""
你是一个专业的医疗会诊申请分析专家。请分析以下用户查询是否与会诊申请相关。

**用户查询**: {query}
**策略选择器分析**: {strategy_selection.reasoning}

**分析要求**:
请判断该查询是否属于以下任何一种情况：
1. 明确的会诊申请请求（如"申请会诊"、"转诊"等）
2. 需要专科医生意见的复杂医疗情况
3. 涉及多科室协作的医疗问题
4. 需要专家诊疗建议的病情
5. 任何形式的医疗咨询或第二诊疗意见

**特殊考虑**:
- 如果策略选择器建议使用递归分析，说明查询复杂度高
- 复杂查询通常涉及多方面因素，可能需要会诊
- 优先支持递归分析与会诊申请的结合

**输出格式**:
请直接返回 "true" 或 "false"，不要添加任何解释。

请分析该查询是否与会诊申请相关：
                """
                
                # 调用LLM进行会诊相关性分析
                response = await call_llm_with_response(
                    user_prompt=consultation_analysis_prompt,
                    model=config.AGENT_MODEL,
                    temperature=0.1,
                    max_tokens=10
                )
                
                result = response.choices[0].message.content.strip().lower()
                can_handle = result == "true"
                
                self.logger.info(f"🤖 递归+会诊分析查询 '{query[:50]}...': {can_handle}")
                self.logger.info(f"📊 策略选择器建议: {strategy_selection.strategy} (置信度: {strategy_selection.confidence:.2f})")
                
                return can_handle
            else:
                # 使用标准会诊分析流程
                analysis_prompt = f"""
你是一个专业的医疗会诊申请分析专家。请分析以下用户查询是否与会诊申请相关。

**用户查询**: {query}

**分析要求**:
请判断该查询是否属于以下任何一种情况：
1. 明确的会诊申请请求（如"申请会诊"、"转诊"等）
2. 需要专科医生意见的复杂医疗情况
3. 涉及多科室协作的医疗问题
4. 需要专家诊疗建议的病情
5. 任何形式的医疗咨询或第二诊疗意见

**判断标准**:
- 会诊相关：包括会诊申请、转诊、专家咨询、多科室协作等
- 非会诊相关：简单的症状描述、常规检查、基础治疗等

**输出格式**:
请直接返回 "true" 或 "false"，不要添加任何解释。

请分析该查询是否与会诊申请相关：
                """
                
                # 调用LLM进行分析
                response = await call_llm_with_response(
                    user_prompt=analysis_prompt,
                    model=config.AGENT_MODEL,
                    temperature=0.1,
                    max_tokens=10
                )
                
                result = response.choices[0].message.content.strip().lower()
                can_handle = result == "true"
                
                self.logger.info(f"🤖 标准会诊分析查询 '{query[:50]}...': {can_handle}")
                
                return can_handle
            
        except Exception as e:
            self.logger.error(f"❌ 大模型分析查询失败: {e}")
            # 如果大模型分析失败，使用简单的关键词匹配作为后备
            query_lower = query.lower().strip()
            fallback_keywords = ["会诊", "转诊", "申请", "consultation", "referral", "专家", "专科"]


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
            
            # 步骤1: 首先获取会诊申请单模版（按照验证要求）
            self.logger.info("🔍 步骤1: 获取会诊申请单模版...")
            template_result = await self._get_consultation_template()
            
            if not template_result["success"]:
                return self._create_result(
                    success=False,
                    response=f"❌ 获取会诊申请单模版失败: {template_result['error']}",
                    session_id=session_id,
                    error=template_result["error"]
                )
            
            template = template_result["template"]
            self.logger.info(f"✅ 成功获取模版: {template_result['template_name']}")
            
            # 步骤2: 获取患者上下文
            self.logger.info("🔍 步骤2: 获取患者上下文...")
            patient_context = await self._get_patient_context(session_id)
            
            # 步骤3: 解析会诊需求
            self.logger.info("🔍 步骤3: 解析会诊需求...")
            consultation_info = await self._parse_consultation_request(query)
            
            # 步骤4: 增强会诊信息，基于患者工作空间数据
            self.logger.info("🔍 步骤4: 增强会诊信息...")
            enhanced_consultation_info = await self._enhance_consultation_info(
                consultation_info, patient_context, query
            )
            
            # 步骤5: 基于患者上下文和查询信息填写模版（递归过程）
            self.logger.info("🔍 步骤5: 填写会诊申请单模版（递归分析）...")
            filled_template = await self._fill_consultation_template_recursive(
                template, query, patient_context, enhanced_consultation_info, context_messages
            )
            
            # 步骤6: 更新患者工作空间，记录会诊申请
            self.logger.info("🔍 步骤6: 更新患者工作空间...")
            await self._update_workspace_with_consultation(
                session_id, enhanced_consultation_info, filled_template
            )
            
            # 步骤7: 生成会诊申请响应
            self.logger.info("🔍 步骤7: 生成最终响应...")
            response = await self._generate_consultation_response(
                filled_template, enhanced_consultation_info, patient_context
            )
            
            # 记录执行日志
            self._log_execution(query, session_id, response)
            
            return self._create_result(
                success=True,
                response=response,
                session_id=session_id,
                data={
                    "consultation_info": enhanced_consultation_info,
                    "filled_template": filled_template,
                    "template_used": template_result["template_name"],
                    "patient_context_valid": patient_context.get("success", False),
                    "workspace_updated": True,
                    "recursive_analysis": True
                }
            )
            
        except Exception as e:
            self.logger.error(f"❌ 会诊申请策略执行失败: {e}")
            return self._create_result(
                success=False,
                response="会诊申请执行失败",
                session_id=session_id,
                error=f"会诊申请执行失败: {e}"
            )

    async def _parse_consultation_request(self, query: str) -> Dict[str, Any]:
        """
        使用大模型分析解析会诊申请请求
        
        Args:
            query: 用户查询
            
        Returns:
            解析后的会诊信息
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 使用大模型分析会诊请求
            analysis_prompt = f"""
你是一个专业的医疗会诊申请分析专家。请分析以下用户查询，提取会诊申请的关键信息。

**用户查询**: {query}

**分析要求**:
请从查询中提取以下信息，并以JSON格式返回：

1. **target_department**: 目标科室（如：心内科、神经内科、外科等，如果无法确定则为null）
2. **consultation_type**: 会诊类型（可选值：general、multidisciplinary、bedside、remote）
3. **urgency**: 紧急程度（可选值：urgent、normal、routine）
4. **consultation_reason**: 会诊理由（简要说明为什么需要会诊）
5. **special_requirements**: 特殊要求（如需要特定设备、特殊检查等）

**科室参考列表**:
心内科、神经内科、呼吸科、消化科、内分泌科、血液科、肾内科、风湿免疫科、感染科、肿瘤科、外科、骨科、妇产科、儿科、眼科、耳鼻喉科、皮肤科、精神科、中医科

**会诊类型说明**:
- general: 普通会诊
- multidisciplinary: 多科室联合会诊
- bedside: 床旁会诊
- remote: 远程会诊

**紧急程度说明**:
- urgent: 紧急（需要尽快处理）
- normal: 普通（常规安排）
- routine: 常规（可以按正常流程）

**输出格式**:
请直接返回JSON格式的分析结果，不要添加任何解释。

请分析该查询并返回JSON结果：
            """
            
            # 调用LLM进行分析
            response = await call_llm_with_response(
                user_prompt=analysis_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=500
            )
            
            # 解析LLM返回的JSON结果
            try:
                llm_result = json.loads(response.choices[0].message.content.strip())
                
                # 构建会诊信息
                consultation_info = {
                    "target_department": llm_result.get("target_department"),
                    "consultation_type": llm_result.get("consultation_type", "general"),
                    "urgency": llm_result.get("urgency", "normal"),
                    "consultation_reason": llm_result.get("consultation_reason", query),
                    "special_requirements": llm_result.get("special_requirements"),
                    "reason": query,
                    "requires_template": True,
                    "analysis_method": "llm"
                }
                
                self.logger.info(f"🤖 大模型解析会诊请求成功: {consultation_info}")
                return consultation_info
                
            except json.JSONDecodeError as e:
                self.logger.error(f"❌ 解析LLM返回的JSON失败: {e}")
                # 如果JSON解析失败，返回默认值
                return self._get_default_consultation_info(query)
                
        except Exception as e:
            self.logger.error(f"❌ 大模型分析会诊请求失败: {e}")
            # 如果大模型分析失败，返回默认值
            return self._get_default_consultation_info(query)

    def _get_default_consultation_info(self, query: str) -> Dict[str, Any]:
        """
        获取默认会诊信息（后备方案）
        
        Args:
            query: 用户查询
            
        Returns:
            默认会诊信息
        """
        return {
            "target_department": None,
            "consultation_type": "general",
            "urgency": "normal",
            "consultation_reason": query,
            "special_requirements": None,
            "reason": query,
            "requires_template": True,
            "analysis_method": "fallback"
        }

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

    async def _fill_consultation_template_recursive(self, template: str, query: str,
                                               patient_context: Dict[str, Any],
                                               consultation_info: Dict[str, Any],
                                               context_messages: List[Dict]) -> str:
        """
        递归填写会诊申请单模版
        
        Args:
            template: 模版内容
            query: 用户查询
            patient_context: 患者上下文
            consultation_info: 会诊信息
            context_messages: 上下文消息列表
            
        Returns:
            递归填写后的模版
        """
        try:
            self.logger.info("🔄 开始递归填写会诊申请单模版...")
            
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            # 第一轮：智能填写基础信息
            self.logger.info("🔄 第一轮：智能填写基础信息...")
            smart_filled = await self._smart_fill_template(template, query, patient_context, consultation_info)
            
            # 第二轮：基于患者工作空间数据进行深度分析
            self.logger.info("🔄 第二轮：基于患者工作空间数据进行深度分析...")
            if patient_context and patient_context.get("success"):
                enhanced_filled = await self._enhance_template_with_workspace_data(
                    smart_filled, patient_context, consultation_info, query
                )
            else:
                enhanced_filled = smart_filled
            
            # 第三轮：LLM递归完善
            self.logger.info("🔄 第三轮：LLM递归完善模版...")
            recursive_prompt = f"""
你是一个专业的医疗会诊申请专家。请基于以下信息，递归完善会诊申请单模版。

**用户原始查询**: {query}

**会诊信息**: 
{json.dumps(consultation_info, ensure_ascii=False, indent=2)}

**患者上下文**: 
{json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

**当前模版状态**: 
{enhanced_filled}

**递归完善要求**:
1. **深度分析**: 基于患者临床数据，进行深度医疗推理
2. **完整性检查**: 确保所有必要字段都已填写
3. **专业性提升**: 使用准确的医学术语和表达
4. **逻辑一致性**: 确保各部分信息逻辑一致
5. **临床合理性**: 基于患者病情，填写合理的会诊理由和要求

**特别关注**:
- 如果患者有复杂病史，请在病情摘要中详细描述
- 如果涉及多科室协作，请在特殊要求中明确说明
- 如果病情紧急，请在会诊要求中强调紧急性
- 基于患者的诊断和症状，提供具体的会诊目的

**输出要求**:
- 直接返回完整的填写后模版
- 保持原有的Markdown格式
- 不要添加额外的解释或说明
- 确保医疗术语的准确性和专业性

请开始递归完善会诊申请单模版：
            """
            
            # 调用LLM进行递归完善
            response = await call_llm_with_response(
                user_prompt=recursive_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=2000
            )
            
            final_template = response.choices[0].message.content.strip()
            
            # 第四轮：最终验证和完善
            self.logger.info("🔄 第四轮：最终验证和完善...")
            verified_template = await self._verify_and_finalize_template(
                final_template, patient_context, consultation_info, query
            )
            
            self.logger.info("✅ 递归填写会诊申请单模版完成")
            return verified_template
            
        except Exception as e:
            self.logger.error(f"❌ 递归填写会诊申请单模版失败: {e}")
            # 如果递归填写失败，返回智能填写的结果
            try:
                smart_filled = await self._smart_fill_template(template, query, patient_context, consultation_info)
                return smart_filled if smart_filled else template
            except:
                return template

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
            
            # 使用LLM智能推断申请科室和其他信息
            enhanced_template = await self._llm_enhance_template_info(filled_template, query, patient_context, consultation_info)
            
            return enhanced_template
            
        except Exception as e:
            self.logger.error(f"❌ 智能填写模版失败: {e}")
            return template  # 返回原始模版

    async def _enhance_template_with_workspace_data(self, template: str, 
                                                  patient_context: Dict[str, Any],
                                                  consultation_info: Dict[str, Any],
                                                  query: str) -> str:
        """
        基于患者工作空间数据增强模版
        
        Args:
            template: 当前模版
            patient_context: 患者上下文
            consultation_info: 会诊信息
            query: 用户查询
            
        Returns:
            增强后的模版
        """
        try:
            enhanced_template = template
            
            if patient_context and patient_context.get("success"):
                data_source = patient_context["data_source"]
                
                # 获取增强的临床上下文
                if hasattr(data_source, 'enhanced_context'):
                    enhanced_context = data_source.enhanced_context
                    
                    # 基于临床摘要增强病情摘要
                    if enhanced_context.get("clinical_summary"):
                        enhanced_template = enhanced_template.replace(
                            "[现病史]", 
                            f"临床摘要：{enhanced_context['clinical_summary']}"
                        )
                    
                    # 基于风险因素增强会诊理由
                    if enhanced_context.get("risk_factors"):
                        risk_factors = enhanced_context["risk_factors"]
                        if risk_factors:
                            risk_text = "；".join(risk_factors[:3])  # 最多显示3个风险因素
                            enhanced_template = enhanced_template.replace(
                                "[会诊目的]", 
                                f"评估风险因素：{risk_text}"
                            )
                    
                    # 基于关键发现增强体格检查
                    if enhanced_context.get("key_findings"):
                        key_findings = enhanced_context["key_findings"]
                        if key_findings:
                            findings_text = "；".join(key_findings[:3])  # 最多显示3个关键发现
                            enhanced_template = enhanced_template.replace(
                                "[体格检查]", 
                                f"关键发现：{findings_text}"
                            )
                    
                    # 基于会诊需求增强特殊要求
                    if enhanced_context.get("consultation_needs"):
                        consultation_needs = enhanced_context["consultation_needs"]
                        if consultation_needs:
                            needs_text = "；".join(consultation_needs[:2])  # 最多显示2个会诊需求
                            enhanced_template = enhanced_template.replace(
                                "[其他特殊要求: [请说明]]", 
                                f"会诊需求：{needs_text}"
                            )
                    
                    # 基于紧急程度调整期望会诊时间
                    if enhanced_context.get("urgency_level"):
                        urgency = enhanced_context["urgency_level"]
                        if urgency == "high":
                            enhanced_template = enhanced_template.replace(
                                "[期望会诊时间]", 
                                "紧急安排（24小时内）"
                            )
                        elif urgency == "medium":
                            enhanced_template = enhanced_template.replace(
                                "[期望会诊时间]", 
                                "优先安排（48小时内）"
                            )
            
            return enhanced_template
            
        except Exception as e:
            self.logger.error(f"❌ 基于工作空间数据增强模版失败: {e}")
            return template

    async def _verify_and_finalize_template(self, template: str,
                                        patient_context: Dict[str, Any],
                                        consultation_info: Dict[str, Any],
                                        query: str) -> str:
        """
        验证和最终化模版
        
        Args:
            template: 待验证的模版
            patient_context: 患者上下文
            consultation_info: 会诊信息
            query: 用户查询
            
        Returns:
            验证后的最终模版
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            verification_prompt = f"""
请验证和完善以下会诊申请单模版：

**原始查询**: {query}

**待验证模版**:
{template}

**验证要求**:
1. 检查所有必要字段是否已填写
2. 验证医疗术语的准确性
3. 确保信息的逻辑一致性
4. 检查格式是否正确
5. 确保符合会诊申请的专业标准

**完善要求**:
- 如果发现未填写的字段，请合理补充
- 如果有格式错误，请修正
- 如果医疗术语不准确，请修正
- 如果信息不一致，请调整

请直接返回最终完善的模版，不要添加说明。
            """
            
            # 调用LLM进行验证和完善
            response = await call_llm_with_response(
                user_prompt=verification_prompt,
                model=config.AGENT_MODEL,
                temperature=0.05,  # 更低的温度，确保准确性
                max_tokens=2000
            )
            
            final_template = response.choices[0].message.content.strip()
            
            self.logger.info("✅ 模版验证和完善完成")
            return final_template
            
        except Exception as e:
            self.logger.error(f"❌ 验证和完善模版失败: {e}")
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
            if consultation_info.get("target_department"):
                response_lines.append(f"🏥 目标科室: {consultation_info['target_department']}")
            
            if consultation_info.get("urgency") == "urgent":
                response_lines.append("🚨 紧急程度: 紧急")
            else:
                response_lines.append("⏰ 紧急程度: 普通")
            
            response_lines.extend([
                f"📝 会诊类型: {consultation_info.get('consultation_type', 'general')}",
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
                    "timestamp": datetime.datetime.now().isoformat(),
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

    async def _llm_enhance_template_info(self, template: str, query: str,
                                       patient_context: Dict[str, Any],
                                       consultation_info: Dict[str, Any]) -> str:
        """
        使用LLM智能推断申请科室和其他信息
        
        Args:
            template: 当前模版
            query: 用户查询
            patient_context: 患者上下文
            consultation_info: 会诊信息
            
        Returns:
            LLM增强后的模版
        """
        try:
            # 导入LLM调用函数
            from ...agents.llm_instance import call_llm_with_response
            from ...core.config import config
            
            enhancement_prompt = f"""
你是一个专业的医疗会诊申请专家。请基于以下信息，智能完善会诊申请单模版中的缺失信息。

**用户查询**: {query}

**当前模版**:
{template}

**患者上下文**: 
{json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

**会诊信息**: 
{json.dumps(consultation_info, ensure_ascii=False, indent=2)}

**智能完善要求**:
1. **申请科室推断**: 基于查询内容和患者诊断，智能推断最合适的申请科室
2. **申请医生信息**: 填写合理的申请医生信息（如"主治医师"）
3. **联系方式**: 填写合理的联系方式格式
4. **会诊目的细化**: 基于患者病情，细化会诊目的
5. **特殊要求**: 如果需要，添加合理的特殊要求

**科室推断规则**:
- 心脏相关疾病 → 心内科
- 神经系统疾病 → 神经内科  
- 呼吸系统疾病 → 呼吸科
- 消化系统疾病 → 消化科
- 肿瘤相关 → 肿瘤科
- 骨科疾病 → 骨科
- 儿童疾病 → 儿科
- 妇科疾病 → 妇产科
- 眼部疾病 → 眼科
- 耳鼻喉疾病 → 耳鼻喉科
- 皮肤疾病 → 皮肤科
- 精神心理疾病 → 精神科
- 中医相关 → 中医科
- 不明确或复杂疾病 → 内科

**输出要求**:
- 直接返回完善后的完整模版
- 保持原有的Markdown格式
- 确保医疗术语的准确性
- 不要添加额外的解释或说明

请开始智能完善会诊申请单模版：
            """
            
            # 调用LLM进行智能完善
            response = await call_llm_with_response(
                user_prompt=enhancement_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1,
                max_tokens=2000
            )
            
            enhanced_template = response.choices[0].message.content.strip()
            
            self.logger.info("✅ LLM智能完善模版信息完成")
            return enhanced_template
            
        except Exception as e:
            self.logger.error(f"❌ LLM智能完善模版信息失败: {e}")
            return template  # 返回原始模版
