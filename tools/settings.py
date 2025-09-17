# -*- coding: utf-8 -*-
"""
小说TTS系统配置文件
====================

本文件集中管理小说文本转语音(TTS)处理系统的所有配置选项。
该系统支持上传EPUB/TXT小说文件，进行章节分割、AI文本处理、角色识别和语音生成。

作者: Claude Code
版本: 2.0
最后更新: 2025-09-13

配置文件结构:
- 项目路径配置: 项目根目录和各功能目录路径
- 应用程序配置: FastAPI应用参数和CORS设置
- 日志配置: 日志级别、格式、文件管理等
- Gemini API配置: AI服务模型和API设置
- TTS配置: 语音生成服务参数
- 分页配置: 数据分页相关参数
- API前缀配置: 路由前缀管理
- 文件处理配置: 支持的文件格式和正则模式
- 状态配置: 任务状态管理
- 错误配置: 错误消息模板
- 性能配置: 异步和批量处理设置

使用方法:
    from tools.settings import PROJECT_ROOT, VOICE_DIR, DEFAULT_PAGE_SIZE
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"语音输出目录: {VOICE_DIR}")

配置修改指南:
1. 修改路径配置: 更新项目根目录后，其他路径会自动计算
2. 修改服务配置: VITS_URL和Gemini模型需要根据实际环境配置
3. 修改日志配置: 可以调整日志级别和文件大小限制
4. 修改性能配置: 根据服务器性能调整并发数和超时时间

注意事项:
- 修改配置后需要重启应用程序
- 路径配置使用Path对象确保跨平台兼容性
- 敏感信息建议通过环境变量注入
- 生产环境建议使用配置文件与环境变量的混合方案
"""

import os
from pathlib import Path
from typing import List, Dict, Any

# ========================================
# 项目根目录配置
# ========================================
# 项目根目录配置，基于当前settings.py文件位置自动计算
# 使用Path对象确保跨平台路径兼容性，自动处理路径分隔符
#
# PROJECT_ROOT: 项目根目录路径，所有其他路径基于此路径计算
# 自动计算路径: tools/settings.py -> 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# ========================================
# 目录配置
# ========================================
# 目录路径配置，定义项目中的所有重要目录路径
# 所有目录路径基于PROJECT_ROOT自动计算，确保路径一致性
# 程序启动时会自动创建不存在的目录
#
# 目录说明:
# INPUT_DIR: 用户上传的原始文件存储目录
# TXT_DIR: 从EPUB转换后的TXT文件目录
# SPLIT_DIR: 章节分割后的文本文件目录
# GENERATED_DIR: AI处理后的生成文本目录
# VOICE_DIR: 语音文件输出目录
# CHARACTER_DIR: 角色配置文件目录
# DATA_DIR: 数据库和配置文件目录
# LOG_DIR: 日志文件存储目录
#
# 路径结构示例:
# PROJECT_ROOT/
# ├── res/input/     # 用户上传文件
# ├── output/
# │   ├── txt/       # 转换后的文本
# │   ├── split/     # 章节分割
# │   ├── generated_story/  # AI处理结果
# │   ├── voice/     # 语音文件
# │   └── character_names/  # 角色配置
# └── tools/data/    # 数据文件
# └── logs/          # 日志文件

# 主要功能目录
INPUT_DIR = PROJECT_ROOT / "res" / "input"          # 用户上传的小说文件目录
TXT_DIR = PROJECT_ROOT / "output" / "txt"           # EPUB转TXT后的文件目录
SPLIT_DIR = PROJECT_ROOT / "output" / "split"        # 章节分割后的文件目录
GENERATED_DIR = PROJECT_ROOT / "output" / "generated_story"  # AI处理后的生成文本目录
VOICE_DIR = PROJECT_ROOT / "output" / "voice"        # 语音文件输出目录
CHARACTER_DIR = PROJECT_ROOT / "output" / "character_names"  # 角色配置文件目录

# 系统功能目录
DATA_DIR = PROJECT_ROOT / "tools" / "data"          # 数据库和配置文件目录
LOG_DIR = PROJECT_ROOT / "logs"                     # 日志文件存储目录

# 自动创建目录，确保程序启动时目录结构完整
for directory in [INPUT_DIR, TXT_DIR, SPLIT_DIR, GENERATED_DIR,
                 VOICE_DIR, CHARACTER_DIR, DATA_DIR, LOG_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# ========================================
# 应用程序配置
# ========================================
# FastAPI Web服务器配置，定义应用程序运行的基本参数
# 这些配置影响应用程序的网络访问、开发环境设置和跨域资源共享
#
# 服务器配置参数:
# APP_HOST: 监听主机地址，"0.0.0.0"表示监听所有网络接口
# APP_PORT: 监听端口号，8080为常用Web服务端口
# APP_RELOAD: 是否启用自动重载，开发时设为True，生产环境设为False
# APP_TITLE: FastAPI应用标题，显示在API文档页面
#
# CORS配置参数:
# CORS_ORIGINS: 允许的跨域请求源，["*"]表示允许所有源（开发环境使用）
# CORS_CREDENTIALS: 是否允许跨域请求携带认证信息
# CORS_METHODS: 允许的HTTP请求方法，["*"]表示允许所有方法
# CORS_HEADERS: 允许的HTTP请求头，["*"]表示允许所有头信息
#
# 使用建议:
# - 开发环境：APP_RELOAD=True，CORS_ORIGINS=["*"]
# - 生产环境：APP_RELOAD=False，CORS_ORIGINS配置具体的允许域名

# FastAPI服务器配置
APP_HOST = "0.0.0.0"                    # 监听地址：0.0.0.0表示监听所有网络接口
APP_PORT = 8080                         # 监听端口：8080为标准Web服务端口
APP_RELOAD = True                      # 自动重载：开发时启用，生产环境禁用
APP_TITLE = "小说处理与分析API"         # 应用标题：显示在Swagger UI界面顶部

# CORS（跨域资源共享）配置
CORS_ORIGINS = ["*"]                   # 允许的源：开发环境允许所有域名
CORS_CREDENTIALS = True                # 凭证支持：允许跨域请求携带cookies和认证信息
CORS_METHODS = ["*"]                   # 允许的方法：GET、POST、PUT、DELETE等所有HTTP方法
CORS_HEADERS = ["*"]                   # 允许的头：所有HTTP请求头

# ========================================
# 日志配置
# ========================================
# 应用程序日志系统配置，定义日志记录的格式、级别、文件管理策略
# 统一的日志配置确保所有模块使用一致的日志格式和管理方式
#
# 日志格式配置:
# LOG_FORMAT: 日志消息格式，包含时间、级别、消息等字段
# LOG_LEVEL: 日志级别，DEBUG/INFO/WARNING/ERROR/CRITICAL
# LOG_MAX_SIZE: 单个日志文件最大大小，超过会自动分割
# LOG_BACKUP_COUNT: 保留的备份日志文件数量
# LOG_ENCODING: 日志文件编码，确保中文等特殊字符正确存储
#
# 日志文件说明:
# APP_LOG_FILE: 主应用程序日志
# SPLITTER_LOG_FILE: 章节分割器日志
# NAME_EXTRACTOR_LOG_FILE: 角色提取器日志
# CLEANER_LOG_FILE: 文件清理器日志
# GEMINI_CALLER_LOG_FILE: Gemini API调用日志
# CONVERTER_LOG_FILE: EPUB转换器日志
# API_LOG_FILE: API路由日志
# BATCH_TTS_LOG_FILE: 批量TTS处理日志
# UTILS_LOG_FILE: 工具函数日志
# PROXY_LOG_FILE: 代理配置日志
#
# 日志管理:
# - 使用RotatingFileHandler自动分割大日志文件
# - 按时间滚动，保留指定数量的备份
# - 同时输出到文件和控制台
# - 不同模块使用独立的日志文件便于调试

# 日志格式和级别配置
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(funcName)s - %(message)s"
LOG_LEVEL = "DEBUG"                                     # 日志级别：DEBUG及以上级别（DEBUG/INFO/WARNING/ERROR/CRITICAL）
LOG_MAX_SIZE = 1024 * 1024 * 5                          # 单个日志文件最大大小：5MB
LOG_BACKUP_COUNT = 5                                   # 保留的备份文件数量：5个
LOG_ENCODING = "utf-8"                                  # 日志文件编码：UTF-8支持中文

# 控制台日志级别（可以设置比文件更高级别，减少控制台噪音）
CONSOLE_LOG_LEVEL = "INFO"                             # 控制台日志级别

# 模块专用日志文件名
APP_LOG_FILE = "app.log"                                # 主应用程序日志文件
SPLITTER_LOG_FILE = "splitter.log"                     # 章节分割器专用日志
NAME_EXTRACTOR_LOG_FILE = "name_extractor.log"          # 角色名称提取器日志
CLEANER_LOG_FILE = "cleaner.log"                        # 文件清理器日志
GEMINI_CALLER_LOG_FILE = "gemini_caller.log"            # Gemini API调用日志
CONVERTER_LOG_FILE = "converter.log"                    # EPUB转换器日志
API_LOG_FILE = "api.log"                               # API路由日志
BATCH_TTS_LOG_FILE = "batch_tts.log"                   # 批量TTS处理日志
UTILS_LOG_FILE = "utils.log"                           # 工具函数日志
PROXY_LOG_FILE = "proxy.log"                           # 代理配置日志
MAIN_LOG_FILE = "main.log"                             # 主程序日志

# 日志配置启用标志
ENABLE_DETAILED_LOGGING = True                         # 启用详细日志记录
ENABLE_PERFORMANCE_LOGGING = True                      # 启用性能日志记录
ENABLE_REQUEST_LOGGING = True                          # 启用请求日志记录
ENABLE_ERROR_LOGGING = True                            # 启用错误日志记录

# 兼容性变量定义（保持向后兼容）
LOG_FILE = os.path.join(LOG_DIR, APP_LOG_FILE)          # 主日志文件完整路径

# ========================================
# 智普AI API 配置
# ========================================
# 智普开放平台AI服务配置，定义AI模型选择和参数设置
# 智普AI GLM模型用于文本分析、角色识别、智能文本处理等功能
#
# 智普AI API使用说明:
# - 支持多个API密钥进行负载均衡和容错
# - 自动管理API密钥轮换和配额监控
# - 提供重试机制和错误处理
# - 支持从文件内容进行智能分析和处理
#
# 模型选择指南:
# glm-4.5-flash: 最新快速响应模型，平衡性能和速度
# glm-4.5-pro: 高质量专业模型，适合复杂分析任务
# glm-4: 大型通用模型，适合高质量文本处理
# glm-4-air: 轻量级模型，适合快速响应和批量处理
# glm-4v: 多模态模型，支持图像理解
# glm-3-turbo: 经济型模型，适合大量任务
#
# 使用成本:
# - Flash模型：响应快，成本低，适合批量处理
# - Pro模型：质量高，成本高，适合关键任务
# - Air模型：响应快，成本低，适合批量处理
# - Turbo模型：经济实惠，适合高并发场景

# Gemini AI模型配置
DEFAULT_GEMINI_MODEL = "glm-4.5-flash"       # 默认使用的AI模型：最新快速响应模型，平衡性能和速度

# ========================================
# TTS（文本转语音）配置
# ========================================
# VITS语音合成服务配置，定义语音生成的基本参数
# VITS是一种高质量的神经网络语音合成模型
#
# VITS服务配置:
# VITS_SERVICE_URL: VITS服务的访问地址，根据实际部署环境修改
# DEFAULT_NARRATOR_ID: 默认旁白角色ID，对应角色表中的旁白声音
# DEFAULT_TTS_FORMAT: 默认音频输出格式，mp3为通用格式
# TTS_TIMEOUT: 语音生成超时时间，避免长时间等待
#
# 音频生成流程:
# 1. 文本分句处理
# 2. 角色ID匹配（旁白/角色）
# 3. 调用VITS服务生成音频
# 4. 保存音频文件到VOICE_DIR
#
# 服务监控:
# - 定期检查VITS服务可用性
# - 监控音频生成质量和速度
# - 处理服务不可用时的重试机制

# TTS语音合成服务配置
TTS_SERVICE_URL = "http://127.0.0.1:8000/infer_single"     # TTS服务访问地址：新的API接口
DEFAULT_NARRATOR_MODEL = "原神-中文-旁白_ZH"                 # 默认旁白模型名称：用于TTS服务的model_name参数
DEFAULT_TTS_FORMAT = "mp3"                                 # 默认音频输出格式：mp3格式
TTS_TIMEOUT = 60                                           # 语音生成超时时间：60秒
TTS_MEDIA_TYPE = "mp3"                                     # 音频媒体类型：mp3格式

# ========================================
# 分页配置
# ========================================
# API接口分页参数配置，优化大数据量时的性能和用户体验
#
# 分页参数说明:
# DEFAULT_PAGE_SIZE: 默认每页数据量，平衡性能和用户体验
# MAX_PAGE_SIZE: 最大每页数据量限制，防止服务器过载
#
# 使用场景:
# - 章节列表分页显示
# - 历史记录分页查询
# - 批量操作结果分页
#
# 性能考虑:
# - 过大页面会导致内存占用增加
# - 过小页面会增加数据库查询次数
# - 根据数据量和用户需求调整

# API分页配置
DEFAULT_PAGE_SIZE = 15      # 默认每页数据量：15条记录，适合大多数场景
MAX_PAGE_SIZE = 100        # 最大每页数据量：100条记录限制，防止服务器过载

# ========================================
# API路由前缀配置
# ========================================
# FastAPI路由前缀管理，用于API版本控制和组织结构
#
# 路由前缀说明:
# API_PREFIX: 主要功能API路由前缀，用于版本管理
# GEMINI_API_PREFIX: Gemini AI服务专用路由前缀
#
# 路由结构示例:
# /api/upload                # 文件上传接口
# /api/novels               # 小说管理接口
# /api/novels/{id}/chapters # 章节管理接口
# /gemini/accounts          # Gemini账户管理接口
# /gemini/usage             # 使用统计接口
#
# 前缀设计原则:
# - 按功能模块组织路由
# - 便于API版本管理
# - 避免路由冲突
# - 支持微服务架构扩展

# API路由前缀配置
API_PREFIX = "/api"                    # 主要功能API前缀：用于基础功能接口
GEMINI_API_PREFIX = "/gemini"           # Gemini服务API前缀：用于AI相关接口

# ========================================
# 文件处理配置
# ========================================
# 文件格式支持和处理规则配置，定义系统支持的文件类型和处理策略
#
# 文件格式配置:
# SUPPORTED_UPLOAD_FORMATS: 用户可上传的文件格式列表
# SUPPORTED_AUDIO_FORMATS: 生成的音频文件格式列表
#
# 章节分割配置:
# CHAPTER_PATTERNS: 用于识别章节标题的正则表达式模式
# 支持中英文章节标题，包括数字和罗马数字
#
# 文件处理流程:
# 1. 格式验证：检查上传文件是否在支持列表中
# 2. 文件转换：EPUB转换为TXT文本
# 3. 章节分割：根据正则表达式分割章节
# 4. 文本清理：移除单行标点符号等清理工作

# 支持的文件格式
SUPPORTED_UPLOAD_FORMATS = [".epub", ".txt"]      # 支持上传的文件格式：电子书和文本文件
SUPPORTED_AUDIO_FORMATS = [".mp3"]                 # 支持的音频格式：MP3格式

# 章节分割正则表达式模式，用于识别不同格式的章节标题
CHAPTER_PATTERNS = [
    r"第[零一二三四五六七八九十百千万\d]+章",     # 中文章节：第X章格式
    r"chapter\s+\d+",                           # 英文章节：Chapter 1格式
    r"chapter\s+[ivx]+",                        # 英文章节：Chapter I格式（罗马数字）
]

# ========================================
# 任务状态配置
# ========================================
# 任务状态管理系统，定义处理任务的不同状态和状态转换规则
#
# 状态说明:
# PENDING/待处理：任务已创建但尚未开始处理
# PROCESSING/处理中：任务正在进行中
# COMPLETED/已完成：任务成功完成
# FAILED/失败：任务执行失败
#
# 状态转换规则:
# PENDING -> PROCESSING -> COMPLETED/FAILED
# 失败的任务可以重试重新进入PENDING状态
#
# 状态管理功能:
# - 实时更新任务状态
# - 状态变更记录和审计
# - 异常状态报警机制

# 任务状态映射表
TASK_STATUSES = {
    "PENDING": "待处理",          # 任务已创建但未开始处理
    "PROCESSING": "处理中",        # 任务正在进行处理
    "COMPLETED": "已完成",          # 任务成功完成
    "FAILED": "失败",             # 任务执行失败
}

# 任务状态管理参数
DEFAULT_TASK_STATUS = "待处理"           # 默认任务状态：新创建的任务状态

# ========================================
# 错误和异常配置
# ========================================
# 错误消息模板和异常处理策略，统一管理应用程序的错误消息
#
# 错误消息模板:
# 使用Python格式化字符串，支持动态参数插入
# 统一的错误消息格式便于国际化处理
#
# 错误类型分类:
# FILE_NOT_FOUND: 文件相关错误
# INVALID_FORMAT: 格式验证错误
# PROCESSING_FAILED: 处理过程错误
# NETWORK_ERROR: 网络连接错误
# SERVICE_UNAVAILABLE: 服务可用性错误
#
# 错误处理策略:
# - 提供用户友好的错误提示
# - 记录详细的错误日志
# - 支持错误重试机制

# 错误消息模板字典
ERROR_MESSAGES = {
    "FILE_NOT_FOUND": "文件不存在: {}",         # 文件操作相关错误
    "INVALID_FORMAT": "不支持的文件格式: {}",     # 文件格式验证错误
    "PROCESSING_FAILED": "处理失败: {}",         # 文本处理过程中的错误
    "NETWORK_ERROR": "网络错误: {}",              # 网络连接和服务调用错误
    "SERVICE_UNAVAILABLE": "服务不可用: {}",      # 外部服务不可用错误
}

# ========================================
# 性能和并发配置
# ========================================
# 应用程序性能优化配置，包括异步处理、批量操作等策略
#
# 异步处理配置:
# MAX_CONCURRENT_REQUESTS: 最大并发请求数，防止服务器过载
# REQUEST_TIMEOUT: 单个请求超时时间，避免长时间阻塞
#
# 批量处理配置:
# BATCH_CHUNK_SIZE: 批量处理的数据块大小，平衡内存和性能
#
# 性能优化建议:
# - 根据服务器CPU和内存调整并发数
# - 监控请求响应时间，动态调整超时设置
# - 使用数据库连接池提高性能
# - 实施缓存机制减少重复计算

# 异步处理和并发控制配置
MAX_CONCURRENT_REQUESTS = 100    # 最大并发请求数：防止服务器过载，建议根据服务器性能调整
REQUEST_TIMEOUT = 30             # 单个请求超时时间：30秒，防止长时间阻塞

# 批量处理配置
BATCH_CHUNK_SIZE = 50            # 批量处理数据块大小：50条记录/批次，平衡内存使用和处理效率

# ========================================
# Gemini服务配置
# ========================================
# 智普AI服务模块专用配置，定义AI服务的并发处理和资源管理参数
#
# Gemini服务配置参数:
# GEMINI_MAX_WORKERS: Gemini服务最大worker数量，控制并发处理能力
# GEMINI_LOG_RETENTION_DAYS: 日志保留天数，控制日志清理周期
# GEMINI_CLEANUP_INTERVAL_HOURS: 日志清理间隔时间，执行清理任务频率
#
# Worker数量考虑因素:
# - 1个worker: 适合单机环境，减少资源占用
# - 多个worker: 适合高并发场景，但会增加资源消耗
# - 根据CPU核心数和API配额进行调整
#
# 日志管理:
# - 定期清理旧日志文件，避免存储空间占用过多
# - 设置合理的保留周期，平衡调试需求和存储成本
# - 监控日志文件大小，及时调整清理策略

# Gemini服务worker数量配置
GEMINI_MAX_WORKERS = 1                      # Gemini服务最大worker数量：1个worker，适合单机环境（降低并发避免429错误）
GEMINI_LOG_RETENTION_DAYS = 7               # 日志保留天数：7天，平衡调试需求和存储空间
GEMINI_CLEANUP_INTERVAL_HOURS = 24           # 日志清理间隔：24小时执行一次清理任务

# ========================================
# 账号并发控制配置
# ========================================
# 单个API账号的并发数限制配置，用于控制每个账号的请求并发量
# 所有账号的并发数之和为系统总并发数，避免超过智普AI API限制
#
# 账号并发控制参数:
# DEFAULT_ACCOUNT_CONCURRENCY: 默认每个账号的最大并发数
# MAX_ACCOUNT_CONCURRENCY: 单个账号允许的最大并发数限制
# SYSTEM_MAX_CONCURRENCY: 系统总并发数限制（所有账号并发数之和）
#
# 并发控制策略:
# - 每个账号独立并发计数，避免互相影响
# - 账号轮询选择时考虑当前并发数，选择并发数最低的账号
# - 系统总并发数超过限制时，等待并发数较低的账号
# - 动态调整并发策略，优化API使用效率
#
# 使用建议:
# - 默认并发数1-2，根据API配额和需求调整
# - 高配额账号可以设置较高并发数
# - 监控各账号成功率，动态调整并发配置

# 账号并发控制配置
DEFAULT_ACCOUNT_CONCURRENCY = 1              # 默认每个账号的最大并发数：1个并发请求
MAX_ACCOUNT_CONCURRENCY = 3                  # 单个账号允许的最大并发数限制：3个并发
SYSTEM_MAX_CONCURRENCY = 5                   # 系统总并发数限制：所有账号并发数之和不超过5个

# ========================================
# Gemini API配置
# ========================================
# 智普AI GLM API服务配置，定义API连接和请求的基本参数
#
# API配置参数:
# GEMINI_API_URL: 智普AI API服务地址
# GEMINI_DEFAULT_MODEL: 默认使用的AI模型
# GEMINI_MAX_RETRIES: 最大重试次数
# GEMINI_REQUEST_TIMEOUT: 请求超时时间（秒）
# GEMINI_API_TOOLS: API工具配置，用于控制深度思考功能
#
# 模型选择指南:
# glm-4.5-flash: 最新快速响应模型，平衡性能和速度（推荐）
# glm-4.5: 标准版本，质量和速度平衡
# glm-4: 大型通用模型，适合高质量处理
# glm-4-air: 轻量级模型，适合快速响应
#
# API配置说明:
# - API URL: 智普AI官方提供的聊天完成接口
# - 默认模型: 建议使用glm-4.5-flash以获得最佳性能
# - 重试机制: 网络异常时自动重试，提高稳定性
# - 超时设置: 防止长时间阻塞，建议60秒
# - 工具配置: 空列表表示关闭深度思考功能，使用简单快速模式

# Gemini API基础配置
GEMINI_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"  # 智普AI API地址
GEMINI_DEFAULT_MODEL = "glm-4.5-flash"                                    # 默认AI模型
GEMINI_MAX_RETRIES = 1                                                    # 最大重试次数：1次（减少重试次数）
GEMINI_REQUEST_TIMEOUT = 300                                              # 请求超时时间：300秒（5分钟，智普AI处理时间较长）
GEMINI_API_TOOLS = []                                                     # API工具配置：关闭深度思考功能

# ========================================
# 配置使用示例
# ========================================
"""
配置文件使用示例
================

注意：这部分代码示例仅在直接运行此文件时才会执行，
在其他模块导入settings时不会执行。

示例1: 基本配置使用
===================

from tools.settings import PROJECT_ROOT, VOICE_DIR, DEFAULT_GEMINI_MODEL

# 获取项目路径
print(f"项目根目录: {PROJECT_ROOT}")

# 获取功能目录
print(f"语音输出目录: {VOICE_DIR}")
print(f"章节分割目录: {SPLIT_DIR}")

# 使用AI模型配置
print(f"默认AI模型: {DEFAULT_GEMINI_MODEL}")

示例2: 自定义配置使用
====================

from tools.settings import ERROR_MESSAGES, TASK_STATUSES
import logging

# 自定义错误处理
def handle_error(error_type, error_detail):
    if error_type in ERROR_MESSAGES:
        message = ERROR_MESSAGES[error_type].format(error_detail)
        logging.error(message)
        return message
    return "未知错误"

# 任务状态管理
# 任务状态管理函数示例（已在文档中说明，实际代码不在文档字符串中）
# def update_task_status(task_id, status):
#     if status not in TASK_STATUSES:
#         raise ValueError(f"无效的状态: {status}")
#
#     # 这里可以添加状态更新逻辑
#     current_status = TASK_STATUSES[status]
#     print(f"任务 {task_id} 状态更新为: {current_status}")

示例3: 性能配置调整
===================

以下是性能配置调整的代码示例（仅在直接运行此文件时执行）：
# from tools.settings import MAX_CONCURRENT_REQUESTS, REQUEST_TIMEOUT, BATCH_CHUNK_SIZE
#
# # 根据服务器性能调整并发设置
# def get_optimal_concurrency():
#     return MAX_CONCURRENT_REQUESTS
#
# def process_large_dataset(data):
#     # 批量处理大数据集
#     chunks = [data[i:i+BATCH_CHUNK_SIZE] for i in range(0, len(data), BATCH_CHUNK_SIZE)]
#     return chunks
#
#    示例4: 文件操作配置使用
#    ======================
#
#    # 以下是文件操作配置使用的代码示例：
#    from tools.settings import SUPPORTED_UPLOAD_FORMATS, CHAPTER_PATTERNS, CHARACTER_DIR
#    import re
#
#    # 文件格式验证
#    def is_supported_format(filename):
#        return any(filename.lower().endswith(ext) for ext in SUPPORTED_UPLOAD_FORMATS)
#
#    # 章节检测
#    def detect_chapters(text):
#        detected_chapters = []
#        for pattern in CHAPTER_PATTERNS:
#            matches = re.finditer(pattern, text)
#            for match in matches:
#                detected_chapters.append({
#                    'title': match.group(),
#                    'position': match.start()
#                })
#        return detected_chapters
#
#    # 角色配置目录使用
#    def get_character_config_path(novel_name):
#        return CHARACTER_DIR / f"{novel_name}_config.xlsx"
#
#    示例5: 环境特定配置
#    ===================
#
#    # 以下是环境特定配置的代码示例：
#    import os
#    from tools.settings import VITS_SERVICE_URL, APP_HOST, APP_PORT
#
#    def get_service_url():
#        # 获取VITS服务URL，支持环境变量覆盖
#        return os.environ.get('VITS_URL', VITS_SERVICE_URL)
#
#    def get_server_config():
#        # 获取服务器配置，支持环境变量覆盖
#        host = os.environ.get('APP_HOST', APP_HOST)
#        port = int(os.environ.get('APP_PORT', APP_PORT))
#        return host, port
#
#    示例6: 配置验证和检查
#    ======================
#
#    # 以下是配置验证和检查的代码示例：
#    from tools.settings import PROJECT_ROOT, LOG_DIR, MAX_PAGE_SIZE
#    from pathlib import Path
#
#    def check_configuration():
#        # 检查配置文件完整性
#        checks = []
#
#        # 检查目录结构
#        required_dirs = [PROJECT_ROOT, LOG_DIR]
#        for directory in required_dirs:
#            if not Path(directory).exists():
#                checks.append(f"目录不存在: {directory}")
#
#        # 检查配置参数
#        if MAX_PAGE_SIZE <= 0:
#            checks.append("最大页面大小必须大于0")
#
#        return checks

"""

if __name__ == "__main__":
    # 运行配置检查
    issues = check_configuration()
    if issues:
        print("配置检查发现问题:")
        for issue in issues:
            print(f"- {issue}")
    else:
        print("配置检查通过，所有配置正常")