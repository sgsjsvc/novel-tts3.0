#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试批量并发查询功能
"""

import asyncio
import aiohttp
import json
import time

async def test_batch_query():
    """测试批量并发查询功能"""
    base_url = "http://localhost:8080/gemini"

    # 测试数据 - 多个提示词
    test_prompts = [
        "你好，请简单介绍一下自己",
        "什么是人工智能？",
        "请解释一下机器学习的基本概念",
        "Python和JavaScript有什么区别？",
        "如何学习编程？"
    ]

    print(f"开始测试批量并发查询功能...")
    print(f"测试提示词数量: {len(test_prompts)}")
    print(f"测试提示词: {test_prompts}")
    print("-" * 50)

    try:
        async with aiohttp.ClientSession() as session:
            # 发送批量查询请求
            payload = {
                "prompts": test_prompts,
                "model": None  # 使用默认模型
            }

            start_time = time.time()

            async with session.post(
                f"{base_url}/batch_query",
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:

                end_time = time.time()
                duration = end_time - start_time

                print(f"请求状态码: {response.status}")
                print(f"请求耗时: {duration:.2f}秒")

                if response.status == 200:
                    result = await response.json()
                    print(f"响应数据:")
                    print(json.dumps(result, indent=2, ensure_ascii=False))

                    # 分析结果
                    print("\n" + "=" * 50)
                    print("结果分析:")
                    stats = result.get("stats", {})
                    print(f"总请求数: {stats.get('total', 0)}")
                    print(f"成功数量: {stats.get('success', 0)}")
                    print(f"失败数量: {stats.get('failed', 0)}")

                    # 显示每个请求的结果
                    prompts = result.get("prompts", [])
                    results = result.get("results", [])

                    print("\n详细结果:")
                    for i, (prompt, result) in enumerate(zip(prompts, results)):
                        status = "✅ 成功" if result is not None else "❌ 失败"
                        print(f"{i+1}. {prompt[:30]}... - {status}")
                        if result:
                            print(f"   结果: {result[:100]}...")
                        else:
                            print(f"   结果: 无")
                else:
                    error_text = await response.text()
                    print(f"错误响应: {error_text}")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_batch_query())