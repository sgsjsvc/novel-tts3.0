# tools/gemini_from_file.py
import requests
import os
import logging
import sys

# --- 日志配置 ---
# 从 settings 导入日志配置
from .settings import LOG_DIR, GEMINI_CALLER_LOG_FILE

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(module)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, GEMINI_CALLER_LOG_FILE), encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)


# --- 辅助函数 ---
def split_text_by_lines(text, window_size=55, overlap=5):
    """
    将长文本按行分段，采用滑动窗口方式。
    例: 1-55, 50-105, 100-155 ...
    :param text: 原始文本
    :param window_size: 每段行数
    :param overlap: 相邻段落重叠的行数
    :return: 分段列表 [(start_line, end_line, chunk_text), ...]
    """
    lines = text.splitlines()
    n = len(lines)
    chunks = []
    start = 0

    while start < n:
        end = min(start + window_size, n)
        chunk = "\n".join(lines[start:end])
        chunks.append((start, end, chunk))
        if end == n:
            break
        start = end - overlap  # 让下一段与上一段重叠 overlap 行

    return chunks


def query_gemini_from_file(input_txt_path, output_base_dir="output/generated_story",
                           model="glm-4.5-flash", api_url="http://127.0.0.1:8080/gemini/query", overlap=5):
    """
    从输入 txt 文件读取内容，调用 Gemini 接口生成内容，并写入输出 txt 文件。
    分段方式: 每55行一段，相邻段落重叠5行，拼接时去掉后一段的重叠部分。
    """
    logging.info(f"开始处理文件: {input_txt_path}")
    if not os.path.isfile(input_txt_path):
        logging.error(f"输入文件不存在: {input_txt_path}")
        raise FileNotFoundError(f"输入文件不存在: {input_txt_path}")

    try:
        with open(input_txt_path, "r", encoding="utf-8") as f:
            full_text = f.read().strip()
        chunks = split_text_by_lines(full_text, window_size=55, overlap=overlap)
        logging.info(f"成功读取输入文件，总共分成 {len(chunks)} 段。")
    except IOError:
        logging.error(f"读取文件失败: {input_txt_path}", exc_info=True)
        return None

    answers = []
    try:
        for i, (start, end, chunk) in enumerate(chunks, 1):
            payload = {"prompt": chunk, "model": model}
            logging.info(f"向 API: {api_url} 发送第 {i}/{len(chunks)} 段请求 (行数: {start+1}-{end})...")
            resp = requests.post(api_url, json=payload, timeout=300)
            resp.raise_for_status()

            data = resp.json()
            answer = data.get("answer", "")
            if not answer:
                logging.warning(f"第 {i} 段 API 返回的 answer 为空。")
            else:
                logging.info(f"成功解析第 {i} 段响应。")

            # 拼接时去掉重叠部分（只保留新内容）
            if i == 1:
                answers.append(answer.strip())
            else:
                prev_lines = answers[-1].splitlines()
                new_lines = answer.splitlines()
                merged = prev_lines + new_lines[overlap:]  # 去掉后一段的前 overlap 行
                answers[-1] = "\n".join(merged)

        final_answer = "\n".join(answers)

        # 获取上一级目录名作为小说名
        novel_name = os.path.basename(os.path.dirname(input_txt_path))
        output_dir = os.path.join(output_base_dir, novel_name)
        os.makedirs(output_dir, exist_ok=True)

        filename = os.path.basename(input_txt_path)
        output_txt_path = os.path.join(output_dir, filename)
        logging.info(f"将内容写入输出文件: {output_txt_path}")

        with open(output_txt_path, "w", encoding="utf-8") as f:
            f.write(final_answer)

        logging.info(f"内容写入完成: {output_txt_path}")
        return output_txt_path

    except requests.RequestException as e:
        logging.error(f"API 请求失败: {e}", exc_info=True)
        return None
    except IOError:
        logging.error(f"写入输出文件时发生错误", exc_info=True)
        return None


if __name__ == "__main__":
    logging.info("=" * 20 + " Gemini 内容生成脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        logging.warning("启动参数不足：未提供输入TXT文件。")
        print("用法: python gemini_from_file.py <输入txt文件>")
        sys.exit(1)

    input_file = sys.argv[1]
    logging.info(f"接收到输入文件: {input_file}")

    try:
        output_path = query_gemini_from_file(input_file)
        if output_path:
            print(f"\n✅ 成功: 内容已生成并保存到: {output_path}")
        else:
            print(f"\n❌ 失败: 未能生成内容。请检查日志 'logs/gemini_caller.log' 获取详细信息。")
    except Exception:
        logging.critical("脚本执行过程中发生未捕获的严重错误。", exc_info=True)
        print(f"\n❌ 错误: 发生意外错误。详情请查看日志文件 'logs/gemini_caller.log'。")
        sys.exit(1)
    finally:
        logging.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")
