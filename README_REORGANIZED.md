# Med-Aider2 项目重构说明

## 当前问题分析

### 1. 模块职责不清晰
- `src/agent.py` 和 `src/agent/` 目录存在功能重叠
- 智能体核心逻辑分散在多个文件中
- MCP相关代码与API代码混合

### 2. 缺乏清晰的层次结构
- 没有明确的包结构划分
- 配置、工具、服务器代码混杂
- 数据访问层不明确

### 3. 重构目标
- 清晰的模块职责分离
- 统一的配置管理
- 标准化的包结构
- 易于扩展和维护

## 新的目录结构设计

```
med-aider2/
├── README.md
├── setup.py
├── requirements.txt
├── main.py                    # 主入口点
├── config/                    # 配置管理
│   ├── __init__.py
│   ├── settings.py           # 应用配置
│   └── mcp_config.py         # MCP服务器配置
├── core/                      # 核心业务逻辑
│   ├── __init__.py
│   ├── agent/                # 智能体模块
│   │   ├── __init__.py
│   │   ├── clinical_reasoning.py
│   │   ├── conversation_manager.py
│   │   ├── instruction_handler.py
│   │   ├── reasoning_chain.py
│   │   ├── recursive_analysis.py
│   │   └── patient_record.py
│   ├── emr/                  # EMR集成模块
│   │   ├── __init__.py
│   │   ├── integration.py
│   │   └── data_models.py
│   └── optimizations/        # 性能优化
│       ├── __init__.py
│       ├── caching.py
│       └── async_utils.py
├── mcp/                      # MCP协议实现
│   ├── __init__.py
│   ├── server.py             # MCP服务器
│   ├── tools.py              # MCP工具定义
│   └── emr_server.py         # EMR MCP服务器
├── api/                      # REST API层
│   ├── __init__.py
│   ├── app.py                # FastAPI应用
│   ├── routes/               # API路由
│   │   ├── __init__.py
│   │   ├── chat.py
│   │   ├── memory.py
│   │   └── health.py
│   └── models/               # API数据模型
│       ├── __init__.py
│       ├── requests.py
│       └── responses.py
├── data/                     # 数据层
│   ├── __init__.py
│   ├── repositories/         # 数据访问
│   │   ├── __init__.py
│   │   └── patient_repository.py
│   └── patient_records/      # 患者数据文件
│       ├── patient_001.json
│       ├── patient_002.json
│       └── patient_003.json
├── utils/                    # 工具函数
│   ├── __init__.py
│   ├── helpers.py
│   └── validators.py
└── scripts/                  # 脚本文件
    ├── start.sh
    ├── cleanup_ports.sh
    └── test_mcp_server.py
```

## 重构原则

### 1. 单一职责原则
- 每个模块/包只负责一个特定的功能领域
- 避免功能交叉和重复

### 2. 依赖倒置原则
- 高层模块不依赖低层模块
- 通过接口和抽象类进行解耦

### 3. 开闭原则
- 对扩展开放，对修改关闭
- 易于添加新功能而不影响现有代码

### 4. 清晰的层次结构
- 配置层 → 数据层 → 业务逻辑层 → API层
- 明确的依赖关系

## 实施步骤

1. **创建新的目录结构**
2. **迁移现有代码到对应位置**
3. **更新导入语句和依赖关系**
4. **测试重构后的功能**
5. **更新文档和配置**

## 预期收益

- **更好的可维护性**：清晰的模块边界
- **更高的可扩展性**：易于添加新功能
- **更低的耦合度**：模块间依赖明确
- **更好的测试性**：可以独立测试各个模块
- **更清晰的架构**：新开发者容易理解项目结构
