"""识别存档文件，并把安卓的 .ssav 转成 PC 的 .aisav。

实测结论（见 README）：两个平台的槽位存档是同一容器格式，
头部魔数为 23 0E，后面紧跟 UE4 属性流 prop_status_*；
PC 只是把扩展名换成 .aisav。所以转换 = 校验 + 改名。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .containers import Found
from .errors import BadSaveFile

SLOT_MAGIC = b"\x23\x0e"
GLOBAL_MAGIC = b"GVAS"

HASH_NAME_RE = re.compile(r"^[0-9A-Fa-f]{24,}$")
SLOT_NAME_RE = re.compile(r"^(?P<dlc>DLC)?GameSave(?P<idx>\d+)$", re.IGNORECASE)
GLOBAL_NAMES = {"global"}

PROP_MARKER = "prop_status_".encode("utf-16-le")


@dataclass
class SaveFile:
    """一个已识别的存档。"""

    slot: str                  # 槽位名，例如 GameSave1 / DLCGameSave2 / Global
    kind: str                  # "slot" | "global"
    source_name: str           # 来源内部路径，用于报错
    data: bytes = field(repr=False)

    @property
    def target_name(self) -> str:
        return f"{self.slot}.aisav"

    @property
    def size(self) -> int:
        return len(self.data)

    @property
    def is_dlc(self) -> bool:
        m = SLOT_NAME_RE.match(self.slot)
        return bool(m and m.group("dlc"))

    @property
    def slot_index(self) -> int:
        m = SLOT_NAME_RE.match(self.slot)
        return int(m.group("idx")) if m else 99


def stem_of(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    if "." in base:
        base = base.rsplit(".", 1)[0]
    return base


def classify(found: Found) -> SaveFile:
    """校验并识别一个候选文件，认不出就抛 BadSaveFile。"""
    data = found.data
    slot = stem_of(found.basename)

    if len(data) < 64:
        raise BadSaveFile(f"{found.basename} 只有 {len(data)} 字节，不可能是存档。")

    if data[:4] == GLOBAL_MAGIC:
        return SaveFile(slot=slot or "Global", kind="global", source_name=found.name, data=data)

    if data[:2] == SLOT_MAGIC and PROP_MARKER in data[:1024]:
        return SaveFile(slot=slot, kind="slot", source_name=found.name, data=data)

    raise BadSaveFile(
        f"{found.basename} 头部不是 23 0E + UE4 属性流，不像是心渊梦境的存档。"
    )


def classify_all(found: list[Found]) -> tuple[list[SaveFile], list[str]]:
    """识别一批文件，返回（存档列表, 警告列表）。"""
    saves: list[SaveFile] = []
    warnings: list[str] = []
    for item in found:
        try:
            saves.append(classify(item))
        except BadSaveFile as exc:
            warnings.append(str(exc))
    return saves, warnings


def pick_installable(saves: list[SaveFile]) -> tuple[list[SaveFile], list[str]]:
    """挑出要装进 PC 的存档。

    规则：
      * Global / 设置档没有进度，跳过（PC 自己会生成）
      * CloudSaveV4 里的哈希副本不是槽位名，跳过
      * 同名槽位只留第一份
    提示合并成几条，不刷屏。
    """
    installable: list[SaveFile] = []
    seen: dict[str, SaveFile] = {}
    dupes: dict[str, list[SaveFile]] = {}
    globals_skipped: list[SaveFile] = []
    unknown = 0

    for save in saves:
        if save.kind == "global":
            # CloudSaveV4 里那份哈希命名的全局副本也算噪声，不列进设置档提示
            if HASH_NAME_RE.match(save.slot):
                unknown += 1
            else:
                globals_skipped.append(save)
            continue
        if not SLOT_NAME_RE.match(save.slot):
            unknown += 1
            continue
        if save.slot in seen:
            dupes.setdefault(save.slot, [seen[save.slot]]).append(save)
            continue
        seen[save.slot] = save
        installable.append(save)

    notes: list[str] = []
    if unknown:
        notes.append(f"跳过了 {unknown} 个不是存档的文件。")
    for slot, items in sorted(dupes.items()):
        notes.append(f"{slot} 共 {len(items)} 份，用了 {items[0].source_name}。")
    if globals_skipped:
        notes.append(f"跳过了 {len(globals_skipped)} 个设置文件，里面没有进度。")

    installable.sort(key=lambda s: (s.is_dlc, s.slot_index, s.slot.lower()))
    return installable, notes

