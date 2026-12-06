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

from bkgame.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
