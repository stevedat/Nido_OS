<p align="center">
  <img src="../branding/logo-nidoos.svg" width="96" alt="NidoOS" />
</p>

<h1 align="center">NidoOS</h1>

<p align="center">
  <a href="../README.md">English</a> · <strong>Tiếng Việt</strong> · <a href="https://nidoos.nido-holdings.com/vi">Trang chủ</a> · <a href="https://github.com/stevedat/Nido_OS/releases">Phát hành</a> · <a href="../CHANGELOG.md">Changelog</a> · <a href="https://nidoos.nido-holdings.com/vi/rss.xml">RSS</a>
</p>

**NidoOS** là hệ điều hành máy tính miễn phí, không quảng cáo dựa trên nền Ubuntu 26.04 LTS cho học tập và công việc hằng ngày — tích hợp sẵn **NidoOffice**, kết nối nhanh chính AI bạn đang dùng (**Claude, ChatGPT, Gemini hoặc AI cục bộ**) cùng trung tâm quản lý gọn nhẹ **NidoHub**.

- **Trang chủ (8 ngôn ngữ):** [nidoos.nido-holdings.com/vi](https://nidoos.nido-holdings.com/vi) ([English](https://nidoos.nido-holdings.com/))
- **Kho cập nhật APT:** [apt.nido-holdings.com](https://apt.nido-holdings.com/) (ký GPG cho `resolute` & `noble`, `amd64` & `arm64`)
- **Cộng đồng & Hỗ trợ:** [GitHub Issues](https://github.com/stevedat/Nido_OS/issues) · [GitHub Discussions](https://github.com/stevedat/Nido_OS/discussions)

<p align="center">
  <img src="screenshots/vi/desktop.webp" alt="NidoOS 0.2.1 — Giao diện gọn gàng với Menu Nido" width="900" />
</p>

<table>
  <tr>
    <td align="center"><img src="screenshots/vi/nidooffice.webp" alt="NidoOffice — Soạn thảo tài liệu và bảng tính kèm trợ lý AI" width="290" /><br /><sub>NidoOffice — Đa định dạng &amp; AI tích hợp</sub></td>
    <td align="center"><img src="screenshots/vi/nidohub-ai.webp" alt="NidoAI — Kết nối Claude, ChatGPT, Gemini và AI cục bộ" width="290" /><br /><sub>NidoAI — Dùng ngay AI bạn có</sub></td>
    <td align="center"><img src="screenshots/vi/about.webp" alt="NidoHub — Hệ thống sạch, bảo mật, sao lưu và kho ứng dụng" width="290" /><br /><sub>NidoHub — Hệ thống sạch &amp; Ứng dụng</sub></td>
  </tr>
</table>

## Có gì trong NidoOS?

- **NidoOffice cho mọi tài liệu:** Mở và chỉnh sửa Word (`.docx`), Excel (`.xlsx`), PowerPoint (`.pptx`), PDF (hỗ trợ ký số USB Token), Markdown, HTML và hồ sơ thuế trong một ứng dụng duy nhất — có sẵn kho mẫu, tài nguyên và AI hỗ trợ trực tiếp.
- **Dùng ngay AI bạn đang có (NidoAI & AI Gateway):** Kết nối Claude, ChatGPT, Gemini hoặc AI chạy cục bộ một lần để dùng xuyên suốt mọi ứng dụng và tệp tin — hoặc tắt hoàn toàn AI bất cứ lúc nào.
- **Sạch sẽ, bảo mật & dễ quản lý (NidoHub):** Kiểm tra tình trạng máy, sao lưu và khôi phục an toàn, cập nhật ổn định cùng kho ứng dụng phổ biến (VS Code, trình duyệt, đồ họa, tiện ích…) cài đặt một chạm.
- **Sẵn sàng học tập và làm việc ngay:** Không quảng cáo, không theo dõi, nhẹ máy, giao diện gọn gàng cùng bộ gõ tiếng Việt Telex/VNI mượt sẵn từ lần mở đầu tiên.

## Tải Bộ Cài

| Thiết bị | Bộ cài (CDN tốc độ cao) | Phù hợp cho |
| :--- | :--- | :--- |
| **PC & Laptop (`amd64`)** | [**NidoOS-desktop-amd64.iso**](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-amd64.iso) (`4.39 GiB`) | Máy tính & Laptop Intel / AMD |
| **Apple Silicon & ARM (`arm64`)** | [**NidoOS-desktop-arm64.iso**](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-arm64.iso) (`2.87 GiB`) | Máy ảo Apple Silicon & thiết bị ARM64 UEFI |

Kiểm tra toàn vẹn tệp bằng [`SHA256SUMS.txt`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/SHA256SUMS.txt):

```sh
sha256sum --ignore-missing -c SHA256SUMS.txt
```

> **Thông tin phát hành & danh sách gói:** [`latest.json`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/latest.json) · [`release-manifest.json`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/release-manifest.json) · [`amd64.manifest`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-amd64.manifest) · [`arm64.manifest`](https://pub-1972d169061247c2aec05aa7ba69026f.r2.dev/releases/v0.2.1/NidoOS-desktop-arm64.manifest)

## Cài đặt nhanh

1. **Tạo USB hoặc máy ảo:** Ghi ISO vào USB từ 8 GB (Etcher, Rufus, Ventoy) hoặc gắn vào máy ảo (VMware, VirtualBox, QEMU, UTM) với 6–8 GB RAM, 25 GB ổ cứng và bật UEFI.
2. **Chọn tiếng Việt:** Chọn tiếng Việt ngay tại menu khởi động hoặc ở bước đầu trình cài đặt.
3. **Dùng AI hoặc ngoại tuyến:** Kết nối AI bạn đang dùng, chạy mô hình cục bộ hoặc bỏ qua. Cập nhật hệ thống gọn gàng trong **NidoHub**.

## Yêu cầu cấu hình

| Thành phần | Tối thiểu | Khuyến nghị |
| :--- | :--- | :--- |
| **CPU** | Intel Gen 6+ / AMD Ryzen 1000+ / ARM64 UEFI | Intel Gen 8+ / Ryzen 2000+ / Apple Silicon |
| **RAM** | 6 GB | 8–16 GB+ (khuyến nghị 16 GB+ cho AI cục bộ) |
| **Ổ cứng** | 25 GB SSD | 64 GB+ SSD |
| **Firmware** | UEFI 64-bit | UEFI + TPM 2.0 |

## Dựng & Kiểm chứng ISO minh bạch

Kho mã nguồn công khai này chứa toàn bộ quy trình dựng ISO theo giấy phép Apache 2.0 (`iso-builder/`), bộ Việt hóa trình cài đặt, trình tạo tài nguyên giao diện và khóa công khai GPG (`keyrings/ubuntu-nido.asc`). Các gói ứng dụng Nido biên dịch sẵn được tải và xác thực chữ ký GPG + SHA-256 trực tiếp từ `https://apt.nido-holdings.com`:

```sh
make check
make fetch-packages ARCH=amd64   # xác thực chữ ký GPG InRelease + SHA-256 từng gói .deb
make iso
# Build nhanh ARM64 tại máy (lưu cache ISO gốc + ext4 workspace + zstd cấp 1)
EXT_DIR=/duong/dan/o-ngoai make iso-arm64-fast
```

## Giấy phép & Nhãn hiệu

- **Miễn phí & minh bạch hai lớp:** Phát hành theo [LICENSE](../LICENSE). Miễn phí tải về, cài đặt và cập nhật cho cá nhân, trường học và doanh nghiệp. Kịch bản dựng hệ thống trong [`iso-builder/`](../iso-builder/LICENSE) là mã nguồn mở theo **Apache License 2.0**; các ứng dụng Nido biên dịch sẵn thuộc bản quyền Nido Holdings (`All Rights Reserved`, miễn phí trên NidoOS).
- **Nguồn gốc gói bên thứ ba:** Các gói mã nguồn mở giữ nguyên giấy phép gốc tại [THIRD_PARTY_PROVENANCE.md](../THIRD_PARTY_PROVENANCE.md).
- **Bảo mật & Phát hành:** [SECURITY.md](SECURITY.md) · [CHANGELOG.md](../CHANGELOG.md) · [Mã nguồn Website](https://github.com/stevedat/nidoos-website).
- NidoOS là bản phân phối Linux độc lập dựa trên nền tảng gói Ubuntu LTS, không liên kết hay được bảo chứng bởi Canonical Ltd. Ubuntu là nhãn hiệu đã đăng ký của Canonical Ltd.
