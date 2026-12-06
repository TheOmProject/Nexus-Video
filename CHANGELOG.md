# Changelog

All notable changes to Nexus Video are documented here.
Dates are in YYYY-MM-DD format.

---

## [0.1.2] — 2026-12-05

### Fixed
- **Boot splash never started on system installs.** `nexus-video.service` used `%h` for its paths.
  In a system unit `%h` is the home of the service manager (`/root`), not of `User=`, so
  `ConditionPathExists` checked `/root/nexus-video/build/nexus_signature/still.rgb565` and systemd
  skipped the unit on every boot ("start condition failed"). The template now uses `@@HOME@@`,
  rendered with the target user's home at install time.
- **`migrate.sh` installed the raw template.** It copied `nexus-video.service` without substituting
  `@@USER@@`, which would install `User=@@USER@@`. It now renders the template like `install.sh` and
  `public-install.sh`.

- **`migrate.sh` (and so `public-install.sh` on printers with `nexus-splash`) aborted on current Nexus
  Screen releases.** It verified an old integration patch by reverse-applying it; that fails on every Nexus
  Screen release since beta.6 ("integration patch has NOT been applied"). The installers now use the
  hand-over check below and never patch the Nexus Screen tree (a modified checkout also blocks Moonraker
  updates). The dev `install.sh` no longer applies the patch either; the obsolete
  `deploy/nexus-screen-startup-video.patch` is removed.
- **Moonraker warned "not permitted to restart service 'nexus-video'".** The recommended
  `[update_manager nexus-video]` block set `managed_services: nexus-video`, which needs an entry in
  `moonraker.asvc` and is not useful (the player runs only at boot). Removed from the snippet and README;
  existing installs can delete that line from `moonraker.conf`.
- **`install.sh` wrote the unit through a fixed `/tmp` file as root**; it now uses `mktemp`.

- **`player.pid` was written in place.** Nexus Screen could read it empty ("no splash") and show its
  UI over the running splash. Now written to a temp file and renamed (found under ARM emulation).

### Added
- **Automatic compatibility check with Nexus Screen.** The player reads `HANDOVER_PROTOCOL` from
  `~/nexus-screen/nexus/splash.py` (pre-release beta.7 builds: the `nexus-video/player.py` marker). With an
  older Nexus Screen it does not draw at all, so updating Nexus Video before Nexus Screen gives a boot without
  animation instead of a frozen frame. `public-install.sh`, `migrate.sh` and `install.sh` refuse an older
  Nexus Screen with a clear message; `player.py --check-nexus-screen` prints `ok`, `old` or `missing`.

### Requires Nexus Screen v0.2.0-beta.7 or later
Older Nexus Screen versions do not recognise `nexus-video/player.py` as a splash: they would show the UI
without handing over and the video's last frame could stay on screen — which the check above now prevents.
Update Nexus Screen first. `tests/test_handover_contract.py` keeps this side of the hand-over contract.

### Upgrading an existing install
Re-run `sudo deploy/install.sh --confirm` (or `public-install.sh`) so the unit in
`/etc/systemd/system/` is regenerated, then reboot. Note: with the unit fixed, the splash really runs
at boot and Nexus Screen waits for its hand-over before showing the UI.

### Tests
- `tests/test_unit_template.py`: no `%h` in unit directives, every path under `@@HOME@@`, all three
  installers render `@@USER@@` and `@@HOME@@`, `migrate.sh` never copies the raw template.

---

## [0.1.1] — 2026-11-15

### Added
- **Raw video auto-discovery**: drop any `.mp4`, `.mkv`, `.mov`, `.avi` or
  `.webm` file into `~/nexus-video/packs/custom/` and it appears in
  **Settings → Startup Video** without a `pack.json` manifest, without
  restarting any service, and without editing any configuration file.
- **`scan_raw_videos(custom_dir)`** in `nexus_video/packs.py`: scans the root
  of `packs/custom/` for bare video files; returns a list with `filename`,
  `path`, `pack_id` and `name` for each file found.
- **`list_raw_videos(build_dir, custom_dir)`** in `nexus_video/settings_bridge.py`:
  wraps `scan_raw_videos` and adds a `built` bool for each entry.
- **`build_raw_video_pack(video_path, build_dir)`** in `nexus_video/settings_bridge.py`:
  copies the video as `intro.mp4` and `loop.mp4` (the boot player handles
  scaling via ffmpeg at play time — no slow re-encode at import), then
  extracts a `still.rgb565` thumbnail in one ffmpeg frame-extraction call
  (~1 second). Falls back to a black frame if ffmpeg fails.
- **Nexus Screen integration** (`startup_video.py`): raw video packs appear in
  the pack grid with a "Custom video file" description; Preview plays the raw
  file immediately (no build step); Apply copies the file and extracts the
  thumbnail in a background QThread while showing a "Preparing Video…" popup,
  then saves the selection. The pack grid refreshes after a successful build
  to show the new thumbnail.

### Tests
- 20 new tests in `tests/test_raw_video_discovery.py`; all 357 tests pass.

---

## [Unreleased] — Public Beta

Initial public beta of Nexus Video as a standalone add-on for Nexus Screen.

### Added

**Core player (`player.py`)**
- Framebuffer auto-detection: reads resolution and pixel format from sysfs at startup
- Supported pixel formats: RGB565 (16bpp), BGRA8888, RGBA8888, ARGB8888, ABGR8888 (32bpp)
- Minimum display resolution enforced: 480×320 (player exits cleanly below this)
- Fit / Fill / Stretch scale modes via FFmpeg `vf` filter — applied per pack from `config.json`
- Resolution-aware still.rgb565 fallback: if the still size does not match the display, a companion `still.png` is used and converted at runtime with FFmpeg
- Capability drop (`PR_CAP_AMBIENT_CLEAR_ALL`) before each FFmpeg subprocess
- Handover protocol: writes `/run/nexus-splash/player.pid` and `/run/nexus-splash/released` — compatible with Nexus Sounds

**Pack system (`nexus_video/`)**
- Pack discovery: scans `packs/builtin/` and `packs/custom/` for valid `pack.json` manifests
- Pack validation: required fields, video stream check, duration, file existence
- Pack conversion: FFmpeg re-encode to display resolution with Fit / Fill / Stretch
- Custom pack support: `packs/custom/` is never modified by updates

**Built-in packs (`packs/builtin/`)**
- `nexus_signature` — official Nexus Video theme: white-on-black grid reveal with the Nexus wordmark
- `mechanical_core` — cinematic macro shots of CoreXY motion components
- `system_init` — green-on-black terminal boot sequence aesthetic

**Installer (`deploy/install.sh`)**
- Hardware preflight check runs before any file writes — failed checks block installation with no system changes
- Update detection: config.json and packs/custom/ are preserved on update
- Service parameterization via `@@USER@@` substitution; `%h` systemd specifier for home directory paths

**Preflight check (`deploy/preflight.sh`)**
- 14 checks: OS, architecture, RAM, disk, framebuffer presence, display resolution (≥480×320), pixel format, Python, PyQt6, FFmpeg, Klipper, Moonraker, Nexus Screen, video/tty group membership
- Hard FAILs block installation; optional items are warnings
- `--json` flag for machine-readable output

**Nexus Screen integration**
- `deploy/nexus-screen-startup-video.patch` — applies startup video screen and video preview to Nexus Screen
- `nexus/screens/startup_video.py` — adaptive Phase C layout (sx/sy/smin/cx helpers)
- `nexus/screens/video_preview.py` — inline video preview using FFmpeg
- Graceful degradation: when Nexus Video is not installed, the Settings screen shows a notice rather than crashing

**Moonraker integration**
- `deploy/moonraker-update-manager.conf` — ready-to-paste Moonraker `update_manager` block

**Documentation**
- `README.md` — installation, requirements, update, troubleshooting
- `CUSTOM_VIDEOS.md` — full guide to creating and importing custom packs
- `deploy/nexus-video.service` — documented parameterized systemd unit
- Minimum supported display resolution stated as 480×320 throughout

---

*Previous development history is tracked in the private development repository.*
