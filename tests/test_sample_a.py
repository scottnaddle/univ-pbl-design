"""샘플 A 세 파일이 검사기를 통과하는지 확인한다."""

import json
import subprocess
import sys
from pathlib import Path

import validate_designer as vd

ROOT = Path(__file__).resolve().parent.parent


def test_input_passes(input_data):
    assert vd.validate_input(input_data) == []


def test_skeleton_passes(skeleton_data, input_data):
    assert vd.validate_skeleton(skeleton_data, input_data) == []


def test_detail_passes(detail_data, input_data, skeleton_data):
    assert vd.validate_detail(detail_data, input_data, skeleton_data) == []


def test_source_input_sha256_matches(input_data, detail_data):
    assert detail_data["extensions"]["univ"]["source_input_sha256"] == vd.canonical_sha256(input_data)


def test_cli_all_exit_zero():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "validate_designer.py"), "all", str(ROOT / "samples" / "sample-a")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_cli_all_json_exit_zero():
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "validate_designer.py"),
            "all",
            str(ROOT / "samples" / "sample-a"),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout) == []
