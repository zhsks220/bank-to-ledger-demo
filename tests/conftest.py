import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def samples():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_samples.py")], check=True, capture_output=True)
    return ROOT / "samples"
