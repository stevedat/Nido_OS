#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PASS_COUNT=0

pass() {
  PASS_COUNT=$((PASS_COUNT + 1))
  echo "[PASS] $1"
}

echo "=== 1. Static Analysis (bash/sh syntax & ShellCheck) ==="
SHELL_FILES=()
while IFS= read -r f; do
  SHELL_FILES+=("$f")
done < <(
  find "${ROOT_DIR}/iso-builder" "${ROOT_DIR}/scripts" "${ROOT_DIR}/tests" \
    -type f \( -name '*.sh' -o -name '*.chroot' \) \
    | sort
)
test "${#SHELL_FILES[@]}" -gt 0

for f in "${SHELL_FILES[@]}"; do
  first_line="$(head -n 1 "$f" || true)"
  if [[ "$first_line" == *"bash"* ]]; then
    bash -n "$f"
  else
    sh -n "$f"
  fi
done
sh -n "${ROOT_DIR}/iso-builder/config/plymouth-live/nido-casper-stop"
pass "Syntax check passed for $(( ${#SHELL_FILES[@]} + 1 )) scripts"

if command -v shellcheck >/dev/null 2>&1; then
  shellcheck -S warning "${SHELL_FILES[@]}"
  pass "ShellCheck (-S warning) passed with 0 warnings across ${#SHELL_FILES[@]} scripts"
else
  echo "WARN: shellcheck not installed locally; skipping lint."
fi

echo "=== 2. Branding Asset Generation & PNG Validation ==="
python3 "${ROOT_DIR}/branding/generate-assets.py"
python3 - "${ROOT_DIR}" <<'PY'
import struct, sys
from pathlib import Path

root = Path(sys.argv[1])
bg_dir = root / "iso-builder/config/includes.chroot/usr/share/backgrounds/ubuntu-nido"
for fname in ("watermark.png", "splash.png", "wallpaper.png", "nidoos-logo.png"):
    p = bg_dir / fname
    data = p.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{fname}: invalid PNG header"
    w, h = struct.unpack(">II", data[16:24])
    assert w > 0 and h > 0, f"{fname}: invalid dimensions"
print("Verified generated PNG branding assets cleanly.")
PY
pass "Branding PNGs generated and verified"

echo "=== 3. Python ISO, Installer & Signed-APT Helper Self-Tests ==="
python3 "${ROOT_DIR}/scripts/fetch_signed_apt_packages.py" --self-test
python3 "${ROOT_DIR}/iso-builder/scripts/patch_initrd_branding.py" --self-test
python3 "${ROOT_DIR}/iso-builder/scripts/render_plymouth_live_assets.py" --self-test
python3 -B -m py_compile \
  "${ROOT_DIR}/scripts/fetch_signed_apt_packages.py" \
  "${ROOT_DIR}/scripts/iso_release_manifest.py" \
  "${ROOT_DIR}/iso-builder/scripts/patch_initrd_branding.py" \
  "${ROOT_DIR}/iso-builder/scripts/prune_snap_seed.py" \
  "${ROOT_DIR}/iso-builder/scripts/reconcile_live_layer.py" \
  "${ROOT_DIR}/iso-builder/scripts/render_plymouth_live_assets.py" \
  "${ROOT_DIR}/iso-builder/scripts/update_install_sources.py" \
  "${ROOT_DIR}/iso-builder/scripts/verify_cdrom_signature.py"

# Casper overlay regression guard
if grep -Fq 'export BUILD_SYSTEM="NidoOS"' \
  "${ROOT_DIR}/iso-builder/scripts/patch_initrd_branding.py" \
  "${ROOT_DIR}/iso-builder/scripts/repack.sh"; then
  echo "ERROR: casper.conf must keep BUILD_SYSTEM=\"Ubuntu\"" >&2
  exit 1
fi
# Subiquity cloud-init regression guard
if grep -Eq "^[[:space:]]*'cloud-init(-base)?'" "${ROOT_DIR}/iso-builder/config/hooks/live/0110-nido-minimal-prune.hook.chroot" \
  || grep -Fq '"cloud-init"' "${ROOT_DIR}/iso-builder/scripts/repack.sh"; then
  echo "ERROR: cloud-init / cloud-init-base must never be purged" >&2
  exit 1
fi
pass "Python helpers & Live ISO regression guards passed"

echo "=== 4. Public GPG Keyring Validation ==="
if command -v gpg >/dev/null 2>&1; then
  gpg --show-keys --with-colons "${ROOT_DIR}/keyrings/ubuntu-nido.asc" \
    | grep -q "AC980631CB8BA9D2602A0990528AF2083F61DC2F"
  if grep -q "PRIVATE KEY" "${ROOT_DIR}/keyrings/ubuntu-nido.asc"; then
    echo "ERROR: keyrings/ubuntu-nido.asc must NEVER contain private key material!" >&2
    exit 1
  fi
  pass "Public GPG keyring fingerprint verified (zero private key material)"
fi

echo "=== 5. Public Repo Hygiene, Anti-Leak & Closed-Source Isolation Audit ==="
python3 - "${ROOT_DIR}" <<'PY'
import re, sys
from pathlib import Path

root = Path(sys.argv[1])

# Strictly forbid proprietary core source directories/files in the public repository
forbidden_paths = (
    "packages/nido-hub",
    "packages/nidoai-gateway",
    "packages/nidoagent-cli",
    "packages/nido-fleet-agent",
    "packages/nido-fleet-server",
    "packages/nido-desktop-settings",
    "scripts/native-build",
    "scripts/audit_closed_source.py",
    "scripts/harden_dist.py",
    "scripts/harden_js.mjs",
    "AGENTS.md",
    ".agents",
)
for fp in forbidden_paths:
    assert not (root / fp).exists(), f"Forbidden proprietary/internal path present in public repo: {fp}"

for wf in sorted((root / ".github/workflows").glob("*.yml")):
    txt = wf.read_text(encoding="utf-8")
    assert re.search(r"^permissions:", txt, re.M), f"{wf.name}: missing top-level permissions:"
    assert "APT_GPG_PRIVATE_KEY" not in txt, f"{wf.name}: public ISO repo must NEVER reference APT_GPG_PRIVATE_KEY"
    for line_no, ln in enumerate(txt.splitlines(), 1):
        m = re.match(r"^\s*(?:-\s*)?uses:\s*([^\s#]+(?:/[^\s#@]+)@[^\s#]+)", ln)
        if m:
            assert re.search(r"@[0-9a-f]{40}$", m.group(1)), f"{wf.name}:{line_no} unpinned action: {m.group(1)}"

forbidden_exts = (".deb", ".iso", ".dmg", ".pkg", ".zip", ".tar.gz", ".pem", ".key", ".p12", ".pyc")
forbidden_tokens = (
    "/" + "Users/",
    "/" + "Volumes/",
    "gh" + "o_",
    "gh" + "p_",
    "github_" + "pat_",
    "AIza" + "Sy",
    "sk-" + "proj-",
    "BEGIN " + "PRIVATE KEY",
    "BEGIN RSA " + "PRIVATE KEY",
    "BEGIN PGP " + "PRIVATE KEY",
)
forbidden_internal_tokens = (
    "cloud" + "flare",
    "harden_dist.py",
    "compile_hub_cython.py",
    "audit_closed_source.py",
    "build_gateway_sea.sh",
)

checked = 0
for p in sorted(root.rglob("*")):
    if not p.is_file():
        continue
    rel = p.relative_to(root).as_posix()
    if rel.startswith(".git/") or rel.startswith("iso-builder/config/includes.chroot/") or "/__pycache__/" in f"/{rel}":
        continue
    low = rel.lower()
    if any(low.endswith(ext) for ext in forbidden_exts):
        raise AssertionError(f"Forbidden binary/secret file in public tree: {rel}")
    raw = p.read_bytes()
    if low.endswith((".sh", ".py", ".yml", ".yaml", ".chroot")):
        assert b"\r\n" not in raw, f"CRLF line ending found in {rel}"
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        checked += 1
        continue
    if rel != "tests/verify_public_repo.sh":
        for tok in forbidden_tokens:
            if tok in txt:
                raise AssertionError(f"Forbidden secret/local path token '{tok}' found in {rel}")
        low_txt = txt.lower()
        for itok in forbidden_internal_tokens:
            if itok in low_txt:
                raise AssertionError(f"Forbidden internal script/infra token '{itok}' found in {rel}")
    checked += 1

print(f"Audited {checked} public files: 0 proprietary core dirs, 0 secrets, 0 internal hardening details, 0 binaries.")
PY
pass "Public repo anti-leak and hygiene audit passed"

echo ""
echo "✅ All ${PASS_COUNT} public verification gates passed cleanly!"
