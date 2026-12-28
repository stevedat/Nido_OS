# Real Screenshots & Press Kit Guide (`v1.0.0` LTS)

To keep users, reviewers, and press confident in what **NidoOS (`v1.0.0` LTS)** looks like on real hardware/VMs, capture **10 real, unedited desktop screenshots** at **1920×1080** (or 2560×1440 scaled 1×/2×), optimized to `.webp` (quality `88`, max width `1920px`, `< 180 KB` where possible).

> **Brand Tagline (Approved):**
> - **VI:** *"Không gian làm việc tĩnh lặng và sẵn sàng."*
> - **EN:** *"A calm workspace, ready when you are."*
>
> **Editorial Rule:** Keep screenshots free of stray mouse cursors, use the flagship **Jade (`#14B8A6`)** accent, match the OS UI language **100%** with the target folder (including top-bar clock and Nido Menu), and author sample documents in **`Be Vietnam Pro`** so no missing-font warnings appear.

---

## Current Audit Status (`v1.0.0`)

| Asset | `nidoos-website/assets/screenshots/` | `docs/screenshots/` | Action |
| :--- | :--- | :--- | :--- |
| `about.webp` (NidoHub Overview) | **Refreshed (Jade, Dec 27)** | Old Amber (`Dec 21`) | Mirror website shot to `docs/` or recapture as true *Settings → About* (`NidoOS 1.0.0 LTS`) |
| `nidohub-ai.webp` (NidoAI) | **Refreshed (Jade, Dec 27)** | Old Amber (`Dec 21`) | Mirror website shot to `docs/` |
| `desktop.webp` | Old Amber + cursor + EN clock in `vi/` | Old Amber + cursor | **Recapture in Jade (`1920×1080`)** |
| `nidooffice.webp` | Old `Calibri` missing-font warning | Old `Calibri` warning | **Recapture using `Be Vietnam Pro` doc (`1920×1080`)** |

## Target 10-Shot List (`en/` and `vi/`)

| # | Filename | What to capture | Quality notes |
| :---: | :--- | :--- | :--- |
| 1 | `desktop.webp` | Clean **Nido Calm Shell** desktop (Ha Long Jade wallpaper, Top Bar, Nido Menu open, Stage Capsule) | Locale matches folder (clock + menu), cursor hidden, Jade accent |
| 2 | `desktop-light.webp` | **Light Mode** (`Rừng Thông Sương` light wallpaper + Files/NidoHub light Jade) | Demonstrates crisp light theme contrast |
| 3 | `nidooffice.webp` | **NidoOffice** with sample `.docx` / `.xlsx` / `.pptx` and Nido AI sidebar | Use `Be Vietnam Pro` font (zero missing-font bar), no text cursor mid-heading |
| 4 | `nidohub-overview.webp` | **NidoHub** `Overview` tab unclipped (AI toggle, status tile, accent switcher) | Full window visible with breathing room around shadows |
| 5 | `nidohub-apps.webp` | **NidoHub** `Apps` tab (curated `.deb`, Flatpak, WebApp cards) | Calm layout, zero idle update clutter |
| 6 | `nidohub-ai.webp` | **NidoAI** companion window (plus optional local model size/delete management view) | Natural, concise sample response; Jade accent |
| 7 | `nidobox-ocr.webp` | **NidoBox** ready for LAN sharing (`LocalSend v2.1`) or offline OCR result | Use clean synthetic sample receipt/note (no real personal info) |
| 8 | `about.webp` | GNOME **Settings → About** displaying **NidoOS 1.0.0 LTS** | Real hardware/VM details, clean hostname (`nido-pc`) |
| 9 | `boot-picker.webp` | **GRUB2 Monolith Horizon** dual-boot icon picker (NidoOS + Windows) | Captured via QEMU/VM framebuffer (`#04070B` OLED backdrop) |
| 10 | `fleet-console.webp` | **`nido-fleet-server` Web Console** (anonymized school lab sample data) | Show `Phòng Tin học 01`, `Exam Mode`, and AI Models/Upstreams tab |

*(For `zh`, `ja`, `ko`, `fr`, `de`, `es`: capture at least `desktop.webp`, `nidooffice.webp`, and `nidohub-overview.webp`, falling back to `en/` for secondary pages.)*

## Golden Capture Environment Checklist

1. **Resolution:** `1920×1080` (1×) or `2560×1440` (2× scaled, downscaled cleanly with Lanczos to max width `1920px`).
2. **Account & Data:** Clean user account (`nido`), zero personal emails, zero local paths, zero demo credentials.
3. **Theme:** Dark mode `Obsidian & Jade` (`accent='teal'`, `nido-icon-theme` default) for dark shots; Light Jade for `desktop-light.webp`.
4. **Input & Clock:** Hide pointer (`unclutter` or park off-screen bottom-right edge before cropping/delay capture); verify clock timezone/locale (`vi_VN.UTF-8` vs `en_US.UTF-8`).
5. **Sample Docs:** Author `.docx`/`.pptx`/`.xlsx` using `Be Vietnam Pro` + `Noto Mono` so status bars stay completely warning-free.

## Quick Optimization Command

If raw `.png` captures are saved under `~/Pictures/nidoos-shots/${LANG_DIR}/`:

```sh
LANG_DIR=vi # or en
OUT_WEB="../nidoos-website/assets/screenshots/${LANG_DIR}"
OUT_DOC="docs/screenshots/${LANG_DIR}"
mkdir -p "$OUT_WEB" "$OUT_DOC"
for name in desktop desktop-light nidooffice nidohub-overview nidohub-apps nidohub-ai nidobox-ocr about boot-picker fleet-console; do
  SRC="$HOME/Pictures/nidoos-shots/${LANG_DIR}/${name}.png"
  [ -f "$SRC" ] || continue
  python3 -c "
from PIL import Image
im = Image.open('${SRC}').convert('RGB')
if im.size == (1280, 803):
    im = im.crop((0, 0, 1280, 800))
im.thumbnail((1920, 1200), Image.Resampling.LANCZOS)
im.save('${OUT_WEB}/${name}.webp', 'WEBP', quality=88, method=6)
im.save('${OUT_DOC}/${name}.webp', 'WEBP', quality=88, method=6)
"
done
```

## Press Kit & Social Cards (Hygiene Rule)

- Do **not** commit binary `.zip`, raw `.png` press exports, or orphan marketing images into this repository (Gate 7 blocks stray binaries).
- Host downloadable press bundles (`NidoOS-PressKit-v1.0.0.zip`) on `downloads.nido-holdings.com/press/` (R2) and web-ready `.webp`/`.jpg` assets inside `stevedat/nidoos-website`.
- Social/Open Graph cards (`1200×630`) must use the canonical color tokens in [`branding/design-tokens.json`](../branding/design-tokens.json) and display the approved tagline (*"Không gian làm việc tĩnh lặng và sẵn sàng."* / *"A calm workspace, ready when you are."*) without feature lists or `Linux`/`Ubuntu` in the hero line.
