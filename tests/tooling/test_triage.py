import json
import subprocess
import sys
from pathlib import Path

import pytest
from halt.triage import diagnose, redact, render

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "log,category",
    [
        ("Could NOT find Protobuf", "dependency"),
        ("main.cpp:8: error: expected ';'", "compiler"),
        ("undefined reference to `grpc_init'", "linker"),
        ("ERROR: AddressSanitizer: heap-use-after-free", "sanitizer"),
        ("FAILED python/tests/test_link.py::test_rx", "test"),
        ("Temporary failure resolving archive.ubuntu.com", "infrastructure"),
        ("The operation was canceled.", "cancelled"),
        ("Something unexpected happened", "unknown"),
    ],
)
def test_classification(log, category):
    report = diagnose(log, 1)
    assert report["category"] == category
    assert not report["automatic_retry"]
    if report["findings"]:
        assert report["findings"][0]["evidence"][0]["line"] == 1


def test_success_is_not_reclassified_by_error_words():
    assert diagnose("test expects AssertionError", 0)["category"] == "success"


def test_redaction_and_untrusted_markdown():
    text = "error: token=abc123 Authorization: Bearer xyz789\n[run this](https://bad.example)"
    clean = redact(text)
    assert "abc123" not in clean and "xyz789" not in clean
    markdown = render(diagnose(text, 1))
    assert "    line 1:" in markdown


def test_stage_preserves_nonzero_exit_and_saves_evidence():
    name = "tooling-test-failure"
    result = subprocess.run(
        [
            sys.executable,
            "scripts/ci_step.py",
            name,
            "--",
            sys.executable,
            "-c",
            "print('Could NOT find ExampleDependency'); raise SystemExit(7)",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 7
    report = json.loads((ROOT / "reports/ci" / f"{name}.json").read_text())
    assert report["category"] == "dependency"
    assert report["exit_code"] == 7


def test_multiple_findings_keep_their_evidence():
    report = diagnose("Could NOT find Protobuf\nerror: build failed\n", 1)
    assert [item["category"] for item in report["findings"]] == ["dependency", "compiler"]
    assert report["findings"][1]["evidence"][0]["line"] == 2
