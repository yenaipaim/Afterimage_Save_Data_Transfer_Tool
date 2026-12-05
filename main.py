#!/usr/bin/env python3
"""BKGame 入口。

    python main.py --ui                       打开本地界面
    python main.py <来源> [--target DIR]      命令行转换
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bkgame.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
