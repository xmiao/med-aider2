"""
会诊申请策略
处理会诊申请相关的查询，包括获取模版和填写申请单
"""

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
            # 步骤1: 获取会诊申请单模版
            template_result = await self._get_consultation_template()
            
            if not template_result["success"]:
                return template_result
            
            template = template_result["template"]
            
            # 步骤2: 基于患者上下文和查询信息填写模版
            filled_template = await self._fill_consultation_template(
                template, query, patient_context, consultation_info, context_messages
            )
            
            # 步骤3: 生成会诊申请响应
            response = await self._generate_consultation_response(
                filled_template, consultation_info, patient_context
            )
            
            return self._create_result(
                success=True,
                response=response,
                session_id=session_id,
                data={
                    "consultation_info": consultation_info,
                    "filled_template": filled_template,
                    "template_used": template_result["template_name"]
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
            
            # 构建填写模版的提示
            fill_prompt = f"""
请根据以下信息填写会诊申请单模版：

用户查询：{query}

会诊信息：
{json.dumps(consultation_info, ensure_ascii=False, indent=2)}

患者上下文：
{json.dumps(patient_context, ensure_ascii=False, indent=2) if patient_context.get("success") else "无患者上下文"}

会诊申请单模版：
{template}

请按照模版格式，基于提供的信息填写完整的会诊申请单。
如果某些信息缺失，请根据医疗常识合理推断，并用[待确认]标记。
确保填写的内容专业、准确、完整。
            """
            
            # 调用LLM填写模版
            response = await call_llm_with_response(
                user_prompt=fill_prompt,
                model=config.AGENT_MODEL,
                temperature=0.1
            )
            
            filled_template = response.choices[0].message.content
            
            self.logger.info("✅ 成功填写会诊申请单模版")
            
            return filled_template
            
        except Exception as e:
            self.logger.error(f"❌ 填写会诊申请单模版失败: {e}")
            # 如果填写失败，返回原始模版并添加错误信息
            return f"{template}\n\n⚠️ 模版填写失败: {e}\n\n原始查询: {query}"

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

