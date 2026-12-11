from pathlib import Path
import shutil
import subprocess

import pytest


def test_headword_search():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the headword search suite")
    result = subprocess.run([node, "--test", str(Path(__file__).with_name("headwords.cjs"))],
                            text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
