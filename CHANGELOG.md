# Changelog

All notable changes to **NidoOS** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.1] - 2026-12-17

### Added
- **Official NidoOS Website & RSS Release Feeds (`stevedat/nidoos-website`):** Bilingual English/Vietnamese project portal for `https://nidoos.nido-holdings.com` with live `latest.json` ISO hydration, SHA-256 verification snippets, VM/USB installation guide, and RSS 2.0 release feeds (`/en/rss.xml`, `/vi/rss.xml`).
- **Bilingual GRUB Boot Menu (`iso-builder/scripts/boot_config.sh`):** Boots into English (`en_US.UTF-8`) by default for international testers and VMs, with a dedicated one-keystroke `Start NidoOS <version> (Vietnamese)` (`vi_VN.UTF-8`) entry directly beneath it and full language selection on screen 1 of the installer.
- **Debian Package Manifest Export (`.manifest`):** `repack.sh`, `iso_release_manifest.py`, `build-iso.yml`, and `promote-iso.yml` now generate, archive, publish, and verify sorted `Package<TAB>Version` manifests (`NidoOS-desktop-{amd64,arm64}.manifest`) alongside ISO releases.
- **Dual-Layer Distribution License (`LICENSE` + `iso-builder/LICENSE`):** Explicit free end-user desktop EULA to download, install, boot, use, and update NidoOS ISOs; Apache License 2.0 for OS build recipes under `iso-builder/`; clear boundary for proprietary first-party applications and upstream copyleft provenance.
- **APT Repository Landing Page (`scripts/build_apt_repo.py`):** Emits a human-readable `index.html` at the root of `https://apt.nido-holdings.com/` with GPG key fingerprint and APT source instructions.

### Changed
- **OS Release Identity:** Updated `HOME_URL`, `SUPPORT_URL`, and Debian package `Homepage:` metadata from the corporate site to `https://nidoos.nido-holdings.com`.
- **SenBoard Global Input & Nido Suite Upgrades:** Updated SenBoard input engine (`vielotus` `2.1.3` with US/EU/JIS keyboard parity & `nido-ime-bridge` `0.2.18`), `nidobox` to `1.5.19`, `nidooffice-desktop` to `0.13.4-2`, and `nido-desktop` to `0.2.90`.
- **AI Gateway & Agent Hardening:** Added automatic multi-CLI MCP/OS-skills sync, 30-minute warm gateway lifecycle, Free 0 ms fast-fail guard, Wayland headless X11 guard, and `EPIPE` process handling.
- **Atomic Release Promotion:** Verified `latest.json` pointers via `verify_pointer` in `promote-iso.yml` and retired redundant mirror jobs.

## [0.2.0] - 2026-12-01

### Added
- **Ubuntu 26.04 LTS (`resolute`) Base:** Rebuilt dual-arch (`amd64` and `arm64`) desktop ISOs on Ubuntu 26.04 LTS with layered Casper SquashFS support and QEMU live boot verification in CI.
- **Nido Calm Shell (GNOME Wayland):** Floating Nido Stage Capsule bottom bar, 1-page organized App Grid, multi-accent Teal/Amber/Slate palettes, static `Be Vietnam Pro` typography, and curated original QHD Vietnamese nature wallpapers.
- **Local-First AI Stack (`nidoai-gateway`, `nidoagent-cli`, `nido-hub`):** Loopback-only `127.0.0.1:18090` gateway with AppArmor confinement, systemd socket activation, and explicit post-install AI ON/OFF onboarding (suppressed during Live ISO sessions).
- **Lightweight AI-Ready Email (`Geary` + `Himalaya CLI`):** Replaced Thunderbird Snap with native GTK Geary, Himalaya CLI `v2.2.1`, and `ubuntu-nido-email` OS skill.
- **GPG-Signed APT Repository:** Published `https://apt.nido-holdings.com` (`resolute` and `noble`, `amd64` and `arm64`) with automated key/signature expiry monitoring and Btrfs pre-upgrade snapshot hooks.
