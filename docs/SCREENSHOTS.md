# Real Screenshots Guide (README & Official Website)

To keep DistroWatch reviewers and new users confident in what NidoOS looks like on real hardware/VMs, capture **4 real, unedited desktop screenshots** at **1920x1080** (or 2560x1440 scaled 1x/2x) and convert them to `.webp` (quality 86, max width 1920px).

## Required Filenames

Save optimized `.webp` captures to `assets/screenshots/` in the [`nidoos-website`](https://github.com/stevedat/nidoos-website) repository (for `https://nidoos.nido-holdings.com`) and optionally copy `desktop.webp` into `branding/` or `docs/` if embedding in `README.md`:

| Filename | What to capture |
| :--- | :--- |
| `desktop.webp` | Clean Nido Calm Shell desktop (Ha Long Jade wallpaper, Top Bar, Nido Menu, floating Nido Stage Capsule) |
| `nidohub-ai.webp` | NidoHub Control Center showing the explicit **AI ON/OFF** toggle, offline Ollama, and cloud account status |
| `nidooffice.webp` | NidoOffice open with a sample `.docx` / `.xlsx` document and integrated Nido AI sidebar |
| `about.webp` | GNOME Settings → About screen displaying **NidoOS 0.2.1 LTS** with floating Stage Capsule |

## Quick Optimization Command

If you have captured `.png` files in a temporary folder (e.g. `~/Pictures/nidoos-shots/`):

```sh
LANG_DIR=en # or vi
OUT_WEB="../nidoos-website/assets/screenshots/${LANG_DIR}"
OUT_DOC="docs/screenshots/${LANG_DIR}"
mkdir -p "$OUT_WEB" "$OUT_DOC"
for name in desktop nidohub-ai nidooffice about; do
  python3 -c "
import os
from PIL import Image
im = Image.open(os.path.expanduser('~/Pictures/nidoos-shots/${name}.png')).convert('RGB')
if im.size == (1280, 803):
    im = im.crop((0, 0, 1280, 800))
im.thumbnail((1920, 1200))
im.save('${OUT_WEB}/${name}.webp', 'WEBP', quality=88, method=6)
im.save('${OUT_DOC}/${name}.webp', 'WEBP', quality=88, method=6)
"
done
```

Once those `.webp` files are pushed to `stevedat/nidoos-website`:
1. **Website (`https://nidoos.nido-holdings.com`)** auto-deploys via Vercel and renders the real screenshots inside the hero showcase with zero HTML edits needed.
2. **README (`README.md` & `docs/README.vi.md`)** can reference the verified `.webp` screenshots cleanly (Gate 7 permits `.webp` without orphan `.png`/`.svg` issues).
