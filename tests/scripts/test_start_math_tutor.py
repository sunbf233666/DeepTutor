"""Exercise the launcher without network, real subprocesses or user files."""

from contextlib import ExitStack, nullcontext
import importlib.util
from pathlib import Path
import signal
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
    with pytest.raises(script.LaunchError, match="environment variable"):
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
        "-m",
        "uvicorn",
        "deeptutor.api.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8137",
    ]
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
        launcher._open_frontend_in_browser.assert_called_once_with(script.START_URL)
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
