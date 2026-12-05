"""异常类型。"""


class BKGameError(Exception):
    """所有可预期错误的基类，CLI 会把它渲染成一行中文提示。"""


class UnsupportedSource(BKGameError):
    """来源既不是目录，也不是可识别的压缩包/备份。"""


class NoSaveFound(BKGameError):
    """来源里没找到任何 .ssav / .aisav 存档。"""


class BadSaveFile(BKGameError):
    """文件内容不像心渊梦境的存档。"""


class GameRunning(BKGameError):
    """游戏正在运行，写存档会被覆盖。"""
