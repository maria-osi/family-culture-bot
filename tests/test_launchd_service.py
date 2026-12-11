import json
import os
import plistlib
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[1]
LAUNCHD_DIR = REPO_DIR / "deploy" / "launchd"
TEMPLATE = LAUNCHD_DIR / "local.family-culture-bot.plist.template"
RUN_BOT = LAUNCHD_DIR / "run-bot.sh"
SCRIPT_NAMES = ("run-bot.sh", "install.sh", "uninstall.sh", "check-secrets.sh")

FAKE_TOKEN = "123456:FAKE-token-for-tests-only"
FAKE_CHAT_ID = "987654321"
FAKE_SEND_TIME = "07:45"
FAKE_GROQ_KEY = "gsk_FAKE-key-for-tests-only"

FAKE_PYTHON = """#!/bin/bash
python3 - "$@" <<'PY'
import json, os, sys
with open(os.environ["FCB_TEST_CAPTURE"], "w", encoding="utf-8") as handle:
    json.dump({"argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ)}, handle)
PY
"""


def _write_env_file(path: Path, mode: int = 0o600) -> Path:
    path.write_text(
        f"TELEGRAM_BOT_TOKEN={FAKE_TOKEN}\n"
        f"TELEGRAM_CHAT_ID={FAKE_CHAT_ID}\n"
        f"WEEKLY_SEND_TIME={FAKE_SEND_TIME}\n",
        encoding="utf-8",
    )
    path.chmod(mode)
    return path


def _fake_python(tmp_path: Path) -> Path:
    path = tmp_path / "fake-python"
    path.write_text(FAKE_PYTHON, encoding="utf-8")
    path.chmod(0o755)
    return path


def _run_bot(
    env_file: Path, python_bin: Path, capture: Path
) -> subprocess.CompletedProcess[str]:
    environment = {
        "PATH": os.environ["PATH"],
        "HOME": str(capture.parent),
        "FCB_ENV_FILE": str(env_file),
        "FCB_PYTHON": str(python_bin),
        "FCB_TEST_CAPTURE": str(capture),
    }
    return subprocess.run(
        ["bash", str(RUN_BOT)],
        env=environment,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=30,
    )


def _assert_no_secrets(*texts: str) -> None:
    for text in texts:
        for secret in (FAKE_TOKEN, FAKE_CHAT_ID, FAKE_GROQ_KEY):
            assert secret not in text


def test_plist_template_is_valid_and_has_no_secrets(tmp_path: Path) -> None:
    raw = TEMPLATE.read_text(encoding="utf-8")
    rendered = raw.replace("__REPO_DIR__", str(tmp_path / "repo")).replace(
        "__LOG_DIR__", str(tmp_path / "logs")
    )
    data = plistlib.loads(rendered.encode("utf-8"))

    assert data["Label"]
    assert data["RunAtLoad"] is True
    assert data["KeepAlive"] == {"SuccessfulExit": False}
    assert data["WorkingDirectory"] == str(tmp_path / "repo")
    assert data["StandardOutPath"].startswith(str(tmp_path / "logs"))
    assert data["StandardErrorPath"].startswith(str(tmp_path / "logs"))
    assert data["ProgramArguments"] == [
        str(tmp_path / "repo" / "deploy/launchd/run-bot.sh")
    ]
    assert "EnvironmentVariables" not in data
    assert "TELEGRAM_BOT_TOKEN" not in raw
    assert "TELEGRAM_CHAT_ID" not in raw


@pytest.mark.skipif(
    shutil.which("plutil") is None, reason="plutil solo existe en macOS"
)
def test_plist_template_passes_plutil_lint(tmp_path: Path) -> None:
    rendered = tmp_path / "service.plist"
    rendered.write_text(
        TEMPLATE.read_text(encoding="utf-8")
        .replace("__REPO_DIR__", str(tmp_path / "repo"))
        .replace("__LOG_DIR__", str(tmp_path / "logs")),
        encoding="utf-8",
    )

    result = subprocess.run(
        ["plutil", "-lint", str(rendered)],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("case", ["missing", "group_readable", "world_readable"])
def test_run_bot_refuses_unsafe_or_missing_env_file(tmp_path: Path, case: str) -> None:
    capture = tmp_path / "capture.json"
    env_file = tmp_path / "bot.env"
    if case == "group_readable":
        _write_env_file(env_file, 0o640)
    elif case == "world_readable":
        _write_env_file(env_file, 0o644)

    result = _run_bot(env_file, _fake_python(tmp_path), capture)

    assert result.returncode != 0
    assert not capture.exists()
    _assert_no_secrets(result.stdout, result.stderr)


def test_run_bot_passes_env_without_leaking_values(tmp_path: Path) -> None:
    capture = tmp_path / "capture.json"
    env_file = _write_env_file(tmp_path / "bot.env")

    result = _run_bot(env_file, _fake_python(tmp_path), capture)

    assert result.returncode == 0, result.stderr
    seen = json.loads(capture.read_text(encoding="utf-8"))
    assert seen["env"]["TELEGRAM_BOT_TOKEN"] == FAKE_TOKEN
    assert seen["env"]["TELEGRAM_CHAT_ID"] == FAKE_CHAT_ID
    assert seen["env"]["WEEKLY_SEND_TIME"] == FAKE_SEND_TIME
    assert Path(seen["cwd"]).resolve() == REPO_DIR
    assert "family_culture_bot" in seen["argv"]
    _assert_no_secrets(" ".join(seen["argv"]), result.stdout, result.stderr)


def test_run_bot_fails_without_python(tmp_path: Path) -> None:
    capture = tmp_path / "capture.json"
    env_file = _write_env_file(tmp_path / "bot.env")
    missing = tmp_path / "no-venv" / "python"

    result = _run_bot(env_file, missing, capture)

    assert result.returncode != 0
    assert not capture.exists()
    assert str(missing) in result.stderr
    _assert_no_secrets(result.stdout, result.stderr)


def test_scripts_are_valid_bash_and_executable() -> None:
    existing = [
        LAUNCHD_DIR / name for name in SCRIPT_NAMES if (LAUNCHD_DIR / name).exists()
    ]
    assert RUN_BOT in existing
    for script in existing:
        assert script.stat().st_mode & stat.S_IXUSR, script.name
        result = subprocess.run(
            ["bash", "-n", str(script)],
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        assert result.returncode == 0, f"{script.name}: {result.stderr}"


FAKE_LAUNCHCTL = """#!/bin/bash
echo "$@" >> "$FCB_TEST_LAUNCHCTL_CALLS"
state="$FCB_TEST_LAUNCHCTL_STATE"
cmd="$1"
case ",${FCB_TEST_LAUNCHCTL_FAIL:-}," in
    *",$cmd,"*) echo "Input/output error" >&2; exit 5 ;;
esac
case "$cmd" in
    bootstrap) : > "$state" ;;
    bootout)
        if [ -n "${FCB_TEST_BOOTOUT_RC:-}" ]; then
            echo "${FCB_TEST_BOOTOUT_MSG:-}" >&2
            exit "$FCB_TEST_BOOTOUT_RC"
        fi
        if [ ! -e "$state" ]; then
            echo "Could not find service" >&2
            exit 113
        fi
        rm -f "$state"
        ;;
esac
exit 0
"""

LABEL = "local.family-culture-bot"


class Sandbox:
    """Directorios temporales y doble de launchctl para los scripts de operación."""

    def __init__(self, tmp_path: Path, scripts_dir: Path = LAUNCHD_DIR) -> None:
        self.root = tmp_path
        self.scripts_dir = scripts_dir
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.agents_dir = tmp_path / "agents"
        self.log_dir = tmp_path / "logs"
        self.env_file = _write_env_file(tmp_path / "bot.env")
        self.calls = tmp_path / "launchctl-calls.txt"
        self.state = tmp_path / "launchctl-loaded"
        self.launchctl = tmp_path / "fake-launchctl"
        self.launchctl.write_text(FAKE_LAUNCHCTL, encoding="utf-8")
        self.launchctl.chmod(0o755)
        self.python = _fake_python(tmp_path)

    @property
    def plist(self) -> Path:
        return self.agents_dir / f"{LABEL}.plist"

    def calls_made(self) -> list[str]:
        if not self.calls.exists():
            return []
        return self.calls.read_text(encoding="utf-8").splitlines()

    def run(
        self, script: str, fail: str = "", **extra: str
    ) -> subprocess.CompletedProcess[str]:
        environment = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.home),
            "FCB_LAUNCHCTL": str(self.launchctl),
            "FCB_AGENTS_DIR": str(self.agents_dir),
            "FCB_LOG_DIR": str(self.log_dir),
            "FCB_ENV_FILE": str(self.env_file),
            "FCB_PYTHON": str(self.python),
            "FCB_TEST_LAUNCHCTL_CALLS": str(self.calls),
            "FCB_TEST_LAUNCHCTL_STATE": str(self.state),
            "FCB_TEST_LAUNCHCTL_FAIL": fail,
            **extra,
        }
        return subprocess.run(
            ["bash", str(self.scripts_dir / script)],
            env=environment,
            capture_output=True,
            encoding="utf-8",
            check=False,
            timeout=30,
        )


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def _copy_scripts(destination: Path) -> Path:
    shutil.copytree(LAUNCHD_DIR, destination)
    return destination


def test_install_renders_valid_plist_and_is_idempotent(sandbox: Sandbox) -> None:
    first = sandbox.run("install.sh")
    assert first.returncode == 0, first.stderr
    second = sandbox.run("install.sh")
    assert second.returncode == 0, second.stderr

    raw = sandbox.plist.read_text(encoding="utf-8")
    data = plistlib.loads(raw.encode("utf-8"))
    assert data["Label"] == LABEL
    assert data["WorkingDirectory"] == str(REPO_DIR)
    assert data["StandardOutPath"].startswith(str(sandbox.log_dir))
    assert "__" not in raw
    _assert_no_secrets(raw, first.stdout, first.stderr, second.stdout, second.stderr)
    assert stat.S_IMODE(sandbox.plist.stat().st_mode) == 0o600
    assert stat.S_IMODE(sandbox.log_dir.stat().st_mode) == 0o700
    assert [path.name for path in sandbox.agents_dir.iterdir()] == [sandbox.plist.name]

    verbs = [line.split()[0] for line in sandbox.calls_made()]
    assert verbs == ["bootout", "bootstrap", "bootout", "bootstrap"]
    assert sandbox.state.exists()


def test_uninstall_unloads_and_keeps_data(sandbox: Sandbox) -> None:
    assert sandbox.run("install.sh").returncode == 0
    (sandbox.log_dir / "bot.log").write_text("linea tecnica\n", encoding="utf-8")
    sandbox.calls.unlink()

    result = sandbox.run("uninstall.sh")

    assert result.returncode == 0, result.stderr
    assert [line.split()[0] for line in sandbox.calls_made()] == ["bootout"]
    assert not sandbox.state.exists()
    assert not sandbox.plist.exists()
    assert sandbox.env_file.exists()
    assert (sandbox.log_dir / "bot.log").exists()


def test_check_secrets_reports_files_without_values(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "notes.txt").write_text("sin nada\n", encoding="utf-8")
    sandbox.log_dir.mkdir()
    (sandbox.log_dir / "service.err").write_text(
        f"traceback token={FAKE_TOKEN}\n", encoding="utf-8"
    )
    (sandbox.log_dir / "chat.err").write_text(
        f"chat {FAKE_CHAT_ID}\n", encoding="utf-8"
    )
    extra = {"FCB_REPO_DIR": str(repo)}

    dirty = sandbox.run("check-secrets.sh", **extra)

    assert dirty.returncode != 0
    assert "service.err" in dirty.stdout + dirty.stderr
    assert "chat.err" in dirty.stdout + dirty.stderr
    assert "notes.txt" not in dirty.stdout + dirty.stderr
    _assert_no_secrets(dirty.stdout, dirty.stderr)

    (sandbox.log_dir / "service.err").write_text("limpio\n", encoding="utf-8")
    (sandbox.log_dir / "chat.err").write_text("limpio\n", encoding="utf-8")

    clean = sandbox.run("check-secrets.sh", **extra)

    assert clean.returncode == 0, clean.stderr
    _assert_no_secrets(clean.stdout, clean.stderr)


def test_check_secrets_finds_secret_in_repository(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "config.txt").write_text(f"{FAKE_TOKEN}\n", encoding="utf-8")

    result = sandbox.run("check-secrets.sh", FCB_REPO_DIR=str(repo))

    assert result.returncode != 0
    assert "config.txt" in result.stdout + result.stderr
    _assert_no_secrets(result.stdout, result.stderr)


def _add_groq_key(env_file: Path) -> None:
    with env_file.open("a", encoding="utf-8") as handle:
        handle.write(f"GROQ_API_KEY={FAKE_GROQ_KEY}\n")


def test_check_secrets_finds_groq_key_in_repository(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    _add_groq_key(sandbox.env_file)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "notes.txt").write_text("sin nada\n", encoding="utf-8")
    (repo / "groq.txt").write_text(f"key={FAKE_GROQ_KEY}\n", encoding="utf-8")

    result = sandbox.run("check-secrets.sh", FCB_REPO_DIR=str(repo))

    assert result.returncode == 1
    output = result.stdout + result.stderr
    assert "groq.txt" in output
    assert "notes.txt" not in output
    _assert_no_secrets(result.stdout, result.stderr)


def test_check_secrets_finds_groq_key_in_logs(sandbox: Sandbox, tmp_path: Path) -> None:
    _add_groq_key(sandbox.env_file)
    repo = tmp_path / "repo"
    repo.mkdir()
    sandbox.log_dir.mkdir()
    (sandbox.log_dir / "service.err").write_text(
        f"traceback {FAKE_GROQ_KEY}\n", encoding="utf-8"
    )

    result = sandbox.run("check-secrets.sh", FCB_REPO_DIR=str(repo))

    assert result.returncode == 1
    assert "service.err" in result.stdout + result.stderr
    _assert_no_secrets(result.stdout, result.stderr)


def test_check_secrets_passes_with_groq_key_absent_from_files(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    _add_groq_key(sandbox.env_file)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "notes.txt").write_text("sin nada\n", encoding="utf-8")

    result = sandbox.run("check-secrets.sh", FCB_REPO_DIR=str(repo))

    assert result.returncode == 0, result.stderr
    _assert_no_secrets(result.stdout, result.stderr)


def test_check_secrets_refuses_unsafe_env_file(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    sandbox.env_file.chmod(0o644)

    result = sandbox.run("check-secrets.sh", FCB_REPO_DIR=str(tmp_path))

    assert result.returncode != 0
    _assert_no_secrets(result.stdout, result.stderr)


def test_install_handles_paths_with_spaces(tmp_path: Path) -> None:
    scripts = _copy_scripts(
        tmp_path / "Application Support" / "my repo" / "deploy" / "launchd"
    )
    sandbox = Sandbox(tmp_path, scripts_dir=scripts)
    repo_copy = tmp_path / "Application Support" / "my repo"

    result = sandbox.run(
        "install.sh", FCB_LOG_DIR=str(tmp_path / "Library Logs" / "bot")
    )

    assert result.returncode == 0, result.stderr
    data = plistlib.loads(sandbox.plist.read_bytes())
    assert data["WorkingDirectory"] == str(repo_copy)
    assert data["ProgramArguments"] == [str(scripts / "run-bot.sh")]
    assert data["StandardOutPath"].startswith(str(tmp_path / "Library Logs" / "bot"))
    assert sandbox.calls_made()[-1].split()[0] == "bootstrap"


def test_install_rejects_ambiguous_path_without_leaving_plist(
    tmp_path: Path,
) -> None:
    scripts = _copy_scripts(tmp_path / "a&b" / "deploy" / "launchd")
    sandbox = Sandbox(tmp_path, scripts_dir=scripts)

    result = sandbox.run("install.sh")

    assert result.returncode != 0
    assert "a&b" in result.stderr
    assert not sandbox.plist.exists()
    assert sandbox.calls_made() == []


@pytest.mark.parametrize("step", ["bootstrap", "bootout"])
def test_install_fails_when_launchctl_fails(sandbox: Sandbox, step: str) -> None:
    result = sandbox.run("install.sh", fail=step)

    assert result.returncode != 0, f"install.sh ignoró el fallo de {step}"
    assert step in result.stderr
    _assert_no_secrets(result.stdout, result.stderr)
    assert [p for p in sandbox.agents_dir.iterdir() if p.suffix == ".tmp"] == []


def test_install_leaves_no_partial_plist_when_bootstrap_fails(
    sandbox: Sandbox,
) -> None:
    result = sandbox.run("install.sh", fail="bootstrap")

    assert result.returncode != 0
    leftovers = [
        p for p in sandbox.agents_dir.iterdir() if p.name != sandbox.plist.name
    ]
    assert leftovers == []
    if sandbox.plist.exists():
        plistlib.loads(sandbox.plist.read_bytes())


def test_uninstall_fails_when_launchctl_fails_to_unload(sandbox: Sandbox) -> None:
    assert sandbox.run("install.sh").returncode == 0

    result = sandbox.run("uninstall.sh", fail="bootout")

    assert result.returncode != 0, "uninstall.sh ignoró un fallo real de bootout"
    assert "bootout" in result.stderr


def test_install_and_uninstall_tolerate_missing_service(sandbox: Sandbox) -> None:
    assert not sandbox.state.exists()
    removed = sandbox.run("uninstall.sh")
    assert removed.returncode == 0, removed.stderr

    first = sandbox.run("install.sh")
    assert first.returncode == 0, first.stderr
    assert sandbox.state.exists()
    again = sandbox.run("install.sh")
    assert again.returncode == 0, again.stderr
    assert sandbox.run("uninstall.sh").returncode == 0
    assert sandbox.run("uninstall.sh").returncode == 0
    assert not sandbox.plist.exists()


BOOTOUT_REAL_FAILURES = [
    ("5", "Input/output error"),
    ("1", "Operation not permitted"),
    ("0x71", "something unrelated"),
]
BOOTOUT_NOT_LOADED = [
    ("113", ""),
    ("113", "Boot-out failed"),
    ("3", "Boot-out failed: Could not find service"),
    ("3", "Boot-out failed: 3: No such process"),
]


@pytest.mark.parametrize(("code", "message"), BOOTOUT_REAL_FAILURES)
def test_install_fails_on_real_bootout_failure(
    sandbox: Sandbox, code: str, message: str
) -> None:
    result = sandbox.run(
        "install.sh", FCB_TEST_BOOTOUT_RC=code, FCB_TEST_BOOTOUT_MSG=message
    )

    assert result.returncode != 0
    assert "bootout" in result.stderr
    assert all(call.split()[0] != "bootstrap" for call in sandbox.calls_made())
    _assert_no_secrets(result.stdout, result.stderr)


@pytest.mark.parametrize(("code", "message"), BOOTOUT_NOT_LOADED)
def test_install_tolerates_not_loaded_bootout(
    sandbox: Sandbox, code: str, message: str
) -> None:
    result = sandbox.run(
        "install.sh", FCB_TEST_BOOTOUT_RC=code, FCB_TEST_BOOTOUT_MSG=message
    )

    assert result.returncode == 0, result.stderr
    assert sandbox.calls_made()[-1].split()[0] == "bootstrap"


@pytest.mark.parametrize(("code", "message"), BOOTOUT_REAL_FAILURES)
def test_uninstall_fails_on_real_bootout_failure_and_keeps_plist(
    sandbox: Sandbox, code: str, message: str
) -> None:
    assert sandbox.run("install.sh").returncode == 0
    before = sandbox.plist.read_bytes()

    result = sandbox.run(
        "uninstall.sh", FCB_TEST_BOOTOUT_RC=code, FCB_TEST_BOOTOUT_MSG=message
    )

    assert result.returncode != 0
    assert "bootout" in result.stderr
    assert sandbox.plist.read_bytes() == before
    assert sandbox.env_file.exists()


@pytest.mark.parametrize(("code", "message"), BOOTOUT_NOT_LOADED)
def test_uninstall_tolerates_not_loaded_bootout_and_removes_plist(
    sandbox: Sandbox, code: str, message: str
) -> None:
    assert sandbox.run("install.sh").returncode == 0

    result = sandbox.run(
        "uninstall.sh", FCB_TEST_BOOTOUT_RC=code, FCB_TEST_BOOTOUT_MSG=message
    )

    assert result.returncode == 0, result.stderr
    assert not sandbox.plist.exists()
    assert sandbox.env_file.exists()
