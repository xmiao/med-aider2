import aiohttp
import logging
from typing import Dict, Any, List

# 配置日志记录器
logger = logging.getLogger(__name__)

class EMRHTTPClient:
    """EMR HTTP API 客户端类"""

    def __init__(self, base_url: str = "http://localhost:8001"):
        """初始化 EMR HTTP 客户端"""
        self.base_url = base_url
        self.session = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """获取或创建 aiohttp 会话"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    async def call_api(self, endpoint: str, method: str = "GET", params: Dict = None, data: Dict = None) -> Dict[
        str, Any]:
        """调用 EMR API"""
        try:
            session = await self._get_session()
            url = f"{self.base_url}{endpoint}"

            # logger.info(f"🌐 调用 EMR API: {method} {url}")

            if method.upper() == "GET":
                async with session.get(url, params=params) as response:
                    result = await response.json()
            elif method.upper() == "POST":
                async with session.post(url, json=data) as response:
                    result = await response.json()
            else:
                raise ValueError(f"不支持的 HTTP 方法: {method}")

            # logger.info(f"✅ EMR API 调用成功: {endpoint}")
            return result

        except Exception as e:
            logger.error(f"❌ EMR API 调用失败 {endpoint}: {e}")
            return {"success": False, "error": f"API 调用失败: {e}"}

    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用的工具列表"""
        result = await self.call_api("/mcp/tools")
        return result.get("tools", [])

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具"""
        import json
        result = await self.call_api("/mcp/call_tool", method="POST", data={
            "tool_name": tool_name,
            "arguments": arguments
        })
        
        # EMR 服务返回的 result 字段是 JSON 字符串，需要额外解析
        if result.get("success") and "result" in result:
            try:
                # 解析 result 字段中的 JSON 字符串
                parsed_result = json.loads(result["result"])
                return parsed_result
            except (json.JSONDecodeError, TypeError):
                # 如果解析失败，返回原始结果
                return result
        return result

    async def get_patient_record(self, patient_id: str) -> Dict[str, Any]:
        """获取患者记录"""
        return await self.call_tool("get_patient_record", {"patient_id": patient_id})

    async def get_emr_context(self, patient_id: str, page_type: str = "overview") -> Dict[str, Any]:
        """获取EMR上下文"""
        return await self.call_tool("get_emr_page_context", {
            "patient_id": patient_id,
            "page_type": page_type
        })

    async def get_available_patients(self) -> List[str]:
        """获取可用患者列表"""
        result = await self.call_tool("get_available_patients", {})
        if result.get("success"):
            return result.get("available_patients", [])
        return []

    async def close(self):
        """关闭连接"""
        if self.session and not self.session.closed:
            await self.session.close()


# 自包含测试代码
if __name__ == "__main__":
    import asyncio
    import sys
    
    async def run_self_contained_tests():
        """运行自包含测试"""
        print("🧪 开始 EMR HTTP 客户端自包含测试...")
        
        emr_client = EMRHTTPClient(base_url="http://localhost:8001")
        
        try:
            # 测试 1: 基本连接测试
            print("\n1️⃣ 测试基本连接...")
            tools = await emr_client.get_available_tools()
            print(f"   ✅ 连接成功，获取到 {len(tools)} 个工具")
            
            # 测试 2: 获取患者列表
            print("\n2️⃣ 测试获取患者列表...")
            patients = await emr_client.get_available_patients()
            print(f"   ✅ 获取到 {len(patients)} 个患者: {patients}")
            
            if patients:
                # 测试 3: 获取患者记录
                print(f"\n3️⃣ 测试获取患者记录 (ID: {patients[0]})...")
                record = await emr_client.get_patient_record(patients[0])
                if record.get('success'):
                    patient_info = record.get('record', {}).get('patient_info', {})
                    print(f"   ✅ 成功获取患者记录: {patient_info.get('name', '未知')}")
                else:
                    print(f"   ❌ 获取患者记录失败: {record.get('error')}")
                
                # 测试 4: 获取 EMR 上下文
                print(f"\n4️⃣ 测试获取 EMR 上下文 (ID: {patients[0]})...")
                context = await emr_client.get_emr_context(patients[0])
                if context.get('success'):
                    print(f"   ✅ 成功获取 EMR 上下文")
                else:
                    print(f"   ❌ 获取 EMR 上下文失败: {context.get('error')}")
                
                # 测试 5: 直接调用工具
                print(f"\n5️⃣ 测试直接调用工具 (ID: {patients[0]})...")
                medical_history = await emr_client.call_tool("get_medical_history", {"patient_id": patients[0]})
                if medical_history.get('success'):
                    print(f"   ✅ 成功获取医疗史")
                else:
                    print(f"   ❌ 获取医疗史失败: {medical_history.get('error')}")
            
            # 测试 6: 错误处理
            print(f"\n6️⃣ 测试错误处理...")
            invalid_result = await emr_client.get_patient_record("INVALID_PATIENT_999")
            if not invalid_result.get('success'):
                print(f"   ✅ 错误处理正常: {invalid_result.get('error')}")
            else:
                print(f"   ❌ 错误处理异常")
            
            print(f"\n🎉 自包含测试完成!")
            
        except Exception as e:
            print(f"❌ 测试过程中发生异常: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
        
        finally:
            await emr_client.close()
    
    # 运行测试
    try:
        asyncio.run(run_self_contained_tests())
    except KeyboardInterrupt:
        print("\n⏹️  测试被用户中断")
    except Exception as e:
        print(f"\n💥 测试运行失败: {e}")
        sys.exit(1)
