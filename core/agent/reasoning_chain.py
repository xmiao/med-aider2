"""
思维链记录模块
负责记录和管理临床推理的思维过程
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ReasoningChain:
    """思维链记录"""
    
    def __init__(self):
        self.steps = []  # 推理步骤
        self.hypotheses = []  # 假设列表
        self.evidence = []  # 证据列表
        self.conclusions = []  # 结论列表
    
    def add_step(self, step_type: str, content: str, confidence: float = None):
        """添加推理步骤"""
        self.steps.append({
            "type": step_type,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "confidence": confidence
        })
    
    def to_markdown(self) -> str:
        """转换为Markdown格式的思维链"""
        md = "## 🧠 思维链推理过程\n\n"
        
        for i, step in enumerate(self.steps, 1):
            md += f"### 步骤 {i}: {step['type']}\n"
            md += f"{step['content']}\n"
            if step.get('confidence'):
                md += f"*置信度: {step['confidence']}*\n"
            md += "\n"
        
        return md
    
    def add_hypothesis(self, hypothesis: str, supporting_evidence: List[str] = None):
        """添加假设"""
        self.hypotheses.append({
            "hypothesis": hypothesis,
            "supporting_evidence": supporting_evidence or [],
            "timestamp": datetime.now().isoformat()
        })
    
    def add_evidence(self, evidence_type: str, content: str, source: str = None):
        """添加证据"""
        self.evidence.append({
            "type": evidence_type,
            "content": content,
            "source": source,
            "timestamp": datetime.now().isoformat()
        })
    
    def add_conclusion(self, conclusion: str, confidence: float = None):
        """添加结论"""
        self.conclusions.append({
            "conclusion": conclusion,
            "confidence": confidence,
            "timestamp": datetime.now().isoformat()
        })
    
    def get_summary(self) -> Dict[str, Any]:
        """获取思维链摘要"""
        return {
            "total_steps": len(self.steps),
            "total_hypotheses": len(self.hypotheses),
            "total_evidence": len(self.evidence),
            "total_conclusions": len(self.conclusions),
            "latest_step": self.steps[-1] if self.steps else None,
            "latest_hypothesis": self.hypotheses[-1] if self.hypotheses else None,
            "latest_conclusion": self.conclusions[-1] if self.conclusions else None
        }
    
    def clear(self):
        """清空思维链"""
        self.steps.clear()
        self.hypotheses.clear()
        self.evidence.clear()
        self.conclusions.clear()
    
    def get_chain(self) -> List[Dict]:
        """获取完整的思维链"""
        return self.steps
