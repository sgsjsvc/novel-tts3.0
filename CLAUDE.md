# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a novel text-to-speech (TTS) processing system built with Python and FastAPI. The system processes novel files through several stages:
1. File upload and format conversion (epub to txt)
2. Chapter splitting
3. Text cleaning
4. AI-powered text processing for role identification
5. TTS audio generation

## Key Components

- **Main API**: FastAPI application in `main.py` with routers in `tools/api.py`
- **AI Service**: Gemini API integration in `tools/gemini_service.py` with account management and load balancing
- **Text Processing**: Chapter splitting (`tools/chapter_splitter.py`), character name extraction (`tools/extract_character_names.py`)
- **TTS Generation**: Batch TTS processing in `tools/batch_tts.py` using external VITS service
- **File Handling**: EPUB parsing (`tools/epub_parser.py`), text cleaning (`tools/remove_single_punct_lines.py`)
- **Configuration**: Centralized settings in `tools/settings.py` with automatic directory creation

## Common Commands

### Running the Application
```bash
python main.py
```

### Code Validation
```bash
python -m py_compile main.py
python -m py_compile tools/*.py
```

## Architecture Notes

- **Configuration Management**: All configuration is centralized in `tools/settings.py`, including paths, API settings, and performance parameters. Directories are automatically created on startup.
- **File Path System**: Uses `pathlib.Path` for cross-platform compatibility. All paths are computed relative to `PROJECT_ROOT` defined in `tools/settings.py`.
- **Database**: SQLite database in `tools/data/` for managing Gemini API accounts and usage tracking.
- **External Services**:
  - VITS TTS service at hardcoded IP (configurable in `tools/settings.py`)
  - Gemini AI API with multi-account support and load balancing
- **Async Processing**: Background task queues for AI operations and TTS generation with concurrent request control.

## Development Considerations

- **Async Patterns**: Heavy use of async/await, especially in queue handling and database operations. Follow existing patterns in `tools/gemini_service.py`.
- **Configuration**: Never hardcode paths or settings - use `tools/settings.py`. All environment-specific configs should be pulled from there.
- **File Operations**: All file operations should use the directory constants from `tools/settings.py` (e.g., `INPUT_DIR`, `VOICE_DIR`).
- **Error Handling**: Comprehensive error handling with status tracking via `status.json` files in generated directories.
- **Logging**: Structured logging with rotation, configured in `tools/settings.py`. Different modules have their own log files.
- **Account Management**: Gemini API supports multiple accounts with automatic rotation and concurrency control per account.

## Service Dependencies

- **VITS TTS**: External service at `http://10.0.2.103:23456/voice/vits` (configurable in `tools/settings.py`)
- **Gemini AI**: Multiple API accounts supported with automatic load balancing
- **Database**: SQLite for account management and usage tracking