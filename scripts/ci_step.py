"""Run one CI stage, retain its output, and preserve its failure status."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from halt.triage import diagnose, render  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+", args.name):
        parser.error("name must contain only lowercase letters, digits, and hyphens")
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("a command is required after --")
    folder = ROOT / "reports" / "ci"
    folder.mkdir(parents=True, exist_ok=True)
    log_path = folder / f"{args.name}.log"
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log:
        try:
            with subprocess.Popen(
                command,
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            ) as process:
                for line in process.stdout:
                    print(line, end="", flush=True)
                    log.write(line)
                    log.flush()
                code = process.wait()
        except OSError as error:
            log.write(f"Could not start stage: {error}\n")
            code = 127
    report = diagnose(log_path.read_text(encoding="utf-8"), code)
    report.update(stage=args.name, duration_seconds=round(time.monotonic() - started, 3))
    (folder / f"{args.name}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = render(report)
    (folder / f"{args.name}.md").write_text(markdown, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
            summary.write(f"## {args.name}\n\n" + markdown)
    return code if code >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
