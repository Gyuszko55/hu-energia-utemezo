"""1.17.0: a Ház és rezsi kártya tervezőjében az ütemezett eszköz törölhető (megerősítés után a HA alfiók-törlése).

A kártya JS-ét Node futtatja (tests/js/torles_170.mjs); Node nélkül a teszt kimarad."""

import shutil
import subprocess
from pathlib import Path

import pytest

SZKRIPT = Path(__file__).parent / "js" / "torles_170.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="nincs Node.js")
def test_kartya_eszkoz_torles():
    ki = subprocess.run(["node", str(SZKRIPT)], capture_output=True, text=True, timeout=60)
    assert ki.returncode == 0, ki.stderr[-2000:]
    assert ki.stdout.strip().endswith("OK")
