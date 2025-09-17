# -*- coding: utf-8 -*-
"""
基于数据库的角色名提取模块
==========================

本模块替代原有的Excel文件存储方式，使用数据库存储角色信息。
从文本文件中提取人物名字和性别，并保存到SQLite数据库。

作者: Claude Code
版本: 2.0
创建时间: 2025-09-17
"""

import os
import re
import logging
import sys
from typing import Dict, List, Optional
from .character_db import get_character_db
from .character_json_manager import (
    get_novel_characters, get_character_modelname_by_name,
    delete_novel_characters, extract_names_from_txt_json
)
from .settings import LOG_DIR, NAME_EXTRACTOR_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING

# 配置日志
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器 - 使用专门的角色名提取器日志文件
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, NAME_EXTRACTOR_LOG_FILE),
        maxBytes=LOG_MAX_SIZE,
        backupCount=LOG_BACKUP_COUNT,
        encoding=LOG_ENCODING
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

def get_random_character_id(db, gender: str, used_ids: set) -> Optional[int]:
    """
    从数据库中随机获取一个未被使用的角色ID

    Args:
        db: 数据库实例
        gender: 角色性别
        used_ids: 已使用的ID集合

    Returns:
        Optional[int]: 随机获取的角色ID，如果没有可用ID则返回None
    """
    try:
        # 获取所有模型列表
        all_models = db.get_all_models()

        # 根据性别筛选
        if gender in ["男", "女"]:
            available_models = [m for m in all_models if m["gender"] == gender]
        else:
            available_models = all_models
            logger.warning(f"⚠️ 性别='{gender}' 非标准值，从所有模型中随机分配")

        # 移除已使用的ID
        available_models = [m for m in available_models if m["id"] not in used_ids]

        if not available_models:
            logger.error(f"没有可用的角色ID（性别={gender}）")
            return None

        # 随机选择一个模型
        import random
        selected_model = random.choice(available_models)
        return selected_model["id"]

    except Exception as e:
        logger.error(f"随机获取角色ID时发生错误: {e}", exc_info=True)
        return None

def extract_names_from_txt_db(txt_file_path: str) -> str:
    """
    从文本文件中提取人物名字和性别，调用随机ID分配函数，保存到JSON文件。

    Args:
        txt_file_path: 文本文件路径

    Returns:
        str: 小说名称（成功时）或错误信息（失败时）
    """
    # 使用JSON文件版本的提取函数
    return extract_names_from_txt_json(txt_file_path)

def get_novel_characters(novel_name: str) -> List[Dict[str, any]]:
    """
    获取指定小说的角色列表

    Args:
        novel_name: 小说名称

    Returns:
        List[Dict[str, any]]: 角色信息列表
    """
    db = get_character_db()
    return db.get_novel_characters(novel_name)

def get_character_id_by_name(novel_name: str, character_name: str) -> Optional[int]:
    """
    根据角色名获取角色ID

    Args:
        novel_name: 小说名称
        character_name: 角色名称

    Returns:
        Optional[int]: 角色ID，如果不存在则返回None
    """
    db = get_character_db()
    return db.get_character_id_by_name(novel_name, character_name)

def delete_novel_characters(novel_name: str) -> bool:
    """
    删除指定小说的所有角色映射

    Args:
        novel_name: 小说名称

    Returns:
        bool: 删除是否成功
    """
    db = get_character_db()
    return db.delete_novel_characters(novel_name)

# =========================
# 主入口
# =========================
if __name__ == "__main__":
    logger.info("=" * 20 + " 基于数据库的角色名提取脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        logger.warning("启动参数不足：未提供输入TXT文件。")
        print("用法: python extract_character_names_db.py <txt文件路径>")
        sys.exit(1)

    txt_file_path = sys.argv[1]

    try:
        novel_name = extract_names_from_txt_db(txt_file_path)
        if novel_name:
            print(f"\n✅ 成功: 人物列表已提取并保存到数据库，小说名称: {novel_name}")

            # 显示提取的角色列表
            characters = get_novel_characters(novel_name)
            if characters:
                print(f"\n📋 角色列表:")
                for char in characters:
                    print(f"   - {char['name']} (ID: {char['id']}, 性别: {char['gender']})")
        else:
            print(f"\n❌ 失败: 未能完成提取。请检查日志 'logs/name_extractor.log' 获取详细信息。")
    except Exception as e:
        logger.critical(f"处理文件 {txt_file_path} 时发生未捕获的严重错误。", exc_info=True)
        print(f"\n❌ 错误: 发生意外错误。详情请查看日志文件 'logs/name_extractor.log'。")
        sys.exit(1)
    finally:
        logger.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")