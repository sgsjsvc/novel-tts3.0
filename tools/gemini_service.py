# -*- coding: utf-8 -*-
"""
智普AI合规说明：
本服务用于在"合法拥有且被允许的多个 API Key"之间做负载分担与节流，
以便在组织内部或测试环境中提升稳定性；请勿用于绕过服务商的配额或使用限制。
"""
import io
import os
import time
import asyncio
import logging
import requests
from typing import Dict, Optional, Any, List
from datetime import datetime, date, timedelta
import aiosqlite
import sqlite3
from fastapi import HTTPException, Request, Path, Query, APIRouter
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
import sys
from .settings import (
    GEMINI_MAX_WORKERS,
    GEMINI_LOG_RETENTION_DAYS,
    GEMINI_CLEANUP_INTERVAL_HOURS,
    GEMINI_API_URL,
    GEMINI_DEFAULT_MODEL,
    GEMINI_MAX_RETRIES,
    GEMINI_REQUEST_TIMEOUT,
    GEMINI_API_TOOLS,
    DEFAULT_ACCOUNT_CONCURRENCY,
    MAX_ACCOUNT_CONCURRENCY,
    SYSTEM_MAX_CONCURRENCY
)

# 导入其他API路由
from .api import router as api_router

# -------------------------------------
# 默认编码
# -------------------------------------
sys.stdout.reconfigure(encoding='utf-8')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
os.environ["PYTHONUTF8"] = "1"

# -------------------------------------
# 常量 & 路径
# -------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "gemini.db")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TEMPLATE_DIR, exist_ok=True)

# -------------------------------------
# FastAPI & Jinja2
# -------------------------------------
# 【重点改动】不再创建 FastAPI 应用，而是创建一个 APIRouter
gemini_api_router = APIRouter(
    prefix="/gemini",  # 为所有路由统一添加 /gemini 前缀
    tags=["Zhipu AI Service"] # 在API文档中分组显示
)
templates = Jinja2Templates(directory=TEMPLATE_DIR)



# -------------------------------------
# 全局默认提示词
# -------------------------------------
DEFAULT_SYSTEM_PROMPT = """
你是小说文本处理助手。请将我提供的小说文本转换为**角色台词与旁白分段格式**，要求：

1. **旁白**：所有叙述、环境、动作、心理活动等非台词内容：
   旁白(未知)：内容

2. **角色台词**：
   - 男性：角色名(男)：台词
   - 女性：角色名(女)：台词
   - 性别不明：角色名(未知)：台词
   - 必须与原文完全一致，不删改或合并

3. **分段**：
   - 每句话或自然段独立一行
   - 心理独白除非明确为旁白，否则当作台词
   - 保留原文标点、停顿、重复、感叹等

4. **顺序与完整性**：
   - 保持原文顺序
   - 不遗漏、不增加解释或额外文字

5. **人物判断**：
   - 根据上下文判断台词归属
   - 多角色同场确保每句话准确归属
   - 无法确定的标注 未知

**输出示例**：
- 旁白(未知)：天武大陆，东域一座小城，李家。
- 李战(男)：老祖，时辰到了。
- 旁白(未知)：李玄嗯了一声，站起来，今日是他的大婚之日。
- 叶不凡(男)：我和婉儿才是真爱，什么李玄，不值一提！
- 苏婉(女)：没错，我和叶不凡才是真爱！

请严格按照以上规则，输出**纯文本**。
"""

# -------------------------------------
# 内存锁和并发控制
# -------------------------------------
account_locks: Dict[int, asyncio.Lock] = {}
account_concurrency: Dict[int, int] = {}  # 账号当前并发数计数
account_concurrency_locks: Dict[int, asyncio.Lock] = {}  # 账号并发计数锁
system_concurrency_sem = asyncio.Semaphore(SYSTEM_MAX_CONCURRENCY)  # 系统总并发信号量

# -------------------------------------
# SQLite 单例连接
# -------------------------------------
db_conn: Optional[aiosqlite.Connection] = None

async def get_db() -> aiosqlite.Connection:
    global db_conn
    if db_conn is None:
        db_conn = await aiosqlite.connect(DB_PATH)
        await db_conn.execute("PRAGMA journal_mode=WAL;")
    return db_conn

# -------------------------------------
# 数据模型
# -------------------------------------
class QueryRequest(BaseModel):
    prompt: str = Field(..., description="要发送给模型的问题/指令")
    model: str = Field(None, description="可选模型名称，不指定时使用默认模型")

class CreateAccountRequest(BaseModel):
    name: str
    token: str
    note: Optional[str] = ""
    min_interval: float = Field(12.0, description="该账号两次调用的最小间隔(秒)")
    max_concurrency: int = Field(DEFAULT_ACCOUNT_CONCURRENCY, description="该账号的最大并发数")
    disabled: bool = False

class UpdateAccountRequest(BaseModel):
    name: Optional[str] = None
    token: Optional[str] = None
    note: Optional[str] = None
    min_interval: Optional[float] = None
    max_concurrency: Optional[int] = None
    disabled: Optional[bool] = None

class BatchQueryRequest(BaseModel):
    prompts: List[str] = Field(..., description="要并发处理的提示词列表")
    model: str = Field(None, description="可选模型名称，不指定时使用默认模型")

class SystemConfigRequest(BaseModel):
    system_max_concurrency: int = Field(SYSTEM_MAX_CONCURRENCY, description="系统总并发数限制", ge=1, le=50)

# -------------------------------------
# 数据库初始化
# -------------------------------------
INIT_SQL = """
CREATE TABLE IF NOT EXISTS accounts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    token        TEXT NOT NULL,
    note         TEXT DEFAULT '',
    min_interval REAL DEFAULT 12.0,
    max_concurrency INTEGER DEFAULT 1,
    disabled     INTEGER DEFAULT 0,
    last_call    REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id  INTEGER NOT NULL,
    prompt      TEXT NOT NULL,
    answer      TEXT,
    created_at  TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts (id)
);
"""

async def init_db():
    db = await get_db()

    # 检查是否存在 max_concurrency 字段
    try:
        await db.execute("SELECT max_concurrency FROM accounts LIMIT 1")
        column_exists = True
    except sqlite3.OperationalError:
        column_exists = False

    if not column_exists:
        # 添加 max_concurrency 字段
        await db.execute("ALTER TABLE accounts ADD COLUMN max_concurrency INTEGER DEFAULT 1")
        await db.commit()
        print("✅ 已添加 max_concurrency 字段到 accounts 表")

    # 执行其他初始化语句
    for stmt in INIT_SQL.strip().split(";"):
        s = stmt.strip()
        if s:
            try:
                await db.execute(s)
            except Exception as e:
                print(f"⚠️ 执行语句时出错: {s}, 错误: {e}")
    await db.commit()

    # 初始化锁和并发控制
    async with db.execute("SELECT id FROM accounts") as cur:
        async for row in cur:
            acc_id = row[0]
            account_locks.setdefault(acc_id, asyncio.Lock())
            account_concurrency_locks.setdefault(acc_id, asyncio.Lock())
            account_concurrency[acc_id] = 0

# -------------------------------------
# 日志队列
# -------------------------------------
# 将队列初始化移到 initialize_gemini_service 函数中，避免在模块加载时就创建队列
log_queue: Optional[asyncio.Queue] = None

async def log_worker():
    global log_queue
    if log_queue is None:
        raise RuntimeError("log_queue 未初始化，请先调用 initialize_gemini_service()")

    db = await get_db()
    while True:
        account_id, prompt, answer = await log_queue.get()
        try:
            await db.execute(
                "INSERT INTO logs (account_id,prompt,answer,created_at) VALUES (?,?,?,?)",
                (account_id, prompt, answer or "", datetime.now().isoformat())
            )
            await db.commit()
        except Exception as e:
            logging.error(f"写日志失败: {e}", exc_info=True)
        finally:
            log_queue.task_done()
# -------------------------------------
# 日志清理任务
# -------------------------------------
async def log_cleaner(retention_days: int = 30, interval_hours: int = 24):
    """
    定时清理日志，默认保留 retention_days 天。
    每 interval_hours 小时执行一次。
    """
    db = await get_db()
    while True:
        try:
            cutoff_date = (datetime.utcnow() - timedelta(days=retention_days)).strftime("%Y-%m-%d %H:%M:%S")
            await db.execute("DELETE FROM logs WHERE created_at < ?", (cutoff_date,))
            await db.commit()
            logging.info(f"已清理 {retention_days} 天前的日志（截止 {cutoff_date}）")
        except Exception as e:
            logging.error(f"日志清理失败: {e}", exc_info=True)
        await asyncio.sleep(interval_hours * 3600)

# -------------------------------------
# 日志写入任务
# -------------------------------------
async def write_log(account_id: int, prompt: str, answer: Optional[str]):
    await log_queue.put((account_id, prompt, answer))

# -------------------------------------
# 工具
# -------------------------------------
async def get_account_concurrency_status() -> Dict[int, Dict[str, int]]:
    """获取所有账号的当前并发状态"""
    status = {}
    db = await get_db()

    # 获取所有启用账号的max_concurrency设置
    rows = await db.execute_fetchall(
        "SELECT id, max_concurrency FROM accounts WHERE disabled=0"
    )

    for row in rows:
        acc_id = row[0]
        max_count = int(row[1] or DEFAULT_ACCOUNT_CONCURRENCY)
        current_count = account_concurrency.get(acc_id, 0)

        status[acc_id] = {
            "current": current_count,
            "max": max_count,
            "available": max_count - current_count
        }

    return status

async def today_count_by_account() -> Dict[int, int]:
    db = await get_db()
    today = date.today().isoformat()
    rows = await db.execute_fetchall(
        "SELECT account_id, COUNT(*) FROM logs WHERE DATE(created_at)=? GROUP BY account_id",
        (today,)
    )
    return {r[0]: r[1] for r in rows}

# -------------------------------------
# 选取可用账号
# -------------------------------------
# -------------------------------------
# 全局轮询索引
# -------------------------------------
account_ids_cycle: List[int] = []
account_cycle_index: int = 0
account_cycle_lock = asyncio.Lock()

async def refresh_account_cycle():
    """刷新轮询队列，只保留可用账号"""
    global account_ids_cycle
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id FROM accounts WHERE disabled=0 ORDER BY id ASC"
    )
    account_ids_cycle = [r[0] for r in rows]

async def select_account() -> Dict[str, Any]:
    global account_cycle_index
    db = await get_db()
    while True:
        now = time.time()
        best_account = None
        best_score = -1

        async with account_cycle_lock:
            if not account_ids_cycle:
                await refresh_account_cycle()
            if not account_ids_cycle:
                await asyncio.sleep(1)
                continue

            # 创建可用账号列表
            available_accounts = []
            for _ in range(len(account_ids_cycle)):
                acc_id = account_ids_cycle[account_cycle_index]
                account_cycle_index = (account_cycle_index + 1) % len(account_ids_cycle)

                cur = await db.execute(
                    "SELECT id,name,token,note,min_interval,max_concurrency,disabled,last_call FROM accounts WHERE id=? AND disabled=0",
                    (acc_id,)
                )
                row = await cur.fetchone()
                await cur.close()
                if not row:
                    continue

                min_interval = float(row[4] or 0.0)
                last_call = float(row[7] or 0.0)

                # 检查时间间隔
                delta = now - last_call
                if delta < min_interval:
                    continue

                # 检查并发数限制
                async with account_concurrency_locks.setdefault(acc_id, asyncio.Lock()):
                    current_concurrency = account_concurrency.get(acc_id, 0)
                    max_concurrency = int(row[5] or DEFAULT_ACCOUNT_CONCURRENCY)

                    if current_concurrency >= max_concurrency:
                        continue

                available_accounts.append((row, acc_id, current_concurrency, max_concurrency))

            # 负载均衡：选择可用并发数最多的账号
            for row, acc_id, current_concurrency, max_concurrency in available_accounts:
                available_slots = max_concurrency - current_concurrency
                # 评分标准：可用并发数越多评分越高
                score = available_slots + (max_concurrency * 0.5)  # 偏好高并发容量的账号

                if score > best_score:
                    best_score = score
                    best_account = dict(zip(
                        ["id","name","token","note","min_interval","max_concurrency","disabled","last_call"], row
                    ))
                    best_account["current_concurrency"] = current_concurrency

        if best_account:
            return best_account

        # 如果没有可用账号，等待最短的时间间隔
        await asyncio.sleep(0.5)


# -------------------------------------
# 智普AI API 调用（异步安全 + HTTP请求）
# -------------------------------------
async def call_zhipu_api(api_key: str, contents: List[str], model: str = None) -> Optional[str]:
    if model is None:
        model = GEMINI_DEFAULT_MODEL
    prompt_text = "\n".join(contents)
    attempt = 0
    max_retries = GEMINI_MAX_RETRIES

    # 智普AI API 请求头
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    # 智普AI API 请求体
    data = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt_text
            }
        ],
        # 关闭深度思考功能，使用简单快速模式
        "tools": GEMINI_API_TOOLS
    }

    url = GEMINI_API_URL

    # 不使用代理

    while attempt < max_retries:
        try:
            print(f"[DEBUG] 第 {attempt + 1} 次请求尝试")
            response = await asyncio.to_thread(
                lambda: requests.post(
                    url,
                    headers=headers,
                    json=data,
                    timeout=GEMINI_REQUEST_TIMEOUT,
                    proxies={'http': None, 'https': None}  # 明确禁用代理
                )
            )

            if response.status_code == 200:
                result = response.json()
                if "choices" in result and len(result["choices"]) > 0:
                    return result["choices"][0]["message"]["content"]
                else:
                    print(f"[ERROR] API返回格式错误: {result}")
                    return None
            else:
                print(f"[ERROR] API请求失败: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            attempt += 1
            print(f"[ERROR] 第 {attempt} 次请求失败: {e}")
            # 指数退避，但最大等待时间不超过30秒
            wait_time = min(2 ** attempt, 30)
            await asyncio.sleep(wait_time)

    return None

# -------------------------------------
# handle_prompt
# -------------------------------------
async def handle_prompt(prompt: str, model: str = None) -> Optional[str]:
    if model is None:
        model = GEMINI_DEFAULT_MODEL
    acc = await select_account()
    acc_id = acc["id"]
    lock = account_locks.setdefault(acc_id, asyncio.Lock())

    async with lock:
        # 获取账号最大并发数
        max_concurrency = acc.get("max_concurrency", DEFAULT_ACCOUNT_CONCURRENCY)
        current_concurrency = acc.get("current_concurrency", 0)

        # 账号并发计数器增加
        async with account_concurrency_locks.setdefault(acc_id, asyncio.Lock()):
            account_concurrency[acc_id] = current_concurrency + 1

        try:
            # 获取系统级并发信号量
            async with system_concurrency_sem:
                full_contents = [DEFAULT_SYSTEM_PROMPT, prompt]
                answer = await call_zhipu_api(acc["token"], full_contents, model)

                now = time.time()
                db = await get_db()
                await db.execute("UPDATE accounts SET last_call=? WHERE id=?", (now, acc_id))
                await db.commit()
                await write_log(acc_id, prompt, answer)
                return answer
        finally:
            # 账号并发计数器减少
            async with account_concurrency_locks.setdefault(acc_id, asyncio.Lock()):
                if account_concurrency.get(acc_id, 0) > 0:
                    account_concurrency[acc_id] -= 1

# -------------------------------------
# 批量并发处理
# -------------------------------------
async def handle_prompt_with_index(prompt: str, index: int, model: str = None) -> Dict[int, Optional[str]]:
    """处理单个提示词并返回带索引的结果"""
    if model is None:
        model = GEMINI_DEFAULT_MODEL

    try:
        acc = await select_account()
        acc_id = acc["id"]
        lock = account_locks.setdefault(acc_id, asyncio.Lock())

        async with lock:
            # 获取账号最大并发数
            max_concurrency = acc.get("max_concurrency", DEFAULT_ACCOUNT_CONCURRENCY)

            # 账号并发计数器增加
            async with account_concurrency_locks.setdefault(acc_id, asyncio.Lock()):
                current_concurrency = account_concurrency.get(acc_id, 0)
                account_concurrency[acc_id] = current_concurrency + 1

            try:
                # 获取系统级并发信号量
                async with system_concurrency_sem:
                    full_contents = [DEFAULT_SYSTEM_PROMPT, prompt]
                    answer = await call_zhipu_api(acc["token"], full_contents, model)

                    now = time.time()
                    db = await get_db()
                    await db.execute("UPDATE accounts SET last_call=? WHERE id=?", (now, acc_id))
                    await db.commit()
                    await write_log(acc_id, prompt, answer)
                    return {"index": index, "result": answer}
            finally:
                # 账号并发计数器减少
                async with account_concurrency_locks.setdefault(acc_id, asyncio.Lock()):
                    if account_concurrency.get(acc_id, 0) > 0:
                        account_concurrency[acc_id] -= 1
    except Exception as e:
        logging.error(f"处理第{index}个提示词失败: {e}")
        return {"index": index, "result": None}

async def handle_batch_prompts(prompts: List[str], model: str = None) -> List[Optional[str]]:
    """批量并发处理多个提示词，确保按原顺序返回结果"""
    if not prompts:
        return []

    # 创建所有任务
    tasks = []
    for index, prompt in enumerate(prompts):
        task = handle_prompt_with_index(prompt, index, model)
        tasks.append(task)

    # 并发执行所有任务
    results_with_index = await asyncio.gather(*tasks, return_exceptions=True)

    # 处理结果并按索引排序
    sorted_results = [None] * len(prompts)
    for result in results_with_index:
        if isinstance(result, Exception):
            logging.error(f"任务执行异常: {result}")
            continue

        if result and "index" in result:
            index = result["index"]
            sorted_results[index] = result["result"]

    return sorted_results

# -------------------------------------
# 异步任务队列 & worker
# -------------------------------------
# 将队列初始化移到 initialize_gemini_service 函数中，避免在模块加载时就创建队列
task_queue: Optional[asyncio.Queue] = None

async def worker():
    global task_queue
    if task_queue is None:
        raise RuntimeError("task_queue 未初始化，请先调用 initialize_gemini_service()")

    while True:
        prompt, fut, model = await task_queue.get()
        try:
            result = None
            for i in range(GEMINI_MAX_RETRIES):
                result = await handle_prompt(prompt, model)
                if result is not None:
                    break
                # 指数退避，但最大等待时间不超过30秒
                wait_time = min(2 ** i, 30)
                await asyncio.sleep(wait_time)
            fut.set_result(result)
        except Exception as e:
            fut.set_exception(e)
        finally:
            task_queue.task_done()

# -------------------------------------
# 路由
# -------------------------------------
@gemini_api_router.get("/", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})

@gemini_api_router.post("/query")
async def query(req: QueryRequest):
    loop = asyncio.get_running_loop()
    fut = loop.create_future()
    await task_queue.put((req.prompt, fut, req.model))
    result = await fut
    if result is None:
        raise HTTPException(status_code=502, detail="上游服务暂不可用或返回空响应")
    return {"prompt": req.prompt, "answer": result, "model": req.model}

@gemini_api_router.post("/batch_query")
async def batch_query(req: BatchQueryRequest):
    """批量并发处理多个提示词，按原顺序返回结果"""
    if not req.prompts:
        return {"prompts": [], "results": [], "model": req.model}

    # 限制批量处理数量，防止资源耗尽
    if len(req.prompts) > 100:
        raise HTTPException(status_code=400, detail="批量处理数量不能超过100个")

    try:
        results = await handle_batch_prompts(req.prompts, req.model)

        # 统计成功和失败的数量
        success_count = sum(1 for result in results if result is not None)
        failed_count = len(results) - success_count

        return {
            "prompts": req.prompts,
            "results": results,
            "model": req.model,
            "stats": {
                "total": len(req.prompts),
                "success": success_count,
                "failed": failed_count
            }
        }
    except Exception as e:
        logging.error(f"批量查询失败: {e}")
        raise HTTPException(status_code=500, detail=f"批量处理失败: {str(e)}")

@gemini_api_router.get("/accounts")
async def list_accounts():
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id,name,token,note,min_interval,max_concurrency,disabled,last_call FROM accounts ORDER BY id ASC"
    )
    today_map = await today_count_by_account()

    def ts2str(ts: Optional[float]) -> str:
        if not ts:
            return "未调用"
        try:
            return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")
        except:
            return "未调用"

    data = []
    for r in rows:
        aid = r[0]
        data.append({
            "id": aid,
            "name": r[1],
            "token": r[2],
            "note": r[3] or "",
            "min_interval": float(r[4] or 0.0),
            "max_concurrency": int(r[5] or DEFAULT_ACCOUNT_CONCURRENCY),
            "disabled": bool(r[6]),
            "last_call_str": ts2str(r[7]),
            "today_count": int(today_map.get(aid, 0)),
        })
    return data

@gemini_api_router.post("/accounts")
async def create_account(body: CreateAccountRequest):
    db = await get_db()
    await db.execute(
        "INSERT INTO accounts (name,token,note,min_interval,disabled) VALUES (?,?,?,?,?)",
        (body.name, body.token, body.note or "", float(body.min_interval), 1 if body.disabled else 0)
    )
    await db.commit()
    rows = await db.execute_fetchall("SELECT last_insert_rowid()")
    acc_id = int(rows[0][0])
    account_locks.setdefault(acc_id, asyncio.Lock())
    return {"status": "ok", "id": acc_id}

@gemini_api_router.put("/accounts/{acc_id}")
async def update_account(acc_id: int = Path(...), body: UpdateAccountRequest = ...):
    fields, values = [], []
    if body.name is not None: fields.append("name=?"); values.append(body.name)
    if body.token is not None: fields.append("token=?"); values.append(body.token)
    if body.note is not None: fields.append("note=?"); values.append(body.note)
    if body.min_interval is not None: fields.append("min_interval=?"); values.append(float(body.min_interval))
    if body.max_concurrency is not None: fields.append("max_concurrency=?"); values.append(int(body.max_concurrency))
    if body.disabled is not None: fields.append("disabled=?"); values.append(1 if body.disabled else 0)

    if not fields:
        return {"status": "no_change"}

    values.append(acc_id)
    q = f"UPDATE accounts SET {', '.join(fields)} WHERE id=?"
    db = await get_db()
    cur = await db.execute(q, tuple(values))
    await db.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="账号不存在")

    account_locks.setdefault(acc_id, asyncio.Lock())
    return {"status": "ok"}

@gemini_api_router.post("/toggle_account/{acc_id}")
async def toggle_account(acc_id: int = Path(...)):
    db = await get_db()
    cursor = await db.execute("SELECT disabled FROM accounts WHERE id=?", (acc_id,))
    row = await cursor.fetchone()
    await cursor.close()
    if not row:
        raise HTTPException(status_code=404, detail="账号不存在")
    nd = 0 if int(row[0]) else 1
    await db.execute("UPDATE accounts SET disabled=? WHERE id=?", (nd, acc_id))
    await db.commit()
    return {"status": "ok", "disabled": bool(nd)}

@gemini_api_router.delete("/accounts/{acc_id}")
async def delete_account(acc_id: int = Path(...)):
    db = await get_db()
    cur = await db.execute("DELETE FROM accounts WHERE id=?", (acc_id,))
    await db.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="账号不存在")
    account_locks.pop(acc_id, None)
    return {"status": "ok"}

@gemini_api_router.get("/concurrency_status")
async def get_concurrency_status():
    """获取当前并发状态"""
    concurrency_status = await get_account_concurrency_status()
    system_available = SYSTEM_MAX_CONCURRENCY - sum(s["current"] for s in concurrency_status.values())
    return {
        "system": {
            "max_concurrency": SYSTEM_MAX_CONCURRENCY,
            "current_total": sum(s["current"] for s in concurrency_status.values()),
            "available": system_available
        },
        "accounts": concurrency_status
    }

@gemini_api_router.put("/system_config")
async def update_system_config(config: SystemConfigRequest):
    """更新系统配置"""
    global SYSTEM_MAX_CONCURRENCY

    # 验证新值是否有效
    if config.system_max_concurrency < 1:
        raise HTTPException(status_code=400, detail="系统最大并发数必须大于0")
    if config.system_max_concurrency > 50:
        raise HTTPException(status_code=400, detail="系统最大并发数不能超过50")

    # 获取当前总并发数
    current_total = sum(s["current"] for s in (await get_account_concurrency_status()).values())

    # 如果当前并发数超过新设置的最大值，拒绝更改
    if current_total > config.system_max_concurrency:
        raise HTTPException(status_code=400, detail=f"当前总并发数({current_total})超过新设置的最大值({config.system_max_concurrency})")

    # 更新全局变量
    global system_concurrency_sem
    SYSTEM_MAX_CONCURRENCY = config.system_max_concurrency
    system_concurrency_sem = asyncio.Semaphore(SYSTEM_MAX_CONCURRENCY)

    return {"status": "ok", "new_max_concurrency": SYSTEM_MAX_CONCURRENCY}

@gemini_api_router.get("/system_config")
async def get_system_config():
    """获取系统配置"""
    return {
        "system_max_concurrency": SYSTEM_MAX_CONCURRENCY,
        "account_concurrency_defaults": {
            "default": DEFAULT_ACCOUNT_CONCURRENCY,
            "max_single": MAX_ACCOUNT_CONCURRENCY
        }
    }

@gemini_api_router.get("/logs")
async def get_logs(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    offset = (page - 1) * page_size
    db = await get_db()
    rows = await db.execute_fetchall(
        """
        SELECT l.id, l.created_at, a.name, l.prompt, l.answer
        FROM logs l
        JOIN accounts a ON a.id = l.account_id
        ORDER BY l.id DESC
        LIMIT ? OFFSET ?
        """,
        (page_size, offset)
    )
    return [
        {"id": r[0], "time": r[1], "account": r[2], "prompt": r[3], "answer": r[4] or ""}
        for r in rows
    ]

# -------------------------------------
# 包含其他API路由
# -------------------------------------
# 包含小说处理和角色管理相关的API路由
gemini_api_router.include_router(api_router, tags=["Novel Processing"])


# -------------------------------------
# 【重点改动】将启动逻辑封装成一个函数
# -------------------------------------
async def initialize_zhipu_service():
    """初始化数据库并启动后台任务"""
    global log_queue, task_queue

    print("=== 正在初始化 智普AI 服务模块 ===")
    await init_db()

    # 初始化队列
    log_queue = asyncio.Queue()
    task_queue = asyncio.Queue(maxsize=500)

    # 启动日志后台 worker
    asyncio.create_task(log_worker())
    # 启动日志清理任务
    asyncio.create_task(log_cleaner(
        retention_days=GEMINI_LOG_RETENTION_DAYS,
        interval_hours=GEMINI_CLEANUP_INTERVAL_HOURS
    ))
    # 启动任务队列 workers
    num_workers = GEMINI_MAX_WORKERS
    for i in range(num_workers):
        asyncio.create_task(worker())
        print(f"Gemini worker {i + 1}/{num_workers} 已启动")

    print("=== Gemini 服务模块初始化完成 ===")


# # -------------------------------------
# # 启动
# # -------------------------------------
# def start_service(host="127.0.0.1", port=8000, workers: Optional[int] = None):
#     async def main():
#         await init_db()
#         # 启动日志后台 worker
#         asyncio.create_task(log_worker())
#         # 启动任务队列 workers
#         num_workers = workers or max(2, min(os.cpu_count() or 2, 8))
#         for _ in range(num_workers):
#             asyncio.create_task(worker())
#
#         config = uvicorn.Config(app, host=host, port=port, loop="asyncio", log_level="info")
#         server = uvicorn.Server(config)
#         await server.serve()
#
#     asyncio.run(main())
#
# if __name__ == "__main__":
#     print("=== 启动 Gemini 合规多账号异步服务（SQLite + 优化版） ===")
#     start_service(host="0.0.0.0", port=8000)
