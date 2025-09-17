# -*- coding: utf-8 -*-
"""
基于JSON文件的批量TTS处理模块（新版TTS API）
===========================================

本模块使用JSON文件存储角色信息，支持从JSON文件读取角色配置。
调用新的TTS API接口生成语音文件。

作者: Claude Code
版本: 2.1
创建时间: 2025-09-17
更新说明: 适配新的TTS服务API，使用POST请求和JSON数据格式
"""

import os
import re
import logging
import logging.handlers
import requests
import json
from pathlib import Path
from tqdm import tqdm
from typing import Optional
from .character_json_manager import get_character_modelname_by_name
from .settings import (
    VOICE_DIR, TTS_SERVICE_URL,
    DEFAULT_NARRATOR_MODEL, DEFAULT_TTS_FORMAT, TTS_TIMEOUT,
    LOG_DIR, BATCH_TTS_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE,
    LOG_BACKUP_COUNT, LOG_ENCODING
)

# 配置常量（从 settings 导入）
TTS_URL = TTS_SERVICE_URL
DEFAULT_FORMAT = DEFAULT_TTS_FORMAT
DEFAULT_TIMEOUT = TTS_TIMEOUT

# 创建批量TTS处理器专用的日志记录器
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    # 日志格式化器
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器 - 使用专门的批量TTS处理日志文件
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, BATCH_TTS_LOG_FILE),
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


def get_character_modelname_from_json(novel_name: str, role: str) -> Optional[str]:
    """从JSON文件获取角色模型名称"""
    # 旁白角色使用默认模型
    if role == "旁白":
        logger.debug(f"使用旁白默认模型: {DEFAULT_NARRATOR_MODEL}")
        return DEFAULT_NARRATOR_MODEL

    modelname = get_character_modelname_by_name(novel_name, role)

    if modelname is None:
        logger.warning(f"角色 '{role}' 在小说 '{novel_name}' 中未找到，使用默认旁白模型")
        return DEFAULT_NARRATOR_MODEL

    return modelname


def extract_role_and_text(line: str) -> tuple:
    """提取角色和对白"""
    # 匹配格式: 角色名(性别):对白内容 或 角色名:对白内容
    match = re.match(r"^(.*?)(（.*?）|\(.*?\))?[:：](.*)", line.strip())
    if match:
        role = match.group(1).strip()
        text = match.group(3).strip()
        # 处理旁白(0)格式，转换为旁白
        if role.startswith("旁白"):
            role = "旁白"
        return role, text
    return "旁白", line.strip()


def request_voice_file(modelname: str, text: str, save_path: str, fmt: str = DEFAULT_FORMAT) -> bool:
    """调用新的TTS接口生成语音"""
    # 构建请求数据
    request_data = {
        "dl_url": "http://127.0.0.1:8000",
        "version": "v4",
        "model_name": modelname,
        "prompt_text_lang": "中文",
        "emotion": "默认",
        "text": text,
        "text_lang": "中文",
        "top_k": 10,
        "top_p": 1,
        "temperature": 1,
        "text_split_method": "按标点符号切",
        "batch_size": 10,
        "batch_threshold": 0.75,
        "split_bucket": True,
        "speed_facter": 1,
        "fragment_interval": 0.3,
        "media_type": fmt,
        "parallel_infer": True,
        "repetition_penalty": 1.35,
        "seed": -1,
        "sample_steps": 16,
        "if_sr": False
    }

    try:
        # 发送POST请求
        response = requests.post(TTS_URL, json=request_data, timeout=DEFAULT_TIMEOUT)

        if response.status_code == 200:
            response_data = response.json()

            # 检查响应是否成功
            if response_data.get("msg") == "合成成功":
                audio_url = response_data.get("audio_url")
                if audio_url:
                    # 下载音频文件
                    audio_response = requests.get(audio_url, timeout=DEFAULT_TIMEOUT)
                    if audio_response.status_code == 200:
                        with open(save_path, "wb") as f:
                            f.write(audio_response.content)
                        return True
                    else:
                        logger.error(f"下载音频文件失败，状态码: {audio_response.status_code} -> 文本: {text}")
                        return False
                else:
                    logger.error(f"响应中缺少audio_url -> 文本: {text}")
                    return False
            else:
                logger.error(f"TTS合成失败: {response_data.get('msg')} -> 文本: {text}")
                return False
        else:
            logger.error(f"TTS请求失败，状态码: {response.status_code} -> 文本: {text}")
            return False

    except requests.RequestException as e:
        logger.error(f"TTS请求异常: {e} -> 文本: {text}", exc_info=True)
        return False
    except json.JSONDecodeError as e:
        logger.error(f"TTS响应解析失败: {e} -> 文本: {text}", exc_info=True)
        return False
    except Exception as e:
        logger.error(f"TTS生成语音时发生未知错误: {e} -> 文本: {text}", exc_info=True)
        return False


def process_txt_db(txt_path: str) -> str:
    """处理单个 txt 文件生成语音（JSON版本）"""
    txt_path = Path(txt_path).resolve()

    # 小说名 = 父目录名，章节名 = 文件名去掉后缀
    novel_name = txt_path.parent.name
    chapter_name = txt_path.stem

    logger.info(f"📖 小说: {novel_name}")
    logger.info(f"📑 章节: {chapter_name}")

    # 输出目录
    output_dir = Path(VOICE_DIR) / novel_name / chapter_name
    output_dir.mkdir(parents=True, exist_ok=True)

    # 读取文本文件
    with open(txt_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    # 统计信息
    total_lines = len(lines)
    success_count = 0
    error_count = 0

    # tqdm 进度条
    for idx, line in enumerate(tqdm(lines, desc=f"生成 {chapter_name} 语音", unit="句"), start=1):
        role, text = extract_role_and_text(line)
        modelname = get_character_modelname_from_json(novel_name, role)

        # 生成文件名：只保留序号，不带角色名
        filename = f"{idx:04d}.{DEFAULT_FORMAT}"
        save_path = output_dir / filename

        # 调用VITS服务生成语音
        if request_voice_file(modelname, text, str(save_path)):
            success_count += 1
        else:
            error_count += 1

    logger.info(f"语音生成完成: 成功 {success_count}/{total_lines}, 失败 {error_count}/{total_lines}")
    return str(output_dir)


def process_novel_chapters(novel_name: str, chapter_files: list = None) -> bool:
    """处理小说的所有章节"""
    try:
        # 构建生成的章节文件路径
        generated_dir = Path(GENERATED_DIR) / novel_name

        if chapter_files is None:
            # 获取所有章节文件
            chapter_files = list(generated_dir.glob("*.txt"))
            if not chapter_files:
                logger.error(f"小说 '{novel_name}' 没有找到章节文件")
                return False

        # 处理每个章节
        for chapter_file in chapter_files:
            try:
                logger.info(f"开始处理章节: {chapter_file.name}")
                output_dir = process_txt_db(str(chapter_file))
                logger.info(f"章节处理完成，输出目录: {output_dir}")
            except Exception as e:
                logger.error(f"处理章节 {chapter_file.name} 时发生错误: {e}", exc_info=True)
                continue

        return True

    except Exception as e:
        logger.error(f"处理小说 '{novel_name}' 时发生错误: {e}", exc_info=True)
        return False


# 修复导入问题 - 添加缺失的导入
from .settings import GENERATED_DIR

if __name__ == "__main__":
    import sys

    logger.info("=" * 20 + " 基于数据库的批量TTS处理脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        print("用法: python batch_tts_db.py <章节txt文件路径>")
        sys.exit(1)

    txt_file = sys.argv[1]

    try:
        output_dir = process_txt_db(txt_file)
        print(f"\n✅ 语音生成完成: {output_dir}")
    except Exception as e:
        logger.error(f"处理文件时发生错误: {e}", exc_info=True)
        print(f"\n❌ 错误: {e}")
        sys.exit(1)
    finally:
        logger.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")