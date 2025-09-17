# -*- coding: utf-8 -*-

import os
import re
import logging
import sys

# --- 日志配置 ---
# 从 settings 导入日志配置
from .settings import LOG_DIR, CLEANER_LOG_FILE

# 配置日志记录器
logging.basicConfig(
    level=logging.INFO,  # 设置日志级别
    format='%(asctime)s - %(levelname)s - %(message)s',  # 定义日志格式
    handlers=[
        # 输出到文件，文件名为 cleaner.log
        logging.FileHandler(os.path.join(LOG_DIR, CLEANER_LOG_FILE), encoding='utf-8'),
        logging.StreamHandler(sys.stdout)  # 输出到控制台
    ]
)


# --- 日志配置结束 ---

def is_only_punct(line):
    """
    判断一行是否基本上只包含标点符号或空白。
    """
    line_clean = line.strip('“”"\'‘’').strip()
    # 如果剥离引号和空白后为空，则视为标点行
    if not line_clean:
        return True

    punctuation_set = set('。，、？！,.!?;:，；：…—-~`"“”‘’\'·•')
    # 检查是否所有字符都在标点符号集合中
    if all(char in punctuation_set for char in line_clean):
        return True
    # 使用正则表达式匹配连续的省略号或句号等情况
    if re.fullmatch(r'[.．。…]{3,}', line_clean):
        return True

    return False


def clean_txt_file(file_path):
    """
    清理单个TXT文件，移除仅包含标点符号或空行的行。
    """
    logging.info(f"开始清理文件: {file_path}")

    try:
        # 读取所有行
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        original_line_count = len(lines)
        logging.info(f"读取到 {original_line_count} 行内容。")

        # 过滤掉所有单独成行的标点行和空行
        filtered_lines = [line for line in lines if not is_only_punct(line.strip())]

        filtered_line_count = len(filtered_lines)
        lines_removed = original_line_count - filtered_line_count
        logging.info(f"过滤后剩余 {filtered_line_count} 行，移除了 {lines_removed} 行。")

        # 保存覆盖原文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(filtered_lines)

        logging.info(f"文件清理完成并已覆盖保存: {file_path}")

    except FileNotFoundError:
        logging.error(f"文件不存在，无法清理: {file_path}")
    except IOError as e:
        logging.error(f"读写文件时发生错误: {file_path}", exc_info=True)
        # 重新抛出异常，让上层调用者知道操作失败
        raise e


def clean_folder_txt(folder_path):
    """
    清理指定文件夹及其子文件夹下所有的 .txt 文件。
    """
    logging.info(f"开始扫描并清理目录: {folder_path}")
    if not os.path.isdir(folder_path):
        logging.error(f"提供的路径不是一个有效的目录: {folder_path}")
        return

    file_count = 0
    for root, _, files in os.walk(folder_path):
        for file in files:
            if file.lower().endswith('.txt'):
                full_path = os.path.join(root, file)
                logging.info(f"发现TXT文件，准备处理: {full_path}")
                try:
                    clean_txt_file(full_path)
                    file_count += 1
                except Exception as e:
                    # 即使单个文件失败，也继续处理下一个
                    logging.error(f"处理文件 {full_path} 失败，将跳过该文件。")

    logging.info(f"目录扫描和清理完成。总共处理了 {file_count} 个TXT文件。")
    return folder_path


if __name__ == "__main__":
    logging.info("=" * 20 + " 文本清理脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        logging.warning("启动参数不足：未提供文件夹路径。")
        print("用法: python <script_name>.py <文件夹路径>")
        sys.exit(1)

    folder = sys.argv[1]
    logging.info(f"接收到目标文件夹路径: {folder}")

    try:
        output=clean_folder_txt(folder)
        print(f"\n成功: 指定目录 '{folder}' 中的所有 .txt 文件已处理完毕。")
        print(f"输出路径: {output}")
    except Exception as e:
        logging.critical(f"在处理目录 {folder} 时发生严重错误。", exc_info=True)
        print(f"\n错误: 操作未完成。详情请查看日志文件 'logs/cleaner.log'。")
        sys.exit(1)
    finally:
        logging.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")