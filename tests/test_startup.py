import os
import subprocess
import sys
from pathlib import Path


def test_module_starts_without_configuration(tmp_path: Path) -> None:
    environment = {key: os.environ[key] for key in ("SYSTEMROOT",) if key in os.environ}
    result = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-m", "family_culture_bot"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip()
