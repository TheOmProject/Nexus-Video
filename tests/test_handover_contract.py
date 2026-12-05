"""Contract with Nexus Screen's hand-over (nexus/splash.py, deploy/precheck.sh in Nexus Screen).

Nexus Screen recognises a splash player by its command line (marker "nexus-video/player.py") plus the
/run/nexus-splash protocol: player.pid when drawing starts, `ready` from Nexus Screen, `released` from the
player. On the reported Voron the marker was missing on the Nexus Screen side: the UI never sent `ready`, the
video drew over it for 90 s and its last frame stayed on screen. These checks keep this side of the contract.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = "nexus-video/player.py"


def test_service_runs_the_player_under_the_recognised_path():
    unit = (ROOT / "deploy" / "nexus-video.service").read_text()
    execs = [l for l in unit.splitlines() if l.startswith("ExecStart=")]
    assert execs and MARKER in execs[0], f"ExecStart must run …/{MARKER} (Nexus Screen matches it): {execs}"


def test_runtime_directory_is_the_handover_directory():
    unit = (ROOT / "deploy" / "nexus-video.service").read_text()
    assert re.search(r"^RuntimeDirectory=nexus-splash$", unit, re.M)


def test_player_implements_the_protocol():
    src = (ROOT / "player.py").read_text()
    assert '"player.pid"' in src and '"ready"' in src and '"released"' in src
    assert "os.replace(tmp, os.path.join(self.run, \"player.pid\"))" in src  # atomic, see test_player_pidfile


def test_player_has_a_time_limit():
    """If Nexus Screen never answers, the player must still end (it releases the screen at its limit)."""
    src = (ROOT / "player.py").read_text()
    assert re.search(r'"--max-seconds",\s*type=float,\s*default=\d+', src)
    unit = (ROOT / "deploy" / "nexus-video.service").read_text()
    assert re.search(r"^RuntimeMaxSec=\d+", unit, re.M)
