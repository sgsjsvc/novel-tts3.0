import os
import shutil
import re
import logging
import json
from typing import List, Dict, Any
from fastapi import APIRouter, UploadFile, File, HTTPException, Query, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from tools.batch_tts import process_txt
from tools.batch_tts_db import process_txt_db
# 动态导入工具模块
from tools.chapter_splitter import split_chapters_from_txt_file
from tools.epub_parser import parse_input_file
from tools.extract_character_names import extract_names_from_txt
from tools.extract_character_names_db import extract_names_from_txt_db, get_novel_characters
from tools.gemini_from_file import query_gemini_from_file
from tools.remove_single_punct_lines import clean_folder_txt
from tools.config import PROJECT_ROOT_PATH, LOG_DIR_PATH
from tools.settings import (
    INPUT_DIR, TXT_DIR, SPLIT_DIR, GENERATED_DIR, VOICE_DIR,
    LOG_FILE, APP_LOG_FILE, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
)
from pydantic import BaseModel
from tools.character_db import get_character_db

router = APIRouter()

# --- 角色管理数据模型 ---
class CharacterModel(BaseModel):
    id: int
    modelname: str
    gender: str

class CharacterUpdate(BaseModel):
    gender: str

class CharacterImportRequest(BaseModel):
    api_url: str = "http://127.0.0.1:8000/models"
    version: str = "v4"

# --- 文件夹路径（从 settings 导入）---
INPUT_FOLDER = str(INPUT_DIR)
TXT_FOLDER = str(TXT_DIR)
SPLIT_FOLDER = str(SPLIT_DIR)
GENERATED_FOLDER = str(GENERATED_DIR)
VOICE_FOLDER = str(VOICE_DIR)
LOG_FILE = os.path.join(LOG_DIR_PATH, APP_LOG_FILE)

# --- 数据模型 ---
class ChapterStatus(BaseModel):
    name: str
    status: str


# --- 辅助函数 ---
# 从utils模块导入
from tools.utils import extract_chapter_number

def update_status_json(novel_name: str, chapter_name: str, status: str):
    status_file = os.path.join(GENERATED_FOLDER, novel_name, "status.json")
    os.makedirs(os.path.dirname(status_file), exist_ok=True)
    data = {}
    if os.path.exists(status_file):
        try:
            with open(status_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError:
            data = {}
    data[chapter_name] = status
    with open(status_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# --- 后台任务 ---
def perform_parsing(split_file: str, generated_file: str, model: str):
    novel_name = os.path.basename(os.path.dirname(split_file))
    chapter_name = os.path.basename(split_file)

    # 标记正在解析
    update_status_json(novel_name, chapter_name, "正在解析")
    logging.info(f"开始解析章节 {chapter_name} 使用模型 {model}")

    try:
        # 核心解析
        query_gemini_from_file(split_file, model=model)
        extract_names_from_txt_db(generated_file)  # 使用数据库版本
        process_txt_db(generated_file)  # 使用数据库版本等待语音生成完成
        # 标记已解析
        update_status_json(novel_name, chapter_name, "已解析")
        logging.info(f"完成解析章节 {chapter_name}")

    except Exception as e:
        update_status_json(novel_name, chapter_name, "未解析")
        logging.error(f"解析失败 {chapter_name}: {e}", exc_info=True)

# --- API 接口 ---
# ... existing code ...

# --- API 接口 ---
@router.post("/upload", summary="上传小说文件")
async def upload_novel(file: UploadFile = File(...)):
    """
    上传并预处理小说文件

    该函数接收用户上传的小说文件，将其保存到指定目录，
    然后进行解析、分章等预处理操作。

    Args:
        file (UploadFile): 用户上传的小说文件对象

    Returns:
        dict: 包含处理结果消息和小说名称的字典
            - message: 处理结果描述信息
            - novelName: 小说名称（不含扩展名）

    Raises:
        HTTPException: 当处理过程中出现异常时抛出500错误
    """
    dest_path = os.path.join(INPUT_FOLDER, file.filename)
    try:
        # 保存上传的文件到本地
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        logging.info(f"文件上传成功: {dest_path}")
        # 解析上传的文件（可能是epub或其他格式）
        parsed_path = parse_input_file(dest_path)
        # 获取小说名称（去除扩展名）
        novel_name = os.path.splitext(os.path.basename(parsed_path))[0]
        # 将小说文件按章节分割
        split_chapters_from_txt_file(parsed_path)
        # 获取分割后的章节文件夹路径
        chapter_folder = os.path.join(SPLIT_FOLDER, novel_name)
        # 清理章节文件夹中的单行标点符号
        clean_folder_txt(chapter_folder)

        logging.info(f"小说预处理完成: {novel_name}")
        return {"message": "小说上传并处理成功！", "novelName": novel_name}
    except Exception as e:
        logging.error(f"上传处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/novels", summary="获取所有小说列表")
async def get_novels() -> List[str]:
    try:
        novels = [d for d in os.listdir(SPLIT_FOLDER) if os.path.isdir(os.path.join(SPLIT_FOLDER, d))]
        return sorted(novels)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/novels/{novel_name}/chapters", summary="分页获取章节列表")
async def get_chapters(
    novel_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
) -> Dict[str, Any]:
    split_path = os.path.join(SPLIT_FOLDER, novel_name)
    generated_path = os.path.join(GENERATED_FOLDER, novel_name)
    status_file = os.path.join(generated_path, "status.json")

    if not os.path.isdir(split_path):
        raise HTTPException(status_code=404, detail="未找到该小说")

    try:
        all_chapters = [f for f in os.listdir(split_path) if f.lower().endswith(".txt")]
        all_chapters.sort(key=extract_chapter_number)
        total_items = len(all_chapters)
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        paginated_chapters = all_chapters[start_index:end_index]

        # 读取 status.json
        status_data = {}
        if os.path.exists(status_file):
            try:
                with open(status_file, "r", encoding="utf-8") as f:
                    status_data = json.load(f)
            except json.JSONDecodeError:
                status_data = {}

        result_chapters = []
        for chap in paginated_chapters:
            status = status_data.get(chap, "未解析")
            result_chapters.append({"name": chap, "status": status})

        return {
            "items": result_chapters,
            "total": total_items,
            "page": page,
            "pageSize": page_size
        }

    except Exception as e:
        logging.error(f"获取章节列表失败 {novel_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/novels/{novel_name}/chapters/{chapter_name}/parse", summary="解析指定章节")
async def parse_chapter(
    novel_name: str,
    chapter_name: str,
    background_tasks: BackgroundTasks,
    model: str = Query("glm-4.5-flash")
):
    split_file = os.path.join(SPLIT_FOLDER, novel_name, chapter_name)
    generated_file = os.path.join(GENERATED_FOLDER, novel_name, chapter_name)
    if not os.path.exists(split_file):
        raise HTTPException(status_code=404, detail="章节源文件不存在")

    background_tasks.add_task(perform_parsing, split_file, generated_file, model)
    return JSONResponse(
        status_code=202,
        content={"message": f"章节 '{chapter_name}' 的解析任务已在后台开始。"}
    )

@router.get("/novels/{novel_name}/chapters/{chapter_name}/view", summary="查看已解析章节")
async def view_parsed_chapter(novel_name: str, chapter_name: str):
    generated_file = os.path.join(GENERATED_FOLDER, novel_name, chapter_name)
    if not os.path.exists(generated_file):
        raise HTTPException(status_code=404, detail="解析后的文件不存在")
    return FileResponse(generated_file, media_type='text/plain; charset=utf-8')

@router.get("/logs", summary="获取应用日志")
async def get_logs():
    if not os.path.exists(LOG_FILE):
        return PlainTextResponse("日志文件不存在。", status_code=404)
    try:
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            content = f.read()
        return PlainTextResponse(content)
    except Exception as e:
        logging.error(f"读取日志失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/novels/{novel_name}/chapters/statuses", response_model=List[ChapterStatus])
async def get_chapters_statuses(novel_name: str, chapter_names: List[str]):
    generated_path = os.path.join(GENERATED_FOLDER, novel_name)
    status_file = os.path.join(generated_path, "status.json")
    status_data = {}
    if os.path.exists(status_file):
        try:
            with open(status_file, "r", encoding="utf-8") as f:
                status_data = json.load(f)
        except json.JSONDecodeError:
            status_data = {}
    response_statuses = []
    for name in chapter_names:
        response_statuses.append({"name": name, "status": status_data.get(name, "未解析")})
    return response_statuses



@router.get("/novels/{novel_name}/chapters/{chapter_name}/audio_list_with_text", summary="获取章节音频及文本列表")
async def get_audio_with_text(novel_name: str, chapter_name: str) -> List[Dict[str, Any]]:
    # 文本路径
    txt_file = os.path.join(GENERATED_FOLDER, novel_name, chapter_name)
    if not os.path.exists(txt_file):
        raise HTTPException(status_code=404, detail="章节文本不存在")

    # 音频路径
    audio_dir = os.path.join(VOICE_FOLDER, novel_name, chapter_name.replace(".txt", ""))
    if not os.path.isdir(audio_dir):
        raise HTTPException(status_code=404, detail="章节音频目录不存在")

    # 读取文本，每行对应一段音频
    with open(txt_file, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]

    # 获取音频文件列表并排序
    audio_files = sorted([f for f in os.listdir(audio_dir) if f.lower().endswith(".mp3")])

    if len(audio_files) == 0:
        raise HTTPException(status_code=404, detail="章节音频文件不存在")

    # 匹配文本与音频文件数量（取最小长度）
    result = []
    count = min(len(lines), len(audio_files))
    for i in range(count):
        result.append({
            "text": lines[i],
            "file": audio_files[i]
        })

    return result


@router.get("/novels/{novel_name}/chapters/{chapter_name}/audio/{file_name}", summary="获取指定音频文件")
async def get_audio_file(novel_name: str, chapter_name: str, file_name: str):
    audio_path = os.path.join(VOICE_FOLDER, novel_name, chapter_name.replace(".txt", ""), file_name)
    if not os.path.exists(audio_path):
        raise HTTPException(status_code=404, detail="音频文件不存在")
    from fastapi.responses import FileResponse
    return FileResponse(audio_path, media_type="audio/mpeg")


# --- 角色管理API接口 ---

@router.get("/characters", summary="获取所有角色模型")
async def get_all_characters():
    """获取数据库中所有角色模型"""
    try:
        db = get_character_db()
        characters = db.get_all_models()
        statistics = db.get_character_statistics()
        return {"data": characters, "total": len(characters), "statistics": statistics}
    except Exception as e:
        logging.error(f"获取角色列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/characters/statistics", summary="获取角色统计信息")
async def get_character_statistics():
    """获取角色总数和性别统计"""
    try:
        db = get_character_db()
        statistics = db.get_character_statistics()
        return statistics
    except Exception as e:
        logging.error(f"获取角色统计信息失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/characters/{character_id}", summary="获取指定角色模型")
async def get_character(character_id: int):
    """根据ID获取角色模型信息"""
    try:
        db = get_character_db()
        character = db.get_model_by_id(character_id)
        if character is None:
            raise HTTPException(status_code=404, detail="角色模型不存在")
        return character
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"获取角色信息失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/characters/{character_id}", summary="更新角色性别")
async def update_character_gender(character_id: int, update_data: CharacterUpdate):
    """更新角色模型的性别"""
    try:
        db = get_character_db()
        success = db.update_model_gender(character_id, update_data.gender)
        if not success:
            raise HTTPException(status_code=404, detail="角色模型不存在或更新失败")
        return {"message": "角色性别更新成功"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"更新角色性别失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/characters/import", summary="从API导入角色模型")
async def import_characters(request_data: CharacterImportRequest):
    """从外部API导入角色模型"""
    try:
        db = get_character_db()
        # 获取模型数据
        models_data = db.fetch_models_from_api(request_data.api_url, request_data.version)
        if not models_data:
            raise HTTPException(status_code=400, detail="无法获取模型数据")

        # 导入到数据库
        imported_count = db.import_models_to_database(models_data)
        return {
            "message": "角色模型导入成功",
            "imported_count": imported_count,
            "total_models": len(models_data)
        }
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"导入角色模型失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/novels/{novel_name}/characters", summary="获取小说角色列表")
async def get_novel_character_list(novel_name: str):
    """获取指定小说的角色列表"""
    try:
        from .character_json_manager import get_novel_characters
        characters = get_novel_characters(novel_name)
        return {"data": characters, "total": len(characters)}
    except Exception as e:
        logging.error(f"获取小说角色列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/novels/{novel_name}/characters", summary="删除小说角色映射")
async def delete_novel_character_mapping(novel_name: str):
    """删除指定小说的所有角色映射"""
    try:
        from .character_json_manager import delete_novel_characters
        success = delete_novel_characters(novel_name)
        if not success:
            raise HTTPException(status_code=500, detail="删除角色映射失败")
        return {"message": "小说角色映射删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"删除小说角色映射失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/characters/{character_id}", summary="删除角色模型")
async def delete_character_model(character_id: int):
    """删除指定角色模型"""
    try:
        db = get_character_db()
        success = db.delete_model(character_id)
        if not success:
            raise HTTPException(status_code=404, detail="角色模型不存在")
        return {"message": "角色模型删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"删除角色模型失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))