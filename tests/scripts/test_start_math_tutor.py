"""Exercise the launcher without network, real subprocesses or user files."""

from contextlib import ExitStack, closing, nullcontext
from hashlib import sha256
import importlib.util
from pathlib import Path
import signal
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from deeptutor.runtime import launcher

CONFIG = """
model = "study-model"
model_provider = "example"

[model_providers.example]
wire_api = "responses"
env_key = "STUDY_API_KEY"
base_url = "https://provider.example/v1/"
"""


@pytest.fixture
def script(monkeypatch, tmp_path):
    path = Path(__file__).resolve().parents[2] / "scripts/start_math_tutor.py"
    spec = importlib.util.spec_from_file_location("math_tutor_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(module, "os", SimpleNamespace(environ={"SAMPLE": "ok"}))
    monkeypatch.setattr(module, "ROOT", tmp_path / "source tree")
    monkeypatch.syspath_prepend(str(module.ROOT))
    monkeypatch.setattr(
        module,
        "subprocess",
        SimpleNamespace(
            DEVNULL=-3, CREATE_NO_WINDOW=0x08000000, Popen=Mock(side_effect=AssertionError)
        ),
    )
    monkeypatch.setattr(
        module,
        "socket",
        SimpleNamespace(
            socket=Mock(side_effect=AssertionError),
            AF_INET=2,
            SOCK_STREAM=1,
            SOL_SOCKET=1,
            SO_EXCLUSIVEADDRUSE=1,
        ),
    )
    monkeypatch.setattr(launcher, "_http_ready", Mock(return_value=True))
    monkeypatch.setattr(launcher, "_terminate_all", Mock())
    monkeypatch.setattr(launcher, "_open_frontend_in_browser", Mock())
    return module


def config_file(home, content=CONFIG):
    path = home / ".codex/config.toml"
    path.parent.mkdir()
    path.write_text(content, encoding="utf-8-sig")
    return path


def test_basic_mode_does_not_access_codex(script, monkeypatch):
    monkeypatch.setattr(Path, "home", Mock(side_effect=AssertionError))
    script.os.environ.update(
        DEEPTUTOR_TUTOR_MODEL="old",
        DEEPTUTOR_TUTOR_API_KEY="old",
        DEEPTUTOR_TUTOR_API_BASE="old",
        STUDY_API_KEY="example-only",
    )
    original = dict(script.os.environ)
    backend, frontend = script._environments(False)
    assert backend["DEEPTUTOR_TUTOR_PUBLIC_URL"] == "http://127.0.0.1:3785/learning/tutor"
    assert "DEEPTUTOR_TUTOR_MODEL" not in backend and "DEEPTUTOR_TUTOR_API_KEY" not in backend
    assert frontend["BACKEND_PORT"] == "8137"
    assert frontend["DEEPTUTOR_STUDENT_VIEW"] == "1"
    assert frontend["DEEPTUTOR_API_BASE_URL"] == "http://127.0.0.1:8137"
    assert "STUDY_API_KEY" not in frontend
    assert not any(key.startswith("DEEPTUTOR_TUTOR_") for key in frontend)
    assert frontend["SAMPLE"] == backend["SAMPLE"] == "ok"
    assert script.os.environ == original


def test_provider_only_reaches_the_api_env(script, tmp_path, capsys):
    path = config_file(tmp_path)
    original = path.read_bytes()
    script.os.environ["STUDY_API_KEY"] = "test-value"
    backend, frontend = script._environments(True)
    assert backend["DEEPTUTOR_TUTOR_MODEL"] == "study-model"
    assert backend["DEEPTUTOR_TUTOR_CHAT"] == "1"
    assert backend["DEEPTUTOR_TUTOR_API_BASE"] == "https://provider.example/v1"
    assert backend["DEEPTUTOR_TUTOR_API_KEY"] == "test-value"
    assert "STUDY_API_KEY" not in backend
    assert "test-value" not in frontend.values()
    assert not any(key.startswith("DEEPTUTOR_TUTOR_") for key in frontend)
    assert path.read_bytes() == original and list(path.parent.iterdir()) == [path]
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    "bad",
    [
        "http://provider.example",
        "https://",
        "https://name:example@provider.example",
        "https://provider.example/path#fragment",
        "https://provider.example/p?query=value",
        "https://provider.example:65536",
        "https://provider.example:",
        "https://provider.example/with space",
        "https://provider.example/?",
        "https://provider.example/#",
    ],
)
def test_reject_unsafe_provider_url(script, tmp_path, bad):
    config_file(tmp_path, CONFIG.replace("https://provider.example/v1/", bad))
    script.os.environ["STUDY_API_KEY"] = "test-value"
    with pytest.raises(script.LaunchError) as exc:
        script._provider()
    assert bad not in str(exc.value)


@pytest.mark.parametrize(
    "field, value",
    [
        ("STUDY_API_KEY", "HOME"),
        ("STUDY_API_KEY", "SESSION_TOKEN"),
        ("STUDY_API_KEY", "1STUDY_API_KEY"),
        ("STUDY_API_KEY", "A:B_API_KEY"),
        ("STUDY_API_KEY", "A$B_API_KEY"),
        ("STUDY_API_KEY", "STUDY_API_KEY_SUFFIX"),
        ("study-model", " "),
        ("responses", "chat"),
        ('model_provider = "example"', 'model_provider = "missing"'),
        ('env_key = "STUDY_API_KEY"', "env_key = 9"),
    ],
)
def test_provider_requires_exact_config_and_env_name(script, tmp_path, field, value):
    config_file(tmp_path, CONFIG.replace(field, value))
    script.os.environ.update({"STUDY_API_KEY": "example", value: "example"})
    with pytest.raises(script.LaunchError):
        script._provider()


def test_missing_or_invalid_config_and_missing_key(script, tmp_path):
    with pytest.raises(script.LaunchError):
        script._provider()
    path = config_file(tmp_path, "this = is not TOML")
    with pytest.raises(script.LaunchError) as exc:
        script._provider()
    assert "this =" not in str(exc.value)
    path.write_text(CONFIG, encoding="utf-8")
    with pytest.raises(script.LaunchError, match="环境变量"):
        script._provider()


@pytest.mark.parametrize("windows", [True, False])
def test_launch_commands_use_the_source_virtual_environment(script, monkeypatch, windows):
    monkeypatch.setattr(script, "WINDOWS", windows)
    which = Mock(return_value="npm.cmd" if windows else "npm")
    monkeypatch.setattr(script.shutil, "which", which)
    python = script.ROOT / ".venv" / ("Scripts/python.exe" if windows else "bin/python")
    for location in (python, script.ROOT / "web/node_modules/next/dist/bin/next"):
        with pytest.raises(script.LaunchError):
            script._commands()
        location.parent.mkdir(parents=True)
        location.touch()
    backend, frontend = script._commands()
    assert backend == [
        str(python),
        "-X",
        "utf8",
        str(script.ROOT / "scripts/start_math_tutor.py"),
        "--serve-api",
        "8137",
        "3785",
    ]
    demo_api, demo_page = script._commands(script.Ports(58456, 58457))
    assert demo_api[-2:] == ["58456", "58457"] and demo_page[-1] == "58457"
    assert frontend == [
        which.return_value,
        "--prefix",
        "web",
        "run",
        "dev",
        "--",
        "--hostname",
        "127.0.0.1",
        "--port",
        "3785",
    ]


@pytest.fixture()
def running(script, monkeypatch):
    children = [launcher.ManagedProcess(name, Mock(), None) for name in ("backend", "frontend")]
    for child in children:
        child.process.poll.return_value = None
    monkeypatch.setattr(script, "_commands", Mock(return_value=(["backend"], ["frontend"])))
    monkeypatch.setattr(script, "_available", Mock())
    monkeypatch.setattr(script, "_start", Mock(side_effect=children))
    monkeypatch.setattr(script, "_stop_listener", lambda _event: nullcontext())
    event = Mock()
    event.is_set.return_value = False
    event.wait.return_value = True
    monkeypatch.setattr(script, "Event", Mock(return_value=event))
    return children


@pytest.mark.parametrize("with_browser", [False, True])
def test_waits_for_both_services_and_stops_on_ctrl_c(script, running, with_browser):
    script.Event.return_value.wait.side_effect = KeyboardInterrupt
    before = signal.getsignal(signal.SIGINT)
    assert script.main([] if with_browser else ["--no-browser"]) == 0
    assert signal.getsignal(signal.SIGINT) is before
    assert script._available.call_args_list == [call(8137), call(3785), call(3785)]
    assert launcher._http_ready.call_args_list == [
        call("http://127.0.0.1:8137/health", timeout=2),
        call("http://127.0.0.1:3785/learning/tutor?dt_workspace=", timeout=2),
    ]
    assert launcher._open_frontend_in_browser.call_count == int(with_browser)
    if with_browser:
        launcher._open_frontend_in_browser.assert_called_once_with(script.DAILY.start_url)
    launcher._terminate_all.assert_called_once_with(running)


def test_no_children_started_on_port_conflicts(script, running):
    script._available.side_effect = [None, script.LaunchError("occupied")]
    assert script.main([]) == 1
    script._start.assert_not_called()
    launcher._terminate_all.assert_not_called()


def test_port_checks_loopback_without_stopping_existing_owner(script):
    sock = Mock()
    script.socket.socket.side_effect = None
    script.socket.socket.return_value = nullcontext(sock)
    sock.bind.side_effect = OSError
    with pytest.raises(script.LaunchError, match="3785"):
        script._available(3785)
    sock.bind.assert_called_once_with(("127.0.0.1", 3785))
    launcher._terminate_all.assert_not_called()


def test_missing_secret_and_early_failures_never_print_values(script, running, tmp_path, capsys):
    config_file(tmp_path)
    assert script.main(["--codex-provider"]) == 1
    script._start.assert_not_called()
    script.os.environ["STUDY_API_KEY"] = "test-value"
    script._start.side_effect = [running[0], OSError("test-value")]
    assert script.main(["--codex-provider"]) == 1
    launcher._terminate_all.assert_called_once_with([running[0]])
    launcher._open_frontend_in_browser.assert_not_called()
    assert "test-value" not in "".join(capsys.readouterr())


def test_missing_provider_creates_no_rehearsal_files(script, tmp_path):
    config_file(tmp_path)
    with pytest.raises(script.LaunchError, match="环境变量"):
        script._environments(True, demo=True)
    assert not list(tmp_path.glob("数学家教彩排-*"))


def test_frontend_timeout_stops_both(script, running, monkeypatch):
    monkeypatch.setattr(script, "time", SimpleNamespace(monotonic=Mock(side_effect=[0, 1, 182])))
    launcher._http_ready.side_effect = [True, False]
    assert script.main([]) == 1
    launcher._open_frontend_in_browser.assert_not_called()
    launcher._terminate_all.assert_called_once_with(running)


def test_backend_crash_during_web_startup(script, running):
    running[0].process.poll.side_effect = [None, None, 1]
    assert script.main([]) == 1
    launcher._open_frontend_in_browser.assert_not_called()
    launcher._terminate_all.assert_called_once_with(running)


def test_windows_job_captures_process_before_resuming(script, monkeypatch):
    monkeypatch.setattr(script, "WINDOWS", True)
    modules = {
        name: Mock() for name in ("psutil", "win32api", "win32con", "win32job", "win32process")
    }
    for name, fake in modules.items():
        monkeypatch.setitem(sys.modules, name, fake)
    modules["win32con"].CREATE_SUSPENDED = 4
    job = modules["win32job"]
    job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 8192
    limits = {"BasicLimitInformation": {"LimitFlags": 0}}
    job.QueryInformationJobObject.return_value = limits
    modules["psutil"].Process.return_value.threads.return_value = [SimpleNamespace(id=27)]
    child = Mock(pid=123, _handle=321)
    script.subprocess.Popen.side_effect = None
    script.subprocess.Popen.return_value = child
    tracker = Mock()
    tracker.attach_mock(job.AssignProcessToJobObject, "assign")
    tracker.attach_mock(modules["win32process"].ResumeThread, "resume")
    with ExitStack() as stack:
        result = script._start(["npm.cmd"], {"EXAMPLE": "safe"}, "frontend", stack, launcher)
        assert result.process is child and result.pgid is None
        assert script.subprocess.Popen.call_args.kwargs["creationflags"] == 4 | 0x08000000
        assert limits["BasicLimitInformation"]["LimitFlags"] == 8192
        assert [action[0] for action in tracker.mock_calls] == ["assign", "resume"]
    job.CreateJobObject.return_value.Close.assert_called_once()


def test_windows_drains_the_api_before_releasing_its_jobs(script, monkeypatch):
    api, web = Mock(), Mock()
    api.name, web.name = "backend", "frontend"
    event = Mock()
    monkeypatch.setitem(sys.modules, "win32event", event)
    api.process.poll.return_value = None
    stop = object()
    script._shutdown([api, web], stop, launcher)
    event.SetEvent.assert_called_once_with(stop)
    api.process.wait.assert_called_once_with(timeout=55)
    web.process.wait.assert_not_called()
    launcher._terminate_all.assert_not_called()


def test_posix_process_is_its_own_session(script, monkeypatch):
    monkeypatch.setattr(script, "WINDOWS", False)
    script.subprocess.Popen.side_effect = None
    script.subprocess.Popen.return_value = Mock(pid=77)
    with ExitStack() as stack:
        result = script._start(["npm"], {}, "frontend", stack, launcher)
    assert result.pgid == 77
    kwargs = script.subprocess.Popen.call_args.kwargs
    assert kwargs["start_new_session"] and kwargs["cwd"] == script.ROOT
    assert kwargs["stdout"] == kwargs["stderr"] == script.subprocess.DEVNULL


@pytest.fixture
def demo_source(script, tmp_path, monkeypatch):
    """Two reviewed papers plus a personal upload, extra fields, tags and tables."""
    from deeptutor.services.practice.exam_bank import DB_NAME, SCHEMA

    path = tmp_path / "教材资源" / DB_NAME
    path.parent.mkdir()
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO chapters VALUES(9,'private-volume',1,'private-title')")
        db.executemany(
            "INSERT INTO knowledge_points VALUES(?,9,?)",
            [(1, "等差数列"), (2, "前n项和"), (3, "private-label")],
        )
        approved = {}
        for n, name in enumerate(("甲卷", "乙卷", "private-upload"), 1):
            digest = sha256(name.encode()).hexdigest()
            paper = (n, 2024, name, f"导入试卷/{digest}.pdf", digest)
            db.execute("INSERT INTO papers VALUES(?,?,?,?,?)", paper)
            db.execute("INSERT INTO questions VALUES(?,?,1,'单选题',?,?)", (n, n, name, name))
            db.execute("INSERT INTO question_images VALUES(?,?)", (n, name.encode()))
            db.execute("INSERT INTO source_regions VALUES(?,1,1,0,0,20,30)", (n,))
            db.execute("INSERT INTO question_knowledge VALUES(?,?,1)", (n, n))
            if n < 3:
                approved[digest] = script._paper_data(db, paper)[0]
        db.executescript("""
            ALTER TABLE questions ADD COLUMN private_notes TEXT DEFAULT 'private-note';
            CREATE TABLE personal_answer_keys (question_id INTEGER,answer TEXT);
            INSERT INTO personal_answer_keys VALUES(1,'private-answer');
            CREATE TABLE attempts (solution TEXT);
            INSERT INTO attempts VALUES('private-attempt');
            CREATE TABLE settings (model TEXT);
            INSERT INTO settings VALUES('private-model');
        """)
    monkeypatch.setattr("deeptutor.services.practice.exam_sources.EXAM_SNAPSHOTS", approved)
    return path


def test_demo_uses_readonly_snapshot_and_excludes_private_data(script, demo_source, monkeypatch):
    before = demo_source.read_bytes()
    connect = Mock(wraps=sqlite3.connect)
    monkeypatch.setattr(script, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error))
    backend, frontend = script._environments(False, demo=True)
    home = Path(backend["DEEPTUTOR_HOME"])
    target = Path(backend["DEEPTUTOR_MATH_BANK"])
    assert connect.call_args_list == [
        call(demo_source.as_uri() + "?mode=ro", uri=True),
        call(":memory:"),
        call(target),
    ]
    assert target.parent == home and list(home.iterdir()) == [target]
    assert str(target) == frontend["DEEPTUTOR_MATH_BANK"]
    assert str(home) == frontend["DEEPTUTOR_HOME"]
    assert b"private-" not in target.read_bytes()
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT png FROM question_images ORDER BY question_id").fetchall() == [
            ("甲卷".encode(),),
            ("乙卷".encode(),),
        ]
        assert db.execute("SELECT 主考点 FROM 题目索引 ORDER BY 题目ID").fetchall() == [
            ("等差数列",),
            ("前n项和",),
        ]
        assert db.execute("SELECT COUNT(*) FROM source_regions").fetchone() == (2,)
        objects = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
        assert not objects & {"personal_answer_keys", "attempts", "settings"}
        db.execute("UPDATE questions SET title='only in rehearsal'")
        db.commit()
    assert demo_source.read_bytes() == before


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM question_images WHERE question_id=1",
        "UPDATE question_images SET png=x'1234' WHERE question_id=1",
        "UPDATE questions SET search_text='private-solution' WHERE id=1",
        "UPDATE question_knowledge SET knowledge_id=3 WHERE question_id=1",
        "UPDATE question_knowledge SET knowledge_id=2 WHERE question_id=1",
        "UPDATE papers SET sha256='private-digest' WHERE id=1",
        "UPDATE papers SET pdf_path='private-path' WHERE id=1",
    ],
)
def test_demo_skips_changed_or_incomplete_paper_only(script, demo_source, change, capsys):
    with closing(sqlite3.connect(demo_source)) as db:
        db.execute(change)
        db.commit()
    env = script._demo_environment()
    output = capsys.readouterr().out
    assert "1 套高考真题" in output and "跳过" in output and "private-" not in output
    with closing(sqlite3.connect(env["DEEPTUTOR_MATH_BANK"])) as db:
        assert db.execute("SELECT name FROM papers").fetchall() == [("乙卷",)]


@pytest.mark.parametrize("missing", [True, False])
def test_no_fallback_to_original_bank_and_textbooks_still_available(
    script, tmp_path, missing, monkeypatch, capsys
):
    from deeptutor.services.practice import exam_bank, tutor_bank

    resources = tmp_path / "教材资源"
    original = resources / exam_bank.DB_NAME
    textbook = resources / "高中数学·人教A版/普通高中教科书·数学（A版）选择性必修 第二册.pdf"
    textbook.parent.mkdir(parents=True)
    textbook.write_bytes(b"book")
    if not missing:
        original.write_bytes(b"damaged-private-bank")
    env = script._demo_environment()
    assert "0 套高考真题" in capsys.readouterr().out
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    for module in (exam_bank, tutor_bank):
        monkeypatch.setattr(module, "get_current_user", lambda: SimpleNamespace(is_admin=True))
        monkeypatch.setattr(module, "current_workspace_id", lambda: "")
    bank = exam_bank.bank_path()
    assert bank.parent == Path(env["DEEPTUTOR_HOME"]) and not bank.exists()
    assert tutor_bank.textbook("等差数列") == (textbook, 17)
    assert exam_bank.catalog(bank)["papers"] == []
    assert bank.is_file()
    assert (not original.exists()) if missing else original.read_bytes() == b"damaged-private-bank"


def test_rehearsal_rejects_daily_ports_and_uses_two_free_loopback_ports(script):
    sockets = [Mock() for _ in range(4)]
    for sock, port in zip(sockets, [3785, 58342, 8137, 58343], strict=True):
        sock.getsockname.return_value = ("127.0.0.1", port)
    script.socket.socket.side_effect = [nullcontext(sock) for sock in sockets]
    assert script._rehearsal_ports() == script.Ports(58342, 58343)
    for sock in sockets:
        sock.bind.assert_called_once_with(("127.0.0.1", 0))
    script.socket.socket.side_effect = OSError
    with pytest.raises(script.LaunchError, match="本机端口"):
        script._rehearsal_ports()


def test_demo_flag_combinations_and_fresh_persistent_sibling(
    script, running, tmp_path, capsys, monkeypatch
):
    ports = script.Ports(52311, 52312)
    monkeypatch.setattr(script, "_rehearsal_ports", lambda: ports)
    config_file(tmp_path)
    script.os.environ.update(
        PATH="runtime-path",
        DEEPTUTOR_HOME="private-home",
        DEEPTUTOR_MATH_BANK="private-bank",
        STUDY_API_KEY="private-key",
        DEEPTUTOR_TUTOR_MODEL="private-model",
        NEXT_PUBLIC_API_BASE_EXTERNAL="private-url",
        POCKETBASE_URL="private-server",
        NEXT_PUBLIC_AUTH_ENABLED="true",
    )
    before = dict(script.os.environ)
    assert script.main(["--demo", "--codex-provider", "--no-browser"]) == 0
    launcher._open_frontend_in_browser.assert_not_called()
    backend, frontend = [c.args[1] for c in script._start.call_args_list]
    home = Path(backend["DEEPTUTOR_HOME"])
    assert (
        home.is_dir()
        and home.parent == script.ROOT.parent
        and home.name.startswith("数学家教彩排-")
    )
    assert backend["DEEPTUTOR_TUTOR_API_KEY"] == "private-key"
    assert backend["DEEPTUTOR_TUTOR_MODEL"] == "study-model"
    assert backend["DEEPTUTOR_TUTOR_CHAT"] == "1"
    assert backend["PATH"] == frontend["PATH"] == "runtime-path"
    assert backend["DEEPTUTOR_TUTOR_REHEARSAL"] == "1"
    assert '"language": "zh"' in (home / "data/user/settings/interface.json").read_text("utf-8")
    script._commands.assert_called_once_with(ports)
    assert script._available.call_args_list == [call(52311), call(52312), call(52312)]
    assert backend["DEEPTUTOR_TUTOR_PUBLIC_URL"] == "http://127.0.0.1:52312/learning/tutor"
    assert (
        frontend["NEXT_PUBLIC_API_BASE_EXTERNAL"]
        == frontend["NEXT_PUBLIC_API_BASE"]
        == ports.api_url
    )
    assert frontend["DEEPTUTOR_API_BASE_URL"] == ports.api_url
    assert frontend["BACKEND_PORT"] == "52311"
    assert launcher._http_ready.call_args_list == [
        call(ports.api_url + "/health", timeout=2),
        call(ports.start_url, timeout=2),
    ]
    assert frontend["NEXT_PUBLIC_AUTH_ENABLED"] == "false"
    assert "private-" not in str(frontend)
    output = capsys.readouterr().out
    assert output.startswith("彩排模式每次运行都会新建文件夹") and str(home) in output
    assert ports.start_url in output and script.DAILY.start_url not in output
    assert "private-" not in output
    (home / "student-note").write_text("preserve", encoding="utf-8")
    second, _ = script._environments(False, demo=True)
    assert "private-" not in str(second)
    other = Path(second["DEEPTUTOR_HOME"])
    assert other.is_dir() and other != home and list(other.iterdir()) == []
    assert (home / "student-note").read_text(encoding="utf-8") == "preserve"
    assert script.os.environ == before
    default, _ = script._environments(False)
    assert default["DEEPTUTOR_HOME"] == str(script.ROOT)
    assert default["DEEPTUTOR_MATH_BANK"] == "private-bank"


def test_browser_calls_stay_on_the_same_local_launch(script):
    from fastapi import FastAPI, WebSocket
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    app = FastAPI()
    calls = []

    @app.api_route("/study", methods=["GET", "OPTIONS", "POST"])
    async def study():
        calls.append(1)
        return "ready"

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept()
        await socket.send_text("ready")
        await socket.close()

    ports = script.Ports(55311, 55312)
    url = "http://127.0.0.1:55312"
    with TestClient(script._local_app(app, ports), base_url=ports.api_url) as client:
        assert client.get("/study").json() == "ready"
        assert (
            client.post(
                "/study", headers={"origin": url, "x-deeptutor-frontend-host": "127.0.0.1:55312"}
            ).json()
            == "ready"
        )
        for headers in [
            {"origin": "null"},
            {"origin": script.DAILY.api_url},
            {"origin": "https://external.example"},
            {"host": "external.example"},
            {"x-deeptutor-frontend-host": "external.example"},
            {"sec-fetch-site": "cross-site"},
            [("origin", url), ("origin", "https://external.example")],
        ]:
            for method in ("POST", "OPTIONS", "GET"):
                assert client.request(method, "/study", headers=headers).status_code == 403
        assert len(calls) == 2
        ws_url = ports.api_url.replace("http:", "ws:") + "/ws"
        with client.websocket_connect(ws_url, headers={"origin": url}) as sock:
            assert sock.receive_text() == "ready"
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(ws_url, headers={"origin": "https://external.example"}),
        ):
            pass


def test_stop_has_no_model_or_child_startup(script, monkeypatch):
    stop = Mock()
    monkeypatch.setattr(script, "_stop_running", stop)
    monkeypatch.setattr(script, "_commands", Mock(side_effect=AssertionError))
    monkeypatch.setattr(script, "_provider", Mock(side_effect=AssertionError))
    assert script.main(["--stop"]) == 0
    stop.assert_called_once_with()
    with pytest.raises(SystemExit):
        script.main(["--stop", "--demo"])


def test_listener_is_scoped_by_checkout(script, monkeypatch, tmp_path):
    name = script._stop_name()
    monkeypatch.setattr(script, "ROOT", tmp_path / "another checkout")
    assert script._stop_name() != name
    assert "source tree" not in name


@pytest.mark.skipif(sys.platform != "win32", reason="uses a per-checkout Windows event")
def test_stop_listener_only_signals_own_event(script, tmp_path, monkeypatch, capsys):
    from threading import Event, Thread

    original = script.ROOT
    stopped = Event()
    with script._stop_listener(stopped):
        monkeypatch.setattr(script, "ROOT", tmp_path / "unrelated")
        assert script.main(["--stop"]) == 0
        assert not stopped.is_set()
        monkeypatch.setattr(script, "ROOT", original)
        with (
            pytest.raises(script.LaunchError, match="已在运行"),
            script._stop_listener(Event()),
        ):
            pass
        sender = Thread(target=script._stop_running)
        sender.start()
        assert stopped.wait(4)
    sender.join(5)
    assert not sender.is_alive()
    assert "数学家教已停止。" in capsys.readouterr().out
    assert script.main(["--stop"]) == 0
