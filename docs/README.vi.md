<p align="center">
  <img src="../branding/logo-nidoos.svg" width="84" alt="NidoOS" />
</p>

<h1 align="center">NidoOS</h1>

<p align="center">
  Ubuntu 26.04 LTS · GNOME Wayland · NidoOffice · AI tùy chọn · 8 ngôn ngữ
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <strong>Tiếng Việt</strong> ·
  <a href="https://nidoos.nido-holdings.com/vi">Trang chủ</a> ·
  <a href="https://nidoos.nido-holdings.com/vi/help">Trợ giúp</a> ·
  <a href="https://github.com/stevedat/Nido_OS/discussions">Cộng đồng</a> ·
  <a href="https://sourceforge.net/projects/nidoos/">SourceForge</a> ·
  <a href="https://github.com/stevedat/Nido_OS/releases">Phát hành</a> ·
  <a href="../CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <img src="screenshots/vi/desktop.webp" alt="NidoOS Desktop" width="900" />
</p>

## Tải Bộ Cài (`v1.0.1` — Bản Ổn Định LTS)

| Kiến trúc | Thiết bị | Dung lượng | Direct CDN | Mirror |
| :--- | :--- | ---: | :--- | :--- |
| **`amd64`** | PC / Laptop Intel & AMD | `4.38 GiB` | [NidoOS-desktop-amd64.iso](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-amd64.iso) | [SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/NidoOS-desktop-amd64.iso/download) |
| **`arm64`** | Máy ảo Apple Silicon / ARM64 UEFI | `2.88 GiB` | [NidoOS-desktop-arm64.iso](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-arm64.iso) | [SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/NidoOS-desktop-arm64.iso/download) |

- **Kiểm tra SHA-256:** [`SHA256SUMS.txt`](https://downloads.nido-holdings.com/releases/v1.0.1/SHA256SUMS.txt) ([SourceForge](https://sourceforge.net/projects/nidoos/files/v1.0.1/SHA256SUMS.txt/download)) → `sha256sum --ignore-missing -c SHA256SUMS.txt`
- **Metadata:** [`latest.json`](https://downloads.nido-holdings.com/latest.json) · [`release-manifest.json`](https://downloads.nido-holdings.com/releases/v1.0.1/release-manifest.json) · [`amd64.manifest`](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-amd64.manifest) · [`arm64.manifest`](https://downloads.nido-holdings.com/releases/v1.0.1/NidoOS-desktop-arm64.manifest)

## Thành phần chính

| Hạng mục | Chi tiết |
| :--- | :--- |
| **Nền tảng** | Ubuntu 26.04 LTS (`resolute`), kho APT ký GPG (`apt.nido-holdings.com`), cập nhật bảo mật tự động |
| **Desktop** | GNOME Wayland (`Nido Calm Shell`), bộ gõ `SenBoard` (IBus), UEFI BootNext / GRUB an toàn LUKS |
| **Ứng dụng** | `NidoOffice` (`.docx`, `.xlsx`, `.pptx`, ký số PDF, Markdown/HTML), `NidoBox` (LocalSend v2.1 LAN, OCR ngoại tuyến), `NidoHub` |
| **AI (Tùy chọn)** | `NidoAI` & gateway hợp nhất (Claude, ChatGPT, Gemini, Ollama / cục bộ) — tắt hoàn toàn 1 chạm |
| **Ngôn ngữ** | [**English**](https://nidoos.nido-holdings.com) (mặc định) · [Tiếng Việt](https://nidoos.nido-holdings.com/vi) · [中文](https://nidoos.nido-holdings.com/zh) · [日本語](https://nidoos.nido-holdings.com/ja) · [한국어](https://nidoos.nido-holdings.com/ko) · [Français](https://nidoos.nido-holdings.com/fr) · [Deutsch](https://nidoos.nido-holdings.com/de) · [Español](https://nidoos.nido-holdings.com/es) |

## Cấu hình

| | Tối thiểu | Khuyến nghị |
| :--- | :--- | :--- |
| **CPU** | Intel Gen 6+ / AMD Ryzen 1000+ / ARM64 UEFI | Intel Gen 8+ / Ryzen 2000+ / Apple Silicon |
| **RAM** | 6 GB | 8–16 GB+ (`16 GB+` cho AI cục bộ) |
| **Ổ cứng** | 25 GB SSD | 64 GB+ SSD |
| **Firmware** | UEFI 64-bit | UEFI + TPM 2.0 |

## Build

```sh
make check
make fetch-packages ARCH=amd64
make iso
```

## Liên kết & Giấy phép

- **Trang chủ:** [nidoos.nido-holdings.com/vi](https://nidoos.nido-holdings.com/vi) · [SourceForge](https://sourceforge.net/projects/nidoos/) · [APT Repo](https://apt.nido-holdings.com/) · [RSS](https://nidoos.nido-holdings.com/vi/rss.xml)
- **Hỗ trợ:** [Issues](https://github.com/stevedat/Nido_OS/issues) · [Discussions](https://github.com/stevedat/Nido_OS/discussions) · [Bảo mật](SECURITY.md)
- **Giấy phép:** [LICENSE](../LICENSE) · [`iso-builder/`](../iso-builder/LICENSE) (`Apache-2.0`) · Ứng dụng Nido (`All Rights Reserved`, miễn phí trên NidoOS) · [Nguồn bên thứ ba](../THIRD_PARTY_PROVENANCE.md)
- Bản phân phối Linux độc lập dựa trên gói Ubuntu LTS; không liên kết với Canonical Ltd.
