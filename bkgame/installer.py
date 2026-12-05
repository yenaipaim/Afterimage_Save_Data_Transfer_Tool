"""把转换好的存档装进 PC 的 SaveGames 目录。"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .errors import GameRunning
from .savefiles import SaveFile

APPID = "1701520"
GAME_EXE = "Afterimage-Win64-Shipping"
PROJECT = "Afterimage"


def default_savegames_dir() -> Path:
    """各平台默认的 SaveGames 目录。"""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / PROJECT / "Saved" / "SaveGames"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / PROJECT / "Saved" / "SaveGames"
    # Linux / Steam Proton
    compat = Path.home() / ".steam" / "steam" / "steamapps" / "compatdata" / APPID / "pfx" / "drive_c"
    alt = Path.home() / ".local" / "share" / "Steam" / "steamapps" / "compatdata" / APPID / "pfx" / "drive_c"
    user = "users/steamuser/AppData/Local"
    for root in (compat, alt):
        candidate = root / user / PROJECT / "Saved" / "SaveGames"
        if candidate.exists():
            return candidate
    return compat / user / PROJECT / "Saved" / "SaveGames"


def game_running() -> bool:
    """游戏是否在跑（在跑的时候写存档会被游戏覆盖）。"""
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["tasklist"], capture_output=True, text=True, errors="ignore", timeout=15
            ).stdout.lower()
        else:
            out = subprocess.run(
                ["ps", "-A"], capture_output=True, text=True, errors="ignore", timeout=15
            ).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False
    return "afterimage" in out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class PlannedWrite:
    save: SaveFile
    dest: Path
    replaced: bool


@dataclass
class InstallReport:
    target: Path
    backup_dir: Path | None
    written: list[PlannedWrite]
    kept: list[Path]

    def lines(self) -> list[str]:
        out = [f"目标目录：{self.target}"]
        if self.backup_dir:
            out.append(f"旧档备份：{self.backup_dir}")
        for item in self.written:
            flag = "覆盖" if item.replaced else "新增"
            out.append(
                f"  [{flag}] {item.dest.name}  {item.save.size:,} B  sha256={sha256(item.save.data)[:16]}"
            )
        return out


def build_plan(saves: list[SaveFile], target: Path) -> tuple[list[PlannedWrite], list[Path]]:
    """算出要写哪些文件；已存在同名档的标记 replaced。"""
    plan: list[PlannedWrite] = []
    kept: list[Path] = []
    for save in saves:
        dest = target / save.target_name
        plan.append(PlannedWrite(save=save, dest=dest, replaced=dest.exists()))
    global_dest = target / "Global.aigsav"
    if global_dest.exists():
        kept.append(global_dest)
    return plan, kept


def apply(
    plan: list[PlannedWrite],
    target: Path,
    *,
    force: bool = False,
    backup: bool = True,
    dry_run: bool = False,
) -> InstallReport:
    """执行安装。dry_run 只算不写。"""
    if game_running() and not force and not dry_run:
        raise GameRunning(
            "心渊梦境正在运行，现在写存档会被游戏覆盖。请先完全退出游戏，或加 --force。"
        )

    backup_dir: Path | None = None
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)
        to_backup = [p.dest for p in plan if p.replaced]
        if backup and to_backup:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            backup_dir = target / "Bakup" / f"bkgame_{stamp}"
            backup_dir.mkdir(parents=True, exist_ok=True)
            for dest in to_backup:
                shutil.copy2(dest, backup_dir / dest.name)

        for item in plan:
            item.dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = item.dest.with_suffix(item.dest.suffix + ".bkgame-tmp")
            tmp.write_bytes(item.save.data)
            os.replace(tmp, item.dest)
            if item.dest.read_bytes() != item.save.data:
                raise OSError(f"写入校验失败：{item.dest}")

    _kept = [target / "Global.aigsav"] if (target / "Global.aigsav").exists() else []
    return InstallReport(target=target, backup_dir=backup_dir, written=plan, kept=_kept)
