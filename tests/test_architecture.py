import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_import_linter_rejects_forbidden_dependency(tmp_path: Path) -> None:
    project = Path(__file__).resolve().parents[1]
    temp_source = tmp_path / "src"
    shutil.copyfile(project / "pyproject.toml", tmp_path / "pyproject.toml")
    shutil.copytree(
        project / "src" / "family_culture_bot", temp_source / "family_culture_bot"
    )

    domain = temp_source / "family_culture_bot" / "domain" / "__init__.py"
    with domain.open("a", encoding="utf-8") as source:
        source.write("\nimport family_culture_bot.infrastructure\n")

    executable = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert executable is not None, "Install the dev extra in this Python environment."

    result = subprocess.run(
        [executable, "--no-cache"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(temp_source), "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=30,
    )

    report = result.stdout + result.stderr
    assert result.returncode == 1, report
    assert "Frontera de dominio BROKEN" in report, report
    forbidden_import = "family_culture_bot.domain -> family_culture_bot.infrastructure"
    assert forbidden_import in report, report
