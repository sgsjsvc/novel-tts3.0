# -*- coding: utf-8 -*-

import os
import shutil
import logging
import sys
from bs4 import BeautifulSoup
from ebooklib import epub, ITEM_DOCUMENT

# --- 日志配置 ---
# 从 settings 导入日志配置
from .settings import LOG_DIR, CONVERTER_LOG_FILE

# 配置日志记录器
logging.basicConfig(
    level=logging.INFO,  # 设置日志级别为 INFO，更低级别（如DEBUG）将被忽略
    format='%(asctime)s - %(levelname)s - %(message)s',  # 定义日志格式
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, CONVERTER_LOG_FILE), encoding='utf-8'),  # 输出到文件
        logging.StreamHandler(sys.stdout)  # 输出到控制台
    ]
)


# --- 日志配置结束 ---


def epub_to_txt(epub_path, txt_save_path=None):
    """
    将 epub 文件转换为纯文本，并保存为 txt 文件（如果指定了路径）

    :param epub_path: 输入 epub 文件路径
    :param txt_save_path: 输出 txt 文件路径（可选）
    :return: 返回转换后的纯文本字符串
    """
    logging.info(f"开始转换 EPUB 文件: {epub_path}")
    if not os.path.isfile(epub_path):
        logging.error(f"EPUB 文件不存在: {epub_path}")
        raise FileNotFoundError(f"EPUB 文件不存在: {epub_path}")
    try:
        book = epub.read_epub(epub_path)
        logging.info("成功读取 EPUB 文件。")
    except Exception as e:
        # exc_info=True 会将异常堆栈信息附加到日志中
        logging.error(f"解析 EPUB 文件失败: {epub_path}", exc_info=True)
        raise RuntimeError(f"EPUB 解析失败: {e}")

    texts = []
    items = list(book.get_items())
    logging.debug(f"在 EPUB 中找到 {len(items)} 个项目。")

    for item in items:
        # 只处理文档类型（正文内容）
        if item.get_type() == ITEM_DOCUMENT:
            logging.debug(f"正在处理文档项目: {item.get_name()}")
            content = item.get_content()
            soup = BeautifulSoup(content, 'html.parser')
            text = soup.get_text(separator='\n')
            texts.append(text.strip())

    full_text = '\n\n'.join(texts).strip()
    logging.info("所有文档内容已成功从 EPUB 中提取。")

    if txt_save_path:
        try:
            os.makedirs(os.path.dirname(txt_save_path), exist_ok=True)
            with open(txt_save_path, 'w', encoding='utf-8') as f:
                f.write(full_text)
            logging.info(f"已将文本内容保存到: {txt_save_path}")
        except IOError as e:
            logging.error(f"写入 TXT 文件失败: {txt_save_path}", exc_info=True)
            raise IOError(f"无法写入文件: {e}")

    logging.info(f"EPUB 文件 {epub_path} 转换完成。")
    return full_text


def parse_input_file(file_path):
    """
    判断文件格式，将其处理为 txt 文件，并返回新生成文件的路径。
    输出的txt文件保存在 'output/txt/' 文件夹内。

    :param file_path: 输入文件路径
    :return: 返回处理后得到的 .txt 文件路径
    """
    logging.info(f"开始处理输入文件: {file_path}")
    if not os.path.isfile(file_path):
        logging.error(f"输入文件不存在: {file_path}")
        raise FileNotFoundError(f"文件不存在: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    logging.info(f"检测到文件类型为: {ext}")

    output_dir = 'output/txt'
    base_name = os.path.basename(file_path)
    os.makedirs(output_dir, exist_ok=True)

    if ext == '.txt':
        output_path = os.path.join(output_dir, base_name)
        logging.info(f"检测到 TXT 文件，将直接复制。")
        shutil.copy(file_path, output_path)
        logging.info(f"TXT 文件已复制到: {output_path}")
        return output_path

    elif ext == '.epub':
        base_name_no_ext = os.path.splitext(base_name)[0]
        txt_save_path = os.path.join(output_dir, base_name_no_ext + '.txt')
        logging.info(f"检测到 EPUB 文件，将转换为 TXT 并保存到: {txt_save_path}")
        epub_to_txt(file_path, txt_save_path)  # 此函数会执行转换和保存
        return txt_save_path

    else:
        logging.error(f"不支持的文件格式: {ext} (来自文件: {file_path})")
        raise ValueError(f"不支持的文件格式: {ext}，仅支持 .txt 和 .epub")


# 测试代码（运行本文件时执行）
if __name__ == '__main__':
    logging.info("=" * 20 + " 脚本启动，由命令行直接运行 " + "=" * 20)

    if len(sys.argv) < 2:
        logging.warning("启动参数不足：未提供文件路径。")
        print("用法: python <script_name>.py <文件路径>")
        sys.exit(1)

    input_path = sys.argv[1]
    logging.info(f"接收到输入文件路径: {input_path}")

    try:
        # 此函数现在总是返回处理后的文件路径
        output_file_path = parse_input_file(input_path)
        logging.info(f"文件处理成功！输出文件位于: {output_file_path}")
        # 保留此 print 作为给用户的直接、简洁的成功反馈
        print(f"\n成功: 文件已处理并保存到: {output_file_path}")
    except Exception as e:
        # 上层函数已经记录了具体错误，这里记录一个顶层失败信息
        logging.critical(f"处理文件 {input_path} 时发生无法恢复的错误。", exc_info=True)
        # 保留此 print 作为给用户的直接、简洁的失败反馈
        print(f"\n错误: 处理失败。详情请查看日志文件 'logs/converter.log'。")
        sys.exit(1)
    finally:
        logging.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")