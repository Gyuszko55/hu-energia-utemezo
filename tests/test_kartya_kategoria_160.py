"""1.16.0: a Ház és rezsi kártya a Rezsikövető 2.9.x és 2.10.0 válaszával is helyes rezsi/egyéb bontást ad.

A kártya JS-ét Node futtatja (tests/js/kategoria_160.mjs); Node nélkül a teszt kimarad."""

import shutil
import subprocess
from pathlib import Path

import pytest

SZKRIPT = Path(__file__).parent / "js" / "kategoria_160.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="nincs Node.js")
def test_kartya_kategoria_regi_es_uj_rezsikovetovel():
    ki = subprocess.run(["node", str(SZKRIPT)], capture_output=True, text=True, timeout=60)
    assert ki.returncode == 0, ki.stderr[-2000:]
    assert ki.stdout.strip().endswith("OK")
