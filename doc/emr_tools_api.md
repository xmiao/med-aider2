# EMR工具MCP协议文档

## 概述

Med-Aider2 EMR系统基于Model Context Protocol (MCP)标准，提供了丰富的工具集用于访问和管理患者病历信息。本文档描述了如何通过MCP协议获取和使用这些工具。

## 通过MCP协议获取工具列表

EMR系统通过MCP协议的`@app.list_tools()`装饰器提供工具列表，通过`call_tool`方法处理工具调用。

### MCP服务器启动

```bash
cd emr_sys
python -m emr_sys.core.emr_server
```

### 获取工具列表

使用MCP客户端连接到EMR服务器后，调用`list_tools()`方法获取可用工具列表：

```python
import asyncio
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession

async def get_emr_tools():
    server_params = {
        "command": "python",
        "args": ["-m", "emr_sys.core.emr_server"],
    }
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # 获取工具列表
            tools_result = await session.list_tools()
            tools = tools_result.tools
            
            print(f"找到 {len(tools)} 个工具:")
            for tool in tools:
                print(f"- {tool.name}: {tool.description}")
                print(f"  参数: {tool.inputSchema}")

asyncio.run(get_emr_tools())
```

### 工具调用示例

```python
async def call_emr_tool():
    server_params = {
        "command": "python",
        "args": ["-m", "emr_sys.core.emr_server"],
    }
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # 调用获取患者记录工具
            result = await session.call_tool("get_patient_record", {"patient_id": "P001"})
            print(f"工具调用结果: {result.content[0].text}")
```

### 响应格式

MCP协议返回的工具列表格式：

```json
{
  "tools": [
    {
      "name": "get_patient_record",
      "description": "获取患者完整病历信息",
      "inputSchema": {
        "type": "object",
        "properties": {
          "patient_id": {
            "type": "string",
            "description": "患者ID (例如: P001, P002)"
          }
        },
        "required": ["patient_id"]
      }
    }
  ]
}
```

## 可用工具列表

### 1. get_patient_record
- **描述**: 获取患者完整病历信息
- **参数**: 
  - `patient_id` (string, 必需): 患者ID

### 2. get_emr_page_context
- **描述**: 获取EMR页面上下文信息
- **参数**:
  - `patient_id` (string, 必需): 患者ID
  - `page_type` (string, 可选): 页面类型 (current, overview, labs, medications)，默认为"current"

### 3. search_patients_by_symptoms
- **描述**: 根据症状搜索匹配的患者
- **参数**:
  - `symptoms` (array, 必需): 症状列表

### 4. get_medical_history
- **描述**: 获取患者详细病史信息
- **参数**:
  - `patient_id` (string, 必需): 患者ID

### 5. get_treatment_plan
- **描述**: 获取患者治疗计划
- **参数**:
  - `patient_id` (string, 必需): 患者ID

### 6. get_available_patients
- **描述**: 获取可用的患者列表
- **参数**: 无

### 7. open_patient_record
- **描述**: 根据患者姓名打开患者病历
- **参数**:
  - `patient_name` (string, 必需): 患者姓名

## 工具注解

所有EMR工具都已在代码中添加了详细的注解，包括：

- **类级别注解**: 在 `MCPEMRTools` 和 `MCPEMRServer` 类中添加了工具列表说明
- **方法级别注解**: 每个工具方法都有详细的参数说明和返回值描述
- **MCP协议支持**: 通过标准的MCP协议提供工具发现和调用

## 集成方式

### 1. MCP协议集成（推荐）
通过MCP协议访问EMR工具，支持标准化的工具发现和调用：

```python
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession

async def use_emr_tools():
    server_params = {
        "command": "python",
        "args": ["-m", "emr_sys.core.emr_server"],
    }
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # 发现可用工具
            tools_result = await session.list_tools()
            
            # 调用具体工具
            result = await session.call_tool("get_patient_record", {"patient_id": "P001"})
```

### 2. 智能体集成
通过智能体框架自动发现和调用EMR工具：

```python
from src.services.mcp.emr_mcp_client import EMRMCPClient

async def agent_integration():
    client = EMRMCPClient()
    await client.connect()
    
    # 智能体会自动发现和调用合适的EMR工具
    tools = await client.list_tools()
```

## 错误处理

MCP协议使用标准的错误处理机制：

- 工具调用失败时返回包含错误信息的TextContent
- 未知工具名称时返回错误信息
- 参数验证失败时返回详细的错误描述

## 版本信息

- **MCP服务器版本**: 1.0.0
- **EMR服务版本**: 2.0.0
- **协议版本**: Model Context Protocol 1.22.0
- **最后更新**: 2025-11-22
