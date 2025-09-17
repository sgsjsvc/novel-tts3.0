import logging
from logging.handlers import RotatingFileHandler
import os
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from tools.api import router as api_router
from tools.config import LOG_DIR  # <--- 【重点改动】从 config.py 导入 LOG_DIR
from tools.gemini_service import gemini_api_router, initialize_zhipu_service
from tools.settings import (
    LOG_LEVEL, LOG_FORMAT, LOG_MAX_SIZE, LOG_BACKUP_COUNT, LOG_ENCODING,
    MAIN_LOG_FILE, APP_LOG_FILE, ENABLE_REQUEST_LOGGING, ENABLE_ERROR_LOGGING
)
# --- 日志配置 ---

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

# 配置根 logger
root_logger = logging.getLogger()
root_logger.setLevel(LOG_LEVEL)

# 格式化器 - 使用 settings 中的格式
formatter = logging.Formatter(LOG_FORMAT)

# 避免重复添加处理器
if not root_logger.handlers:
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # 文件处理器 (现在使用从 config 导入的 LOG_DIR)
    main_log_file = MAIN_LOG_FILE if MAIN_LOG_FILE else APP_LOG_FILE
    file_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, main_log_file),
        maxBytes=LOG_MAX_SIZE,
        backupCount=LOG_BACKUP_COUNT,
        encoding=LOG_ENCODING
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

# 创建应用专用的日志记录器
logger = logging.getLogger(__name__)

# --- 生命周期事件 ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 FastAPI 应用启动中...")
    # 启动时执行初始化
    await initialize_zhipu_service()
    logger.info("✅ 智普AI服务模块初始化完成")
    logger.info("🌐 应用服务已启动，等待请求...")
    yield
    # 关闭时可以执行清理工作（如果需要）
    logger.info("🔄 应用正在关闭...")

# --- FastAPI 应用 ---
app = FastAPI(title="小说处理与分析API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix="/api")
app.include_router(gemini_api_router)
@app.get("/")
def read_root():
    logger.info("📱 根路径访问请求")
    return {"message": "欢迎使用小说处理与分析API"}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        log_level="info"
    )