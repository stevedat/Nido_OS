#!/usr/bin/env python3
"""Fetch and cryptographically verify signed NidoOS .deb packages from APT.

Copyright (c) 2026 Nido Holdings — Licensed under the Apache License, Version 2.0.

Verifies:
1. `InRelease` clearsigned GPG signature against the public keyring
   (`keyrings/ubuntu-nido.asc`, primary fingerprint AC980631CB8BA9D2602A0990528AF2083F61DC2F).
2. `main/binary-<arch>/Packages.gz` SHA-256 digest against the signed `InRelease`.
3. Every downloaded `.deb` exact SHA-256 digest against `Packages.gz`.
4. Optional `--require-signed-manifests`: verifies detached `.sha256.asc` integrity
   manifests embedded inside each core NidoOS `.deb`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import lzma
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

DEFAULT_APT_BASE = "https://apt.nido-holdings.com"
EXPECTED_PRIMARY_FPR = "AC980631CB8BA9D2602A0990528AF2083F61DC2F"

CORE_DIST_PACKAGES = (
    "nidoai-gateway",
    "nidoagent-cli",
    "nido-desktop-settings",
    "nido-hub",
    "nidooffice-cli",
    "nidooffice-desktop",
    "nido-desktop",
)

VENDOR_PACKAGES = (
    "nido-ime-bridge",
    "nido-browser-companion",
    "vielotus",
    "nidobox",
)

OPTIONAL_VENDOR_PACKAGES = (
    "nido-icon-theme",
)

SIGNED_MANIFEST_PKGS = frozenset(
    {
        "nido-browser-companion",
        "nido-desktop",
        "nido-desktop-settings",
        "nido-hub",
        "nido-ime-bridge",
        "nidoagent-cli",
        "nidoai-gateway",
        "nidooffice-cli",
        "nidooffice-desktop",
    }
)


def _fetch_bytes(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "NidoOS-ISO-Builder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _download_file(url: str, dest: Path, timeout: int = 180) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "NidoOS-ISO-Builder/1.0"})
    hasher = hashlib.sha256()
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
            out.write(chunk)
    tmp.replace(dest)
    return hasher.hexdigest()


def _dearmor_keyring(asc_path: Path, out_gpg: Path) -> None:
    if not asc_path.is_file():
        raise FileNotFoundError(f"Missing public GPG keyring: {asc_path}")
    # Verify expected primary fingerprint before trusting the keyring
    chk = subprocess.run(
        ["gpg", "--show-keys", "--with-colons", str(asc_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    fprs = [
        line.split(":")[9]
        for line in chk.stdout.splitlines()
        if line.startswith("fpr:") and len(line.split(":")) > 9
    ]
    if EXPECTED_PRIMARY_FPR not in fprs:
        raise RuntimeError(
            f"Keyring {asc_path} does not contain expected NidoOS primary key {EXPECTED_PRIMARY_FPR} (found: {fprs})"
        )
    subprocess.run(
        ["gpg", "--batch", "--yes", "--dearmor", "-o", str(out_gpg), str(asc_path)],
        check=True,
        capture_output=True,
    )


def verify_inrelease(inrelease_bytes: bytes, keyring_gpg: Path) -> str:
    """Verify clearsigned InRelease with gpgv and return inner Release text."""
    with tempfile.TemporaryDirectory(prefix="nido-apt-gpg-") as td:
        inrel_path = Path(td) / "InRelease"
        inrel_path.write_bytes(inrelease_bytes)
        res = subprocess.run(
            ["gpgv", "--keyring", str(keyring_gpg), str(inrel_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"GPG signature verification failed for InRelease:\n{res.stderr.strip()}")
    text = inrelease_bytes.decode("utf-8", errors="replace")
    # Strip clearsign envelope to parse Release headers & SHA256 section cleanly
    m = re.search(
        r"-----BEGIN PGP SIGNED MESSAGE-----\r?\n(?:[^\r\n]*\r?\n)*?\r?\n(.*?)\r?\n-----BEGIN PGP SIGNATURE-----",
        text,
        re.S,
    )
    if not m:
        raise RuntimeError("InRelease is missing PGP signed message boundaries")
    return m.group(1)


def parse_release_sha256(release_text: str) -> dict[str, tuple[str, int]]:
    """Parse SHA256 section from Release text into {rel_path: (sha256, size)}."""
    out: dict[str, tuple[str, int]] = {}
    in_sha256 = False
    for line in release_text.splitlines():
        if not line.startswith((" ", "\t")):
            in_sha256 = line.strip() == "SHA256:"
            continue
        if not in_sha256:
            continue
        parts = line.split()
        if len(parts) >= 3 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            out[parts[2]] = (parts[0].lower(), int(parts[1]))
    return out


def _ver_key(ver: str) -> list[tuple[int, int | str]]:
    """Deterministic Debian version sort key fallback when dpkg is unavailable."""
    out: list[tuple[int, int | str]] = []
    for tok in re.split(r"([0-9]+)", ver):
        if not tok:
            continue
        if tok.isdigit():
            out.append((1, int(tok)))
        else:
            out.append((0, tok))
    return out


def _is_newer_version(cand: str, cur: str) -> bool:
    if shutil.which("dpkg"):
        r = subprocess.run(["dpkg", "--compare-versions", cand, "gt", cur], check=False)
        return r.returncode == 0
    return _ver_key(cand) > _ver_key(cur)


def parse_packages_index(packages_text: str) -> dict[str, dict[str, str]]:
    """Parse Debian Packages index, returning latest entry per package name."""
    latest: dict[str, dict[str, str]] = {}
    for stanza in re.split(r"\r?\n\r?\n+", packages_text.strip()):
        rec: dict[str, str] = {}
        cur_key = ""
        for line in stanza.splitlines():
            if line.startswith((" ", "\t")) and cur_key:
                rec[cur_key] += "\n" + line.strip()
                continue
            if ":" in line:
                k, v = line.split(":", 1)
                cur_key = k.strip()
                rec[cur_key] = v.strip()
        pkg = rec.get("Package", "")
        ver = rec.get("Version", "")
        if not pkg or not ver:
            continue
        prev = latest.get(pkg)
        if prev is None or _is_newer_version(ver, prev["Version"]):
            latest[pkg] = rec
    return latest


def verify_deb_embedded_manifest(deb_path: Path, pkg_name: str, keyring_gpg: Path) -> bool:
    """Verify embedded /usr/share/nido-security/manifests/<pkg>.sha256.asc inside a .deb."""
    raw = deb_path.read_bytes()
    if not raw.startswith(b"!<arch>\n"):
        raise RuntimeError(f"{deb_path.name}: invalid ar archive")
    pos = 8
    data_name = ""
    data_payload = b""
    while pos + 60 <= len(raw):
        hdr = raw[pos : pos + 60]
        pos += 60
        name = hdr[:16].decode("ascii", errors="replace").strip().rstrip("/")
        size = int(hdr[48:58].decode("ascii").strip())
        payload = raw[pos : pos + size]
        pos += size + (size % 2)
        if name.startswith("data.tar"):
            data_name = name
            data_payload = payload
            break
    if not data_payload:
        raise RuntimeError(f"{deb_path.name}: missing data.tar member")
    if data_name.endswith(".xz"):
        tar_bytes = lzma.decompress(data_payload)
    elif data_name.endswith(".gz"):
        tar_bytes = gzip.decompress(data_payload)
    elif data_name.endswith(".zst"):
        tar_bytes = subprocess.run(["zstd", "-dc"], input=data_payload, check=True, capture_output=True).stdout
    else:
        tar_bytes = data_payload

    mf_target = f"./usr/share/nido-security/manifests/{pkg_name}.sha256"
    asc_target = f"{mf_target}.asc"
    mf_bytes: bytes | None = None
    asc_bytes: bytes | None = None
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for m in tf.getmembers():
            norm = m.name if m.name.startswith("./") else f"./{m.name.lstrip('/')}"
            if norm == mf_target:
                f = tf.extractfile(m)
                mf_bytes = f.read() if f else None
            elif norm == asc_target:
                f = tf.extractfile(m)
                asc_bytes = f.read() if f else None
    if not mf_bytes or not asc_bytes:
        return False
    with tempfile.TemporaryDirectory(prefix="nido-mf-gpg-") as td:
        mf_p = Path(td) / "manifest.sha256"
        asc_p = Path(td) / "manifest.sha256.asc"
        mf_p.write_bytes(mf_bytes)
        asc_p.write_bytes(asc_bytes)
        res = subprocess.run(
            ["gpgv", "--keyring", str(keyring_gpg), str(asc_p), str(mf_p)],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"{deb_path.name}: invalid GPG signature on {pkg_name}.sha256.asc: {res.stderr.strip()}")
    return True


def run_self_test() -> int:
    sample_release = (
        "Origin: Ubuntu-Nido\n"
        "Suite: resolute\n"
        "SHA256:\n"
        " " + ("a" * 64) + " 1234 main/binary-amd64/Packages.gz\n"
        " " + ("b" * 64) + " 5678 main/binary-arm64/Packages.gz\n"
    )
    parsed_sha = parse_release_sha256(sample_release)
    assert parsed_sha["main/binary-amd64/Packages.gz"] == ("a" * 64, 1234)
    assert parsed_sha["main/binary-arm64/Packages.gz"] == ("b" * 64, 5678)

    sample_pkgs = (
        "Package: nido-hub\n"
        "Version: 0.3.23\n"
        "Architecture: amd64\n"
        "Filename: pool/main/n/nido-hub/nido-hub_0.3.23_amd64.deb\n"
        "SHA256: " + ("1" * 64) + "\n\n"
        "Package: nido-hub\n"
        "Version: 0.3.27\n"
        "Architecture: amd64\n"
        "Filename: pool/main/n/nido-hub/nido-hub_0.3.27_amd64.deb\n"
        "SHA256: " + ("2" * 64) + "\n"
    )
    pkgs = parse_packages_index(sample_pkgs)
    assert pkgs["nido-hub"]["Version"] == "0.3.27"
    assert pkgs["nido-hub"]["SHA256"] == "2" * 64
    print("fetch_signed_apt_packages.py --self-test: PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch GPG-verified NidoOS packages from signed APT repo")
    ap.add_argument("--apt-base", default=DEFAULT_APT_BASE, help="Signed APT repository base URL")
    ap.add_argument("--suite", default="resolute", choices=("resolute", "noble"))
    ap.add_argument("--arch", default="amd64", choices=("amd64", "arm64"))
    ap.add_argument("--keyring", default="keyrings/ubuntu-nido.asc", help="Public ASCII-armored GPG keyring")
    ap.add_argument("--dist-dir", default="packages/dist")
    ap.add_argument("--native-dir", default="packages/dist/native")
    ap.add_argument("--vendor-dir", default="packages/vendor")
    ap.add_argument("--require-signed-manifests", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="Verify APT GPG + index and print resolved versions without downloading .debs")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    apt_base = args.apt_base.rstrip("/")
    keyring_asc = Path(args.keyring)

    with tempfile.TemporaryDirectory(prefix="nido-fetch-apt-") as td:
        keyring_gpg = Path(td) / "ubuntu-nido.gpg"
        _dearmor_keyring(keyring_asc, keyring_gpg)

        inrelease_url = f"{apt_base}/dists/{args.suite}/InRelease"
        print(f"[NidoOS APT] Fetching & verifying GPG signature: {inrelease_url}")
        inrelease_bytes = _fetch_bytes(inrelease_url)
        release_text = verify_inrelease(inrelease_bytes, keyring_gpg)
        sha_map = parse_release_sha256(release_text)

        pkg_rel = f"main/binary-{args.arch}/Packages.gz"
        if pkg_rel not in sha_map:
            raise RuntimeError(f"InRelease missing {pkg_rel}")
        expected_pkg_sha, _ = sha_map[pkg_rel]

        pkg_gz_bytes = _fetch_bytes(f"{apt_base}/dists/{args.suite}/{pkg_rel}")
        actual_pkg_sha = hashlib.sha256(pkg_gz_bytes).hexdigest()
        if actual_pkg_sha != expected_pkg_sha:
            raise RuntimeError(
                f"Packages.gz SHA-256 mismatch: expected {expected_pkg_sha}, got {actual_pkg_sha}"
            )
        packages = parse_packages_index(gzip.decompress(pkg_gz_bytes).decode("utf-8", errors="replace"))
        print(f"[NidoOS APT] Verified {pkg_rel} ({len(packages)} packages indexed for {args.suite}/{args.arch}).")

        plan: list[tuple[str, str, dict[str, str]]] = []
        missing_required: list[str] = []
        for name in CORE_DIST_PACKAGES:
            if name not in packages:
                missing_required.append(name)
            else:
                plan.append(("dist", name, packages[name]))
        for name in VENDOR_PACKAGES:
            if name not in packages:
                missing_required.append(name)
            else:
                plan.append(("vendor", name, packages[name]))
        for name in OPTIONAL_VENDOR_PACKAGES:
            if name in packages:
                plan.append(("vendor", name, packages[name]))
            else:
                print(f"[NidoOS APT] Note: optional package '{name}' not yet in {args.suite}/{args.arch} index.")

        if missing_required:
            raise RuntimeError(f"Required package(s) missing from {args.suite}/{args.arch}: {', '.join(missing_required)}")

        for bucket, name, rec in plan:
            print(f"  - {name:24s} {rec['Version']:16s} ({rec.get('Architecture', '?')}) -> {bucket}")

        if args.dry_run:
            print("[NidoOS APT] Dry-run verification succeeded.")
            return 0

        dist_dir = Path(args.dist_dir)
        native_dir = Path(args.native_dir)
        vendor_dir = Path(args.vendor_dir)
        for d in (dist_dir, native_dir, vendor_dir):
            d.mkdir(parents=True, exist_ok=True)
            for old in d.glob("*.deb"):
                old.unlink()

        signed_count = 0
        for bucket, name, rec in plan:
            filename = rec["Filename"].lstrip("/")
            expected_sha = rec["SHA256"].lower()
            deb_basename = Path(filename).name
            dest_dir = dist_dir if bucket == "dist" else vendor_dir
            dest_path = dest_dir / deb_basename
            actual_sha = _download_file(f"{apt_base}/{filename}", dest_path)
            if actual_sha != expected_sha:
                dest_path.unlink(missing_ok=True)
                raise RuntimeError(f"SHA-256 mismatch for {deb_basename}: expected {expected_sha}, got {actual_sha}")

            if bucket == "dist" and rec.get("Architecture") == args.arch:
                shutil.copy2(dest_path, native_dir / deb_basename)

            if name in SIGNED_MANIFEST_PKGS:
                ok_sig = verify_deb_embedded_manifest(dest_path, name, keyring_gpg)
                if ok_sig:
                    signed_count += 1
                elif args.require_signed_manifests:
                    raise RuntimeError(
                        f"{deb_basename}: missing required detached GPG manifest signature ({name}.sha256.asc)"
                    )

        print(
            f"[NidoOS APT] Downloaded & SHA-256 verified {len(plan)} packages "
            f"({signed_count}/{len(SIGNED_MANIFEST_PKGS)} core integrity manifests GPG-verified)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
