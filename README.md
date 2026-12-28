<p align="center">
  <img src="branding/logo-nidoos.svg" width="84" alt="NidoOS" />
</p>

<h1 align="center">NidoOS</h1>

<p align="center">
  Ubuntu 26.04 LTS desktop · GNOME Wayland · NidoOffice · Optional BYO AI · 8 Languages
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="docs/README.vi.md">Tiếng Việt</a> ·
  <a href="https://nidoos.nido-holdings.com">Website</a> ·
  <a href="https://nidoos.nido-holdings.com/help">Help Center</a> ·
  <a href="https://github.com/stevedat/Nido_OS/discussions">Community</a> ·
  <a href="https://sourceforge.net/projects/nidoos/">SourceForge</a> ·
  <a href="https://github.com/stevedat/Nido_OS/releases">Releases</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img src="docs/screenshots/en/desktop.webp" alt="NidoOS Desktop" width="900" />
</p>

## Downloads (`v1.0.1` — Stable LTS)

| Architecture | Target | Size | Direct CDN | Mirror |
| :--- | :--- | ---: | :--- | :--- |
| **`amd64`** | PC / Intel & AMD Laptops | `4.38 GiB` | [NidoOS-desktop-amd64.iso](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-amd64.iso) | [SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/NidoOS-desktop-amd64.iso/download) |
| **`arm64`** | Apple Silicon VMs / ARM64 UEFI | `2.88 GiB` | [NidoOS-desktop-arm64.iso](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-arm64.iso) | [SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/NidoOS-desktop-arm64.iso/download) |

- **Verify:** [`SHA256SUMS.txt`](https://downloads.nido-holdings.com/releases/v1.0.1/SHA256SUMS.txt) ([SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/SHA256SUMS.txt/download)) → `sha256sum --ignore-missing -c SHA256SUMS.txt`
- **Metadata:** [`latest.json`](https://downloads.nido-holdings.com/latest.json) · [`release-manifest.json`](https://downloads.nido-holdings.com/releases/v1.0.1/release-manifest.json) · [`amd64.manifest`](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-amd64.manifest) · [`arm64.manifest`](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-arm64.manifest)

## Stack

| Component | Details |
| :--- | :--- |
| **Base** | Ubuntu 26.04 LTS (`resolute`), GPG-signed APT (`apt.nido-holdings.com`), security-only auto-updates |
| **Desktop** | GNOME Wayland (`Nido Calm Shell`), `SenBoard` IBus input, UEFI BootNext / LUKS-safe GRUB |
| **Apps** | `NidoOffice` (`.docx`, `.xlsx`, `.pptx`, PDF signing, Markdown/HTML), `NidoBox` (LocalSend v2.1 LAN, offline OCR), `NidoHub` |
| **AI (Optional)** | `NidoAI` & unified gateway (Claude, ChatGPT, Gemini, Ollama / local) — 1-click OFF |
| **Languages** | [**English**](https://nidoos.nido-holdings.com) (default) · [Tiếng Việt](https://nidoos.nido-holdings.com/vi) · [中文](https://nidoos.nido-holdings.com/zh) · [日本語](https://nidoos.nido-holdings.com/ja) · [한국어](https://nidoos.nido-holdings.com/ko) · [Français](https://nidoos.nido-holdings.com/fr) · [Deutsch](https://nidoos.nido-holdings.com/de) · [Español](https://nidoos.nido-holdings.com/es) |

## Requirements

| | Minimum | Recommended |
| :--- | :--- | :--- |
| **CPU** | Intel Gen 6+ / AMD Ryzen 1000+ / ARM64 UEFI | Intel Gen 8+ / Ryzen 2000+ / Apple Silicon |
| **RAM** | 6 GB | 8–16 GB+ (`16 GB+` for local AI) |
| **Storage** | 25 GB SSD | 64 GB+ SSD |
| **Firmware** | 64-bit UEFI | UEFI + TPM 2.0 |

## Build

```sh
make check
make fetch-packages ARCH=amd64
make iso
```

## Links & License

- **Website:** [nidoos.nido-holdings.com](https://nidoos.nido-holdings.com) · [SourceForge](https://sourceforge.net/projects/nidoos/) · [APT Repo](https://apt.nido-holdings.com/) · [RSS](https://nidoos.nido-holdings.com/en/rss.xml)
- **Support:** [Issues](https://github.com/stevedat/Nido_OS/issues) · [Discussions](https://github.com/stevedat/Nido_OS/discussions) · [Security](docs/SECURITY.md)
- **License:** [LICENSE](LICENSE) · [`iso-builder/`](iso-builder/LICENSE) (`Apache-2.0`) · First-party apps (`All Rights Reserved`, free on NidoOS) · [Third-Party Provenance](THIRD_PARTY_PROVENANCE.md)
- Independent Linux distribution built on Ubuntu LTS packages; not affiliated with or endorsed by Canonical Ltd.
