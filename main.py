#!/usr/bin/env python3
"""BKGame 入口。

    python main.py --ui                       打开本地界面
    python main.py <来源> [--target DIR]      命令行转换
"""

import sys
from pathlib import Path

# 不生成 __pycache__：程序很小，缓存没意义，留一堆字节码文件反而脏
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

# 输出到管道/文件时统一成 UTF-8：Windows 默认按系统码页编码，
# 和 run.bat 里 chcp 65001 的控制台混着看容易一半乱码。
# 打包成 exe 后 PYTHONIOENCODING 不再生效，所以在这里自己收口；控制台（tty）不动。
if sys.stdout is not None and not sys.stdout.isatty():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

from bkgame.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
