import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from validate_designer import _load_json  # noqa: E402


@pytest.fixture(scope="session")
def sample_dir() -> Path:
    return ROOT / "samples" / "sample-a"


@pytest.fixture(scope="session")
def input_data(sample_dir):
    return _load_json(str(sample_dir / "input.json"))


@pytest.fixture(scope="session")
def skeleton_data(sample_dir):
    return _load_json(str(sample_dir / "skeleton.json"))


@pytest.fixture(scope="session")
def detail_data(sample_dir):
    return _load_json(str(sample_dir / "detail.coursespec.json"))
