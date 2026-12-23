#!/usr/bin/env python3
"""Run the source checkout's local maths tutor without editing saved settings."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
from threading import Event
import time
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
API_PORT, WEB_PORT = 8137, 3785
API = f"http://{HOST}:{API_PORT}"
PAGE = f"http://{HOST}:{WEB_PORT}/learning/tutor"
START_URL = PAGE + "?dt_workspace="
WINDOWS = sys.platform == "win32"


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


def _environments(codex_provider: bool) -> tuple[dict[str, str], dict[str, str]]:
    common = {k: v for k, v in os.environ.items() if not k.upper().startswith("DEEPTUTOR_TUTOR_")}
    common["DEEPTUTOR_HOME"] = str(ROOT)
    backend = {**common, "DEEPTUTOR_TUTOR_PUBLIC_URL": PAGE}
    frontend = {k: v for k, v in common.items() if not k.upper().endswith("_API_KEY")}
    frontend.update(BACKEND_PORT=str(API_PORT), DEEPTUTOR_API_BASE_URL=API)
    if codex_provider:
        name, settings = _provider()
        backend.pop(name, None)
        if WINDOWS:
            backend.pop(name.upper(), None)
        backend.update(settings)
    return backend, frontend


def _commands() -> tuple[list[str], list[str]]:
    python = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    npm = shutil.which("npm.cmd" if WINDOWS else "npm")
    if not python.is_file():
        raise LaunchError("Install the project dependencies in .venv first.")
    if not npm or not (ROOT / "web/node_modules/next/dist/bin/next").is_file():
        raise LaunchError("Install Node.js and run npm --prefix web ci --legacy-peer-deps first.")
    return (
        [
            str(python),
            "-m",
            "uvicorn",
            "deeptutor.api.main:app",
            "--host",
            HOST,
            "--port",
            str(API_PORT),
        ],
        [npm, "--prefix", "web", "run", "dev", "--", "--hostname", HOST, "--port", str(WEB_PORT)],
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


def _run(args) -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from deeptutor.runtime import launcher

    api_cmd, web_cmd = _commands()
    _available(API_PORT)
    _available(WEB_PORT)
    backend, frontend = _environments(args.codex_provider)
    stopped = Event()
    processes = []
    with ExitStack() as stack:
        for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP"):
            sig = getattr(signal, name, None)
            if sig is not None:
                original = signal.signal(sig, lambda *_: stopped.set())
                stack.callback(signal.signal, sig, original)
        try:
            print("Starting local DeepTutor API...", flush=True)
            processes.append(_start(api_cmd, backend, "backend", stack, launcher))
            if not _ready(processes, API + "/health", stopped, launcher):
                return
            # A slow API startup may have allowed another instance to start.
            _available(WEB_PORT)
            print("Preparing the maths tutor page...", flush=True)
            processes.append(_start(web_cmd, frontend, "frontend", stack, launcher))
            if not _ready(processes, START_URL, stopped, launcher):
                return
            print(f"Ready: {START_URL}\nPress Ctrl+C here to stop both services.", flush=True)
            if not args.no_browser:
                launcher._open_frontend_in_browser(START_URL)
            while not stopped.wait(0.5):
                _check_children(processes)
        finally:
            launcher._terminate_all(processes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the local maths tutor from this checkout (ports 8137 and 3785).",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="Print the URL without opening it."
    )
    parser.add_argument(
        "--codex-provider",
        action="store_true",
        help="Use the custom Responses provider and its API key environment variable from ~/.codex/config.toml.",
    )
    args = parser.parse_args(argv)
    try:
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
    raise SystemExit(main())
