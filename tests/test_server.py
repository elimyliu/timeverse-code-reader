"""测试 MCP Server 和核心服务逻辑

功能简述:
    测试所有 MCP 工具的注册和核心业务逻辑。
    handler.py 的 CodeReaderService 为主要测试目标。

主要测试清单:
    - TestReadFile: 读取文件内容
    - TestListDirectory: 列出目录内容
    - TestGetFileInfo: 获取文件元数据
    - TestFileCache: 文件缓存机制
    - TestLanguageMap: 语言检测映射
"""

# ==================== 导入依赖 ====================

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from timeverse_code_reader.cache import FileCache
from timeverse_code_reader.handler import CodeReaderService, _resolve_path
from timeverse_code_reader.language_map import detect_language


# ==================== 测试辅助 ====================


@pytest.fixture
def temp_dir():
    """创建临时目录用于测试"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        os.chdir(tmpdir)

        # 创建测试文件结构
        (Path(tmpdir) / "hello.txt").write_text("Hello, World!\nLine 2\nLine 3\n")
        (Path(tmpdir) / "main.py").write_text("# Python file\nprint('hello')\n")
        (Path(tmpdir) / "empty.txt").write_text("")
        subdir = Path(tmpdir) / "subdir"
        subdir.mkdir()
        (subdir / "nested.txt").write_text("nested content\n")

        yield Path(tmpdir)

        os.chdir(original_cwd)


# ==================== 测试 ReadFile ====================


class TestReadFile:
    """测试 read_file 功能"""

    def test_read_whole_file(self, temp_dir: Path):
        """读取整个文件"""
        path = str(temp_dir / "hello.txt")
        content = CodeReaderService.read_file(path)
        assert content == "Hello, World!\nLine 2\nLine 3\n"

    def test_read_with_line_range(self, temp_dir: Path):
        """读取指定行范围"""
        path = str(temp_dir / "hello.txt")
        content = CodeReaderService.read_file(path, start_line=2, end_line=3)
        assert content == "Line 2\nLine 3\n"

    def test_read_single_line(self, temp_dir: Path):
        """读取单行"""
        path = str(temp_dir / "hello.txt")
        content = CodeReaderService.read_file(path, start_line=1, end_line=1)
        assert content == "Hello, World!\n"

    def test_read_empty_file(self, temp_dir: Path):
        """读取空文件"""
        path = str(temp_dir / "empty.txt")
        content = CodeReaderService.read_file(path)
        assert content == ""

    def test_file_not_found(self, temp_dir: Path):
        """文件不存在"""
        with pytest.raises(FileNotFoundError):
            CodeReaderService.read_file(str(temp_dir / "nonexistent.txt"))

    def test_path_is_directory(self, temp_dir: Path):
        """路径是目录"""
        with pytest.raises(ValueError, match="路径不是文件"):
            CodeReaderService.read_file(str(temp_dir))

    def test_invalid_start_line(self, temp_dir: Path):
        """start_line < 1"""
        with pytest.raises(ValueError, match="start_line 必须 >= 1"):
            CodeReaderService.read_file(str(temp_dir / "hello.txt"), start_line=0)

    def test_end_line_exceeds_total(self, temp_dir: Path):
        """end_line 超出文件总行数"""
        with pytest.raises(ValueError, match="超出文件总行数"):
            CodeReaderService.read_file(str(temp_dir / "hello.txt"), end_line=100)

    def test_start_gt_end(self, temp_dir: Path):
        """start_line > end_line"""
        with pytest.raises(ValueError, match="不能大于"):
            CodeReaderService.read_file(str(temp_dir / "hello.txt"), start_line=3, end_line=1)

    def test_only_start_line(self, temp_dir: Path):
        """只传 start_line，不传 end_line"""
        path = str(temp_dir / "hello.txt")
        content = CodeReaderService.read_file(path, start_line=2)
        assert content == "Line 2\nLine 3\n"

    def test_only_end_line(self, temp_dir: Path):
        """只传 end_line，不传 start_line"""
        path = str(temp_dir / "hello.txt")
        content = CodeReaderService.read_file(path, end_line=2)
        assert content == "Hello, World!\nLine 2\n"

    def test_read_file_permission_denied(self, temp_dir: Path):
        """文件无权限时抛出 PermissionError"""
        import stat as stat_mod
        no_perm_file = temp_dir / "noperm.txt"
        no_perm_file.write_text("secret\n")
        no_perm_file.chmod(0o000)
        try:
            with pytest.raises(PermissionError, match="无读取权限"):
                CodeReaderService.read_file(str(no_perm_file))
        finally:
            no_perm_file.chmod(0o644)


# ==================== 测试 ListDirectory ====================


class TestListDirectory:
    """测试 list_directory 功能"""

    def test_list_directory(self, temp_dir: Path):
        """列出目录内容"""
        entries = CodeReaderService.list_directory(str(temp_dir))
        names = [e["name"] for e in entries]
        assert "hello.txt" in names
        assert "main.py" in names
        assert "subdir" in names
        assert "empty.txt" in names

        # 验证类型
        subdir_entry = next(e for e in entries if e["name"] == "subdir")
        assert subdir_entry["type"] == "dir"
        assert subdir_entry["size"] is None

        # 验证文件大小
        py_entry = next(e for e in entries if e["name"] == "main.py")
        assert py_entry["type"] == "file"
        assert py_entry["size"] > 0

    def test_list_directory_sorted(self, temp_dir: Path):
        """目录条目按名称排序"""
        entries = CodeReaderService.list_directory(str(temp_dir))
        names = [e["name"] for e in entries]
        assert names == sorted(names)

    def test_directory_not_found(self):
        """目录不存在"""
        with pytest.raises(FileNotFoundError):
            CodeReaderService.list_directory("/nonexistent/path")

    def test_path_is_file(self, temp_dir: Path):
        """路径是文件不是目录"""
        with pytest.raises(NotADirectoryError):
            CodeReaderService.list_directory(str(temp_dir / "hello.txt"))

    def test_empty_directory(self, temp_dir: Path):
        """空目录返回提示"""
        empty_dir = temp_dir / "emptydir"
        empty_dir.mkdir()
        entries = CodeReaderService.list_directory(str(empty_dir))
        assert len(entries) == 1
        assert entries[0]["type"] == "info"
        assert "目录为空" in entries[0]["name"]
        assert "没有文件或子目录" in entries[0]["message"]

    def test_permission_denied_directory(self, temp_dir: Path):
        """无权限目录返回提示"""
        import stat as stat_mod
        no_perm_dir = temp_dir / "noperm"
        no_perm_dir.mkdir()
        no_perm_dir.chmod(0o000)  # 移除所有权限
        try:
            entries = CodeReaderService.list_directory(str(no_perm_dir))
            assert len(entries) == 1
            assert entries[0]["type"] == "info"
            assert "无权限" in entries[0]["name"]
        finally:
            no_perm_dir.chmod(0o755)  # 恢复权限便于清理


# ==================== 测试 GetFileInfo ====================


class TestGetFileInfo:
    """测试 get_file_info 功能"""

    def test_file_info(self, temp_dir: Path):
        """获取文件元数据"""
        info = CodeReaderService.get_file_info(str(temp_dir / "main.py"))
        assert info["exists"] is True
        assert info["is_file"] is True
        assert info["is_dir"] is False
        assert info["size_bytes"] > 0
        assert info["size_display"] is not None
        assert info["modified_at"] is not None
        assert info["language"] == "Python"
        assert info["encoding"] == "utf-8"
        assert info["line_count"] == 2

    def test_directory_info(self, temp_dir: Path):
        """获取目录元数据"""
        info = CodeReaderService.get_file_info(str(temp_dir / "subdir"))
        assert info["exists"] is True
        assert info["is_file"] is False
        assert info["is_dir"] is True
        assert info["size_bytes"] is None
        assert info["size_display"] is None

    def test_nonexistent_path(self, temp_dir: Path):
        """路径不存在"""
        info = CodeReaderService.get_file_info(str(temp_dir / "nonexistent"))
        assert info["exists"] is False
        assert "error" in info

    def test_mime_type(self, temp_dir: Path):
        """文件 MIME 类型"""
        info = CodeReaderService.get_file_info(str(temp_dir / "main.py"))
        assert info["mime_type"] in ("text/x-python", "text/x-script.python")

    def test_language_detection(self, temp_dir: Path):
        """文件语言检测"""
        info = CodeReaderService.get_file_info(str(temp_dir / "main.py"))
        assert info["language"] == "Python"

    def test_get_file_info_permission_denied(self, temp_dir: Path):
        """无权限路径返回 error 信息"""
        import stat as stat_mod
        no_perm_dir = temp_dir / "noperm_getinfo"
        no_perm_dir.mkdir()
        no_perm_dir.chmod(0o000)
        try:
            info = CodeReaderService.get_file_info(str(no_perm_dir))
            assert info["exists"] is True
            assert "error" in info
            assert "无权限" in info["error"]
        finally:
            no_perm_dir.chmod(0o755)


# ==================== 测试 FileCache ====================


class TestFileCache:
    """测试文件缓存机制"""

    def test_cache_hit(self, temp_dir: Path):
        """缓存命中"""
        cache = FileCache()
        path = temp_dir / "hello.txt"
        content = "Hello, World!\nLine 2\nLine 3\n"

        cache.set(path, content)
        cached = cache.get(path)
        assert cached == content

    def test_cache_miss(self, temp_dir: Path):
        """缓存未命中"""
        cache = FileCache()
        path = temp_dir / "hello.txt"

        cached = cache.get(path)
        assert cached is None

    def test_cache_invalidation_on_mtime_change(self, temp_dir: Path):
        """mtime 变更后缓存自动失效"""
        cache = FileCache()
        path = temp_dir / "hello.txt"
        original_content = "Hello, World!\nLine 2\nLine 3\n"

        cache.set(path, original_content)
        assert cache.get(path) == original_content

        # 修改文件
        path.write_text("Modified content\n")
        cached = cache.get(path)
        assert cached is None  # mtime 已变，应失效

    def test_cache_size_limit(self, temp_dir: Path):
        """缓存条目上限"""
        cache = FileCache()
        # 通过 monkey patch 设置较小上限
        cache.MAX_ENTRIES = 2

        for i in range(3):
            f = temp_dir / f"test_{i}.txt"
            f.write_text(f"content {i}")
            cache.set(f, f"content {i}")

        assert cache.size <= 2

    def test_cache_lru_eviction(self, temp_dir: Path):
        """LRU 淘汰策略"""
        cache = FileCache()
        cache.MAX_ENTRIES = 2

        f1 = temp_dir / "a.txt"
        f1.write_text("a")
        f2 = temp_dir / "b.txt"
        f2.write_text("b")
        f3 = temp_dir / "c.txt"
        f3.write_text("c")

        cache.set(f1, "a")
        cache.set(f2, "b")

        # 访问 f1（移到队尾）
        cache.get(f1)

        # 插入 f3，应淘汰 f2（最久未访问）
        cache.set(f3, "c")

        assert cache.get(f1) is not None  # f1 应仍在
        assert cache.get(f2) is None  # f2 应被淘汰
        assert cache.get(f3) is not None  # f3 应存在

    def test_large_file_not_cached(self, temp_dir: Path):
        """大文件不缓存"""
        cache = FileCache()
        path = temp_dir / "large.txt"
        # 创建一个超过限制的"大文件"
        with patch.object(cache, "MAX_FILE_SIZE", 1):  # 1 byte max
            path.write_text("x" * 100)
            cache.set(path, "x" * 100)
            assert cache.get(path) is None

    def test_clear_cache(self, temp_dir: Path):
        """清空缓存"""
        cache = FileCache()
        path = temp_dir / "hello.txt"

        cache.set(path, "content")
        assert cache.size == 1

        cache.clear()
        assert cache.size == 0


# ==================== 测试 LanguageMap ====================


class TestLanguageMap:
    """测试语言检测映射"""

    @pytest.mark.parametrize(
        "filename, expected_language",
        [
            ("main.py", "Python"),
            ("script.ts", "TypeScript"),
            ("component.tsx", "TypeScript"),
            ("app.js", "JavaScript"),
            ("component.jsx", "JavaScript"),
            ("main.go", "Go"),
            ("lib.rs", "Rust"),
            ("Main.java", "Java"),
            ("main.kt", "Kotlin"),
            ("program.c", "C"),
            ("program.cpp", "C++"),
            ("program.h", "C"),
            ("Main.cs", "C#"),
            ("main.swift", "Swift"),
            ("app.rb", "Ruby"),
            ("index.php", "PHP"),
            ("build.sh", "Shell"),
            ("index.html", "HTML"),
            ("style.css", "CSS"),
            ("style.scss", "SCSS"),
            ("style.sass", "Sass"),
            ("style.less", "Less"),
            ("query.sql", "SQL"),
            ("config.yaml", "YAML"),
            ("config.yml", "YAML"),
            ("package.json", "JSON"),
            ("config.toml", "TOML"),
            ("readme.md", "Markdown"),
            ("page.vue", "Vue"),
            ("component.svelte", "Svelte"),
            ("main.dart", "Dart"),
            ("main.lua", "Lua"),
            ("main.zig", "Zig"),
            ("schema.graphql", "GraphQL"),
            ("schema.prisma", "Prisma"),
            ("main.tf", "Terraform"),
        ],
    )
    def test_detect_language(self, filename: str, expected_language: str):
        """检测各种文件扩展名对应的语言"""
        assert detect_language(filename) == expected_language

    def test_special_filenames(self):
        """特殊文件名"""
        assert detect_language("Dockerfile") == "Dockerfile"
        assert detect_language("Makefile") == "Makefile"
        assert detect_language("GNUmakefile") == "Makefile"
        assert detect_language("CMakeLists.txt") == "CMake"

    def test_path_with_directory(self):
        """带路径的文件名"""
        assert detect_language("/path/to/src/main.py") == "Python"
        assert detect_language("./src/components/Button.tsx") == "TypeScript"

    def test_unknown_extension(self):
        """无法识别的扩展名"""
        assert detect_language("file.xyz") is None
        assert detect_language("unknown") is None


# ==================== 测试路径解析 ====================


class TestPathResolution:
    """测试路径解析功能"""

    def test_absolute_path_resolution(self):
        """绝对路径解析"""
        resolved = _resolve_path("/tmp")
        assert resolved.is_absolute()

    def test_relative_path_resolution(self):
        """相对路径解析"""
        with patch("timeverse_code_reader.handler.PROJECT_ROOT", "/test/project"):
            resolved = _resolve_path("some/file.txt")
            assert str(resolved) == "/test/project/some/file.txt"

    def test_project_root_env(self):
        """环境变量 PROJECT_ROOT 影响路径解析"""
        with patch("timeverse_code_reader.handler.PROJECT_ROOT", "/custom/root"):
            resolved = _resolve_path("some/file.txt")
            assert str(resolved) == "/custom/root/some/file.txt"
