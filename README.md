<p align="center">
  <img src="branding/logo-nidoos.svg" width="96" alt="NidoOS" />
</p>

<h1 align="center">NidoOS</h1>

<p align="center">
  <strong>English</strong> · <a href="docs/README.vi.md">Tiếng Việt</a> · <a href="https://nidoos.nido-holdings.com">Website</a> · <a href="https://github.com/stevedat/Nido_OS/releases">Releases</a> · <a href="CHANGELOG.md">Changelog</a> · <a href="https://nidoos.nido-holdings.com/en/rss.xml">RSS</a>
</p>

**NidoOS** is a free, ad-free desktop operating system built on Ubuntu 26.04 LTS for everyday study and work — shipping **NidoOffice**, one-step connection to the AI you already use (**Claude, ChatGPT, Gemini, or local AI**), and clean system care in **NidoHub**.

- **Website (8 languages):** [nidoos.nido-holdings.com](https://nidoos.nido-holdings.com) ([Tiếng Việt](https://nidoos.nido-holdings.com/vi))
- **APT Repository:** [apt.nido-holdings.com](https://apt.nido-holdings.com/) (GPG-signed `resolute` & `noble`, `amd64` & `arm64`)
- **Release Feeds:** [English RSS](https://nidoos.nido-holdings.com/en/rss.xml) · [GitHub Releases Atom](https://github.com/stevedat/Nido_OS/releases.atom)
- **Community & Support:** [GitHub Issues](https://github.com/stevedat/Nido_OS/issues) · [GitHub Discussions](https://github.com/stevedat/Nido_OS/discussions)

<p align="center">
  <img src="docs/screenshots/en/desktop.webp" alt="NidoOS 0.2.1 — Calm Desktop with Quick Nido Menu" width="900" />
</p>

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/en/nidooffice.webp" alt="NidoOffice — All-in-One Documents &amp; Spreadsheets with Built-in AI" width="290" /><br /><sub>NidoOffice — All-in-One Suite &amp; AI</sub></td>
    <td align="center"><img src="docs/screenshots/en/nidohub-ai.webp" alt="NidoAI &amp; AI Connectors — Claude, ChatGPT, Gemini, and Local AI" width="290" /><br /><sub>NidoAI — Bring Your Own AI</sub></td>
    <td align="center"><img src="docs/screenshots/en/about.webp" alt="NidoHub — System Health, Security, Backups &amp; One-Click Apps" width="290" /><br /><sub>NidoHub — Clean System &amp; Apps</sub></td>
  </tr>
</table>

## What's Included

- **One office suite for every file (NidoOffice):** Open and edit Word (`.docx`), Excel (`.xlsx`), PowerPoint (`.pptx`), PDF, Markdown, HTML, and tax forms in one fast app — with templates, resources, and built-in document AI.
- **Use the AI you already have (NidoAI & AI Gateway):** Connect Claude, ChatGPT, Gemini, or offline local AI once and use it smoothly across apps, files, and local tools — or turn AI completely off anytime.
- **Clean, safe, easy to manage (NidoHub):** Built-in security checks, simple backup and restore, reliable updates, and popular apps (VS Code, browsers, media, creative tools) installed in one click.
- **Ready to study and work out of the box:** Zero ads, zero tracking, light on memory, with quiet GNOME Wayland design and native multilingual input ready from day one.

## Downloads

| Device | Installer (Edge CDN) | Recommended For |
| :--- | :--- | :--- |
| **PC & Laptop (`amd64`)** | [**NidoOS-desktop-amd64.iso**](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-amd64.iso) (`4.39 GiB`) | Intel & AMD PCs / Laptops |
| **Apple Silicon & ARM (`arm64`)** | [**NidoOS-desktop-arm64.iso**](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-arm64.iso) (`2.87 GiB`) | Apple Silicon VMs & UEFI ARM64 |

Verify downloads with [`SHA256SUMS.txt`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/SHA256SUMS.txt):

```sh
sha256sum --ignore-missing -c SHA256SUMS.txt
```

> **Release metadata & package lists:** [`latest.json`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/latest.json) · [`release-manifest.json`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/release-manifest.json) · [`amd64.manifest`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-amd64.manifest) · [`arm64.manifest`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-arm64.manifest)

## Quick Start

1. **Create a USB or VM:** Write the ISO to an 8 GB+ USB (Etcher, Rufus, or Ventoy), or attach it to a VM (VMware, VirtualBox, QEMU, UTM) with 6–8 GB RAM, 25 GB disk, and UEFI.
2. **Pick your language:** Boots in **English** by default (with Vietnamese directly beneath in the boot menu). Select any system language and keyboard on screen 1 of the installer.
3. **Connect AI or stay offline:** Sign in to your AI provider, enable local offline models, or skip AI completely. Keep your system updated via **NidoHub** or standard APT.

## System Requirements

| Component | Minimum | Recommended |
| :--- | :--- | :--- |
| **CPU** | Intel Gen 6+ / AMD Ryzen 1000+ / UEFI ARM64 | Intel Gen 8+ / Ryzen 2000+ / Apple Silicon |
| **RAM** | 6 GB | 8–16 GB+ (16 GB+ for local offline AI) |
| **Storage** | 25 GB SSD | 64 GB+ SSD |
| **Firmware** | 64-bit UEFI | UEFI + TPM 2.0 |

## Build & Verify ISO

This public repository contains the transparent Apache 2.0 ISO build system (`iso-builder/`), Vietnamese installer localization, branding generator, and public GPG verification key (`keyrings/ubuntu-nido.asc`). Compiled first-party NidoOS packages are fetched and cryptographically verified directly from `https://apt.nido-holdings.com`:

```sh
make check
make fetch-packages ARCH=amd64   # verifies GPG InRelease + SHA-256 of every .deb
make iso
# Fast local ARM64 build (cached base ISO + ext4 workspace + zstd level 1)
EXT_DIR=/path/to/external-workspace make iso-arm64-fast
```

## License & Trademark

- **Free & Transparent Two-Layer Terms:** Governed by [LICENSE](LICENSE). NidoOS desktop ISOs are free to download, verify, install, and update for personal, school, and business use. OS build scripts under [`iso-builder/`](iso-builder/LICENSE) are open source under **Apache License 2.0**; first-party compiled Nido apps remain proprietary to Nido Holdings (`All Rights Reserved`, free on NidoOS).
- **Third-Party Provenance:** Open-source packages retain their original licenses as documented in [THIRD_PARTY_PROVENANCE.md](THIRD_PARTY_PROVENANCE.md).
- **Security & Releases:** [docs/SECURITY.md](docs/SECURITY.md) · [CHANGELOG.md](CHANGELOG.md) · [Website Repo](https://github.com/stevedat/nidoos-website).
- NidoOS is an independent Linux distribution built on Ubuntu LTS packages and is not affiliated with or endorsed by Canonical Ltd. Ubuntu is a registered trademark of Canonical Ltd.
