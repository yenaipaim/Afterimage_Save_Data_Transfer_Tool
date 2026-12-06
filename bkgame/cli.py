"""命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .containers import collect
from .errors import BKGameError
from .installer import apply, build_plan, default_savegames_dir
from .savefiles import classify_all, pick_installable


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bkgame",
        description="把心渊梦境(Afterimage)的手机存档转成电脑版可用的存档。",
    )
    p.add_argument("source", nargs="?", help="手机存档来源：目录 / zip / .bak")
    p.add_argument("--target", help="PC 的 SaveGames 目录（默认自动定位）")
    p.add_argument("--dry-run", action="store_true", help="只看会做什么，不写任何文件")
    p.add_argument("--force", action="store_true", help="游戏在跑也强行写入")
    p.add_argument("--no-backup", action="store_true", help="不备份 PC 上已有的同名存档")
    p.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    p.add_argument("--list", action="store_true", help="只列出识别到的存档")
    p.add_argument("--ui", action="store_true", help="打开本地界面（浏览器）")
    p.add_argument("--port", type=int, default=8765, help="界面端口，默认 8765")
    p.add_argument("--no-browser", action="store_true", help="只起服务，不自动开浏览器")
    p.add_argument("--version", action="version", version=f"bkgame {__version__}")
    return p


def run(args: argparse.Namespace) -> int:
    if args.ui:
        from .server import serve

        return serve(args.port, open_browser=not args.no_browser)

    if not args.source:
        raise BKGameError("请给一个来源，例如：python main.py 备份.zip")

    found = collect(args.source)
    saves, warnings = classify_all(found)
    installable, notes = pick_installable(saves)
    target = Path(args.target) if args.target else default_savegames_dir()

    for line in warnings:
        print(f"[跳过] {line}", file=sys.stderr)
    for line in notes:
        print(f"[提示] {line}", file=sys.stderr)

    if not installable:
        raise BKGameError(
            "来源里没有可安装的存档。确认备份包含了「心渊梦境」的应用数据。"
        )

    if args.list:
        for save in installable:
            print(f"{save.slot:<14} {save.size:>10,} B  <- {save.source_name}")
        return 0

    plan, kept = build_plan(installable, target)

    if args.json:
        payload = {
            "target": str(target),
            "dryRun": args.dry_run,
            "writes": [
                {
                    "slot": item.save.slot,
                    "dest": item.dest.name,
                    "bytes": item.save.size,
                    "replaced": item.replaced,
                }
                for item in plan
            ],
            "warnings": warnings + notes,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if args.dry_run:
            return 0

    report = apply(
        plan,
        target,
        force=args.force,
        backup=not args.no_backup,
        dry_run=args.dry_run,
    )

    verb = "将会写入" if args.dry_run else "已写入"
    print(f"来源：{args.source}")
    print(f"{verb} {len(report.written)} 个存档 -> {report.target}")
    print("")
    for line in report.lines():
        print(line)
    if kept:
        print("")
        print("保留原文件：Global.aigsav（PC 自己的设置档，不要用手机的覆盖）")
    print("")
    print("下一步：启动游戏 -> 开始游戏，槽位里应能看到地图名 / 时长 / 等级 / 金币。")
    return 0


def interactive() -> int:
    """不带参数双击运行时的菜单。文本全在这里，bat 里只留 ASCII。"""
    print("")
    print("  心渊梦境 手机存档 -> 电脑存档")
    print("")
    print("  [1] 打开界面（浏览器里拖入备份，推荐）")
    print("  [2] 命令行转换")
    print("  [q] 退出")
    print("")
    try:
        choice = input("  选 1 / 2 / q，直接回车 = 1：").strip().lower() or "1"
    except (EOFError, KeyboardInterrupt):
        return 0
    if choice in ("q", "3", "exit"):
        return 0
    if choice == "2":
        try:
            src = input("  备份路径（把文件拖进这个窗口就会填上）：").strip().strip('"')
        except (EOFError, KeyboardInterrupt):
            return 0
        if not src:
            print("  没有给路径，退出。", file=sys.stderr)
            return 2
        return main([src])
    return main(["--ui"])


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        return interactive()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except BKGameError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 2