"""1.20.0: a klíma állapota a mért teljesítményből.

A kártya JS-ét Node futtatja (tests/js/klima_200.mjs); Node nélkül a teszt kimarad."""

import shutil
import subprocess
from pathlib import Path

import pytest

SZKRIPT = Path(__file__).parent / "js" / "klima_200.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="nincs Node.js")
def test_kartya_klima():
    ki = subprocess.run(["node", str(SZKRIPT)], capture_output=True, text=True, timeout=60)
    assert ki.returncode == 0, ki.stderr[-2000:]
    assert ki.stdout.strip().endswith("OK")
