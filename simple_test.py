#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单测试脚本
"""

import requests
import json

def test_simple():
    base_url = "http://localhost:8080"

    print("测试API连接...")

    try:
        # 测试根路径
        response = requests.get(f"{base_url}/")
        print(f"根路径状态码: {response.status_code}")
        print(f"根路径响应: {response.json()}")

        # 测试Gemini路由
        response = requests.get(f"{base_url}/gemini/")
        print(f"Gemini页面状态码: {response.status_code}")

        # 测试账号列表
        response = requests.get(f"{base_url}/gemini/accounts")
        print(f"账号列表状态码: {response.status_code}")
        if response.status_code == 200:
            accounts = response.json()
            print(f"账号数量: {len(accounts)}")

        # 测试批量查询API
        test_data = {
            "prompts": ["测试提示词"],
            "model": None
        }

        response = requests.post(
            f"{base_url}/gemini/batch_query",
            json=test_data,
            headers={"Content-Type": "application/json"}
        )
        print(f"批量查询状态码: {response.status_code}")
        if response.status_code != 200:
            print(f"错误: {response.text}")
        else:
            print("✅ 批量查询API可用")

    except Exception as e:
        print(f"测试失败: {e}")

if __name__ == "__main__":
    test_simple()