"""1.21.0: a Költségek oldal hónaplapozása (Rezsikövető 2.15.0 osszesites honap).

A kártya JS-ét Node futtatja (tests/js/honap_lapozas_1210.mjs); Node nélkül a teszt kimarad."""

import shutil
import subprocess
from pathlib import Path

import pytest

SZKRIPT = Path(__file__).parent / "js" / "honap_lapozas_1210.mjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="nincs Node.js")
def test_kartya_honap_lapozas():
    ki = subprocess.run(["node", str(SZKRIPT)], capture_output=True, text=True, timeout=60)
    assert ki.returncode == 0, ki.stderr[-2000:]
    assert ki.stdout.strip().endswith("OK")
