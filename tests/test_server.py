"""Web 界面的接口测试：起一个真服务，用 urllib 打。"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bkgame.server import Handler  # noqa: E402

SLOT_HEADER = bytes.fromhex("230ec008000019006f0000000000000032000000")
SLOT = SLOT_HEADER + "prop_status_last_run_time".encode("utf-16-le") + b"\x00" * 64 + b"payload" * 40


class TestWebAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # 整套测试自己的临时目录，跑完就删，不在工作区留东西
        cls.tmp = Path(tempfile.mkdtemp(prefix="bkgame-test-"))
        os.environ["BKGAME_TEMP"] = str(cls.tmp)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        os.environ.pop("BKGAME_TEMP", None)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def get(self, path: str) -> tuple[int, bytes]:
        try:
            with urllib.request.urlopen(self.url(path), timeout=10) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def post(self, path: str, body: bytes, ctype: str = "application/json") -> tuple[int, dict]:
        req = urllib.request.Request(self.url(path), data=body, method="POST",
                                     headers={"Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.status, json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_index_served(self) -> None:
        status, body = self.get("/")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("BKGame", text)
        self.assertIn("把备份文件拖到这里", text)

    def test_assets_served(self) -> None:
        for path, needle in (("/app.css", "--accent"), ("/app.js", "/api/inspect")):
            status, body = self.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn(needle, body.decode("utf-8"))

    def test_state(self) -> None:
        status, body = self.get("/api/state")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertIn("SaveGames", data["target"])
        self.assertIn("version", data)

    def test_404(self) -> None:
        status, _ = self.get("/nope")
        self.assertEqual(status, 404)

    def test_inspect_and_install_dry_run(self) -> None:
        src = self.tmp / "ui-upload.zip"
        with zipfile.ZipFile(src, "w") as zf:
            zf.writestr("x/UE4Game/Afterimage/Afterimage/Saved/SaveGames/GameSave1.ssav", SLOT)
        payload = src.read_bytes()

        status, data = self.post("/api/inspect?name=" + src.name, payload, "application/octet-stream")
        self.assertEqual(status, 200, data)
        self.assertEqual([s["slot"] for s in data["slots"]], ["GameSave1"])
        self.assertTrue(data["token"])

        status, result = self.post("/api/install", json.dumps(
            {"token": data["token"], "dryRun": True}).encode())
        self.assertEqual(status, 200, result)
        self.assertTrue(result["dryRun"])
        self.assertEqual(len(result["written"]), 1)

    def test_install_rejects_unknown_token(self) -> None:
        status, data = self.post("/api/install", json.dumps({"token": "deadbeef", "dryRun": True}).encode())
        self.assertEqual(status, 400)
        self.assertIn("过期", data["error"])

    def test_inspect_rejects_garbage(self) -> None:
        status, data = self.post("/api/inspect?name=bad.zip", b"not a zip at all", "application/octet-stream")
        self.assertEqual(status, 400)
        self.assertIn("error", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
