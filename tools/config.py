# backend/config.py
import os
from pathlib import Path
from .settings import (
    PROJECT_ROOT, LOG_DIR, INPUT_DIR, TXT_DIR, SPLIT_DIR,
    GENERATED_DIR, VOICE_DIR, CHARACTER_DIR, DATA_DIR
)

# 向后兼容的变量定义
# 这些变量现在从 settings.py 导入，保持向后兼容性
PROJECT_ROOT_PATH = PROJECT_ROOT
LOG_DIR_PATH = LOG_DIR