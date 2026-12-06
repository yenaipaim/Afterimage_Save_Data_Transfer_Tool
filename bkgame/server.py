"""本地 Web 界面：python main.py --ui

只用标准库：http.server 起一个只监听 127.0.0.1 的小服务，
前端是 web/ 下的静态文件，不打包、不加载 CDN 依赖（字体按需回退）。
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__
from .containers import collect
from .errors import BKGameError, GameRunning, NoSaveFound
from .installer import apply, build_plan, default_savegames_dir, sha256
from .savefiles import classify_all, pick_installable

WEB_DIR = Path(__file__).resolve().parent / "web"
HOST = "127.0.0.1"

MAX_UPLOAD = 4 * 1024 * 1024 * 1024  # 4 GB：小米整包通常是 1.2 GB 上下
UPLOAD_TTL = 6 * 3600

# 前端拿到 token，安装时凭 token 取服务器上的临时文件
_PENDING: dict[str, Path] = {}
_LOCK = threading.Lock()


def temp_root() -> Path:
    """临时文件放项目根的 temp/ 下（BKGame 的上一级）。

    打包成 exe 后 __file__ 指向 PyInstaller 的临时解包目录，写在那里会被清掉，
    所以冻结态一律落到系统临时目录下的 bkgame/。
    """
    env = os.environ.get("BKGAME_TEMP")
    if env:
        root = Path(env)
    elif getattr(sys, "frozen", False):
        import tempfile

        root = Path(tempfile.gettempdir()) / "bkgame"
    else:
        root = Path(__file__).resolve().parents[2] / "temp"
    root.mkdir(parents=True, exist_ok=True)
    return root


class Handler(BaseHTTPRequestHandler):
    server_version = "BKGame/" + __version__
    protocol_version = "HTTP/1.1"

    # ---------------------------------------------------------------- 输出
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        if os.environ.get("BKGAME_VERBOSE"):
            super().log_message(fmt, *args)

    # ---------------------------------------------------------------- GET
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._file("index.html", "text/html; charset=utf-8")
        if path == "/app.css":
            return self._file("app.css", "text/css; charset=utf-8")
        if path == "/app.js":
            return self._file("app.js", "application/javascript; charset=utf-8")
        if path == "/api/state":
            return self._json(200, {
                "version": __version__,
                "target": str(default_savegames_dir()),
                "platform": f"{sys.platform} · Python {sys.version_info.major}.{sys.version_info.minor}",
                "gameRunning": _game_running(),
            })
        self._json(404, {"error": "没有这个地址"})

    def _file(self, name: str, ctype: str) -> None:
        path = WEB_DIR / name
        if not path.is_file():
            return self._json(500, {"error": f"前端文件缺失：{name}"})
        self._send(200, path.read_bytes(), ctype)

    # ---------------------------------------------------------------- POST
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path == "/api/inspect":
                return self._inspect()
            if path == "/api/install":
                return self._install()
            if path == "/api/reveal":
                return self._reveal()
            self._json(404, {"error": "没有这个地址"})
        except BKGameError as exc:
            self._json(409 if isinstance(exc, GameRunning) else 400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 - 界面要看到原因
            self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def _inspect(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = (query.get("name") or ["upload.zip"])[0]
        safe = Path(name).name.replace("/", "_").replace("\\", "_") or "upload.zip"
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            raise BKGameError("没有收到文件内容")
        if length > MAX_UPLOAD:
            raise BKGameError("文件太大（上限 4 GB）。可以先用命令行跑。")

        uploads = temp_root() / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        _sweep(uploads)
        token = secrets.token_hex(8)
        dest = uploads / f"{token}-{safe}"
        remaining = length
        with open(dest, "wb") as fh:
            while remaining > 0:
                chunk = self.rfile.read(min(1 << 20, remaining))
                if not chunk:
                    break
                fh.write(chunk)
                remaining -= len(chunk)

        try:
            found = collect(dest)
            saves, warnings = classify_all(found)
            installable, notes = pick_installable(saves)
            if not installable:
                raise NoSaveFound(
                    "这个文件里没有找到存档。备份时确认勾选了「心渊梦境」；"
                    "其他手机的备份要能找到 .../Saved/SaveGames/*.ssav。"
                )
            target = default_savegames_dir()
            plan, kept = build_plan(installable, target)
            with _LOCK:
                _PENDING[token] = dest
            self._json(200, {
                "token": token,
                "sourceName": safe,
                "bytes": length,
                "target": str(target),
                "kept": [p.name for p in kept],
                "notes": notes,
                "warnings": warnings,
                "slots": [
                    {
                        "slot": item.save.slot,
                        "dest": item.dest.name,
                        "bytes": item.save.size,
                        "sha": sha256(item.save.data)[:16],
                        "dlc": item.save.is_dlc,
                        "replaced": item.replaced,
                        "from": item.save.source_name,
                    }
                    for item in plan
                ],
            })
        except Exception:
            dest.unlink(missing_ok=True)
            raise

    def _install(self) -> None:
        payload = self._read_json()
        token = str(payload.get("token") or "")
        dry_run = bool(payload.get("dryRun"))
        with _LOCK:
            source = _PENDING.get(token)
        if source is None or not source.exists():
            raise BKGameError("上传的文件已过期，请重新拖入备份。")

        found = collect(source)
        saves, warnings = classify_all(found)
        installable, notes = pick_installable(saves)
        if not installable:
            raise NoSaveFound("这个文件里没有能装的存档。")

        target = default_savegames_dir()
        plan, kept = build_plan(installable, target)
        report = apply(plan, target, force=False, dry_run=dry_run)
        self._json(200, {
            "dryRun": dry_run,
            "target": str(report.target),
            "backup": str(report.backup_dir) if report.backup_dir else None,
            "kept": [p.name for p in report.kept],
            "notes": notes + warnings,
            "written": [
                {
                    "dest": item.dest.name,
                    "bytes": item.save.size,
                    "replaced": item.replaced,
                    "sha": sha256(item.save.data)[:16],
                }
                for item in report.written
            ],
        })
        if not dry_run:
            with _LOCK:
                _PENDING.pop(token, None)
            source.unlink(missing_ok=True)

    def _reveal(self) -> None:
        target = default_savegames_dir()
        target.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        self._json(200, {"opened": str(target)})


def _game_running() -> bool:
    from .installer import game_running

    return game_running()


def _sweep(uploads: Path) -> None:
    """清掉放太久的临时上传。"""
    now = time.time()
    for item in uploads.glob("*"):
        try:
            if now - item.stat().st_mtime > UPLOAD_TTL:
                item.unlink()
        except OSError:
            pass


def serve(port: int = 8765, open_browser: bool = True) -> int:
    try:
        httpd = ThreadingHTTPServer((HOST, port), Handler)
    except OSError as exc:
        print(f"[错误] 端口 {port} 起不来：{exc}。换一个：--port 8766", file=sys.stderr)
        return 2
    url = f"http://{HOST}:{port}/"
    print(f"BKGame 界面已启动：{url}")
    print(f"存档目标目录：{default_savegames_dir()}")
    print("按 Ctrl+C 结束。")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
    return 0
