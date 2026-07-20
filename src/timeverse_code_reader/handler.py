"""
CodeReaderService - 文件读取核心逻辑

功能简述:
    提供文件读取、目录列取和元数据获取的底层实现。
    与 server.py 分离，便于独立测试。

主要方法清单:
    - read_file: 读取文件内容（支持行范围）
    - list_directory: 列出目录内容
    - get_file_info: 获取文件元数据
"""

# ==================== 导入依赖 ====================

import logging
import mimetypes
import os
from datetime import datetime, timezone
from pathlib import Path

from timeverse_code_reader.cache import FileCache
from timeverse_code_reader.language_map import detect_language

logger = logging.getLogger(__name__)

# ==================== 工作区根目录 ====================

# 优先使用 PROJECT_ROOT 环境变量，兜底当前工作目录
PROJECT_ROOT = os.environ.get("PROJECT_ROOT", os.getcwd())

# ==================== 全局缓存实例 ====================

# MCP 子进程长驻，缓存跨多次 tool_call 复用
_file_cache = FileCache()


def _resolve_path(file_path: str) -> Path:
    """
    将文件路径解析为绝对路径

    Args:
        file_path: 用户传入的文件路径

    Returns:
        解析后的绝对路径 Path 对象
    """
    p = Path(file_path)
    if not p.is_absolute():
        p = Path(PROJECT_ROOT) / p
    return p.resolve()


# ==================== 核心服务 ====================


class CodeReaderService:
    """文件读取服务"""

    @staticmethod
    def read_file(
        file_path: str,
        start_line: int | None = None,
        end_line: int | None = None,
    ) -> str:
        """
        读取文件内容

        支持按行范围读取，不设自动截断阈值。
        大文件由 LLM 上下文窗口自然截断。

        Args:
            file_path: 文件路径
            start_line: 起始行号（从 1 开始）
            end_line: 结束行号

        Returns:
            文件内容的纯文本字符串

        Raises:
            FileNotFoundError: 文件不存在
            PermissionError: 文件存在但无读取权限
            ValueError: 行号参数不合法
        """
        path = _resolve_path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")
        if not path.is_file():
            raise ValueError(f"路径不是文件: {path}")
        if not os.access(path, os.R_OK):
            raise PermissionError(f"文件 '{file_path}' 存在但无读取权限")

        # 全量读取：尝试走缓存
        if start_line is None and end_line is None:
            cached = _file_cache.get(path)
            if cached is not None:
                return cached

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except PermissionError:
            raise PermissionError(f"文件 '{file_path}' 存在但无读取权限")
        except OSError as e:
            raise OSError(f"读取文件 '{file_path}' 失败: {e}")

        # 全量读取：写入缓存（行范围读取不缓存，因为内容已被截取）
        if start_line is None and end_line is None:
            _file_cache.set(path, content)

        if start_line is not None or end_line is not None:
            lines = content.splitlines(keepends=True)
            total_lines = len(lines)

            if start_line is None:
                start_line = 1
            if end_line is None:
                end_line = total_lines

            if start_line < 1:
                raise ValueError(f"start_line 必须 >= 1，当前值: {start_line}")
            if end_line > total_lines:
                raise ValueError(f"end_line ({end_line}) 超出文件总行数 ({total_lines})")
            if start_line > end_line:
                raise ValueError(f"start_line ({start_line}) 不能大于 end_line ({end_line})")

            content = "".join(lines[start_line - 1 : end_line])

        return content

    @staticmethod
    def list_directory(dir_path: str) -> list[dict]:
        """
        列出目录内容（不递归）

        Args:
            dir_path: 目录路径

        Returns:
            目录条目列表，每个条目包含 name, type, size。
            空目录返回一条 (目录为空) 提示，避免 LLM 收到空列表后循环调用。
            权限不足时返回 (无权限) 提示，明确区分"没有文件"和"无法访问"。

        Raises:
            FileNotFoundError: 目录不存在
            NotADirectoryError: 路径不是目录
        """
        path = _resolve_path(dir_path)

        if not path.exists():
            raise FileNotFoundError(f"目录不存在: {path}")
        if not path.is_dir():
            raise NotADirectoryError(f"路径不是目录: {path}")

        # 检查目录本身是否可读
        if not os.access(path, os.R_OK):
            return [
                {
                    "name": "(无权限)",
                    "type": "info",
                    "size": None,
                    "message": f"目录 '{dir_path}' 存在但因权限原因无法读取内容",
                }
            ]

        entries = []
        permission_skipped = 0
        for entry in sorted(path.iterdir()):
            try:
                stat_info = entry.stat()
                entries.append(
                    {
                        "name": entry.name,
                        "type": "dir" if entry.is_dir() else "file",
                        "size": stat_info.st_size if entry.is_file() else None,
                    }
                )
            except (PermissionError, OSError) as e:
                logger.warning(f"跳过无法访问的条目 {entry}: {e}")
                permission_skipped += 1
                continue

        # 空结果时返回提示条目，避免 LLM 收到空列表后循环调用
        if not entries:
            if permission_skipped > 0:
                msg = f"目录 '{dir_path}' 下没有可访问的文件或子目录（{permission_skipped} 个条目因权限原因无法读取）"
            else:
                msg = f"目录 '{dir_path}' 下没有文件或子目录"
            return [
                {
                    "name": "(目录为空)",
                    "type": "info",
                    "size": None,
                    "message": msg,
                }
            ]

        return entries

    @staticmethod
    def get_file_info(path_str: str) -> dict:
        """
        获取文件或目录的元数据

        返回文件大小、最后修改时间、编程语言类型、行数等信息。

        Args:
            path_str: 文件或目录路径

        Returns:
            元数据字典
        """
        path = _resolve_path(path_str)

        if not path.exists():
            return {
                "exists": False,
                "is_file": False,
                "is_dir": False,
                "error": f"路径不存在: {path_str}",
            }

        try:
            stat_info = path.stat()
        except PermissionError:
            return {
                "exists": True,
                "is_file": False,
                "is_dir": False,
                "error": f"路径 '{path_str}' 存在但无权限获取元数据",
            }
        except OSError as e:
            return {
                "exists": True,
                "is_file": False,
                "is_dir": False,
                "error": f"获取路径 '{path_str}' 元数据失败: {e}",
            }

        is_file = path.is_file()
        is_dir = path.is_dir()

        modified_ts = stat_info.st_mtime
        modified_at = datetime.fromtimestamp(modified_ts, tz=timezone.utc).isoformat()

        result: dict = {
            "exists": True,
            "is_file": is_file,
            "is_dir": is_dir,
            "size_bytes": stat_info.st_size if is_file else None,
            "size_display": CodeReaderService._format_size(stat_info.st_size) if is_file else None,
            "modified_at": modified_at,
        }

        if is_file:
            language = detect_language(path.name)
            if language:
                result["language"] = language

            mime_type, _ = mimetypes.guess_type(path.name)
            if mime_type:
                result["mime_type"] = mime_type

            result["encoding"] = "utf-8"

            try:
                content = path.read_bytes()
                if b"\x00" not in content[:1024]:
                    result["line_count"] = content.count(b"\n")
                else:
                    result["is_binary"] = True
            except Exception:
                pass

        return result

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """格式化文件大小显示"""
        size = float(size_bytes)
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
