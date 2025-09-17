# -*- coding: utf-8 -*-
"""
工具函数模块
"""

import os
import re
import logging
import logging.handlers
from .settings import LOG_DIR, UTILS_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING

# 创建工具函数模块专用的日志记录器
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    # 日志格式化器
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器 - 使用专门的工具函数日志文件
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, UTILS_LOG_FILE),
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


def extract_chapter_number(chap_name: str) -> int:
    """
    提取章节名称中的数字编号

    Args:
        chap_name (str): 章节名称

    Returns:
        int: 章节编号，如果无法提取则返回99999
    """
    logger.debug(f"开始提取章节编号: {chap_name}")
    # 匹配 "第X章/节/回" 格式，支持数字和中文数字
    match = re.search(r'第?([0-9零一二三四五六七八九十百千万]+)[章节回]', chap_name)
    if match:
        try:
            # 如果是阿拉伯数字，直接转换为整数
            if match.group(1).isdigit():
                result = int(match.group(1))
                logger.debug(f"提取到章节编号（数字）: {result}")
                return result
            else:
                # 对于中文数字，返回其长度作为排序依据
                result = len(match.group(1))
                logger.debug(f"提取到章节编号（中文长度）: {result}")
                return result
        except ValueError:
            # 转换失败时，返回长度作为排序依据
            result = len(match.group(1))
            logger.debug(f"提取到章节编号（转换失败，使用长度）: {result}")
            return result
    # 无法匹配时返回一个较大的数，确保无法匹配的章节排在最后
    logger.debug(f"无法提取章节编号，返回默认值: 99999")
    return 99999


def is_only_punct(line: str) -> bool:
    """
    判断一行是否基本上只包含标点符号或空白

    Args:
        line (str): 待检查的文本行

    Returns:
        bool: 如果只包含标点符号返回True，否则返回False
    """
    logger.debug(f"检查标点符号: '{line[:50]}...'")
    # 去除引号和首尾空白
    line_clean = line.strip('“”"\'‘’').strip()
    if not line_clean:
        logger.debug("空行或纯空白，返回True")
        return True

    # 定义标点符号集合
    punctuation_set = set('。，、？！,.!?;:，；：…—-~`"“”‘’\'·•')
    # 检查是否全部为标点符号
    if all(char in punctuation_set for char in line_clean):
        logger.debug(f"全为标点符号: True")
        return True

    # 检查是否为连续的点号
    if re.fullmatch(r'[.．。…]{3,}', line_clean):
        logger.debug(f"连续点号: True")
        return True

    logger.debug(f"非标点符号: False")
    return False