"""
语言检测映射 - 文件扩展名到编程语言的映射

功能简述:
    提供 40+ 种常见编程语言的文件扩展名到标准化语言名称的映射。
    与 timeverse-code-editor 的语言策略保持一致。

主要方法:
    - detect_language: 根据文件名检测编程语言类型
"""

# ==================== 语言扩展名映射 ====================

_LANGUAGE_MAP: dict[str, str] = {
    # Python
    ".py": "Python",
    ".pyi": "Python",
    ".pyx": "Python",
    ".pyw": "Python",
    # TypeScript
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    # JavaScript
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    # Go
    ".go": "Go",
    # Rust
    ".rs": "Rust",
    ".rlib": "Rust",
    # Java
    ".java": "Java",
    ".class": "Java",
    # Kotlin
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    # C & C++
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".hpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hxx": "C++",
    # C#
    ".cs": "C#",
    # Swift
    ".swift": "Swift",
    # Ruby
    ".rb": "Ruby",
    ".erb": "Ruby",
    ".gemspec": "Ruby",
    # PHP
    ".php": "PHP",
    ".phtml": "PHP",
    # Shell
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".zshrc": "Shell",
    ".profile": "Shell",
    ".bashrc": "Shell",
    # HTML
    ".html": "HTML",
    ".htm": "HTML",
    ".xhtml": "HTML",
    # CSS
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".less": "Less",
    # SQL
    ".sql": "SQL",
    # YAML / JSON
    ".yaml": "YAML",
    ".yml": "YAML",
    ".json": "JSON",
    ".jsonc": "JSON with Comments",
    # TOML
    ".toml": "TOML",
    # Markdown
    ".md": "Markdown",
    ".mdx": "MDX",
    # Lua
    ".lua": "Lua",
    # Dart
    ".dart": "Dart",
    # Scala
    ".scala": "Scala",
    # Elixir
    ".ex": "Elixir",
    ".exs": "Elixir",
    # Haskell
    ".hs": "Haskell",
    ".lhs": "Haskell",
    # R
    ".r": "R",
    ".R": "R",
    ".rmd": "R Markdown",
    # Perl
    ".pl": "Perl",
    ".pm": "Perl",
    # Zig
    ".zig": "Zig",
    # GraphQL
    ".graphql": "GraphQL",
    ".gql": "GraphQL",
    # Protocol Buffers
    ".proto": "Protocol Buffers",
    # Docker
    "Dockerfile": "Dockerfile",
    "Containerfile": "Dockerfile",
    # Makefile
    "Makefile": "Makefile",
    "makefile": "Makefile",
    "GNUmakefile": "Makefile",
    # Terraform
    ".tf": "Terraform",
    ".tfvars": "Terraform",
    # Vue
    ".vue": "Vue",
    # Svelte
    ".svelte": "Svelte",
    # Astro
    ".astro": "Astro",
    # Prisma
    ".prisma": "Prisma",
    # CMake
    ".cmake": "CMake",
    "CMakeLists.txt": "CMake",
    # Nix
    ".nix": "Nix",
    # ReasonML / OCaml
    ".ml": "OCaml",
    ".mli": "OCaml",
    ".re": "ReasonML",
}

# 无扩展名的特殊文件名映射（如 Dockerfile, Makefile）
_NAMELESS_MAP: dict[str, str] = {
    "Dockerfile": "Dockerfile",
    "Containerfile": "Dockerfile",
    "Makefile": "Makefile",
    "GNUmakefile": "Makefile",
    "CMakeLists.txt": "CMake",
}


def detect_language(filename: str) -> str | None:
    """
    根据文件名检测编程语言类型

    优先匹配文件扩展名，再匹配特殊文件名（如 Dockerfile, Makefile）。

    Args:
        filename: 文件名（可包含路径）

    Returns:
        标准化语言名称，无法识别返回 None

    Example:
        >>> detect_language("main.py")
        'Python'
        >>> detect_language("Dockerfile")
        'Dockerfile'
        >>> detect_language("unknown.xyz")
        None
    """
    import os

    base = os.path.basename(filename)

    # 先尝试完全匹配特殊文件名
    if base in _NAMELESS_MAP:
        return _NAMELESS_MAP[base]

    # 再按扩展名匹配
    _, ext = os.path.splitext(base)
    if ext:
        return _LANGUAGE_MAP.get(ext.lower())

    return None
