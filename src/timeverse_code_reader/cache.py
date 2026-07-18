"""
FileCache - 文件内容缓存

功能简述:
    基于 mtime 校验 + LRU 淘汰策略的文件内容缓存。
    跨多次 tool_call 复用，避免重复读取同一文件。
    单文件超过 10MB 不缓存，单次对话典型命中 10-30 次。

主要方法:
    - get: 获取缓存内容，mtime 变更时自动失效
    - set: 写入缓存，超过 MAX_FILE_SIZE 时跳过
    - invalidate: 主动失效（预留）
    - clear: 清空缓存
"""

from collections import OrderedDict
from pathlib import Path


class FileCache:
    """
    文件内容缓存 - mtime 校验 + LRU 淘汰

    MAX_ENTRIES: 最多缓存 100 个文件（~30MB）
    MAX_FILE_SIZE: 单文件超过 10MB 不缓存
    """

    MAX_ENTRIES = 100
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

    def __init__(self):
        self._cache: OrderedDict[str, tuple[float, str]] = OrderedDict()

    def get(self, path: Path) -> str | None:
        """
        获取缓存内容

        读取前检查文件的 mtime，如果文件已变更则自动失效。
        缓存命中时将条目移到队尾（LRU 标记）。

        Args:
            path: 文件路径

        Returns:
            缓存的文件内容，未命中或已失效返回 None
        """
        key = str(path)
        cached = self._cache.get(key)
        if cached is None:
            return None

        try:
            current_mtime = path.stat().st_mtime
        except OSError:
            self._cache.pop(key, None)
            return None

        if cached[0] != current_mtime:
            # 文件已修改，缓存失效
            del self._cache[key]
            return None

        # 命中：移到末尾（LRU 标记为最近使用）
        self._cache.move_to_end(key)
        return cached[1]

    def set(self, path: Path, content: str):
        """
        写入缓存

        大文件（超过 MAX_FILE_SIZE）不缓存，避免挤占内存。

        Args:
            path: 文件路径
            content: 文件内容
        """
        try:
            stat_result = path.stat()
            if stat_result.st_size > self.MAX_FILE_SIZE:
                return
            mtime = stat_result.st_mtime
        except OSError:
            return

        key = str(path)

        # 超过上限：淘汰最久未访问的（队首）
        if len(self._cache) >= self.MAX_ENTRIES:
            self._cache.popitem(last=False)

        self._cache[key] = (mtime, content)
        self._cache.move_to_end(key)

    def invalidate(self, path: Path):
        """主动失效缓存条目（预留，外部通知文件变更时使用）"""
        self._cache.pop(str(path), None)

    def clear(self):
        """清空所有缓存"""
        self._cache.clear()

    @property
    def size(self) -> int:
        """当前缓存条目数"""
        return len(self._cache)
