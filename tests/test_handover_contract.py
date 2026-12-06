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


# ── compatibility with the installed Nexus Screen (partial updates must never freeze the screen) ──────────
import importlib.util
import os
import subprocess
import sys

import pytest

_spec = importlib.util.spec_from_file_location("nv_player", ROOT / "player.py")
player = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(player)

OLD_SPLASH = '''def splash_pid(run_dir=RUN_DIR):
    return pid if b"splash/player.py" in cmd else None
'''


def _ns(tmp_path, src):
    (tmp_path / "nexus").mkdir(parents=True)
    (tmp_path / "nexus" / "splash.py").write_text(src)
    return tmp_path


@pytest.mark.parametrize("src, expected", [
    ("HANDOVER_PROTOCOL = 2\n", "ok"),
    ("HANDOVER_PROTOCOL = 3  # later\n", "ok"),
    ("HANDOVER_PROTOCOL = 1\n", "old"),
    ('PLAYER_MARKERS = (b"splash/player.py", b"nexus-video/player.py")\n', "ok"),  # pre-release beta.7
    (OLD_SPLASH, "old"),                                                          # beta.6 and earlier
])
def test_handover_support_detection(tmp_path, src, expected):
    assert player.nexus_screen_handover(_ns(tmp_path, src)) == expected


def test_missing_nexus_screen(tmp_path):
    assert player.nexus_screen_handover(tmp_path / "nope") == "missing"


def _run(*args):
    return subprocess.run([sys.executable, str(ROOT / "player.py"), *args],
                          capture_output=True, text=True, timeout=30)


def test_check_flag_exit_codes(tmp_path):
    assert _run("--check-nexus-screen", "--nexus-screen", str(_ns(tmp_path / "a", "HANDOVER_PROTOCOL = 2\n"))).returncode == 0
    r = _run("--check-nexus-screen", "--nexus-screen", str(_ns(tmp_path / "b", OLD_SPLASH)))
    assert (r.returncode, r.stdout.strip()) == (3, "old")
    assert _run("--check-nexus-screen", "--nexus-screen", str(tmp_path / "c")).returncode == 4


def test_old_nexus_screen_means_no_drawing(tmp_path):
    """Nexus Video updated before Nexus Screen: the player exits at once, before it waits for or opens the
    framebuffer and before it writes player.pid, so the old Nexus Screen boots on a clean screen."""
    run = tmp_path / "run"
    r = _run("--nexus-screen", str(_ns(tmp_path / "ns", OLD_SPLASH)), "--fb", str(tmp_path / "fb0"),
             "--run-dir", str(run), "--wait-fb", "5", "--disable-file", str(tmp_path / "DISABLED"))
    assert r.returncode == 0
    assert "too old for the hand-over" in r.stdout + r.stderr
    assert not run.exists()


def test_current_nexus_screen_checkout_is_compatible():
    """The Nexus Screen this release is validated with (dev checkout or NEXUS_SCREEN_DIR) passes the check."""
    for cand in (os.environ.get("NEXUS_SCREEN_DIR"), ROOT / "nexus-screen-dev", ROOT.parent / "Nexus-Screen"):
        if cand and (Path(cand) / "nexus" / "splash.py").exists():
            assert player.nexus_screen_handover(cand) == "ok", cand
            return
    pytest.skip("no Nexus Screen checkout next to this repo")


@pytest.mark.parametrize("script", ["public-install.sh", "migrate.sh", "install.sh"])
def test_installers_check_the_handover_not_a_patch(script):
    """The old check reverse-applied nexus-screen-startup-video.patch, which fails on every Nexus Screen release
    since beta.6 (migrate.sh then aborted the public install). Installers use the player's own check and never
    patch the Nexus Screen tree (a modified git checkout blocks Moonraker updates)."""
    src = (ROOT / "deploy" / script).read_text()
    assert "--check-nexus-screen" in src
    assert not re.search(r"^\s*(if !? *)?patch\b", src, re.M), f"{script} still runs patch"
