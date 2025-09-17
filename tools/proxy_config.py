# -*- coding: utf-8 -*-
"""
代理配置文件
================

本文件用于配置智普AI API的代理设置。
如果需要自定义代理地址，请修改以下配置。

配置方法：
1. 直接修改 PROXY_URL 为你的代理地址
2. 或者设置环境变量：HTTP_PROXY 和 HTTPS_PROXY

支持的代理格式：
- http://127.0.0.1:7890  (本地代理)
- http://proxy.company.com:8080  (企业代理)
- socks5://127.0.0.1:1080  (SOCKS5代理)
"""
import os

# 默认代理配置
PROXY_URL = "http://127.0.0.1:7897"

# 是否启用代理
ENABLE_PROXY = True

# 代理超时时间（秒）
PROXY_TIMEOUT = 60

# 跳过SSL验证（避免代理SSL证书问题）
VERIFY_SSL = False

def get_proxy_config():
    """获取代理配置"""
    # 首先检查环境变量
    http_proxy = os.environ.get('http_proxy') or os.environ.get('HTTP_PROXY')
    https_proxy = os.environ.get('https_proxy') or os.environ.get('HTTPS_PROXY')

    if http_proxy:
        return {
            'http': http_proxy,
            'https': https_proxy or http_proxy,
            'enabled': True
        }

    # 然后使用配置文件设置
    if ENABLE_PROXY:
        return {
            'http': PROXY_URL,
            'https': PROXY_URL,
            'enabled': True
        }

    # 不使用代理
    return {'enabled': False}

if __name__ == "__main__":
    import os
    print("当前代理配置:")
    config = get_proxy_config()
    print(f"代理启用: {config['enabled']}")
    if config['enabled']:
        print(f"HTTP代理: {config['http']}")
        print(f"HTTPS代理: {config['https']}")