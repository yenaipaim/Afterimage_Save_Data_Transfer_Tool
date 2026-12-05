"""从各种来源里把存档文件捞出来。

支持的来源：
    * 已解压的目录（任意层级）
    * 普通 zip（内部可直接是 .ssav，也可以是小米备份里的 .bak）
    * 小米「备份与恢复」产出的整包 zip（内含 *.bak）
    * 单独一个 *.bak / *.ab（android backup）

对外只暴露两个东西：Found 与 collect()。
"""

from __future__ import annotations

import io
import os
import tarfile
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .errors import UnsupportedSource

SAVE_SUFFIXES = (".ssav", ".aisav")

MIUI_MAGIC = b"MIUI BACKUP"
AB_MAGIC = b"ANDROID BACKUP"

_HEADER_LINE_LIMIT = 40


def wants_save(name: str, size: int = 0) -> bool:
    """来源里的这个名字是不是我们要读的存档。"""
    return name.lower().endswith(SAVE_SUFFIXES)


@dataclass
class Found:
    """找到的一个存档候选。name 是来源内部的路径。"""

    name: str
    data: bytes

    @property
    def basename(self) -> str:
        return os.path.basename(self.name.replace("\\", "/"))


def collect(source: str | os.PathLike, want: Callable[[str, int], bool] = wants_save) -> list[Found]:
    """把 source 里所有符合 want 的文件读出来。"""
    path = Path(source)
    if not path.exists():
        raise UnsupportedSource(f"路径不存在：{path}")
    if path.is_dir():
        return _collect_dir(path, want)
    if zipfile.is_zipfile(path):
        return _collect_zip(path, want)
    if path.suffix.lower() in (".bak", ".ab"):
        with open(path, "rb") as fh:
            return _collect_bak(fh, want, label=path.name)
    raise UnsupportedSource(
        f"认不出这个文件：{path.name}。可以是 zip、解压后的文件夹，或手机备份导出的 .bak。"
    )


# --------------------------------------------------------------------------
# 目录
# --------------------------------------------------------------------------

def _collect_dir(root: Path, want: Callable[[str, int], bool]) -> list[Found]:
    found: list[Found] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            full = Path(dirpath) / fn
            rel = full.relative_to(root).as_posix()
            try:
                size = full.stat().st_size
            except OSError:
                continue
            if not want(rel, size):
                continue
            found.append(Found(rel, full.read_bytes()))
    return found


# --------------------------------------------------------------------------
# zip（普通 zip / 小米备份整包）
# --------------------------------------------------------------------------

def _collect_zip(path: Path, want: Callable[[str, int], bool]) -> list[Found]:
    found: list[Found] = []
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            lowered = name.lower()
            if lowered.endswith((".bak", ".ab")):
                # 小米备份：真正的内容在 .bak 里，边解边找，不落盘
                with zf.open(info) as fh:
                    found.extend(_collect_bak(fh, want, label=name))
                continue
            if not want(name, info.file_size):
                continue
            with zf.open(info) as fh:
                found.append(Found(name, fh.read()))
    return found


# --------------------------------------------------------------------------
# 小米备份 / android backup 的 .bak
# --------------------------------------------------------------------------

class _DeflateReader(io.RawIOBase):
    """把 zlib 流包装成可顺序读的 RawIOBase，供 tarfile 流式消费。"""

    def __init__(self, fh) -> None:
        self._fh = fh
        self._dec = zlib.decompressobj()
        self._buf = b""
        self._eof = False

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:  # type: ignore[override]
        while not self._buf and not self._eof:
            chunk = self._fh.read(65536)
            if not chunk:
                self._buf = self._dec.flush()
                self._eof = True
            else:
                self._buf = self._dec.decompress(chunk)
        if not self._buf:
            return 0
        n = min(len(b), len(self._buf))
        b[:n] = self._buf[:n]
        self._buf = self._buf[n:]
        return n


def _readline(fh) -> bytes:
    """逐字节读到换行，用于啃掉备份的文本头。"""
    buf = bytearray()
    while len(buf) < 8192:
        ch = fh.read(1)
        if not ch:
            break
        buf += ch
        if ch == b"\n":
            break
    return bytes(buf)


def _collect_bak(fh, want: Callable[[str, int], bool], label: str = "") -> list[Found]:
    """啃掉 MIUI BACKUP / ANDROID BACKUP 头，然后把后面的 tar 流走一遍。"""
    compressed = _skip_backup_header(fh, label)
    stream = fh
    if compressed:
        stream = io.BufferedReader(_DeflateReader(fh))

    found: list[Found] = []
    try:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                if not want(member.name, member.size):
                    continue
                extracted = tar.extractfile(member)
                if extracted is None:
                    continue
                found.append(Found(member.name, extracted.read()))
    except tarfile.TarError:
        # .bak 里不是 tar（少见），当成没有存档处理
        return found
    return found


def _skip_backup_header(fh, label: str = "") -> bool:
    """跳过备份头，返回 tar 段是否被 zlib 压缩过。"""
    saw_ab = False
    for _ in range(_HEADER_LINE_LIMIT):
        line = _readline(fh)
        if not line:
            break
        stripped = line.strip()
        if stripped.startswith(AB_MAGIC):
            saw_ab = True
            break
    if not saw_ab:
        raise UnsupportedSource(
            f"{label or '备份文件'} 里找不到 ANDROID BACKUP 头，可能不是备份包。"
        )
    # 头后面还有三行：版本号 / 是否压缩 / 加密算法
    _readline(fh)  # version
    compressed_line = _readline(fh).strip()
    _readline(fh)  # encryption algorithm
    return compressed_line == b"1"
