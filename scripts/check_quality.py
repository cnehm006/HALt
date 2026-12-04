"""Run formatting, Python lint, shell syntax and workflow structure checks."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def run(*command):
    subprocess.run(command, cwd=ROOT, check=True)


run(sys.executable, "-m", "ruff", "check", "python", "scripts", "tests/web", "tests/tooling")
run(sys.executable, "-m", "black", "--check", "python", "scripts", "tests/web", "tests/tooling")
sources = sorted((ROOT / "cpp").rglob("*.cpp")) + sorted((ROOT / "cpp").rglob("*.hpp"))
sources += sorted((ROOT / "tests" / "cpp").glob("*.cpp"))
run("clang-format", "--dry-run", "--Werror", *(str(path) for path in sources))
for script in sorted((ROOT / "scripts").glob("*.sh")):
    run("bash", "-n", str(script))
# BaseLoader avoids YAML 1.1 interpreting the Actions 'on' key as a boolean.
for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
    data = yaml.load(workflow.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert set(data["on"]) & {
        "push",
        "pull_request",
        "workflow_dispatch",
        "workflow_call",
    }, workflow
    assert data["jobs"], workflow
    for job in data["jobs"].values():
        assert "uses" in job or ("runs-on" in job and job["steps"]), workflow
print("Quality checks passed (workflow parsing is not a hosted Actions run).")
