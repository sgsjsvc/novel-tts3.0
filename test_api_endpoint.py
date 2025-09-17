#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试API端点是否正常响应
"""

import asyncio
import aiohttp
import json

async def test_api_endpoint():
    """测试API端点是否正常响应"""
    base_url = "http://localhost:8080/gemini"

    print(f"测试API端点可用性...")
    print("-" * 50)

    try:
        async with aiohttp.ClientSession() as session:
            # 1. 测试获取账号列表
            print("1. 测试获取账号列表...")
            async with session.get(f"{base_url}/accounts") as response:
                print(f"   状态码: {response.status}")
                if response.status == 200:
                    data = await response.json()
                    print(f"   账号数量: {len(data)}")
                else:
                    print(f"   错误: {await response.text()}")

            # 2. 测试系统配置
            print("\n2. 测试获取系统配置...")
            async with session.get(f"{base_url}/system_config") as response:
                print(f"   状态码: {response.status}")
                if response.status == 200:
                    data = await response.json()
                    print(f"   系统最大并发数: {data.get('system_max_concurrency', 'N/A')}")
                else:
                    print(f"   错误: {await response.text()}")

            # 3. 测试批量查询API路由是否存在
            print("\n3. 测试批量查询API路由...")
            test_payload = {
                "prompts": ["测试"],
                "model": None
            }

            async with session.post(
                f"{base_url}/batch_query",
                json=test_payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                print(f"   状态码: {response.status}")
                if response.status != 200:
                    print(f"   错误: {await response.text()}")
                else:
                    print("   ✅ 批量查询API路由可用")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_api_endpoint())