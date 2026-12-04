"""Offline log diagnosis. Findings are suggestions, never commands to execute."""

import argparse
import json
import re
from pathlib import Path

RULES = (
    (
        "sanitizer",
        r"AddressSanitizer:|runtime error:|LeakSanitizer:",
        "Inspect the first sanitizer stack trace and reproduce with HALT_SANITIZERS=ON.",
    ),
    (
        "dependency",
        r"Could NOT find |Could not find a package configuration file|"
        r"No module named |fatal error: .*: No such file",
        "Check the missing dependency, active interpreter, toolchain, and dependency versions.",
    ),
    (
        "linker",
        r"undefined reference to|unresolved external symbol|LNK2019|LNK2001",
        "Check linked targets, exported symbols, library architecture, and build configuration.",
    ),
    (
        "compiler",
        r"(?:fatal )?error C\d+:|\berror: (?!.*(?:AddressSanitizer|LeakSanitizer))",
        "Start with the first compiler diagnostic and its source location.",
    ),
    (
        "test",
        r"FAILED .*::|AssertionError|\b[1-9]\d* failed\b|\*\*\*Failed",
        "Reproduce the named test with the same commit, environment, and simulator settings.",
    ),
    (
        "infrastructure",
        r"Temporary failure resolving|Could not resolve host|"
        r"Connection timed out|No space left on device",
        "Check DNS, network access, disk space, and runner health before a bounded retry.",
    ),
    (
        "cancelled",
        r"operation was cancel(?:ed|led)|exceeded.*(?:time|limit)|job.*timed out",
        "Check job timing and cancellation history. A cancellation is not proof of a code defect.",
    ),
)


def redact(text):
    text = re.sub(r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+|basic\s+)?\S+", r"\1[REDACTED]", text)
    text = re.sub(
        r"(?i)((?:api[_-]?key|password|token|secret)\s*[:=]\s*)\S+", r"\1[REDACTED]", text
    )
    return re.sub(r"\b(?:ghp_|github_pat_|sk-)[A-Za-z0-9_-]+", "[REDACTED]", text)


def diagnose(text, exit_code):
    findings = []
    if exit_code != 0:
        for category, pattern, suggestion in RULES:
            matches = [
                {"line": number, "text": redact(line)[:500]}
                for number, line in enumerate(text.splitlines(), 1)
                if re.search(pattern, line, re.IGNORECASE)
            ]
            if matches:
                findings.append(
                    {"category": category, "evidence": matches[:3], "suggestion": suggestion}
                )
    return {
        "exit_code": exit_code,
        "status": "passed" if exit_code == 0 else "failed",
        "category": (
            findings[0]["category"] if findings else ("success" if exit_code == 0 else "unknown")
        ),
        "method": "ordered regex rules; not an AI model or a verified root cause",
        "findings": findings,
        "automatic_retry": False,
    }


def render(report):
    lines = [
        "# Pipeline diagnosis",
        "",
        f"Result: {report['status']} (exit {report['exit_code']}).",
        f"Category: {report['category']}.",
        "",
        report["method"],
        "",
    ]
    for finding in report["findings"]:
        lines.extend([f"## {finding['category']}", "", finding["suggestion"], ""])
        for evidence in finding["evidence"]:
            # Indent log text so embedded Markdown cannot create links or instructions.
            lines.extend([f"    line {evidence['line']}: {evidence['text']}", ""])
    if report["category"] == "unknown":
        lines.append("No known signature matched. Inspect the raw log; do not guess a fix.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--output", type=Path, default=Path("reports/triage.json"))
    args = parser.parse_args()
    report = diagnose(args.log.read_text(encoding="utf-8", errors="replace"), args.exit_code)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    args.output.with_suffix(".md").write_text(render(report), encoding="utf-8")
    print(render(report))


if __name__ == "__main__":
    main()
