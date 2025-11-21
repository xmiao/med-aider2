# Med-Aider2 MCP Package

基于Model Context Protocol (MCP) 标准的EMR系统工具包，为医疗AI助手提供标准化的电子病历数据访问接口。

## 特性

- ✅ **MCP标准兼容**: 完全符合Model Context Protocol标准
- 🏥 **EMR系统集成**: 提供完整的电子病历数据访问能力
- 🔧 **6个核心工具**: 患者记录、症状搜索、病史获取等
- 📊 **智能分析**: 自动风险评估和趋势分析
- 🚀 **高性能**: 单例模式确保高效数据访问
- 🛡️ **错误处理**: 完整的错误响应和验证机制

## 安装

### 从PyPI安装

```bash
pip install med-aider2-mcp
```

### 从源码安装

```bash
git clone https://github.com/med-aider2/med-aider2-mcp.git
cd med-aider2-mcp
pip install -e .
```

## 快速开始

### 1. 基本使用

```python
from mcp_package import call_tool, list_tools

# 列出可用工具
tools = list_tools()
print(f"可用工具: {len(tools)}个")

# 获取患者记录
result = call_tool("get_patient_record", patient_id="P001")
if result.get("success"):
    record = result["record"]
    print(f"患者: {record['name']} ({record['age']}岁)")
```

### 2. 使用EMR服务器

```python
from mcp_package import EMRServer

# 创建EMR服务器实例
emr_server = EMRServer()

# 获取可用患者
patients = emr_server.get_available_patients()
print(f"可用患者: {patients}")

# 获取患者完整病历
record = emr_server.get_patient_record("P001")
```

### 3. 症状搜索

```python
from mcp_package import call_tool

# 根据症状搜索患者
result = call_tool("search_patients_by_symptoms", symptoms=["发热", "咳嗽"])
if result.get("success"):
    for patient in result["matched_patients"]:
        print(f"{patient['name']}: {patient['matched_symptoms']}")
```

## MCP工具列表

| 工具名称 | 描述 | 必需参数 |
|---------|------|----------|
| `get_patient_record` | 获取患者完整病历信息 | `patient_id` |
| `get_emr_page_context` | 获取EMR页面上下文信息 | `patient_id` |
| `search_patients_by_symptoms` | 根据症状搜索匹配的患者 | `symptoms` |
| `get_medical_history` | 获取患者详细病史信息 | `patient_id` |
| `get_treatment_plan` | 获取患者治疗计划 | `patient_id` |
| `get_available_patients` | 获取可用的患者列表 | 无 |

## 完整示例

### 患者全面评估

```python
from mcp_package import call_tool

def comprehensive_patient_assessment(patient_id):
    """患者全面评估"""
    
    # 1. 获取基本信息
    record_result = call_tool("get_patient_record", patient_id=patient_id)
    if not record_result.get("success"):
        print(f"获取患者记录失败: {record_result.get('error')}")
        return
    
    record = record_result["record"]
    print(f"👤 患者: {record['name']} ({record['age']}岁)")
    print(f"主诉: {record['current_visit']['chief_complaint']}")
    
    # 2. 获取病史
    history_result = call_tool("get_medical_history", patient_id=patient_id)
    if history_result.get("success"):
        history = history_result["medical_history"]
        print(f"📋 病史: {', '.join(history.get('chronic_conditions', []))}")
    
    # 3. 获取治疗计划
    treatment_result = call_tool("get_treatment_plan", patient_id=patient_id)
    if treatment_result.get("success"):
        treatment = treatment_result["treatment_plan"]
        print(f"💊 治疗: {', '.join(treatment.get('medications', []))}")

# 使用示例
comprehensive_patient_assessment("P001")
```

### EMR页面导航

```python
from mcp_package import call_tool

def navigate_emr_pages(patient_id):
    """EMR页面导航"""
    
    # 概览页面
    overview = call_tool("get_emr_page_context", 
                        patient_id=patient_id, page_type="overview")
    if overview.get("success"):
        print(f"📄 {overview['context']['current_page']}")
    
    # 实验室页面
    labs = call_tool("get_emr_page_context", 
                    patient_id=patient_id, page_type="labs")
    if labs.get("success"):
        print(f"🔬 {labs['context']['current_page']}")
    
    # 药物页面
    meds = call_tool("get_emr_page_context", 
                    patient_id=patient_id, page_type="medications")
    if meds.get("success"):
        print(f"💊 {meds['context']['current_page']}")

navigate_emr_pages("P001")
```

## MCP服务器集成

### 作为MCP服务器运行

```python
from mcp_package.mcp_server import MCPServer
import asyncio

async def main():
    # 创建MCP服务器
    server = MCPServer()
    
    # 初始化
    await server.initialize()
    
    # 列出工具
    tools = await server.list_tools()
    print(f"可用工具: {len(tools['tools'])}个")
    
    # 调用工具
    result = await server.call_tool("get_available_patients", {})
    print(result)

asyncio.run(main())
```

### 命令行接口

```bash
# 运行MCP服务器测试
python -m mcp_package.mcp_server

# 使用CLI工具
med-aider2-mcp --help
```

## 数据格式

### 患者记录结构

```json
{
  "patient_id": "P001",
  "name": "张三",
  "age": 45,
  "gender": "male",
  "current_visit": {
    "chief_complaint": "发热、咳嗽、咽痛3天",
    "symptoms": ["发热(最高38.5°C)", "咳嗽(干咳)", "咽痛"],
    "vital_signs": {
      "temperature": "38.2°C",
      "blood_pressure": "135/85 mmHg",
      "heart_rate": "92 bpm"
    },
    "lab_results": {
      "cbc": {
        "wbc": "12.5 × 10^9/L",
        "neutrophils": "78%",
        "lymphocytes": "15%"
      },
      "crp": "25 mg/L"
    }
  },
  "medical_history": {
    "chronic_conditions": ["高血压", "2型糖尿病"],
    "allergies": ["青霉素"],
    "surgeries": ["阑尾切除术(2015年)"],
    "medications": ["二甲双胍 500mg bid", "赖诺普利 10mg qd"]
  },
  "assessment": {
    "primary_diagnosis": "急性上呼吸道感染",
    "severity": "中度"
  },
  "treatment_plan": {
    "medications": [
      "对乙酰氨基酚 500mg prn (发热/疼痛时)",
      "布洛芬 400mg prn (发热/疼痛时)",
      "复方甘草片 2片 tid"
    ],
    "procedures": ["多喝水，充分休息"]
  },
  "emr_context": {
    "current_page": "患者概览",
    "active_alerts": ["白细胞升高警报"],
    "recent_activities": ["生命体征测量", "实验室检查"]
  }
}
```

## 开发指南

### 添加新工具

1. 在 `mcp_package/tools.py` 中添加工具定义
2. 在 `MCP_TOOLS` 列表中注册工具
3. 在 `call_tool` 函数中实现工具逻辑
4. 在 `EMRServer` 类中添加对应方法

### 测试

```bash
# 运行单元测试
pytest tests/

# 运行综合测试
python test_mcp_comprehensive.py

# 运行性能测试
python test_mcp_performance.py
```

### 代码质量

```bash
# 代码格式化
black mcp_package/

# 类型检查
mypy mcp_package/

# 导入排序
isort mcp_package/
```

## 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 支持

- 📧 邮箱: support@med-aider2.com
- 🐛 问题: [GitHub Issues](https://github.com/med-aider2/med-aider2-mcp/issues)
- 📚 文档: [项目文档](https://med-aider2.github.io/med-aider2-mcp/)

## 致谢

感谢以下项目的启发和支持：

- [Model Context Protocol](https://modelcontextprotocol.io/)
- [OpenAI](https://openai.com/)
- [医疗AI社区](https://github.com/medical-ai)

---

**Med-Aider2 MCP Package** - 让医疗AI更智能地访问EMR数据 🏥✨
