# Third-Party & Upstream Provenance (NidoOS 1.0.x LTS)

This ledger records every upstream base system, first-party external package, bundled binary/asset, and curated vendor repository consumed by NidoOS (`amd64` and `arm64`).

## 1. Base OS & First-Party Packages

| Component | Version / Suite | Upstream Source | License | Integrity Verification |
| --- | --- | --- | --- | --- |
| Ubuntu Desktop LTS | `26.04` (`resolute`) / `24.04` (`noble`) | `https://ubuntu.com` | Mixed OSI | Official Ubuntu archive GPG keys (`archive.ubuntu.com`, `ports.ubuntu.com`, `security.ubuntu.com`; optional `mirror.bizflycloud.vn` on `amd64` only) |
| Sen Việt / SenBoard (`vielotus`) | `>= 2.1.8` | `https://github.com/stevedat/VieLotus-IM` | GPL-3.0 (commercial dual-license available upstream) | GPG-signed NidoOS APT repo + release SHA-256 check (`0150-vielotus-im.hook.chroot`) |
| NidoBox (`nidobox`) | `>= 1.5.30` | `https://apt.nido-holdings.com` / `https://github.com/stevedat/nidobox-releases` | NidoOS First-Party | GPG-signed NidoOS APT repo (`0160-nidobox.hook.chroot`) |
| NidoOffice Desktop | `>= 0.13.8-2` (tracks latest release) | `https://github.com/stevedat/nidooffice-releases` | NidoOS First-Party | Release `SHA256SUMS.txt` verification in `install-runtime.sh` (`0170-nidooffice-desktop.hook.chroot`) |
| NidoCut (`nidocut`) | `0.6.7` / `0.6.8` | `https://apt.nido-holdings.com` / `https://github.com/stevedat/nidocut-releases` | NidoOS First-Party | GPG-signed NidoOS APT repo (curated store, optional) |
| Nido Browser Companion (`nido-browser-companion`) | `0.1.8` | `https://apt.nido-holdings.com` | NidoOS First-Party | GPG-signed NidoOS APT repo + signed AMO extension |

## 2. Bundled Upstream Tools, Fonts & Artwork

| Component | Version / Ref | Upstream Source | License | Integrity / Hygiene Rule |
| --- | --- | --- | --- | --- |
| Himalaya CLI | `v2.2.1` | `https://github.com/pimalaya/himalaya` | MIT | Pinned `amd64` & `arm64` SHA-256 digests in `0180-nido-email-stack.hook.chroot` |
| Node.js | `>= 22.x` | `https://nodejs.org` / `https://deb.nodesource.com` | MIT | Ubuntu APT preferred; NodeSource 22.x fallback (`customize.sh`, `0200-nido-ai-stack.hook.chroot`) |
| Be Vietnam Pro | Static TTF (`main`) | `https://github.com/bettergui/BeVietnamPro` | SIL OFL 1.1 | Static `fonts/ttf/*.ttf` only; variable `*[wght].ttf` excluded (`0100-nido-gnome-setup.hook.chroot`) |
| Noto Sans & Liberation Fonts | Ubuntu archive | `https://fonts.google.com/noto` / `https://github.com/liberationfonts/liberation-fonts` | SIL OFL 1.1 | Ubuntu APT signed packages + Vietnamese cmap audit (`customize.sh`, `bind-installer-fonts`) |
| Bibata Modern Classic Cursor | `v2.0.6` | `https://github.com/ful1e5/Bibata_Cursor` | GPL-3.0 | Version-pinned GitHub Release tarball (`0100-nido-gnome-setup.hook.chroot`) |

## 2b. First-Party Curated Nature Wallpapers (`branding/wallpapers/`)

Tracked directly in Git (`1.44 MiB` total, progressive RGB JPEG `quality=90`) so every clean checkout is reproducible. `branding/generate-assets.py` fails fast with `FileNotFoundError` if any asset is missing. All four files are original NidoOS generative artwork (no third-party stock photography) generated at native `1376x768` (16:9), center-cropped to exact 16:9, and mastered to `2560x1440` QHD via Lanczos resampling with mild unsharp masking (`radius=1.0, percent=32, threshold=4`).

| File | Adaptive Pair / Name | License / Origin | Resolution | SHA-256 |
| --- | --- | --- | --- | --- |
| `branding/wallpapers/wallpaper-halong.jpg` | Vịnh Ngọc Hạ Long (`Ha Long Jade` — Dark) | Nido Holdings original generative artwork (`All Rights Reserved`) | `2560x1440` | `78f0f3ec944e34f1099d69182ac53838f0459ce5deb6af35c8c41d7f2d692196` |
| `branding/wallpapers/wallpaper-halong-light.jpg` | Vịnh Ngọc Hạ Long (`Ha Long Jade` — Light) | Nido Holdings original generative artwork (`All Rights Reserved`) | `2560x1440` | `7f23d35114e0931fe0ce304c9293ff066c1febffaaefbc7741b9147c9d23af3c` |
| `branding/wallpapers/wallpaper-highlands.jpg` | Rừng Thông Sương (`Highland Pines` — Dark) | Nido Holdings original generative artwork (`All Rights Reserved`) | `2560x1440` | `ca52d76ca5eb1f82e979f1ec314be191961035fd6b635d03db701b41e88fb912` |
| `branding/wallpapers/wallpaper-highlands-light.jpg` | Rừng Thông Sương (`Highland Pines` — Light) | Nido Holdings original generative artwork (`All Rights Reserved`) | `2560x1440` | `024f2e7d8e23e5e09b88eacb3a0c83a5c039d8dd919994f22fd6df5a3e952fbe` |

## 3. Curated Vendor Repositories (`vendors.json` & Flatpak)

All third-party APT vendors configured through `nido-hub` (`packages/nido-hub/files/usr/share/nido-hub/vendors.json`) require explicit OpenPGP fingerprint pinning and APT package allowlist pinning:

| Vendor | Repository URI | License | Pinned GPG Fingerprint(s) / Verification |
| --- | --- | --- | --- |
| Mozilla Firefox DEB | `https://packages.mozilla.org/apt` | MPL-2.0 | `35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3` (priority 1000, blocks Snap stub) |
| Google Chrome | `https://dl.google.com/linux/chrome/deb` | Proprietary | `EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796`, `3B068FB4789ABE4AEFA3BB491397BC53640DB551` |
| Brave Browser | `https://brave-browser-apt-release.s3.brave.com` | MPL-2.0 | `DBF1A116C220B8C7164F98230686B78420038257`, `47D32A74E9A9E013A4B4926C68D513D36A73CD96` |
| Visual Studio Code | `https://packages.microsoft.com/repos/code` | Proprietary | `BC528686B50D79E339D3721CEB3E94ADBE1229CF` |
| Docker CE | `https://download.docker.com/linux/ubuntu` | Apache-2.0 | `9DC858229FC7DD38854AE2D88D81803C0EBFCD88`, `D3306A018370199E527AE7997EA0A9C3F273FCD8` |
| Flathub (fallback remote) | `https://dl.flathub.org/repo/flathub.flatpakrepo` | Mixed | Flatpak GPG repo verification + host-arch filtering in `app_store.py` |

## 4. Release Verification & Signed-APT Supply-Chain Audit

Official dual-arch NidoOS ISOs are assembled publicly by the open-source recipe workflows in `https://github.com/stevedat/Nido_OS` from two verified package sources:

1. **Official Ubuntu LTS archives** (`archive.ubuntu.com`, `ports.ubuntu.com`, `security.ubuntu.com`), verified with Ubuntu's keyring.
2. **Signed NidoOS APT repository** (`https://apt.nido-holdings.com`), signed with OpenPGP primary fingerprint `AC980631CB8BA9D2602A0990528AF2083F61DC2F` and carrying per-package `.sha256` + `.asc` integrity manifests verified by `nido-security-verify` and `nido-doctor`.

Every published ISO release ships four auditable files under `https://downloads.nido-holdings.com/releases/<tag>/`:
- `SHA256SUMS.txt` — canonical SHA-256 digests for `NidoOS-desktop-amd64.iso` and `NidoOS-desktop-arm64.iso`.
- `release-manifest.json` — exact public recipe `commit_sha`, GitHub Actions `build_run_id`, byte sizes, and package counts.
- `NidoOS-desktop-{amd64,arm64}.manifest` — complete sorted `Package<TAB>Version` inventory of every `.deb` baked into each ISO.
