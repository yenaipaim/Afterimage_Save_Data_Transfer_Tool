"""BKGame —— 心渊梦境(Afterimage) 收集存档转电脑存档。

模块划分：
    containers  读取各种来源（目录 / zip / 小米备份 .bak / adb backup）
    savefiles   识别存档文件类型并做 .ssav -> .aisav 改名转换
    installer   校验、备份、安装到 PC 的 SaveGames 目录
"""

__version__ = "1.0.0"
