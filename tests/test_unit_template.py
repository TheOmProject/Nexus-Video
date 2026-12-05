"""nexus-video.service template: user-dependent paths must be rendered at install time.

Regression: the unit used %h. In a *system* unit %h is the service manager's home (/root), not the home of
User=, so ConditionPathExists looked for /root/nexus-video/build/... and the splash was skipped on every
boot ("start condition failed ... /root/nexus-video/build/nexus_signature/still.rgb565 was not met").
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "deploy" / "nexus-video.service"
INSTALLERS = ["install.sh", "public-install.sh", "migrate.sh"]


def _directives(text):
    return [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def render(user="voron", home="/home/voron"):
    text = TEMPLATE.read_text()
    return text.replace("@@USER@@", user).replace("@@HOME@@", home)


def test_no_percent_h_in_directives():
    bad = [l for l in _directives(TEMPLATE.read_text()) if "%h" in l]
    assert not bad, f"%h resolves to /root in a system unit: {bad}"


def test_paths_use_home_placeholder():
    text = TEMPLATE.read_text()
    for key in ("ConditionPathExists=!", "ConditionPathExists=", "WorkingDirectory=", "ExecStart="):
        line = next(l for l in _directives(text) if l.startswith(key))
        assert "@@HOME@@/nexus-video" in line, line


def test_rendered_unit_has_no_placeholders_and_absolute_paths():
    unit = render()
    assert "@@" not in unit
    assert "User=voron" in unit and "Group=voron" in unit
    assert "ConditionPathExists=/home/voron/nexus-video/build/nexus_signature/still.rgb565" in unit
    assert "ConditionPathExists=!/home/voron/nexus-video/DISABLED" in unit
    assert "WorkingDirectory=/home/voron/nexus-video" in unit
    assert "/root/" not in unit


def test_rendered_unit_for_non_default_home():
    unit = render("printer", "/srv/printer-home")
    assert "WorkingDirectory=/srv/printer-home/nexus-video" in unit


def test_every_installer_substitutes_user_and_home():
    for name in INSTALLERS:
        script = (ROOT / "deploy" / name).read_text()
        assert re.search(r'sed[^\n]*@@USER@@[^\n]*@@HOME@@', script), f"{name} must render @@USER@@ and @@HOME@@"


def test_migrate_never_copies_the_raw_template():
    script = (ROOT / "deploy" / "migrate.sh").read_text()
    assert not re.search(r'\bcp\s+"\$\{DEPLOY_DIR\}/nexus-video\.service"', script), \
        "migrate.sh must render the template, a raw copy installs User=@@USER@@"


def test_installers_parse():
    for name in INSTALLERS:
        r = subprocess.run(["bash", "-n", str(ROOT / "deploy" / name)], capture_output=True, text=True)
        assert r.returncode == 0, f"{name}: {r.stderr}"
