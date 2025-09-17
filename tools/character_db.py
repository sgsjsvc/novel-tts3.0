# -*- coding: utf-8 -*-
"""
角色数据库管理模块
==================

本模块提供角色数据库的创建和管理功能，用于替代Excel文件存储角色信息。
支持SQLite数据库操作，包含角色ID、模型名称和性别字段的存储和查询。

作者: Claude Code
版本: 2.0
创建时间: 2025-09-17
"""

import sqlite3
import logging
import logging.handlers
import requests
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from .settings import DATA_DIR, LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING

# 配置日志
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

# 避免重复添加处理器
if not logger.handlers:
    formatter = logging.Formatter(LOG_FORMAT)

    # 文件处理器
    file_handler = logging.handlers.RotatingFileHandler(
        DATA_DIR / "character_db.log",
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

# 数据库配置
CHARACTER_DB_PATH = DATA_DIR / "characters.db"

class CharacterDB:
    """角色数据库管理类"""

    def __init__(self, db_path: str = str(CHARACTER_DB_PATH)):
        self.db_path = db_path
        self.init_database()

    def init_database(self):
        """初始化数据库和表结构"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()

                # 创建角色表
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS characters (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        modelname TEXT NOT NULL UNIQUE,
                        gender TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')

                # 创建小说角色映射表
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS novel_characters (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        novel_name TEXT NOT NULL,
                        character_name TEXT NOT NULL,
                        character_id INTEGER NOT NULL,
                        gender TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(novel_name, character_name)
                    )
                ''')

                conn.commit()
                logger.info("角色数据库初始化完成")

        except Exception as e:
            logger.error(f"数据库初始化失败: {e}", exc_info=True)
            raise

    def fetch_models_from_api(self, api_url: str = "http://127.0.0.1:8000/models", version: str = "v4") -> Dict[str, Any]:
        """从API获取语音模型列表"""
        try:
            payload = {"version": version}
            response = requests.post(api_url, json=payload, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get("msg") == "获取成功":
                    return data.get("models", {})
                else:
                    logger.error(f"API返回错误消息: {data.get('msg')}")
                    return {}
            else:
                logger.error(f"API请求失败，状态码: {response.status_code}")
                return {}

        except requests.RequestException as e:
            logger.error(f"请求API时发生网络错误: {e}", exc_info=True)
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"解析API响应时发生JSON错误: {e}", exc_info=True)
            return {}
        except Exception as e:
            logger.error(f"获取模型列表时发生未知错误: {e}", exc_info=True)
            return {}

    def import_models_to_database(self, models_data: Dict[str, Any], default_gender: str = "未知") -> int:
        """将模型数据导入数据库"""
        imported_count = 0

        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()

                for model_name, model_info in models_data.items():
                    # 插入或忽略已存在的模型
                    cursor.execute('''
                        INSERT OR IGNORE INTO characters (modelname, gender)
                        VALUES (?, ?)
                    ''', (model_name, default_gender))

                    if cursor.rowcount > 0:
                        imported_count += 1
                        logger.info(f"导入模型: {model_name}")

                conn.commit()
                logger.info(f"成功导入 {imported_count} 个模型到数据库")

        except Exception as e:
            logger.error(f"导入模型到数据库失败: {e}", exc_info=True)
            raise

        return imported_count

    def get_all_models(self) -> List[Dict[str, Any]]:
        """获取所有模型列表"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id, modelname, gender FROM characters ORDER BY id')

                results = cursor.fetchall()
                return [
                    {
                        "id": row[0],
                        "modelname": row[1],
                        "gender": row[2]
                    }
                    for row in results
                ]

        except Exception as e:
            logger.error(f"获取模型列表失败: {e}", exc_info=True)
            return []

    def get_model_by_id(self, model_id: int) -> Optional[Dict[str, Any]]:
        """根据ID获取模型信息"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id, modelname, gender FROM characters WHERE id = ?', (model_id,))

                row = cursor.fetchone()
                if row:
                    return {
                        "id": row[0],
                        "modelname": row[1],
                        "gender": row[2]
                    }
                return None

        except Exception as e:
            logger.error(f"获取模型信息失败: {e}", exc_info=True)
            return None

    def update_model_gender(self, model_id: int, gender: str) -> bool:
        """更新模型性别"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE characters
                    SET gender = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (gender, model_id))

                if cursor.rowcount > 0:
                    conn.commit()
                    logger.info(f"更新模型ID {model_id} 的性别为: {gender}")
                    return True
                else:
                    logger.warning(f"未找到ID为 {model_id} 的模型")
                    return False

        except Exception as e:
            logger.error(f"更新模型性别失败: {e}", exc_info=True)
            return False

    # novel_characters表相关功能已移至 character_json_manager.py
# 保留数据库表结构以避免兼容性问题，但不再使用

    def delete_model(self, model_id: int) -> bool:
        """删除角色模型"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM characters WHERE id = ?', (model_id,))

                if cursor.rowcount > 0:
                    conn.commit()
                    logger.info(f"删除角色模型ID: {model_id}")
                    return True
                else:
                    logger.warning(f"未找到ID为 {model_id} 的角色模型")
                    return False

        except Exception as e:
            logger.error(f"删除角色模型失败: {e}", exc_info=True)
            return False

    def get_character_statistics(self) -> Dict[str, Any]:
        """获取角色统计信息"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()

                # 总角色数
                cursor.execute('SELECT COUNT(*) FROM characters')
                total_count = cursor.fetchone()[0]

                # 按性别统计
                cursor.execute('''
                    SELECT gender, COUNT(*)
                    FROM characters
                    GROUP BY gender
                ''')
                gender_stats = dict(cursor.fetchall())

                return {
                    "total": total_count,
                    "gender": {
                        "男": gender_stats.get("男", 0),
                        "女": gender_stats.get("女", 0),
                        "未知": gender_stats.get("未知", 0)
                    }
                }

        except Exception as e:
            logger.error(f"获取角色统计信息失败: {e}", exc_info=True)
            return {"total": 0, "gender": {"男": 0, "女": 0, "未知": 0}}

# 创建全局数据库实例
character_db = CharacterDB()

def get_character_db():
    """获取角色数据库实例"""
    return character_db