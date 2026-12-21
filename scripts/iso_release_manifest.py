#!/usr/bin/env python3
"""Deterministic release manifest and atomic latest.json pointer helper for NidoOS ISOs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_ARCHES = ("amd64", "arm64")
RELEASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
RESERVED_IDS = {"latest", "staging", "candidates"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_release_id(release_id: str) -> str:
    """Validate an immutable release identifier (path-traversal and reserved-name safe)."""
    if not release_id:
        raise ValueError("release_id must not be empty")
    if "/" in release_id or "\\" in release_id or ".." in release_id:
        raise ValueError(f"release_id contains forbidden path characters: {release_id!r}")
    if release_id.lower() in RESERVED_IDS:
        raise ValueError(f"release_id uses reserved name: {release_id!r}")
    if not RELEASE_ID_RE.fullmatch(release_id):
        raise ValueError(
            f"release_id {release_id!r} must match {RELEASE_ID_RE.pattern} (2-64 chars, alphanumeric start)"
        )
    return release_id


def _clean_prefix(prefix: str) -> str:
    cleaned = prefix.strip().strip("/")
    if not cleaned or ".." in cleaned.split("/"):
        raise ValueError(f"Invalid CDN prefix: {prefix!r}")
    return cleaned


def _join_url(public_base: str, rel_path: str) -> str:
    base = public_base.strip().rstrip("/")
    if not base:
        return ""
    return f"{base}/{rel_path.lstrip('/')}"


def _validate_sha256(value: object, label: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise ValueError(f"Invalid SHA-256 digest for {label}: {value!r}")
    return value


def _load_arch_metadata(meta_dir: Path) -> dict[str, dict[str, object]]:
    artifacts_meta: dict[str, dict[str, object]] = {}
    for arch in EXPECTED_ARCHES:
        json_path = meta_dir / f"NidoOS-desktop-{arch}.json"
        if not json_path.is_file():
            continue
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if data.get("arch") != arch:
            raise ValueError(f"{json_path}: expected arch={arch!r}, got {data.get('arch')!r}")
        expected_filename = f"NidoOS-desktop-{arch}.iso"
        if data.get("filename") != expected_filename:
            raise ValueError(f"{json_path}: expected filename={expected_filename!r}, got {data.get('filename')!r}")
        sha256 = _validate_sha256(data.get("sha256"), f"{json_path}.sha256")
        size_bytes = data.get("size_bytes")
        if not isinstance(size_bytes, int) or isinstance(size_bytes, bool) or size_bytes <= 0:
            raise ValueError(f"{json_path}: size_bytes must be a positive integer, got {size_bytes!r}")
        entry: dict[str, object] = {
            "arch": arch,
            "filename": expected_filename,
            "sha256": sha256,
            "size_bytes": size_bytes,
        }
        pkg_mf_name = data.get("package_manifest_filename")
        if pkg_mf_name is not None:
            expected_mf_name = f"NidoOS-desktop-{arch}.manifest"
            if pkg_mf_name != expected_mf_name:
                raise ValueError(
                    f"{json_path}: expected package_manifest_filename={expected_mf_name!r}, got {pkg_mf_name!r}"
                )
            entry["package_manifest_filename"] = expected_mf_name
            entry["package_manifest_sha256"] = _validate_sha256(
                data.get("package_manifest_sha256"), f"{json_path}.package_manifest_sha256"
            )
            pkg_count = data.get("package_count")
            if pkg_count is not None:
                if not isinstance(pkg_count, int) or isinstance(pkg_count, bool) or pkg_count <= 0:
                    raise ValueError(f"{json_path}: package_count must be a positive integer, got {pkg_count!r}")
                entry["package_count"] = pkg_count
        artifacts_meta[arch] = entry
    return artifacts_meta


def build_manifest(
    *,
    release_id: str,
    version: str,
    ubuntu_version: str,
    commit_sha: str,
    build_run_id: str,
    prefix: str,
    public_base: str,
    meta_dir: Path,
    out_manifest: Path,
    out_sums: Path,
    require_dual_arch: bool = False,
) -> dict[str, object]:
    validate_release_id(release_id)
    clean_prefix = _clean_prefix(prefix)
    raw_meta = _load_arch_metadata(meta_dir)
    if not raw_meta:
        raise ValueError(f"No NidoOS-desktop-{{amd64,arm64}}.json metadata files found in {meta_dir}")
    complete_dual_arch = all(a in raw_meta for a in EXPECTED_ARCHES)
    if require_dual_arch and not complete_dual_arch:
        missing = [a for a in EXPECTED_ARCHES if a not in raw_meta]
        raise ValueError(f"Dual-arch release required, missing architecture metadata: {', '.join(missing)}")

    sums_lines: list[str] = []
    artifacts: dict[str, dict[str, object]] = {}
    for arch in sorted(raw_meta, key=lambda a: raw_meta[a]["filename"]):  # type: ignore[arg-type]
        entry = raw_meta[arch]
        filename = str(entry["filename"])
        sha256 = str(entry["sha256"])
        size_bytes = int(entry["size_bytes"])  # type: ignore[arg-type]
        rel_path = f"{clean_prefix}/{filename}"
        sums_lines.append(f"{sha256}  {filename}\n")
        art_obj: dict[str, object] = {
            "filename": filename,
            "path": rel_path,
            "url": _join_url(public_base, rel_path),
            "sha256": sha256,
            "size_bytes": size_bytes,
        }
        if "package_manifest_filename" in entry:
            mf_name = str(entry["package_manifest_filename"])
            mf_rel = f"{clean_prefix}/{mf_name}"
            art_obj["package_manifest_filename"] = mf_name
            art_obj["package_manifest_path"] = mf_rel
            art_obj["package_manifest_url"] = _join_url(public_base, mf_rel)
            art_obj["package_manifest_sha256"] = str(entry["package_manifest_sha256"])
            if "package_count" in entry:
                art_obj["package_count"] = int(entry["package_count"])  # type: ignore[arg-type]
        artifacts[arch] = art_obj

    sums_text = "".join(sums_lines)
    sums_bytes = sums_text.encode("utf-8")
    out_sums.parent.mkdir(parents=True, exist_ok=True)
    out_sums.write_bytes(sums_bytes)

    checksums_path = f"{clean_prefix}/SHA256SUMS.txt"
    checksums_sha256 = hashlib.sha256(sums_bytes).hexdigest()

    manifest: dict[str, object] = {
        "schema_version": 1,
        "release_id": release_id,
        "version": version,
        "ubuntu_version": ubuntu_version,
        "commit_sha": commit_sha,
        "build_run_id": str(build_run_id),
        "published_at": utc_now_iso(),
        "prefix": clean_prefix,
        "complete_dual_arch": complete_dual_arch,
        "checksums_path": checksums_path,
        "checksums_url": _join_url(public_base, checksums_path),
        "checksums_sha256": checksums_sha256,
        "artifacts": artifacts,
    }

    out_manifest.parent.mkdir(parents=True, exist_ok=True)
    out_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def build_pointer(
    *,
    manifest_path: Path,
    out_pointer: Path,
    public_base: str = "",
    previous_pointer_path: Path | None = None,
) -> dict[str, object]:
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    release_id = validate_release_id(str(manifest.get("release_id", "")))
    prefix = _clean_prefix(str(manifest.get("prefix", "")))
    if not prefix.startswith("releases/") or prefix == "latest" or prefix.startswith("latest/"):
        raise ValueError(f"Pointer target must use an immutable releases/<id> prefix, got {prefix!r}")
    if manifest.get("complete_dual_arch") is not True:
        raise ValueError("Cannot build latest.json pointer from an incomplete non-dual-arch manifest")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict):
        raise ValueError("Manifest missing artifacts mapping")
    for arch in EXPECTED_ARCHES:
        art = artifacts.get(arch)
        if not isinstance(art, dict):
            raise ValueError(f"Manifest missing required arch {arch!r} for atomic latest promotion")
        art_path = str(art.get("path", ""))
        if not art_path.startswith("releases/") or art_path.startswith("latest/"):
            raise ValueError(f"Artifact {arch} path must point under releases/, got {art_path!r}")
        _validate_sha256(art.get("sha256"), f"artifacts.{arch}.sha256")
        size_bytes = art.get("size_bytes")
        if not isinstance(size_bytes, int) or isinstance(size_bytes, bool) or size_bytes <= 0:
            raise ValueError(f"Artifact {arch} size_bytes must be > 0, got {size_bytes!r}")

    _validate_sha256(manifest.get("checksums_sha256"), "checksums_sha256")
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
    manifest_rel_path = f"{prefix}/release-manifest.json"
    checksums_rel_path = str(manifest.get("checksums_path", f"{prefix}/SHA256SUMS.txt"))
    manifest_url = _join_url(public_base, manifest_rel_path) if public_base else ""
    if not manifest_url:
        sample_url = str(artifacts["amd64"].get("url", ""))
        if sample_url.endswith(f"/{artifacts['amd64']['filename']}"):
            inferred_base = sample_url[: -len(f"/{prefix}/{artifacts['amd64']['filename']}")]
            if inferred_base:
                manifest_url = _join_url(inferred_base, manifest_rel_path)

    previous_release_id: str | None = None
    if previous_pointer_path is not None and previous_pointer_path.is_file():
        try:
            prev = json.loads(previous_pointer_path.read_text(encoding="utf-8"))
            prev_id = prev.get("release_id")
            if isinstance(prev_id, str) and prev_id:
                previous_release_id = prev_id
        except (json.JSONDecodeError, OSError):
            previous_release_id = None

    pointer: dict[str, object] = {
        "schema_version": 1,
        "channel": "latest",
        "release_id": release_id,
        "version": manifest.get("version", ""),
        "ubuntu_version": manifest.get("ubuntu_version", ""),
        "commit_sha": manifest.get("commit_sha", ""),
        "build_run_id": str(manifest.get("build_run_id", "")),
        "promoted_at": utc_now_iso(),
        "previous_release_id": previous_release_id,
        "prefix": prefix,
        "manifest_path": manifest_rel_path,
        "manifest_url": manifest_url,
        "manifest_sha256": manifest_sha256,
        "checksums_path": checksums_rel_path,
        "checksums_url": manifest.get("checksums_url", ""),
        "checksums_sha256": manifest["checksums_sha256"],
        "artifacts": artifacts,
    }

    out_pointer.parent.mkdir(parents=True, exist_ok=True)
    out_pointer.write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")
    return pointer


def verify_sums(*, sums_path: Path, manifest_path: Path, require_dual_arch: bool = False) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        raise ValueError("Manifest contains no artifacts")

    if require_dual_arch:
        if manifest.get("complete_dual_arch") is not True or not all(a in artifacts for a in EXPECTED_ARCHES):
            raise ValueError("Manifest is not complete_dual_arch across both amd64 and arm64")

    parsed: dict[str, str] = {}
    for raw_line in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"Malformed SHA256SUMS line: {raw_line!r}")
        digest, filename = parts
        _validate_sha256(digest, filename)
        if filename in parsed:
            raise ValueError(f"Duplicate filename in SHA256SUMS.txt: {filename}")
        parsed[filename] = digest

    expected: dict[str, str] = {}
    for arch, art in artifacts.items():
        if not isinstance(art, dict):
            raise ValueError(f"Invalid artifact entry for {arch}")
        filename = str(art.get("filename", ""))
        digest = _validate_sha256(art.get("sha256"), f"manifest.{arch}.sha256")
        expected[filename] = digest

    if parsed != expected:
        raise ValueError(f"SHA256SUMS mismatch vs manifest: sums={parsed!r}, manifest={expected!r}")


def verify_pointer(
    *,
    pointer_path: Path,
    manifest_path: Path,
    expected_release_id: str | None = None,
    expected_prefix: str | None = None,
) -> None:
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))

    if not isinstance(manifest, dict) or not isinstance(pointer, dict):
        raise ValueError("Pointer and manifest must be JSON objects")
    if manifest.get("complete_dual_arch") is not True:
        raise ValueError("Manifest is not complete_dual_arch")

    rel_id = validate_release_id(str(manifest.get("release_id", "")))
    prefix = _clean_prefix(str(manifest.get("prefix", "")))
    if expected_release_id is not None and rel_id != expected_release_id:
        raise ValueError(f"Manifest release_id mismatch: {rel_id!r} != {expected_release_id!r}")
    if expected_prefix is not None and prefix != _clean_prefix(expected_prefix):
        raise ValueError(f"Manifest prefix mismatch: {prefix!r} != {expected_prefix!r}")
    if not prefix.startswith("releases/") or prefix == "latest" or prefix.startswith("latest/"):
        raise ValueError(f"Pointer prefix must be under releases/, got {prefix!r}")

    if pointer.get("channel") != "latest":
        raise ValueError(f"Pointer channel must be 'latest', got {pointer.get('channel')!r}")
    if pointer.get("release_id") != rel_id:
        raise ValueError(f"Pointer release_id mismatch: {pointer.get('release_id')!r} != {rel_id!r}")
    if pointer.get("prefix") != prefix:
        raise ValueError(f"Pointer prefix mismatch: {pointer.get('prefix')!r} != {prefix!r}")

    expected_manifest_path = f"{prefix}/release-manifest.json"
    if pointer.get("manifest_path") != expected_manifest_path:
        raise ValueError(
            f"Pointer manifest_path mismatch: {pointer.get('manifest_path')!r} != {expected_manifest_path!r}"
        )
    expected_manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    if pointer.get("manifest_sha256") != expected_manifest_sha:
        raise ValueError(
            f"Pointer manifest_sha256 mismatch: {pointer.get('manifest_sha256')!r} != {expected_manifest_sha!r}"
        )
    if pointer.get("checksums_sha256") != manifest.get("checksums_sha256"):
        raise ValueError("Pointer checksums_sha256 does not match manifest")

    ptr_artifacts = pointer.get("artifacts")
    man_artifacts = manifest.get("artifacts")
    if not isinstance(ptr_artifacts, dict) or not all(a in ptr_artifacts for a in EXPECTED_ARCHES):
        raise ValueError(f"Pointer missing required dual-arch artifacts: {ptr_artifacts!r}")
    if ptr_artifacts != man_artifacts:
        raise ValueError("Pointer artifacts do not match release manifest artifacts")


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage NidoOS ISO release manifests and latest.json pointer.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-id", help="Validate an immutable release_id.")
    p_val.add_argument("release_id")

    p_man = sub.add_parser("build-manifest", help="Build release-manifest.json and SHA256SUMS.txt.")
    p_man.add_argument("--release-id", required=True)
    p_man.add_argument("--version", required=True)
    p_man.add_argument("--ubuntu-version", required=True)
    p_man.add_argument("--commit-sha", required=True)
    p_man.add_argument("--run-id", required=True)
    p_man.add_argument("--prefix", required=True)
    p_man.add_argument("--public-base", default="")
    p_man.add_argument("--meta-dir", required=True, type=Path)
    p_man.add_argument("--out-manifest", required=True, type=Path)
    p_man.add_argument("--out-sums", required=True, type=Path)
    p_man.add_argument("--require-dual-arch", action="store_true")

    p_ptr = sub.add_parser("build-pointer", help="Build single atomic latest.json pointer.")
    p_ptr.add_argument("--manifest", required=True, type=Path)
    p_ptr.add_argument("--out-pointer", required=True, type=Path)
    p_ptr.add_argument("--public-base", default="")
    p_ptr.add_argument("--previous-pointer", type=Path, default=None)

    p_ver = sub.add_parser("verify-sums", help="Verify SHA256SUMS.txt matches release-manifest.json.")
    p_ver.add_argument("--sums", required=True, type=Path)
    p_ver.add_argument("--manifest", required=True, type=Path)
    p_ver.add_argument("--require-dual-arch", action="store_true")

    p_vptr = sub.add_parser("verify-pointer", help="Verify latest.json pointer matches release-manifest.json.")
    p_vptr.add_argument("--pointer", required=True, type=Path)
    p_vptr.add_argument("--manifest", required=True, type=Path)
    p_vptr.add_argument("--expected-release-id", default=None)
    p_vptr.add_argument("--expected-prefix", default=None)

    args = parser.parse_args()
    try:
        if args.cmd == "validate-id":
            print(validate_release_id(args.release_id))
            return 0
        if args.cmd == "build-manifest":
            build_manifest(
                release_id=args.release_id,
                version=args.version,
                ubuntu_version=args.ubuntu_version,
                commit_sha=args.commit_sha,
                build_run_id=args.run_id,
                prefix=args.prefix,
                public_base=args.public_base,
                meta_dir=args.meta_dir,
                out_manifest=args.out_manifest,
                out_sums=args.out_sums,
                require_dual_arch=args.require_dual_arch,
            )
            return 0
        if args.cmd == "build-pointer":
            build_pointer(
                manifest_path=args.manifest,
                out_pointer=args.out_pointer,
                public_base=args.public_base,
                previous_pointer_path=args.previous_pointer,
            )
            return 0
        if args.cmd == "verify-sums":
            verify_sums(
                sums_path=args.sums,
                manifest_path=args.manifest,
                require_dual_arch=args.require_dual_arch,
            )
            return 0
        if args.cmd == "verify-pointer":
            verify_pointer(
                pointer_path=args.pointer,
                manifest_path=args.manifest,
                expected_release_id=args.expected_release_id,
                expected_prefix=args.expected_prefix,
            )
            return 0
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
