#!/usr/bin/env python3
"""Run the source checkout's local maths tutor without editing saved settings."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
from tempfile import mkdtemp
from threading import Event
import time
import tomllib
from typing import NamedTuple
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
WINDOWS = sys.platform == "win32"


class Ports(NamedTuple):
    api: int = 8137
    web: int = 3785

    @property
    def api_url(self) -> str:
        return f"http://{HOST}:{self.api}"

    @property
    def page(self) -> str:
        return f"http://{HOST}:{self.web}/learning/tutor"

    @property
    def start_url(self) -> str:
        return self.page + "?dt_workspace="


DAILY = Ports()


def _rehearsal_ports() -> Ports:
    """Separate browser storage, live requests and vault links from the daily server."""
    # Hold each reservation while choosing the other. Even if the system's
    # ephemeral range includes our fixed ports, never reuse either one.
    chosen = []
    try:
        with ExitStack() as stack:
            for _ in range(4):
                sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
                sock.bind((HOST, 0))
                port = sock.getsockname()[1]
                if port not in DAILY:
                    chosen.append(port)
                if len(chosen) == 2:
                    return Ports(*chosen)
    except OSError:
        pass
    raise LaunchError("Cannot reserve two loopback ports for the rehearsal.")


# Original PDF digest -> fingerprint of the exported fields. Three approved
# papers share the upload directory with private imports, so paths, names and
# years alone cannot identify safe records. Never export an unreviewed edit.
_DEMO_PAPERS = {
    # 2020 浙江卷 (22)
    "a7f6a199abda893b556d769f4d27f9db6104c99d49ecdcb5c62140edb130a8c7": "2fe859e332736fd8b50be17d03591bda4f8e96dad111107a4346beb7d6e6d26f",
    # 2021 浙江卷 (22)
    "0fe0cb5edd91dc862b8453ba7ec705ea7d0029a28847c993c381cc0be6241e25": "58e1a45560d51df9f9b24b81983d680ef42b8bdc7b6cb1c5d002000c40fce20b",
    # 2022 浙江卷 (22)
    "9f30d4382c8bc67e6b4051ef76526de22a8838211d0a9b353582dc73205d481f": "6d1385ff16b2bb07a51f2e33a6af75bab63f28204c01ced10a86855f0fb96fb2",
    # 2023 新课标Ⅰ卷 (22)
    "009f7fc761e05596dafc29c8714481725deec40e37e09ef90b5cbef85157e848": "14fe15319c8f33ea6ce0d29e7d90496eab20eda69a53882f069750dc2941892e",
    # 2024 新课标Ⅰ卷 (19)
    "76b353a6cc76e01840a3f2092a57bcdccd8c26ecdb598562d3d670729c13720b": "f14499067fe44dd4af5aed33cfaa30020eb7f903822c2d4b72e4c4df8427d58c",
    # 2025 全国一卷 (19)
    "221aeea90ccb7fb26c181693d06618170931038a73732c1018b02aa7feb4379a": "158141bf692de2e2b7219dda908367932fb0bef23382aa5174f8bd0cf4a2f4e8",
    # 2026 全国一卷 (19)
    "6a6cef2b2392f212a563ed4594a1e44c965bfcb585ec5ae35895afcd86991ac5": "775d54c2ecbb1537ddf6d93efd6e2ec92fa7541bbb6b64ee1bff697e7834bc01",
    # 2024 新课标Ⅱ卷 (19)
    "0c36577fb1b30822ae1108ae56fa6ff37edc368d62441bf36d857e458b9a9e1c": "bb0c375ee225bfec2ed6b73a9300953ed9d5ad935f96960d12e1c8d8984223af",
    # 2026 全国二卷 (19)
    "9dd89bf36ada151e3afba9fababb9bea363f8a05d7afd82034b22db9f089a1ee": "86d90b2962486eb21a6bc00a5ab3ffecfc1c24cec83db690a15804d105098fbb",
    # 2026 北京卷 (21)
    "48b32fe2eb1fb0256925d64ee8cd7a47e0ad12619764e1418218ee1732e3fbb3": "6ce9e9ef11f29a95b04703229e1e4c490afac145c70b242ed20a6f5c41415426",
}


def _paper_data(source, paper):
    """Fingerprint all retained columns, including images and assigned curriculum labels."""
    key = (paper[0],)
    questions = source.execute(
        """SELECT q.id,q.paper_id,q.number,q.kind,q.title,q.search_text,i.png
           FROM questions q JOIN question_images i ON i.question_id=q.id
           WHERE q.paper_id=? ORDER BY q.id""",
        key,
    ).fetchall()
    regions = source.execute(
        """SELECT r.question_id,r.part,r.page,r.x0,r.y0,r.x1,r.y1
           FROM source_regions r JOIN questions q ON r.question_id=q.id
           WHERE q.paper_id=? ORDER BY r.question_id,r.part""",
        key,
    ).fetchall()
    tags = source.execute(
        """SELECT r.question_id,k.name,r.is_primary
           FROM question_knowledge r JOIN questions q ON r.question_id=q.id
           JOIN knowledge_points k ON r.knowledge_id=k.id
           WHERE q.paper_id=? ORDER BY r.question_id,k.name COLLATE BINARY""",
        key,
    ).fetchall()
    text = [(*q[:-1], sha256(q[-1]).hexdigest()) for q in questions]
    payload = json.dumps([paper, text, regions, tags], separators=(",", ":"))
    return sha256(payload.encode()).hexdigest(), questions, regions, tags


def _demo_bank(path: Path, destination: Path) -> tuple[int, int]:
    """Read one snapshot. Only the clean in-memory database reaches disk."""
    from deeptutor.services.practice.exam_bank import SCHEMA, _seed

    if not path.is_file() or path.resolve() != path:
        return 0, 0
    with (
        closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source,
        closing(sqlite3.connect(":memory:")) as clean,
    ):
        source.execute("PRAGMA trusted_schema=OFF")
        source.execute("PRAGMA temp_store=MEMORY")
        source.execute("PRAGMA query_only=ON")
        source.execute("BEGIN")
        clean.execute("PRAGMA foreign_keys=ON")
        clean.executescript(SCHEMA)
        _seed(clean)
        topics = dict(clean.execute("SELECT name,id FROM knowledge_points"))
        papers = questions = 0
        for digest, expected in _DEMO_PAPERS.items():
            for paper in source.execute(
                "SELECT id,year,name,pdf_path,sha256 FROM papers WHERE sha256=?", (digest,)
            ):
                stamp, rows, regions, tags = _paper_data(source, paper)
                if stamp != expected or not rows or not all(q[-1] for q in rows):
                    continue
                clean.execute("INSERT INTO papers VALUES(?,?,?,?,?)", paper)
                clean.executemany(
                    "INSERT INTO questions VALUES(?,?,?,?,?,?)", (q[:-1] for q in rows)
                )
                clean.executemany(
                    "INSERT INTO question_images VALUES(?,?)", ((q[0], q[-1]) for q in rows)
                )
                clean.executemany("INSERT INTO source_regions VALUES(?,?,?,?,?,?,?)", regions)
                clean.executemany(
                    "INSERT INTO question_knowledge VALUES(?,?,?)",
                    ((qid, topics[tag], primary) for qid, tag, primary in tags),
                )
                papers += 1
                questions += len(rows)
                break
        clean.commit()
        if papers:
            with closing(sqlite3.connect(destination)) as target:
                clean.backup(target)
        return papers, questions


def _demo_environment() -> dict[str, str]:
    from deeptutor.services.practice.exam_bank import DB_NAME

    home = Path(mkdtemp(prefix=time.strftime("数学家教彩排-%Y%m%d-"), dir=ROOT.parent))
    print(f"本次彩排目录（退出后保留）  {home}", flush=True)
    bank = home / DB_NAME
    try:
        papers, questions = _demo_bank(ROOT.parent / "教材资源" / DB_NAME, bank)
    except (sqlite3.Error, OSError, KeyError, TypeError, ValueError):
        # A failed backup must never be exposed as a valid bank. Keep the
        # rehearsal available with original drills and local textbook links.
        bank = home / "空白题库.sqlite3"
        papers = questions = 0
    print(f"已载入 {papers} 套高考真题，共 {questions} 题。", flush=True)
    if papers < len(_DEMO_PAPERS):
        print("缺失、缺图或未通过校验的试卷已跳过。仍可使用原创练习和本地教材。", flush=True)
    # Always set both variables, even when no source exists. The default
    # bank resolver otherwise falls back to the real bank beside the checkout.
    return {"DEEPTUTOR_HOME": str(home), "DEEPTUTOR_MATH_BANK": str(bank)}


class LaunchError(Exception):
    """Only messages safe for the local console, never configuration values."""


def _provider() -> tuple[str, dict[str, str]]:
    """Read only the explicit custom Responses provider in the user's TOML."""
    try:
        path = Path.home() / ".codex" / "config.toml"
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError
        config = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        selected = config["model_provider"]
        if not isinstance(selected, str) or not selected.strip():
            raise ValueError
        provider = config["model_providers"][selected]
        model, url, name = config["model"], provider["base_url"], provider["env_key"]
        if not all(isinstance(value, str) and value for value in (model, url, name)):
            raise ValueError
        parsed = urlsplit(url)
        if (
            provider["wire_api"] != "responses"
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*_API_KEY", name)
            or not model.isprintable()
            or model.strip() != model
            or parsed.scheme != "https"
            or not parsed.hostname
            or parsed.netloc.endswith(":")
            or parsed.port == 0
            or parsed.username is not None
            or not url.isprintable()
            or re.search(r"[\s\\?#]", url)
        ):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise LaunchError(
            "Check the custom Responses provider in ~/.codex/config.toml "
            "(model, model_provider, HTTPS base_url, wire_api, env_key ending in _API_KEY)."
        ) from None
    key = os.environ.get(name, "").strip()
    if not key or not key.isprintable():
        raise LaunchError("The provider API key environment variable is missing or invalid.")
    return name, {
        "DEEPTUTOR_TUTOR_MODEL": model,
        "DEEPTUTOR_TUTOR_API_BASE": url.rstrip("/"),
        "DEEPTUTOR_TUTOR_API_KEY": key,
    }


def _environments(
    codex_provider: bool, *, demo: bool = False, ports: Ports = DAILY
) -> tuple[dict[str, str], dict[str, str]]:
    common = {k: v for k, v in os.environ.items() if not k.upper().startswith("DEEPTUTOR_TUTOR_")}
    common["DEEPTUTOR_HOME"] = str(ROOT)
    if demo:
        # Do not inherit account, model, external database or saved service
        # overrides. Pass only what Python, Node and the OS need to start.
        keep = set(
            (
                "PATH PATHEXT COMSPEC SYSTEMDRIVE SYSTEMROOT WINDIR PROGRAMFILES PROGRAMFILES(X86) "
                "PROGRAMW6432 PROGRAMDATA ALLUSERSPROFILE APPDATA LOCALAPPDATA HOMEDRIVE HOMEPATH "
                "USERPROFILE USERNAME HOME USER SHELL TEMP TMP TMPDIR LANG LC_ALL LC_CTYPE TZ "
                "PYTHONUTF8 PYTHONIOENCODING SSL_CERT_FILE SSL_CERT_DIR REQUESTS_CA_BUNDLE"
            ).split()
        )
        common = {k: v for k, v in common.items() if k.upper() in keep}
        common.update(_demo_environment())
    backend = {**common, "DEEPTUTOR_TUTOR_PUBLIC_URL": ports.page}
    frontend = {k: v for k, v in common.items() if not k.upper().endswith("_API_KEY")}
    # Explicitly override Next's saved addresses for both runs. Web requests,
    # internal proxy routes and vault links must all target the same instance.
    frontend.update(
        BACKEND_PORT=str(ports.api),
        DEEPTUTOR_API_BASE_URL=ports.api_url,
        NEXT_PUBLIC_API_BASE=ports.api_url,
        NEXT_PUBLIC_API_BASE_EXTERNAL=ports.api_url,
    )
    if demo:
        backend["DEEPTUTOR_TUTOR_REHEARSAL"] = "1"
        frontend.update(
            NEXT_PUBLIC_AUTH_ENABLED="false",
            DEEPTUTOR_AUTH_ENABLED="false",
        )
    if codex_provider:
        name, settings = _provider()
        backend.pop(name, None)
        if WINDOWS:
            backend.pop(name.upper(), None)
        backend.update(settings)
        backend["DEEPTUTOR_TUTOR_CHAT"] = "1"
    return backend, frontend


def _commands(ports: Ports = DAILY) -> tuple[list[str], list[str]]:
    python = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    npm = shutil.which("npm.cmd" if WINDOWS else "npm")
    if not python.is_file():
        raise LaunchError("Install the project dependencies in .venv first.")
    if not npm or not (ROOT / "web/node_modules/next/dist/bin/next").is_file():
        raise LaunchError("Install Node.js and run npm --prefix web ci --legacy-peer-deps first.")
    backend = [
        str(python),
        "-X",
        "utf8",
        str(ROOT / "scripts/start_math_tutor.py"),
        "--serve-api",
        str(ports.api),
        str(ports.web),
    ]
    return (
        backend,
        [npm, "--prefix", "web", "run", "dev", "--", "--hostname", HOST, "--port", str(ports.web)],
    )


def _available(port: int) -> None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if WINDOWS:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((HOST, port))
    except OSError:
        raise LaunchError(
            f"Cannot use {HOST}:{port}. Close the previous instance or free this port first."
        ) from None


def _start(command, env, name, stack, launcher):
    # The Windows npm and venv launchers delegate to other processes. Attach a
    # suspended parent to a private job before its first child can be created.
    kwargs = {"start_new_session": True}
    if WINDOWS:
        import psutil
        import win32api
        import win32con
        import win32job
        import win32process

        job = win32job.CreateJobObject(None, "")
        stack.callback(job.Close)
        info = win32job.JobObjectExtendedLimitInformation
        limits = win32job.QueryInformationJobObject(job, info)
        limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, info, limits)
        kwargs = {"creationflags": win32con.CREATE_SUSPENDED | subprocess.CREATE_NO_WINDOW}
    # Do not forward arbitrary child output (provider exception bodies can
    # include request headers). All launcher diagnostics are fixed messages.
    child = subprocess.Popen(
        command,
        cwd=ROOT,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )
    if WINDOWS:
        try:
            win32job.AssignProcessToJobObject(job, int(child._handle))
            threads = psutil.Process(child.pid).threads()
            if len(threads) != 1:
                raise LaunchError("Unexpected Windows launcher state.")
            thread = win32api.OpenThread(win32con.THREAD_SUSPEND_RESUME, False, threads[0].id)
            try:
                win32process.ResumeThread(thread)
            finally:
                thread.Close()
        except BaseException:
            child.kill()
            child.wait(timeout=5)
            raise
    return launcher.ManagedProcess(name, child, None if WINDOWS else child.pid)


def _check_children(processes) -> None:
    for child in processes:
        if child.process.poll() is not None:
            raise LaunchError(
                f"The {child.name} process exited. Check source dependencies and ports."
            )


def _ready(processes, url, stopped, launcher) -> bool:
    deadline = time.monotonic() + 180
    while not stopped.is_set():
        _check_children(processes)
        if launcher._http_ready(url, timeout=2):
            _check_children(processes)
            return not stopped.is_set()
        if time.monotonic() >= deadline:
            raise LaunchError(f"Timed out waiting for {url}.")
        stopped.wait(0.5)
    return False


def _stop_name() -> str:
    """Session-local event for this checkout, shared only by our Windows launcher."""
    source = str(ROOT.resolve()).casefold()
    return "Local\\DeepTutor.Math." + sha256(source.encode("utf-8")).hexdigest()[:24]


@contextmanager
def _stop_listener(stop):
    if not WINDOWS:
        yield
        return

    from threading import Thread

    import win32api
    import win32event
    import winerror

    handle = win32event.CreateEvent(None, True, False, _stop_name())
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        handle.Close()
        raise LaunchError("A maths tutor is already running from this checkout.")

    def watch():
        while not stop.is_set():
            if win32event.WaitForSingleObject(handle, 250) == win32event.WAIT_OBJECT_0:
                stop.set()
                return

    watcher = Thread(target=watch, daemon=True)
    try:
        watcher.start()
        yield handle
    finally:
        stop.set()
        win32event.SetEvent(handle)
        if watcher.ident is not None:
            watcher.join()
        handle.Close()


def _stop_running() -> None:
    """Never terminate an arbitrary PID or another app listening on these ports."""
    if not WINDOWS:
        raise LaunchError("Use Ctrl+C in the terminal that started the tutor.")

    import pywintypes
    import win32event
    import winerror

    def open_listener():
        try:
            return win32event.OpenEvent(win32event.EVENT_MODIFY_STATE, False, _stop_name())
        except pywintypes.error as exc:
            if exc.winerror == winerror.ERROR_FILE_NOT_FOUND:
                return None
            raise LaunchError("Could not reach the local maths tutor.") from None

    handle = open_listener()
    if handle is None:
        print("No maths tutor is running from this checkout.")
        return
    try:
        win32event.SetEvent(handle)
    finally:
        handle.Close()
    deadline = time.monotonic() + 65
    while time.monotonic() < deadline:
        time.sleep(0.2)
        check = open_listener()
        if check is None:
            print("Maths tutor stopped.")
            return
        check.Close()
    raise LaunchError("Stop requested. Please wait for the launcher to finish.")


def _local_app(app, ports: Ports):
    """Constrain browser requests to this local pair, including the Next proxy.

    The upstream single-user app supports third-party sites by default. A
    launch with a local provider and a student's vault is local only. Apply
    this outside the application so preflight and WebSockets are checked too.
    """
    from starlette.datastructures import Headers
    from starlette.responses import PlainTextResponse

    hosts = {f"{HOST}:{port}" for port in ports}
    origins = {"http://" + host for host in hosts}

    async def local(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = Headers(scope=scope)
            origin = headers.getlist("origin")
            host = headers.getlist("host")
            proxy = headers.getlist("x-deeptutor-frontend-host")
            if (
                len(host) != 1
                or host[0] not in hosts
                or (proxy and proxy != [f"{HOST}:{ports.web}"])
                or (origin and (len(origin) != 1 or origin[0] not in origins))
                or (not origin and headers.get("sec-fetch-site") == "cross-site")
            ):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await PlainTextResponse("Local DeepTutor only", status_code=403)(
                        scope, receive, send
                    )
                return
        await app(scope, receive, send)

    return local


def _serve_api(ports: Ports) -> None:
    """Serve the source app. On Windows, drain reviews before closing the job."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import uvicorn

    from deeptutor.api.main import app

    config = uvicorn.Config(
        _local_app(app, ports),
        host=HOST,
        port=ports.api,
        timeout_graceful_shutdown=50,
        access_log=False,
    )
    if not WINDOWS:
        uvicorn.Server(config).run()
        return
    import win32con
    import win32event

    handle = win32event.OpenEvent(win32con.SYNCHRONIZE, False, _stop_name())

    class LocalServer(uvicorn.Server):
        async def on_tick(self, counter: int) -> bool:
            if win32event.WaitForSingleObject(handle, 0) == win32event.WAIT_OBJECT_0:
                return True
            return await super().on_tick(counter)

    try:
        LocalServer(config).run()
    finally:
        handle.Close()


def _shutdown(processes, stop_handle, launcher):
    if stop_handle is None:
        launcher._terminate_all(processes)
        return
    import win32event

    # Every Windows child has its own kill-on-close job. Signal Uvicorn
    # first, then let ExitStack release both jobs. This avoids a PID lookup
    # and the unresponsive taskkill /T command on headless Windows workers.
    win32event.SetEvent(stop_handle)
    for child in processes:
        if child.name == "backend" and child.process.poll() is None:
            try:
                child.process.wait(timeout=55)
            except subprocess.TimeoutExpired:
                print("The API did not finish in time. Closing the tutor jobs.", flush=True)


def _run(args) -> None:
    if args.demo:
        print("彩排模式每次运行都会新建文件夹，退出后不会自动删除。", flush=True)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from deeptutor.runtime import launcher

    stopped = Event()
    processes = []
    with _stop_listener(stopped) as stop_handle, ExitStack() as stack:
        ports = _rehearsal_ports() if args.demo else DAILY
        api_cmd, web_cmd = _commands(ports)
        _available(ports.api)
        _available(ports.web)
        backend, frontend = _environments(args.codex_provider, demo=args.demo, ports=ports)
        if args.demo:
            # Only this newly created workspace gets Chinese UI defaults.
            ui = Path(backend["DEEPTUTOR_HOME"]) / "data/user/settings/interface.json"
            ui.parent.mkdir(parents=True, exist_ok=True)
            with ui.open("x", encoding="utf-8") as settings:
                json.dump({"language": "zh", "response_language": "zh"}, settings)
        for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP"):
            sig = getattr(signal, name, None)
            if sig is not None:
                original = signal.signal(sig, lambda *_: stopped.set())
                stack.callback(signal.signal, sig, original)
        try:
            print("Starting local DeepTutor API...", flush=True)
            processes.append(_start(api_cmd, backend, "backend", stack, launcher))
            if not _ready(processes, ports.api_url + "/health", stopped, launcher):
                return
            # A slow API startup may have allowed another instance to start.
            _available(ports.web)
            print("Preparing the maths tutor page...", flush=True)
            processes.append(_start(web_cmd, frontend, "frontend", stack, launcher))
            if not _ready(processes, ports.start_url, stopped, launcher):
                return
            print(f"Ready: {ports.start_url}\nPress Ctrl+C here to stop both services.", flush=True)
            if not args.no_browser:
                launcher._open_frontend_in_browser(ports.start_url)
            while not stopped.wait(0.5):
                _check_children(processes)
        finally:
            _shutdown(processes, stop_handle, launcher)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the local maths tutor from this checkout (daily ports 8137 and 3785, temporary ports for rehearsals).",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="Print the URL without opening it."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Create a new, persistent rehearsal folder beside the checkout with reviewed exam papers only.",
    )
    parser.add_argument(
        "--codex-provider",
        action="store_true",
        help="Use the custom Responses provider in ~/.codex/config.toml for tutoring and for chat when no model is saved.",
    )
    parser.add_argument(
        "--stop", action="store_true", help="Stop this checkout's Windows tutor and its services."
    )
    args = parser.parse_args(argv)
    if args.stop and (args.codex_provider or args.demo or args.no_browser):
        parser.error("--stop cannot be combined with launch options.")
    try:
        if args.stop:
            _stop_running()
        else:
            _run(args)
    except KeyboardInterrupt:
        return 0
    except LaunchError as exc:
        print(f"DeepTutor: {exc}", file=sys.stderr)
        return 1
    except ImportError:
        print("DeepTutor: install server and parsing requirements in .venv.", file=sys.stderr)
        return 1
    except Exception:
        print(
            "DeepTutor could not start or stop cleanly. Check dependencies and ports.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--serve-api":
        _serve_api(Ports(int(sys.argv[2]), int(sys.argv[3])))
    else:
        raise SystemExit(main())
