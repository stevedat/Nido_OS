# Changelog

All notable changes to **NidoOS** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.1] - 2026-12-28 (Official Production LTS)

### Added
- **4-Tier Self-Service Help Center & Offline System KB (`nido-desktop-settings 0.2.107`, `nido-hub 0.3.52`):** Integrated the full NidoOS Help Center guides (USB install, BitLocker-safe dual-boot with `nido-boot-ctl`, Intel MacBook APFS & Broadcom Wi-Fi, NVIDIA Wayland MOK, Btrfs rollback, offline support bundle) directly into `nido-kb` so NidoAI answers accurately offline; added direct Help Center & GitHub Discussions links across all 8 languages in NidoHub (`0.3.52`) and `nido-doctor`; launched the 8-language Help Center at `https://nidoos.nido-holdings.com/help` protected by Turnstile anti-bot verification and multi-layer anti-spam guards.

### Fixed
- **App Launcher 5-Column Geometry, Theme Icons & Deduplication (`nido-shell` v15 / `0.2.106–0.2.107`):** Overrode Yaru `28em` modal cap, accounted for display scale factor and St `content-box` tile chrome so the 5-column App Launcher grid never clips horizontally on `1280×800` screens, restored real full-color `Gio.AppInfo` icons under `NidoOS-Amber-Dark`, and deduplicated duplicate `Brave Web Browser` entries out of the box on Live USB.
- **Boot Picker CLI Reference (`nido-boot-ctl`):** Standardized Help Center and offline `nido-kb` playbook commands to use the public `/usr/bin/nido-boot-ctl` CLI instead of internal `/usr/libexec/ubuntu-nido/nido-boot-picker`.

## [1.0.0] - 2026-12-28 (Final Stable LTS)

### Added
- **Full 8-Language Desktop Localization (`vi`, `en`, `zh`, `ja`, `ko`, `fr`, `de`, `es`):** 100% UI coverage across NidoHub (`0.3.51`), NidoAI, `nido-pkg-helper`, and Nido Calm Shell with live `AccountsService` D-Bus language sync and instant hot reload without re-login.
- **Zero-PII Telemetry, Crash Triage & Offline Support Bundle (`nido-desktop-settings 0.2.104`):** Opt-in Zero-PII telemetry routed to `https://telemetry.nido-holdings.com`, 4 coarse hardware buckets (`cpuVendor`, `ramBucket`, `gpuVendor`, `formFactor`), 1-click **Export Offline Support Bundle** (`nido-telemetry export-support-bundle`, `0600` redacted diagnostics usable on Live USB without internet), passive Zero-IP APT/ISO counters, and staged `resolute-testing` APT channel support.
- **Canonical Download CDN (`https://downloads.nido-holdings.com`):** Dedicated range-resumable ISO/manifest delivery with SHA-256 verification and automatic SourceForge FRS mirroring.
- **Bare-Metal Hardware & Boot Hardening:** LUKS-safe `/boot` GRUB theme, HiDPI 2K/4K GRUB Icon Boot Picker with BitLocker-safe `UEFI BootNext` switching (Windows / macOS APFS / Linux), NVIDIA Wayland suspend/resume guard, Secure Boot MOK check, Intel/AMD VA-API & Vulkan acceleration, and Broadcom `wl` live Wi-Fi autoload.
- **Pre-installed & Curated Ecosystem:** NidoOffice `0.13.8`, NidoBox `1.5.30` (LocalSend v2.1 LAN sharing & offline OCR), SenBoard `vielotus 2.1.8`, Nido Browser Companion `0.1.8`, Edu-Type WebApp, plus curated APT Store entries (`EqnTide 1.14.0`, `Luti English Conqueror 1.0.4-16`, `NidoCut 0.6.7`).

### Fixed
- Resolved a WebApp creator dialog crash (`TypeError: clamp_dialog_size()` invalid `min_w` keyword) in NidoHub (`0.3.50+`) and fixed GTK4 `TextView` 1-line collapse on long Markdown tables in NidoAI.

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
