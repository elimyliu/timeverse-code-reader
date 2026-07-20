# Changelog

## [0.1.2] - 2026-07-18

### Added
- list_directory 空目录和无权限时返回提示信息，避免 LLM 循环调用
- read_file 和 get_file_info 增加权限检查，明确区分"不存在"和"无权限"

## [0.1.1] - 2026-07-18

### Added
- 与 @modelcontextprotocol/server-filesystem 的对比优势说明
- 新增核心优势章节（缓存机制、语言识别等）

### Fixed
- 修复 ruff isort 检查失败（import os 移至模块顶部）

## [0.1.0] - 2026-07-18

### Added
- 初始发布
- 基础 MCP Server 功能：read_file / list_directory / get_file_info
