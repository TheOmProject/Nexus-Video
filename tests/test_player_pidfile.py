"""player.pid must appear atomically.

Nexus Screen polls /run/nexus-splash/player.pid to decide whether a splash is on screen. The player used to
create it with open('w') and then write the PID, so for a moment the file existed but was empty; read then,
it meant "no splash" and the UI could be shown on top of a splash that was still drawing. Seen under
emulation (slower process start), possible on a busy boot.
"""
from pathlib import Path

PLAYER = Path(__file__).resolve().parent.parent / "player.py"


def test_pidfile_written_via_temp_and_rename():
    src = PLAYER.read_text()
    assert 'open(os.path.join(self.run, "player.pid"), "w")' not in src, "player.pid written in place"
    assert 'os.replace(tmp, os.path.join(self.run, "player.pid"))' in src
