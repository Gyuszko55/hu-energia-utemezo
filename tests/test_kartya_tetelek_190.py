"""1.19.0: az előfizetéses (tételes) fiók tételei a Számla és a Szerződés felugróban (Rezsikövető 2.11.1+ tetelek).

A kártya JS-ét Node futtatja (tests/js/tetelek_190.mjs); Node nélkül a teszt kimarad."""

import shutil
import subprocess
from pathlib import Path

import pytest

SZKRIPT = Path(__file__).parent / "js" / "tetelek_190.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="nincs Node.js")
def test_kartya_tetelek():
    ki = subprocess.run(["node", str(SZKRIPT)], capture_output=True, text=True, timeout=60)
    assert ki.returncode == 0, ki.stderr[-2000:]
    assert ki.stdout.strip().endswith("OK")
