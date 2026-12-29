import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(not shutil.which("node"), reason="hace falta Node para probar la web")
def test_direcciones():
    s = subprocess.run(["node", str(Path(__file__).parent / "direcciones.mjs")], capture_output=True, text=True, encoding="utf-8")
    assert s.returncode == 0, s.stderr
