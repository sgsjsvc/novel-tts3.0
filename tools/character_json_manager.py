# -*- coding: utf-8 -*-
"""
基于JSON文件的角色映射管理模块
===============================

本模块使用JSON文件存储小说角色映射关系，替代数据库存储方式。
每个小说目录下都有一个characters.json文件存储该小说的角色信息。

作者: Claude Code
版本: 2.0
创建时间: 2025-09-17
"""

import os
import json
import logging
import logging.handlers
import random
import re
from typing import Dict, List, Optional
from .settings import GENERATED_DIR, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING, LOG_DIR

# 配置日志
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, "character_json_manager.log"),
        maxBytes=LOG_MAX_SIZE,
        backupCount=LOG_BACKUP_COUNT,
        encoding=LOG_ENCODING
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

def get_characters_file_path(novel_name: str) -> str:
    """
    获取小说角色映射文件的路径

    Args:
        novel_name: 小说名称

    Returns:
        str: characters.json文件路径
    """
    novel_dir = os.path.join(GENERATED_DIR, novel_name)
    return os.path.join(novel_dir, "characters.json")

def load_characters_data(novel_name: str) -> Dict:
    """
    加载小说角色映射数据

    Args:
        novel_name: 小说名称

    Returns:
        Dict: 角色映射数据
    """
    file_path = get_characters_file_path(novel_name)

    if not os.path.exists(file_path):
        return {"characters": []}

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"读取角色映射文件失败 {file_path}: {e}")
        return {"characters": []}

def save_characters_data(novel_name: str, data: Dict) -> bool:
    """
    保存小说角色映射数据

    Args:
        novel_name: 小说名称
        data: 角色映射数据

    Returns:
        bool: 保存是否成功
    """
    file_path = get_characters_file_path(novel_name)

    # 确保目录存在
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except IOError as e:
        logger.error(f"保存角色映射文件失败 {file_path}: {e}")
        return False

def get_random_character_modelname(gender: str, used_modelnames: set, all_characters: List[Dict]) -> Optional[str]:
    """
    从所有角色中随机获取一个未被使用的角色模型名称

    Args:
        gender: 角色性别
        used_modelnames: 已使用的modelname集合
        all_characters: 所有角色模型列表

    Returns:
        Optional[str]: 随机获取的角色modelname，如果没有可用则返回None
    """
    try:
        # 根据性别筛选
        if gender in ["男", "女"]:
            available_models = [c for c in all_characters if c.get("gender") == gender]
        else:
            available_models = all_characters
            logger.warning(f"⚠️ 性别='{gender}' 非标准值，从所有模型中随机分配")

        # 移除已使用的modelname
        available_models = [c for c in available_models if c.get("modelname") not in used_modelnames]

        if not available_models:
            logger.error(f"没有可用的角色模型（性别={gender}）")
            return None

        # 随机选择一个模型
        selected_model = random.choice(available_models)
        return selected_model.get("modelname")

    except Exception as e:
        logger.error(f"随机获取角色模型名称时发生错误: {e}", exc_info=True)
        return None

def get_novel_characters(novel_name: str) -> List[Dict[str, any]]:
    """
    获取指定小说的角色列表

    Args:
        novel_name: 小说名称

    Returns:
        List[Dict[str, any]]: 角色信息列表
    """
    data = load_characters_data(novel_name)
    return data.get("characters", [])

def get_character_modelname_by_name(novel_name: str, character_name: str) -> Optional[str]:
    """
    根据角色名获取角色模型名称

    Args:
        novel_name: 小说名称
        character_name: 角色名称

    Returns:
        Optional[str]: 角色模型名称，如果不存在则返回None
    """
    characters = get_novel_characters(novel_name)
    for char in characters:
        if char.get("name") == character_name:
            return char.get("modelname")
    return None

def add_novel_character(novel_name: str, character_name: str, modelname: str, gender: str) -> bool:
    """
    添加小说角色映射

    Args:
        novel_name: 小说名称
        character_name: 角色名称
        modelname: 角色模型名称
        gender: 角色性别

    Returns:
        bool: 添加是否成功
    """
    # 检查是否已存在
    existing_modelname = get_character_modelname_by_name(novel_name, character_name)
    if existing_modelname is not None:
        logger.debug(f"角色 {character_name} 已存在，modelname: {existing_modelname}")
        return True

    # 加载现有数据
    data = load_characters_data(novel_name)

    # 添加新角色
    new_character = {
        "name": character_name,
        "modelname": modelname,
        "gender": gender
    }

    data["characters"].append(new_character)

    # 保存数据
    if save_characters_data(novel_name, data):
        logger.info(f"✅ 为角色 {character_name} 分配modelname: {modelname} (性别: {gender})")
        return True
    else:
        logger.error(f"❌ 保存角色 {character_name} 失败")
        return False

def delete_novel_characters(novel_name: str) -> bool:
    """
    删除指定小说的所有角色映射

    Args:
        novel_name: 小说名称

    Returns:
        bool: 删除是否成功
    """
    file_path = get_characters_file_path(novel_name)

    if os.path.exists(file_path):
        try:
            os.remove(file_path)
            logger.info(f"✅ 删除小说 {novel_name} 的角色映射文件")
            return True
        except IOError as e:
            logger.error(f"❌ 删除角色映射文件失败 {file_path}: {e}")
            return False
    else:
        logger.info(f"小说 {novel_name} 的角色映射文件不存在")
        return True

def extract_names_from_txt_json(txt_file_path: str) -> str:
    """
    从文本文件中提取人物名字和性别，并保存到JSON文件

    Args:
        txt_file_path: 文本文件路径

    Returns:
        str: 小说名称（成功时）或错误信息（失败时）
    """
    logger.info(f"开始从文件提取人物名称: {txt_file_path}")

    if not os.path.isfile(txt_file_path):
        logger.error(f"输入文件不存在: {txt_file_path}")
        raise FileNotFoundError(f"文件不存在: {txt_file_path}")

    names_dict = {}

    # 逐行读取文件
    with open(txt_file_path, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue

            # 匹配角色名和性别
            # 格式: 角色名(性别):对白内容
            m = re.match(r'-?\s*(.+?)\(([男女0])\)\s*[:：]', line)
            if m:
                name = m.group(1).strip()
                gender = m.group(2).strip()

                # 排除旁白和重复角色
                if name != "旁白" and name not in names_dict:
                    names_dict[name] = gender

    logger.info(f"文件读取完成，共找到 {len(names_dict)} 个角色。")

    # 获取小说名称
    novel_name = os.path.basename(os.path.dirname(txt_file_path))

    # 获取所有角色模型
    from .character_db import get_character_db
    db = get_character_db()
    all_characters = db.get_all_models()

    # 获取该小说已存在的角色
    existing_characters = get_novel_characters(novel_name)
    existing_names = {char["name"] for char in existing_characters}
    used_modelnames = {char["modelname"] for char in existing_characters}

    # 追加新角色
    new_character_count = 0
    for name, gender in names_dict.items():
        if name in existing_names:
            logger.debug(f"角色 {name} 已存在于映射中，跳过")
            continue

        # 分配随机角色模型名称
        modelname = get_random_character_modelname(gender, used_modelnames, all_characters)
        if modelname is not None:
            # 添加到JSON文件
            if add_novel_character(novel_name, name, modelname, gender):
                used_modelnames.add(modelname)
                new_character_count += 1
                logger.info(f"✅ 为角色 {name} 分配modelname: {modelname} (性别: {gender})")
            else:
                logger.error(f"❌ 添加角色 {name} 到JSON文件失败")
        else:
            logger.error(f"❌ 无法为角色 {name} 分配角色模型 (性别: {gender})")

    logger.info(f"✅ 处理完成，新增 {new_character_count} 个角色到JSON文件")
    return novel_name