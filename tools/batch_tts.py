import os
import re
import pandas as pd
import requests
import logging
from pathlib import Path
from tqdm import tqdm
from .settings import (
    CHARACTER_DIR, VOICE_DIR, TTS_SERVICE_URL,
    DEFAULT_NARRATOR_MODEL, DEFAULT_TTS_FORMAT, LOG_DIR, BATCH_TTS_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING
)

# 配置常量（从 settings 导入）
VITS_URL = TTS_SERVICE_URL
DEFAULT_FORMAT = DEFAULT_TTS_FORMAT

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


def load_character_excel(novel_name: str):
    """自动匹配小说角色表，兼容特殊字符"""
    # 遍历 CHARACTER_DIR 下的所有小说文件夹
    all_dirs = [d for d in os.listdir(CHARACTER_DIR) if os.path.isdir(os.path.join(CHARACTER_DIR, d))]
    matched_dir = None
    for d in all_dirs:
        # 只要包含关键字就匹配
        if novel_name in d or d in novel_name:
            matched_dir = d
            break
    if not matched_dir:
        raise FileNotFoundError(f"小说 {novel_name} 的角色表目录不存在: {CHARACTER_DIR}")

    base_dir = os.path.join(CHARACTER_DIR, matched_dir)

    # 搜索目录下第一个 Excel 文件
    excel_files = [f for f in os.listdir(base_dir) if f.lower().endswith(('.xlsx', '.xls'))]
    if not excel_files:
        raise FileNotFoundError(f"小说 {novel_name} 的角色表不存在: {base_dir}")

    excel_path = os.path.join(base_dir, excel_files[0])
    print(f"✅ 自动匹配到角色表: {excel_path}")
    df = pd.read_excel(excel_path)
    return df


def extract_role_and_text(line: str):
    """提取角色和对白"""
    match = re.match(r"^(.*?)(（.*?）|\(.*?\))?[:：](.*)", line.strip())
    if match:
        role = match.group(1).strip()
        text = match.group(3).strip()
        return role, text
    return "旁白", line.strip()


def get_character_id(df: pd.DataFrame, role: str) -> int:
    """根据角色名获取 ID"""
    row = df[df["Name"].str.contains(role, na=False)]
    if row.empty:
        return 1  # 默认旁白ID
    return int(row.iloc[0]["ID"])


def request_voice_file(char_id: int, text: str, save_path: str, fmt=DEFAULT_FORMAT):
    """调用 VITS 接口生成语音"""
    url = f"{VITS_URL}?id={char_id}&format={fmt}&text={text}"
    try:
        r = requests.get(url, timeout=20)
        if r.status_code == 200:
            with open(save_path, "wb") as f:
                f.write(r.content)
        else:
            logger.error(f"请求失败 {r.status_code} -> {text}")
    except Exception as e:
        logger.error(f"请求异常: {e} -> {text}", exc_info=True)


def process_txt(txt_path: str):
    """处理单个 txt 文件生成语音"""
    txt_path = Path(txt_path).resolve()

    # 小说名 = 父目录名，章节名 = 文件名去掉后缀
    novel_name = txt_path.parent.name
    chapter_name = txt_path.stem

    print(f"📖 小说: {novel_name}")
    print(f"📑 章节: {chapter_name}")

    df = load_character_excel(novel_name)

    # 输出目录
    output_dir = Path(VOICE_DIR) / novel_name / chapter_name
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(txt_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    # tqdm 进度条
    for idx, line in enumerate(tqdm(lines, desc=f"生成 {chapter_name} 语音", unit="句"), start=1):
        role, text = extract_role_and_text(line)
        char_id = get_character_id(df, role)
        # 只保留序号，不带角色名
        filename = f"{idx:04d}.{DEFAULT_FORMAT}"
        save_path = output_dir / filename
        request_voice_file(char_id, text, str(save_path))
    return str(output_dir)

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python batch_tts.py <章节txt文件路径>")
        sys.exit(1)

    txt_file = sys.argv[1]
    process_txt(txt_file)
