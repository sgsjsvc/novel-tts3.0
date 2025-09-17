# -*- coding: utf-8 -*-

import os
import re
import logging
import sys

# --- 日志配置 ---
# 从 settings 导入日志配置
from .settings import LOG_DIR, LOG_FILE, SPLITTER_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING

# 创建章节拆分器专用的日志记录器
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    # 日志格式化器
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器 - 使用专门的章节拆分器日志文件
    file_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, SPLITTER_LOG_FILE),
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

# --- 日志配置结束 ---

def process_paragraph(paragraph):
    """
    处理段落：将对话和旁白分离，并将多句对话拆分。
    """
    logger.debug(f"开始处理段落，内容: '{paragraph[:50]}...'")

    # 查找所有独立的对话引用
    quotes = re.findall(r'“[^”]+”', paragraph)
    if not quotes:
        logger.debug("段落中未找到对话，作为旁白直接返回。")
        # 如果没有对话，直接返回原始段落（去除首尾空白）
        return [paragraph.strip()] if paragraph.strip() else []

    logger.debug(f"在段落中找到 {len(quotes)} 处对话。")

    placeholder = '<<<QUOTE>>>'
    # 用占位符替换所有对话，以便分割旁白
    temp_text = re.sub(r'“[^”]+”', placeholder, paragraph)
    # 根据占位符分割出旁白部分
    narration_parts = temp_text.split(placeholder)

    result_lines = []

    # 交错合并旁白和对话
    for i, part in enumerate(narration_parts):
        part = part.strip()
        if part:
            result_lines.append(part)

        if i < len(quotes):
            quote_content = quotes[i][1:-1]  # 去掉外层的“”
            # 按句子结束符分割对话内容，同时保留分隔符
            sentences = re.split(r'([。！？])', quote_content)

            # 将句子和其结尾的标点合并
            merged_sentences = []
            for j in range(0, len(sentences) - 1, 2):
                sentence = (sentences[j] + sentences[j + 1]).strip()
                if sentence:
                    merged_sentences.append('“' + sentence + '”')

            # 处理最后一个可能没有标点的句子片段
            if len(sentences) % 2 != 0 and sentences[-1].strip():
                merged_sentences.append('“' + sentences[-1].strip() + '”')

            result_lines.extend(merged_sentences)
            logger.debug(f"处理对话 '{quotes[i]}' -> 拆分为 {len(merged_sentences)} 句。")

    return result_lines


# 从utils模块导入
from tools.utils import is_only_punct


def split_chapters_from_txt_file(txt_file_path):
    """
    从单个TXT文件中拆分章节，并对内容进行格式化。
    """
    logger.info(f"开始处理小说文件: {txt_file_path}")
    if not os.path.isfile(txt_file_path):
        logger.error(f"输入文件不存在: {txt_file_path}")
        raise FileNotFoundError(f"文件不存在: {txt_file_path}")

    novel_name = os.path.splitext(os.path.basename(txt_file_path))[0]
    logger.info(f"小说名称识别为: {novel_name}")

    try:
        with open(txt_file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        logger.info("文件读取成功。")
    except IOError as e:
        logger.error(f"读取文件时发生IO错误: {txt_file_path}", exc_info=True)
        raise e

    # 章节标题的正则表达式，匹配 "第X章/回 标题"
    chapter_pattern = re.compile(
        r'^(第[\d一二三四五六七八九十百千万]+[章节回])(.*)', re.MULTILINE
    )

    chapters = []
    logger.info("正在使用正则表达式查找章节标题...")
    for m in chapter_pattern.finditer(text):
        # 清理并合并章节号和标题
        chapter_title = (m.group(1) + m.group(2).strip()).strip()
        chapters.append((m.start(), chapter_title))
        logger.debug(f"找到章节: '{chapter_title}' at position {m.start()}")

    if not chapters:
        logger.error("未找到任何匹配'第X章'格式的章节标题，无法继续拆分。")
        raise ValueError("未找到章节标题，无法拆分")

    logger.info(f"共找到 {len(chapters)} 个章节。")

    # 创建输出目录
    output_dir = os.path.join('output/split', novel_name)
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"输出目录已创建/确认存在: {output_dir}")

    # 添加文本末尾位置，便于处理最后一章
    chapters_pos = chapters + [(len(text), None)]

    for i in range(len(chapters_pos) - 1):
        start_pos, chapter_title = chapters_pos[i]
        end_pos, _ = chapters_pos[i + 1]

        logger.info(f"正在处理章节: {chapter_title}")

        # 提取并清理章节内容
        chapter_content_raw = text[start_pos:end_pos].strip()
        # 移除章节标题行
        content_without_title = chapter_pattern.sub('', chapter_content_raw, count=1).strip()

        # 按连续两个换行符分割段落
        paragraphs = content_without_title.split('\n\n')
        logger.debug(f"章节 '{chapter_title}' 包含 {len(paragraphs)} 个段落。")

        processed_lines = []
        for para in paragraphs:
            if para.strip():  # 避免处理空段落
                lines = process_paragraph(para)
                processed_lines.extend(lines)
                processed_lines.append('')  # 在处理完的段落（可能包含多行）后添加一个空行

        # 统一过滤最终生成的行
        filtered_lines = [line for line in processed_lines if not is_only_punct(line)]
        logger.debug(f"过滤标点行后，章节 '{chapter_title}' 剩余 {len(filtered_lines)} 行。")

        # 构造并清理文件名
        safe_filename = re.sub(r'[\\/*?:"<>|]', '_', chapter_title) + ".txt"
        file_path = os.path.join(output_dir, safe_filename)

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(filtered_lines).strip())
            logger.info(f"章节已成功保存到: {file_path}")
        except IOError as e:
            logger.error(f"写入章节文件失败: {file_path}", exc_info=True)

    logger.info(f"所有章节拆分完成！总共拆分 {len(chapters)} 章，保存在目录: {output_dir}")
    return output_dir


if __name__ == '__main__':
    logger.info("=" * 20 + " 章节拆分脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        logger.warning("启动参数不足：未提供TXT文件路径。")
        print("用法: python <script_name>.py <txt文件路径>")
        sys.exit(1)

    txt_file_path = sys.argv[1]
    logger.info(f"接收到输入文件路径: {txt_file_path}")

    try:
        output_dir=split_chapters_from_txt_file(txt_file_path)
        print(f"成功: 拆分文件保存在: {output_dir}")
        print(f"\n成功: 文件拆分和处理已完成。")
    except Exception as e:
        logger.critical(f"处理文件 {txt_file_path} 时发生致命错误: {e}", exc_info=True)
        print(f"\n错误: 处理失败。详情请查看日志文件 'logs/splitter.log'。")
        sys.exit(1)
    finally:
        logger.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")