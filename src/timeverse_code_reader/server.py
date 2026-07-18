"""
timeverse-code-reader MCP 服务器 - 文件读取工具

功能简述:
    使用 FastMCP 框架实现的标准 stdio MCP 服务器。
    提供 3 个文件读取工具，可通过任何 MCP 客户端调用。

主要工具清单:
    - read_file: 读取文件内容（支持行范围）
    - list_directory: 列出目录内容
    - get_file_info: 获取文件元数据

使用示例:
    # 作为独立进程运行
    timeverse-code-reader

    # 在 MCP 客户端中配置
    {
        "command": "timeverse-code-reader",
        "args": []
    }
"""

# ==================== 导入依赖 ====================

from mcp.server import FastMCP

from timeverse_code_reader.handler import CodeReaderService

# ==================== MCP 服务器初始化 ====================

# 创建 MCP 服务器实例
app = FastMCP("timeverse-code-reader")

# ==================== 工具注册 ====================


@app.tool()
def read_file(
    path: str,
    start_line: int | None = None,
    end_line: int | None = None,
) -> str:
    """
    读取指定文件的内容

    Args:
        path: 文件路径，支持绝对路径或基于工作区的相对路径
        start_line: 起始行号（从 1 开始），不传则从文件开头读取
        end_line: 结束行号，不传则读到文件结尾

    Returns:
        文件内容的纯文本字符串

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 行号参数不合法
    """
    return CodeReaderService.read_file(path, start_line, end_line)


@app.tool()
def list_directory(path: str) -> list[dict]:
    """
    列出指定目录下的文件和子目录（不递归）

    Args:
        path: 目录路径，支持绝对路径或相对路径

    Returns:
        条目列表，每项包含 name, type(file/dir), size

    Raises:
        FileNotFoundError: 目录不存在
        NotADirectoryError: 路径不是目录
    """
    return CodeReaderService.list_directory(path)


@app.tool()
def get_file_info(path: str) -> dict:
    """
    获取文件或目录的元数据

    返回文件大小、最后修改时间、编程语言类型、行数等信息。

    Args:
        path: 文件或目录路径

    Returns:
        元数据字典，包含 exists, is_file, size_bytes, language 等
    """
    return CodeReaderService.get_file_info(path)


# ==================== 入口 ====================


def main():
    """命令行入口"""
    app.run(transport="stdio")


if __name__ == "__main__":
    main()
