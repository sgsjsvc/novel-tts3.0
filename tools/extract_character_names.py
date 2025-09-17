# -*- coding: utf-8 -*-
import os
import re
import logging
import sys
import pandas as pd

# --- 日志配置 ---
# 从 settings 导入日志配置
from .settings import LOG_DIR, NAME_EXTRACTOR_LOG_FILE, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING

# 创建角色名提取器专用的日志记录器
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    # 日志格式化器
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

# =========================
# 随机 ID 分配函数（带防重复）
# =========================
def get_random_id_by_gender(excel_file: str, gender: str, used_ids: set, id_min: int = 0, id_max: int = 803):
    """
    从 Excel 文件中按性别筛选后，随机返回一个未被使用的角色 ID。
    如果性别不是男/女，则从全库随机。
    """
    try:
        df = pd.read_excel(excel_file)
        if gender in ["男", "女"]:
            candidate_df = df[(df["Gender"] == gender) & (df["ID"].between(id_min, id_max))]
        else:
            candidate_df = df[df["ID"].between(id_min, id_max)]
            logger.warning(f"⚠️ 性别='{gender}' 非标准值，随机全库分配")

        # 去掉已分配过的 ID
        candidate_df = candidate_df[~candidate_df["ID"].isin(used_ids)]

        if candidate_df.empty:
            logger.error(f"没有可用的 ID（性别={gender}，范围={id_min}-{id_max}）")
            return None

        random_row = candidate_df.sample(n=1).iloc[0]
        return int(random_row["ID"])
    except Exception as e:
        logger.error(f"读取或处理 Excel 出错: {e}")
        return None

# =========================
# 名字提取并分配 ID
# =========================
def extract_names_from_txt(txt_file_path, id_source_excel="res/character.xlsx"):
    """
    从文本文件中提取人物名字和性别，调用随机ID分配函数，输出到 Excel。
    已存在 Excel 时追加，不重复。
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
            m = re.match(r'-?\s*(.+?)\(([男女0])\)\s*[:：]', line)
            if m:
                name = m.group(1).strip()
                gender = m.group(2).strip()
                if name != "旁白" and name not in names_dict:
                    names_dict[name] = gender

    logger.info(f"文件读取完成，共找到 {len(names_dict)} 个角色。")

    # --- Excel 文件路径 ---
    novel_dir = os.path.basename(os.path.dirname(txt_file_path))
    output_dir = os.path.join("output", "character_names", novel_dir)
    os.makedirs(output_dir, exist_ok=True)
    output_file_path = os.path.join(output_dir, novel_dir + ".xlsx")

    # 已存在 Excel 则读取，不存在则创建空 DataFrame
    if os.path.exists(output_file_path):
        df_existing = pd.read_excel(output_file_path)
        logger.info(f"已存在 Excel 文件: {output_file_path}，将追加新角色")
    else:
        df_existing = pd.DataFrame(columns=["Name", "Gender", "ID"])
        logger.info(f"Excel 文件不存在，将创建新文件: {output_file_path}")

    used_ids = set(df_existing["ID"].dropna().astype(int).tolist())
    existing_names = set(df_existing["Name"].tolist())

    # 追加新角色
    new_rows = []
    for name, gender in names_dict.items():
        if name in existing_names:
            logger.debug(f"角色 {name} 已存在 Excel 中，跳过")
            continue
        assigned_id = get_random_id_by_gender(id_source_excel, gender, used_ids)
        if assigned_id is not None:
            used_ids.add(assigned_id)
        new_rows.append({"Name": name, "Gender": gender, "ID": assigned_id})

    # 合并 DataFrame
    df_final = pd.concat([df_existing, pd.DataFrame(new_rows)], ignore_index=True)
    df_final.to_excel(output_file_path, index=False)
    logger.info(f"✅ 已写入 Excel 文件: {output_file_path}，新增 {len(new_rows)} 条记录")
    return output_file_path

# =========================
# 主入口
# =========================
if __name__ == "__main__":
    logger.info("=" * 20 + " 角色名提取脚本启动 " + "=" * 20)

    if len(sys.argv) < 2:
        logger.warning("启动参数不足：未提供输入TXT文件。")
        print("用法: python extract_character_names.py <txt文件路径>")
        sys.exit(1)

    txt_file_path = sys.argv[1]

    try:
        output_path = extract_names_from_txt(txt_file_path, id_source_excel="res/character.xlsx")
        if output_path:
            print(f"\n✅ 成功: 人物列表已提取并保存到 Excel 文件: {output_path}")
        else:
            print(f"\n❌ 失败: 未能完成提取。请检查日志 'logs/name_extractor.log' 获取详细信息。")
    except Exception as e:
        logger.critical(f"处理文件 {txt_file_path} 时发生未捕获的严重错误。", exc_info=True)
        print(f"\n❌ 错误: 发生意外错误。详情请查看日志文件 'logs/name_extractor.log'。")
        sys.exit(1)
    finally:
        logger.info("=" * 20 + " 脚本执行完毕 " + "=" * 20 + "\n")
