"""BKGame 的单元测试。全部临时文件写在仓库根的 temp/ 下。"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tarfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TEMP = ROOT.parent / "temp" / "tests"

from bkgame.containers import Found, collect, wants_save          # noqa: E402
from bkgame.errors import BadSaveFile, GameRunning, UnsupportedSource  # noqa: E402
from bkgame.installer import apply, build_plan, game_running      # noqa: E402
from bkgame.savefiles import classify, classify_all, pick_installable, stem_of  # noqa: E402

SLOT_HEADER = bytes.fromhex("230ec008000019006f0000000000000032000000")
SLOT_PROP = "prop_status_last_run_time".encode("utf-16-le")


def fake_slot(padding: int = 200) -> bytes:
    """构造一个形状正确的槽位存档。"""
    return SLOT_HEADER + SLOT_PROP + b"\x00" * 8 + b"payload-" + b"x" * padding


def fake_global() -> bytes:
    return b"GVAS" + b"\x02\x00\x00\x00" + b"++Afterimage+master\x00" + b"\x00" * 64


def miui_header(name: str = "心渊梦境(com.aurogon.Afterimage).bak") -> bytes:
    head = (
        "MIUI BACKUP\n2\n"
        f"com.aurogon.Afterimage {name}\n"
        "102\n0\n"
        "ANDROID BACKUP\n5\n0\nnone\n"
    )
    return head.encode("utf-8")


def build_tar(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def make_miui_bak(payload: dict[str, bytes], compress: bool = False) -> bytes:
    tarball = build_tar(payload)
    head = (
        "MIUI BACKUP\n2\ncom.aurogon.Afterimage 心渊梦境\n102\n0\n"
        f"ANDROID BACKUP\n5\n{1 if compress else 0}\nnone\n"
    ).encode("utf-8")
    body = zlib.compress(tarball) if compress else tarball
    return head + body


class TempDirCase(unittest.TestCase):
    def setUp(self) -> None:
        TEMP.mkdir(parents=True, exist_ok=True)
        self.work = TEMP / f"{self.__class__.__name__}_{self._testMethodName}"
        if self.work.exists():
            shutil.rmtree(self.work)
        self.work.mkdir(parents=True)

    def tearDown(self) -> None:
        if self.work.exists():
            shutil.rmtree(self.work)


class TestContainers(TempDirCase):
    def test_directory_source(self) -> None:
        nested = self.work / "a" / "Saved" / "SaveGames"
        nested.mkdir(parents=True)
        (nested / "GameSave1.ssav").write_bytes(fake_slot())
        (nested / "readme.txt").write_text("hi", encoding="utf-8")

        found = collect(self.work)
        self.assertEqual([f.basename for f in found], ["GameSave1.ssav"])
        self.assertEqual(found[0].data, fake_slot())

    def test_plain_zip_source(self) -> None:
        zpath = self.work / "plain.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("UE4Game/Afterimage/Afterimage/Saved/SaveGames/GameSave2.ssav", fake_slot())
            zf.writestr("UE4Game/Afterimage/Afterimage/Saved/Config/Android/Engine.ini", "x")

        found = collect(zpath)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].basename, "GameSave2.ssav")

    def test_miui_zip_source(self) -> None:
        """小米备份整包：zip 里套一个 MIUI 头的 .bak。"""
        zpath = self.work / "miui.zip"
        bak = make_miui_bak(
            {
                "apps/com.aurogon.Afterimage/a/base.apk": b"P" * 4096,
                "apps/com.aurogon.Afterimage/f/files/UE4Game/Afterimage/Afterimage/Saved/SaveGames/GameSave1.ssav": fake_slot(),
                "apps/com.aurogon.Afterimage/sp/com.aurogon.Afterimage_preferences.xml": b"<map/>",
            }
        )
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("心渊梦境(com.aurogon.Afterimage).bak", bak)
            zf.writestr("descript.xml", "<backup/>")

        found = collect(zpath)
        self.assertEqual([f.basename for f in found], ["GameSave1.ssav"])
        self.assertEqual(found[0].data, fake_slot())

    def test_compressed_bak(self) -> None:
        """compression flag = 1 时走 zlib。"""
        bak_path = self.work / "c.bak"
        bak_path.write_bytes(
            make_miui_bak(
                {"apps/com.aurogon.Afterimage/f/files/Saved/SaveGames/DLCGameSave1.ssav": fake_slot(64)},
                compress=True,
            )
        )
        found = collect(bak_path)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].basename.startswith("DLCGameSave1"))

    def test_unknown_source_raises(self) -> None:
        bad = self.work / "x.txt"
        bad.write_text("nope", encoding="utf-8")
        with self.assertRaises(UnsupportedSource):
            collect(bad)

    def test_wants_save_filter(self) -> None:
        self.assertTrue(wants_save("a/GameSave1.ssav"))
        self.assertTrue(wants_save("GameSave1.AISAV"))
        self.assertFalse(wants_save("base.apk"))
        self.assertFalse(wants_save("state.json"))


class TestSaveFiles(unittest.TestCase):
    def test_classify_slot(self) -> None:
        save = classify(Found("x/GameSave3.ssav", fake_slot()))
        self.assertEqual(save.kind, "slot")
        self.assertEqual(save.slot, "GameSave3")
        self.assertEqual(save.target_name, "GameSave3.aisav")
        self.assertEqual(save.slot_index, 3)
        self.assertFalse(save.is_dlc)

    def test_classify_global(self) -> None:
        save = classify(Found("x/Global.ssav", fake_global()))
        self.assertEqual(save.kind, "global")

    def test_classify_rejects_junk(self) -> None:
        with self.assertRaises(BadSaveFile):
            classify(Found("GameSave1.ssav", b"not a save at all" * 10))
        with self.assertRaises(BadSaveFile):
            classify(Found("tiny.ssav", b"\x23\x0e"))

    def test_stem_of(self) -> None:
        self.assertEqual(stem_of("a/b/GameSave1.ssav"), "GameSave1")
        self.assertEqual(stem_of("GameSave1"), "GameSave1")

    def test_pick_installable_sorts_and_skips_global(self) -> None:
        saves = [
            classify(Found("GameSave2.ssav", fake_slot())),
            classify(Found("Global.ssav", fake_global())),
            classify(Found("DLCGameSave1.ssav", fake_slot(10))),
            classify(Found("GameSave1.ssav", fake_slot(20))),
        ]
        picked, notes = pick_installable(saves)
        self.assertEqual([s.slot for s in picked], ["GameSave1", "GameSave2", "DLCGameSave1"])
        self.assertTrue(any("设置文件" in n for n in notes))

    def test_pick_installable_skips_cloud_hash_copies(self) -> None:
        saves = [
            classify(Found("GameSave1.ssav", fake_slot())),
            classify(Found("CloudSaveV4/BeforeCloudUpgrade/GameSave1/BE8E8952E9AEF687.ssav", fake_slot())),
        ]
        picked, notes = pick_installable(saves)
        self.assertEqual([s.slot for s in picked], ["GameSave1"])
        self.assertTrue(any("不是存档的文件" in n for n in notes))

    def test_pick_installable_hash_global_is_noise_not_setting(self) -> None:
        saves = [
            classify(Found("GameSave1.ssav", fake_slot())),
            classify(Found("CloudSaveV4/DA23005204720050D93FFA1AADF79285E21094C.ssav", fake_global())),
        ]
        picked, notes = pick_installable(saves)
        self.assertEqual([s.slot for s in picked], ["GameSave1"])
        self.assertFalse(any("设置文件" in n for n in notes))
        self.assertTrue(any("不是存档的文件" in n for n in notes))

    def test_pick_installable_dedupes(self) -> None:
        saves = [
            classify(Found("a/GameSave1.ssav", fake_slot(1))),
            classify(Found("b/GameSave1.ssav", fake_slot(2))),
        ]
        picked, notes = pick_installable(saves)
        self.assertEqual(len(picked), 1)
        self.assertEqual(picked[0].source_name, "a/GameSave1.ssav")
        self.assertTrue(any("共 2 份" in n for n in notes))


class TestInstaller(TempDirCase):
    def _saves(self):
        return [
            classify(Found("GameSave1.ssav", fake_slot(100))),
            classify(Found("GameSave2.ssav", fake_slot(200))),
        ]

    def test_build_plan_flags_replacement(self) -> None:
        target = self.work / "SaveGames"
        target.mkdir()
        (target / "GameSave1.aisav").write_bytes(b"old")
        plan, kept = build_plan(self._saves(), target)
        self.assertTrue(plan[0].replaced)
        self.assertFalse(plan[1].replaced)
        self.assertEqual(kept, [])

    def test_apply_writes_and_backs_up(self) -> None:
        target = self.work / "SaveGames"
        target.mkdir()
        (target / "GameSave1.aisav").write_bytes(b"old-data")
        (target / "Global.aigsav").write_bytes(b"settings")

        plan, _ = build_plan(self._saves(), target)
        report = apply(plan, target, force=True)

        self.assertEqual((target / "GameSave1.aisav").read_bytes(), fake_slot(100))
        self.assertEqual((target / "GameSave2.aisav").read_bytes(), fake_slot(200))
        self.assertEqual((target / "Global.aigsav").read_bytes(), b"settings")
        self.assertIsNotNone(report.backup_dir)
        backup_files = sorted(p.name for p in report.backup_dir.iterdir())
        self.assertEqual(backup_files, ["GameSave1.aisav"])
        self.assertEqual((report.backup_dir / "GameSave1.aisav").read_bytes(), b"old-data")

    def test_apply_dry_run_touches_nothing(self) -> None:
        target = self.work / "SaveGames"
        plan, _ = build_plan(self._saves(), target)
        report = apply(plan, target, force=True, dry_run=True)
        self.assertFalse(target.exists())
        self.assertIsNone(report.backup_dir)
        self.assertEqual(len(report.written), 2)

    def test_apply_refuses_when_game_running(self) -> None:
        """游戏在跑就拒绝写入（--force 才越过）。"""
        from unittest import mock

        target = self.work / "SaveGames"
        plan, _ = build_plan(self._saves(), target)
        with mock.patch("bkgame.installer.game_running", return_value=True):
            with self.assertRaises(GameRunning):
                apply(plan, target, force=False)
            # --force 时照写
            report = apply(plan, target, force=True)
        self.assertEqual(len(report.written), 2)
        self.assertEqual((target / "GameSave1.aisav").read_bytes(), fake_slot(100))


class TestCli(TempDirCase):
    def test_dry_run_json(self) -> None:
        from bkgame.cli import main

        src = self.work / "src"
        (src / "SaveGames").mkdir(parents=True)
        (src / "SaveGames" / "GameSave1.ssav").write_bytes(fake_slot())
        target = self.work / "target"

        import contextlib

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main([str(src), "--target", str(target), "--dry-run", "--json"])
        self.assertEqual(code, 0)
        self.assertFalse(target.exists())

    def test_list_mode(self) -> None:
        from bkgame.cli import main

        src = self.work / "src"
        src.mkdir()
        (src / "GameSave1.ssav").write_bytes(fake_slot())

        import contextlib

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main([str(src), "--list"])
        self.assertEqual(code, 0)
        self.assertIn("GameSave1", buf.getvalue())

    def test_missing_source_errors(self) -> None:
        from bkgame.cli import main

        import contextlib

        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = main([str(self.work / "nope")])
        self.assertEqual(code, 2)
        self.assertIn("路径不存在", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
