#!/usr/bin/env python3
"""Prune unwanted pre-seeded Ubuntu snaps from ISO base and live SquashFS layers.

Removes Ubuntu App Center (snap-store), desktop-security-center, Firefox Snap,
Thunderbird Snap, snapd-desktop-integration, prompting-client, and
firmware-updater from ``/var/lib/snapd/seed/`` and cleans any residual pre-seed
artifacts while preserving ``snapd``, ``bare``, ``core*``, and the Live
Installer (``ubuntu-desktop-bootstrap``).

When ``--prune-unused-runtimes`` is enabled, inspects the actual
``meta/snap.yaml`` inside every kept ``.snap`` archive (via ``unsquashfs``) and
also prunes desktop content/runtime snaps (``gnome-*``, ``mesa-*``,
``gtk-common-themes``, etc.) that are NOT referenced by any remaining kept snap
via ``base:``, ``plugs.*.default-provider``, or matching ``content`` slots.

For layered Casper Live ISOs, ``--stash-runtimes`` + ``--restore-needed-from-stash``
guarantees that if a future ``ubuntu-desktop-bootstrap`` release ever starts
plugging a desktop content runtime, only the exact required runtime snap(s) are
restored strictly into ``minimal.standard.live.squashfs`` while keeping the
installed OS (``minimal.squashfs``) lean.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Any, Callable

UNWANTED_SNAPS: tuple[str, ...] = (
    "snap-store",
    "desktop-security-center",
    "firefox",
    "thunderbird",
    "snapd-desktop-integration",
    "prompting-client",
    "firmware-updater",
)

RUNTIME_SNAP_PREFIXES: tuple[str, ...] = (
    "gnome-",
    "mesa-",
    "gtk-common-themes",
    "icon-themes",
    "sound-themes",
    "kde-frameworks-",
    "kf5-",
    "kf6-",
)

SQUASHFS_MAGICS: tuple[bytes, ...] = (b"hsqs", b"sqsh")

SNAPD_WHITEOUT_PREFIXES: tuple[str, ...] = (
    "var/lib/snapd/state.json",
    "var/lib/snapd/snaps",
    "var/lib/snapd/assertions",
    "var/lib/snapd/apparmor/profiles",
    "var/lib/snapd/seccomp/bpf",
    "var/lib/snapd/mount",
    "var/lib/snapd/cookie",
    "var/lib/snapd/sequence",
    "var/lib/snapd/inhibit",
    "var/lib/snapd/desktop/applications",
    "var/lib/snapd/dbus-1/services",
    "var/lib/snapd/dbus-1/system-services",
    "snap",
    "etc/systemd/system",
    "etc/systemd/user",
    "etc/udev/rules.d",
)

MetaReader = Callable[[Path], dict[str, Any] | None]


def is_runtime_content_snap(name: str) -> bool:
    """Return True if ``name`` is a shared desktop runtime/content snap."""
    return any(name == pref or name.startswith(pref) for pref in RUNTIME_SNAP_PREFIXES)


def _is_core_anchor_snap(name: str) -> bool:
    return name in ("bare", "snapd") or name.startswith("core")


def _systemd_escape_snap(name: str) -> str:
    return name.replace("-", r"\x2d")


def _is_whiteout(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISCHR(st.st_mode) and st.st_rdev == 0


def _unlink_if_exists(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISCHR(st.st_mode) and st.st_rdev == 0:
        return False
    if stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode):
        shutil.rmtree(path)
        return True
    path.unlink()
    return True


def _hardlink_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _strip_yaml_scalar(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1]
    return s


def parse_snap_meta_yaml(text: str) -> dict[str, Any]:
    """Parse key dependency fields from a snap's ``meta/snap.yaml`` (stdlib-only).

    Extracts ``name``, ``base``, ``type``, ``confinement``,
    ``default_providers`` (from top-level ``plugs``), ``plug_contents``
    (content tags plugged), and ``slot_contents`` (content tags provided).
    """
    meta: dict[str, Any] = {
        "name": "",
        "base": "",
        "type": "",
        "confinement": "",
        "default_providers": set(),
        "plug_contents": set(),
        "slot_contents": set(),
    }

    section: str | None = None
    item_name: str | None = None
    item_indent: int = -1
    item_props: dict[str, str] = {}
    skip_block_indent: int | None = None
    in_single_quote = False

    def _flush_item() -> None:
        nonlocal item_name, item_props
        if not item_name or section not in ("plugs", "slots"):
            item_name = None
            item_props = {}
            return
        iface = item_props.get("interface", "")
        content_tag = item_props.get("content", "")
        default_prov = item_props.get("default-provider", "")
        if section == "plugs":
            if default_prov:
                # Strip optional ":channel" suffix (e.g. "gnome-46-2404:stable")
                meta["default_providers"].add(default_prov.split(":", 1)[0].strip())
            if iface == "content":
                meta["plug_contents"].add(content_tag or item_name)
        elif section == "slots":
            if iface == "content":
                meta["slot_contents"].add(content_tag or item_name)
        item_name = None
        item_props = {}

    for raw_line in text.splitlines():
        if in_single_quote:
            # YAML single-quoted multiline scalar ends at an unescaped single quote
            stripped_q = raw_line.replace("''", "")
            if "'" in stripped_q:
                in_single_quote = False
            continue

        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))

        if skip_block_indent is not None:
            if indent > skip_block_indent:
                continue
            skip_block_indent = None

        if indent == 0:
            _flush_item()
            section = None
            if ":" not in stripped:
                continue
            k, v = stripped.split(":", 1)
            k = k.strip()
            v_strip = v.strip()
            if v_strip in ("|", "|-", "|+", ">", ">-", ">+"):
                skip_block_indent = 0
                continue
            if v_strip.startswith("'") and not (len(v_strip) >= 2 and v_strip.replace("''", "").endswith("'")):
                in_single_quote = True
                continue
            if k in ("name", "base", "type", "confinement"):
                meta[k] = _strip_yaml_scalar(v_strip)
            elif k in ("plugs", "slots") and not v_strip:
                section = k
                item_indent = -1
            continue

        if section not in ("plugs", "slots"):
            continue

        if stripped.startswith("-"):
            continue

        if ":" not in stripped:
            continue

        k, v = stripped.split(":", 1)
        k = k.strip()
        v_strip = v.strip()

        if item_indent < 0 or indent <= item_indent:
            _flush_item()
            item_name = k
            item_indent = indent
            item_props = {}
            if v_strip in ("|", "|-", "|+", ">", ">-", ">+"):
                skip_block_indent = indent
            continue

        # Nested property inside current plug/slot entry
        if indent > item_indent:
            if v_strip in ("|", "|-", "|+", ">", ">-", ">+"):
                skip_block_indent = indent
                continue
            if k in ("interface", "content", "default-provider") and v_strip:
                item_props[k] = _strip_yaml_scalar(v_strip)

    _flush_item()
    return meta


def _is_squashfs_file(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    return magic in SQUASHFS_MAGICS


def read_snap_meta_from_file(snap_path: Path) -> dict[str, Any] | None:
    """Read and parse ``meta/snap.yaml`` from a SquashFS ``.snap`` file.

    Returns ``None`` for synthetic/non-SquashFS placeholder files (e.g. unit
    test fixtures). Raises ``ValueError`` if ``snap_path`` IS a real SquashFS
    archive but ``unsquashfs`` is unavailable or fails to extract
    ``meta/snap.yaml``.
    """
    if not snap_path.is_file() or _is_whiteout(snap_path):
        return None
    if not _is_squashfs_file(snap_path):
        return None
    unsquashfs = shutil.which("unsquashfs")
    if not unsquashfs:
        raise ValueError(f"Cannot inspect real snap archive {snap_path}: 'unsquashfs' not found in PATH")
    res = subprocess.run(
        [unsquashfs, "-cat", str(snap_path), "meta/snap.yaml"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise ValueError(
            f"Failed to read meta/snap.yaml from {snap_path} (rc={res.returncode}): {res.stderr.strip()}"
        )
    return parse_snap_meta_yaml(res.stdout)


def parse_seed_yaml(text: str) -> list[list[tuple[str, str]]]:
    """Parse Canonical snap ``seed.yaml`` into ordered list of key/value pairs per snap.

    Supports both multiline (``  -\\n    name: core24``) and inline
    (``  - name: core24``) list item styles without third-party YAML packages.
    """
    entries: list[list[tuple[str, str]]] = []
    in_snaps = False
    current: list[tuple[str, str]] | None = None

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not in_snaps:
            if stripped == "snaps:":
                in_snaps = True
                continue
            raise ValueError(f"Unsupported top-level seed.yaml line before 'snaps:': {raw_line!r}")

        if not raw_line.startswith((" ", "\t")) and stripped.endswith(":"):
            raise ValueError(f"Unsupported extra top-level section in seed.yaml: {raw_line!r}")

        if stripped == "-":
            if current is not None:
                if not current:
                    raise ValueError("Empty snap stanza in seed.yaml")
                entries.append(current)
            current = []
            continue

        if stripped.startswith("- "):
            if current is not None:
                if not current:
                    raise ValueError("Empty snap stanza in seed.yaml")
                entries.append(current)
            rest = stripped[2:].strip()
            if ":" not in rest:
                raise ValueError(f"Malformed inline seed.yaml entry: {raw_line!r}")
            k, v = rest.split(":", 1)
            current = [(k.strip(), v.strip())]
            continue

        if current is None:
            raise ValueError(f"Unexpected seed.yaml field outside snap stanza: {raw_line!r}")
        if ":" not in stripped:
            raise ValueError(f"Malformed seed.yaml field: {raw_line!r}")
        k, v = stripped.split(":", 1)
        current.append((k.strip(), v.strip()))

    if current is not None:
        if not current:
            raise ValueError("Empty trailing snap stanza in seed.yaml")
        entries.append(current)

    if not in_snaps or not entries:
        raise ValueError("seed.yaml missing 'snaps:' list or contains no entries")

    for idx, entry in enumerate(entries):
        keys = {k for k, _ in entry}
        if "name" not in keys or "file" not in keys:
            raise ValueError(f"seed.yaml entry #{idx} missing required 'name' or 'file': {entry!r}")

    return entries


def _entry_get(entry: list[tuple[str, str]], key: str) -> str:
    for k, v in entry:
        if k == key:
            return v.strip().strip("'\"")
    return ""


def format_seed_yaml(entries: list[list[tuple[str, str]]]) -> str:
    lines = ["snaps:"]
    for entry in entries:
        lines.append("  -")
        for k, v in entry:
            lines.append(f"    {k}: {v}")
    return "\n".join(lines) + "\n"


def _dbus_service_belongs_to_unwanted(path: Path, unwanted: set[str]) -> bool:
    if not path.is_file() or path.is_symlink() or _is_whiteout(path):
        return False
    try:
        txt = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for name in unwanted:
        if f"X-Snap={name}" in txt or f"snap.{name}." in txt or f"snap run {name}" in txt:
            return True
    return False


def _collect_meta_for_entries(
    entries: list[list[tuple[str, str]]],
    seed_snaps_dir: Path,
    meta_reader: MetaReader | None = None,
) -> dict[str, dict[str, Any] | None]:
    reader = meta_reader or read_snap_meta_from_file
    out: dict[str, dict[str, Any] | None] = {}
    for entry in entries:
        name = _entry_get(entry, "name")
        fname = _entry_get(entry, "file")
        if not name or not fname:
            continue
        snap_path = seed_snaps_dir / fname
        if snap_path.is_file() and not _is_whiteout(snap_path):
            out[name] = reader(snap_path)
        else:
            out[name] = None
    return out


def compute_required_runtime_snaps(
    anchor_names: set[str],
    meta_by_name: dict[str, dict[str, Any] | None],
) -> tuple[set[str], bool]:
    """Compute transitive closure of snaps required by ``anchor_names``.

    Returns ``(required_names, inspectable_ok)``. If any non-core anchor snap
    lacks inspectable metadata (``meta is None``), returns ``(set(), False)``
    so callers fail-safe and avoid pruning runtimes blindly.
    """
    for anchor in anchor_names:
        if not _is_core_anchor_snap(anchor) and meta_by_name.get(anchor) is None:
            return set(), False

    content_providers: dict[str, set[str]] = {}
    for snap_name, meta in meta_by_name.items():
        if not meta:
            continue
        for tag in meta.get("slot_contents", ()):
            content_providers.setdefault(tag, set()).add(snap_name)

    required: set[str] = set(anchor_names)
    queue: deque[str] = deque(sorted(anchor_names))
    while queue:
        cur = queue.popleft()
        meta = meta_by_name.get(cur)
        if not meta:
            continue
        deps: set[str] = set()
        base = meta.get("base", "")
        if base:
            deps.add(base)
        deps.update(meta.get("default_providers", ()))
        for tag in meta.get("plug_contents", ()):
            deps.update(content_providers.get(tag, ()))
        for dep in sorted(deps):
            if dep and dep not in required:
                required.add(dep)
                queue.append(dep)
    return required, True


def compute_unused_runtime_snaps(
    kept_entries: list[list[tuple[str, str]]],
    seed_snaps_dir: Path,
    *,
    meta_reader: MetaReader | None = None,
) -> set[str]:
    """Return runtime/content snaps in ``kept_entries`` unused by any kept non-runtime snap."""
    kept_names = {_entry_get(e, "name") for e in kept_entries}
    runtime_candidates = {n for n in kept_names if is_runtime_content_snap(n)}
    if not runtime_candidates:
        return set()

    anchors = kept_names - runtime_candidates
    meta_by_name = _collect_meta_for_entries(kept_entries, seed_snaps_dir, meta_reader=meta_reader)
    required, inspectable_ok = compute_required_runtime_snaps(anchors, meta_by_name)
    if not inspectable_ok:
        return set()
    return runtime_candidates - required


def _validate_kept_entries(
    kept: list[list[tuple[str, str]]],
    seed_snaps_dir: Path,
    *,
    require_installer: bool,
    delta_only: bool,
    meta_reader: MetaReader | None = None,
) -> None:
    names = {_entry_get(e, "name") for e in kept}
    for req in ("snapd", "bare"):
        if req not in names:
            raise ValueError(f"Refusing to leave seed.yaml without required base snap {req!r}")
    if not any(n.startswith("core") for n in names):
        raise ValueError("Refusing to leave seed.yaml without a core* base snap")
    if require_installer and "ubuntu-desktop-bootstrap" not in names:
        raise ValueError("Refusing to leave live seed.yaml without 'ubuntu-desktop-bootstrap'")

    for e in kept:
        name = _entry_get(e, "name")
        fname = _entry_get(e, "file")
        if delta_only and name != "ubuntu-desktop-bootstrap":
            continue
        if not (seed_snaps_dir / fname).is_file():
            raise ValueError(f"Missing kept seed snap file: {seed_snaps_dir / fname}")

    if not delta_only:
        meta_by_name = _collect_meta_for_entries(kept, seed_snaps_dir, meta_reader=meta_reader)
        for name, meta in sorted(meta_by_name.items()):
            if not meta:
                continue
            base = meta.get("base", "")
            if base and base not in names:
                raise ValueError(f"Kept snap {name!r} requires base snap {base!r}, which is missing from seed.yaml")
            for prov in sorted(meta.get("default_providers", ())):
                if prov not in names:
                    raise ValueError(
                        f"Kept snap {name!r} plugs default-provider {prov!r}, which is missing from seed.yaml"
                    )


def _iter_unwanted_residual_paths(rootfs: Path, unwanted: set[str]) -> list[Path]:
    found: list[Path] = []

    def add_glob(parent: Path, pattern: str) -> None:
        if not parent.is_dir() or parent.is_symlink():
            return
        for p in sorted(parent.glob(pattern)):
            if not _is_whiteout(p):
                found.append(p)

    for name in sorted(unwanted):
        esc = _systemd_escape_snap(name)
        add_glob(rootfs / "var/lib/snapd/seed/snaps", f"{name}_*.snap")
        add_glob(rootfs / "var/lib/snapd/seed/assertions", f"{name}_*.assert")
        add_glob(rootfs / "var/lib/snapd/snaps", f"{name}_*.snap")
        add_glob(rootfs / "var/lib/snapd/desktop/applications", f"{name}_*.desktop")
        add_glob(rootfs / "var/lib/snapd/apparmor/profiles", f"snap.{name}.*")
        add_glob(rootfs / "var/lib/snapd/apparmor/profiles", f"snap-update-ns.{name}")
        add_glob(rootfs / "var/lib/snapd/seccomp/bpf", f"snap.{name}.*")
        add_glob(rootfs / "var/lib/snapd/mount", f"snap.{name}.*")
        add_glob(rootfs / "var/lib/snapd/cookie", f"snap.{name}")
        add_glob(rootfs / "var/lib/snapd/sequence", f"{name}.json")
        add_glob(rootfs / "var/lib/snapd/inhibit", f"{name}.lock")
        add_glob(rootfs / "var/snap", name)
        add_glob(rootfs / "snap", name)
        add_glob(rootfs / "snap/bin", name)
        add_glob(rootfs / "snap/bin", f"{name}.*")
        add_glob(rootfs / "etc/udev/rules.d", f"70-snap.{name}.rules")
        add_glob(rootfs / "etc/systemd/user", f"snap.{name}.*")
        add_glob(rootfs / "etc/systemd/user", f"*.wants/snap.{name}.*")
        add_glob(rootfs / "etc/systemd/system", f"snap-{esc}-*.mount")
        add_glob(rootfs / "etc/systemd/system", f"*.wants/snap-{esc}-*.mount")
        add_glob(rootfs / "etc/systemd/system", f"snap.{name}.*")
        add_glob(rootfs / "etc/systemd/system", f"*.wants/snap.{name}.*")

    for dbus_rel in ("var/lib/snapd/dbus-1/services", "var/lib/snapd/dbus-1/system-services"):
        dbus_dir = rootfs / dbus_rel
        if dbus_dir.is_dir() and not dbus_dir.is_symlink():
            for svc in sorted(dbus_dir.glob("*.service")):
                if _dbus_service_belongs_to_unwanted(svc, unwanted):
                    found.append(svc)

    # Deduplicate while preserving order
    unique: list[Path] = []
    seen: set[Path] = set()
    for p in found:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def stash_runtime_snaps(base_rootfs: Path, stash_dir: Path) -> list[str]:
    """Stash runtime content snaps from ``base_rootfs`` before base pruning.

    Uses hardlinks when on the same filesystem (0 extra bytes) so layered Live
    ISO builds can restore any runtime snap if ``ubuntu-desktop-bootstrap``
    declares a dependency on it.
    """
    seed_yaml = base_rootfs / "var/lib/snapd/seed/seed.yaml"
    seed_snaps = base_rootfs / "var/lib/snapd/seed/snaps"
    seed_asserts = base_rootfs / "var/lib/snapd/seed/assertions"
    if not seed_yaml.is_file() or _is_whiteout(seed_yaml):
        return []

    entries = parse_seed_yaml(seed_yaml.read_text(encoding="utf-8"))
    stashed_entries: list[list[tuple[str, str]]] = []
    stashed_names: list[str] = []

    if stash_dir.exists():
        shutil.rmtree(stash_dir)

    for entry in entries:
        name = _entry_get(entry, "name")
        fname = _entry_get(entry, "file")
        if not is_runtime_content_snap(name) or not fname:
            continue
        snap_src = seed_snaps / fname
        if not snap_src.is_file() or _is_whiteout(snap_src):
            continue
        _hardlink_or_copy(snap_src, stash_dir / "snaps" / fname)
        if seed_asserts.is_dir():
            for a_file in sorted(seed_asserts.glob(f"{name}_*.assert")):
                if a_file.is_file() and not _is_whiteout(a_file):
                    _hardlink_or_copy(a_file, stash_dir / "assertions" / a_file.name)
        stashed_entries.append(entry)
        stashed_names.append(name)

    if stashed_entries:
        stash_dir.mkdir(parents=True, exist_ok=True)
        (stash_dir / "seed.yaml").write_text(format_seed_yaml(stashed_entries), encoding="utf-8")

    return stashed_names


def restore_needed_from_stash(
    rootfs: Path,
    stash_dir: Path,
    *,
    unwanted: set[str] | None = None,
    require_installer: bool = True,
    meta_reader: MetaReader | None = None,
) -> list[str]:
    """Restore ONLY stashed runtime snaps actually required by kept snaps in ``rootfs``."""
    stash_seed_yaml = stash_dir / "seed.yaml"
    seed_yaml = rootfs / "var/lib/snapd/seed/seed.yaml"
    seed_snaps = rootfs / "var/lib/snapd/seed/snaps"
    seed_asserts = rootfs / "var/lib/snapd/seed/assertions"

    if not stash_seed_yaml.is_file() or not seed_yaml.is_file() or _is_whiteout(seed_yaml):
        return []

    drop = set(UNWANTED_SNAPS) if unwanted is None else set(unwanted)
    cur_entries = parse_seed_yaml(seed_yaml.read_text(encoding="utf-8"))
    stash_entries = parse_seed_yaml(stash_seed_yaml.read_text(encoding="utf-8"))

    # Inspect non-unwanted, non-runtime snaps in target rootfs + stashed runtime snaps
    live_non_runtime = [
        e for e in cur_entries
        if _entry_get(e, "name") not in drop and not is_runtime_content_snap(_entry_get(e, "name"))
    ]
    anchors = {_entry_get(e, "name") for e in live_non_runtime}
    if require_installer and "ubuntu-desktop-bootstrap" not in anchors:
        raise ValueError("Refusing stash restore without 'ubuntu-desktop-bootstrap' in live seed.yaml")

    meta_by_name = _collect_meta_for_entries(live_non_runtime, seed_snaps, meta_reader=meta_reader)
    stash_meta = _collect_meta_for_entries(stash_entries, stash_dir / "snaps", meta_reader=meta_reader)
    combined_meta = dict(stash_meta)
    combined_meta.update(meta_by_name)

    required, inspectable_ok = compute_required_runtime_snaps(anchors, combined_meta)
    stash_by_name = {_entry_get(e, "name"): e for e in stash_entries}
    if not inspectable_ok:
        # Fail-safe: if a non-core live snap couldn't be inspected, restore all stashed runtimes
        needed_names = sorted(stash_by_name.keys())
    else:
        needed_names = sorted(n for n in stash_by_name if n in required)

    if not needed_names:
        return []

    cur_names = {_entry_get(e, "name") for e in cur_entries}
    restored: list[str] = []
    for name in needed_names:
        entry = stash_by_name[name]
        fname = _entry_get(entry, "file")
        src_snap = stash_dir / "snaps" / fname
        if not src_snap.is_file():
            raise ValueError(f"Required stashed runtime snap missing: {src_snap}")
        dst_snap = seed_snaps / fname
        dst_snap.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_snap, dst_snap)
        stash_assert_dir = stash_dir / "assertions"
        if stash_assert_dir.is_dir():
            for a_file in sorted(stash_assert_dir.glob(f"{name}_*.assert")):
                if a_file.is_file():
                    dst_a = seed_asserts / a_file.name
                    dst_a.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(a_file, dst_a)
        if name not in cur_names:
            cur_entries.append(entry)
            cur_names.add(name)
        restored.append(name)

    seed_yaml.write_text(format_seed_yaml(cur_entries), encoding="utf-8")
    return restored


def prune_rootfs(
    rootfs: Path,
    *,
    unwanted: set[str] | None = None,
    require_installer: bool = False,
    delta_only: bool = False,
    reset_state: bool = False,
    prune_unused_runtimes: bool = False,
    meta_reader: MetaReader | None = None,
) -> tuple[list[str], int]:
    drop = set(UNWANTED_SNAPS) if unwanted is None else set(unwanted)
    seed_yaml = rootfs / "var/lib/snapd/seed/seed.yaml"
    seed_snaps = rootfs / "var/lib/snapd/seed/snaps"
    removed_names: list[str] = []
    deleted_count = 0

    if seed_yaml.is_file() and not _is_whiteout(seed_yaml):
        entries = parse_seed_yaml(seed_yaml.read_text(encoding="utf-8"))
        kept: list[list[tuple[str, str]]] = []
        for entry in entries:
            name = _entry_get(entry, "name")
            if name in drop:
                removed_names.append(name)
                fname = _entry_get(entry, "file")
                if fname and _unlink_if_exists(seed_snaps / fname):
                    deleted_count += 1
            else:
                kept.append(entry)

        if prune_unused_runtimes and not delta_only:
            unused_runtimes = compute_unused_runtime_snaps(kept, seed_snaps, meta_reader=meta_reader)
            if unused_runtimes:
                drop |= unused_runtimes
                final_kept: list[list[tuple[str, str]]] = []
                for entry in kept:
                    name = _entry_get(entry, "name")
                    if name in unused_runtimes:
                        removed_names.append(name)
                        fname = _entry_get(entry, "file")
                        if fname and _unlink_if_exists(seed_snaps / fname):
                            deleted_count += 1
                    else:
                        final_kept.append(entry)
                kept = final_kept

        _validate_kept_entries(
            kept,
            seed_snaps,
            require_installer=require_installer,
            delta_only=delta_only,
            meta_reader=meta_reader,
        )
        seed_yaml.write_text(format_seed_yaml(kept), encoding="utf-8")

    for p in _iter_unwanted_residual_paths(rootfs, drop):
        if _unlink_if_exists(p):
            deleted_count += 1

    mime_cache = rootfs / "var/lib/snapd/desktop/applications/mimeinfo.cache"
    if _unlink_if_exists(mime_cache):
        deleted_count += 1

    if reset_state:
        if _unlink_if_exists(rootfs / "var/lib/snapd/state.json"):
            deleted_count += 1

    return removed_names, deleted_count


def verify_rootfs(
    rootfs: Path,
    *,
    unwanted: set[str] | None = None,
    require_installer: bool = False,
    delta_only: bool = False,
    verify_no_unused_runtimes: bool = False,
    meta_reader: MetaReader | None = None,
) -> None:
    drop = set(UNWANTED_SNAPS) if unwanted is None else set(unwanted)
    issues: list[str] = []
    seed_yaml = rootfs / "var/lib/snapd/seed/seed.yaml"
    seed_snaps = rootfs / "var/lib/snapd/seed/snaps"

    if not seed_yaml.is_file() or _is_whiteout(seed_yaml):
        issues.append(f"Missing seed.yaml at {seed_yaml}")
    else:
        entries = parse_seed_yaml(seed_yaml.read_text(encoding="utf-8"))
        present_unwanted = [_entry_get(e, "name") for e in entries if _entry_get(e, "name") in drop]
        if present_unwanted:
            issues.append(f"Unwanted snap(s) still in seed.yaml: {', '.join(present_unwanted)}")
        try:
            _validate_kept_entries(
                entries,
                seed_snaps,
                require_installer=require_installer,
                delta_only=delta_only,
                meta_reader=meta_reader,
            )
        except ValueError as exc:
            issues.append(str(exc))

        if verify_no_unused_runtimes and not delta_only:
            unused = compute_unused_runtime_snaps(entries, seed_snaps, meta_reader=meta_reader)
            if unused:
                issues.append(f"Unused runtime snap(s) still present in seed.yaml: {', '.join(sorted(unused))}")

        # Ensure any runtime snap removed from seed.yaml leaves zero residual artifacts
        kept_names = {_entry_get(e, "name") for e in entries}
        for stale_dir in (seed_snaps, rootfs / "var/lib/snapd/snaps"):
            if stale_dir.is_dir() and not stale_dir.is_symlink():
                for snap_file in sorted(stale_dir.glob("*.snap")):
                    if _is_whiteout(snap_file):
                        continue
                    sname = snap_file.name.split("_", 1)[0]
                    if is_runtime_content_snap(sname) and sname not in kept_names:
                        drop.add(sname)
        for snap_dir_rel in ("snap", "var/snap"):
            sdir = rootfs / snap_dir_rel
            if sdir.is_dir() and not sdir.is_symlink():
                for child in sorted(sdir.iterdir()):
                    if not _is_whiteout(child) and is_runtime_content_snap(child.name) and child.name not in kept_names:
                        drop.add(child.name)

    leftovers = _iter_unwanted_residual_paths(rootfs, drop)
    for p in leftovers:
        issues.append(f"Residual unwanted snap artifact: {p.relative_to(rootfs)}")

    if issues:
        raise ValueError("\n".join(issues))


def dedupe_live_delta(live_delta: Path, base_rootfs: Path) -> int:
    """Unlink byte-identical .snap files in ``live_delta`` already provided by ``base_rootfs``."""
    removed = 0
    for rel_dir in ("var/lib/snapd/snaps", "var/lib/snapd/seed/snaps"):
        upper_dir = live_delta / rel_dir
        lower_dir = base_rootfs / rel_dir
        if not upper_dir.is_dir() or upper_dir.is_symlink() or not lower_dir.is_dir():
            continue
        for upper in sorted(upper_dir.glob("*.snap")):
            try:
                ust = os.lstat(upper)
            except OSError:
                continue
            if not stat.S_ISREG(ust.st_mode):
                continue
            lower = lower_dir / upper.name
            try:
                lst = os.lstat(lower)
            except OSError:
                continue
            if not stat.S_ISREG(lst.st_mode) or ust.st_size != lst.st_size:
                continue
            if _sha256_file(upper) == _sha256_file(lower):
                upper.unlink()
                removed += 1
    return removed


def _is_snapd_managed_rel(rel_posix: str) -> bool:
    if rel_posix == "var/lib/snapd/state.json":
        return True
    if rel_posix.startswith(("var/lib/snapd/", "snap/")):
        return not rel_posix.startswith("var/lib/snapd/seed/")
    base = os.path.basename(rel_posix)
    if rel_posix.startswith(("etc/systemd/system/", "etc/systemd/user/")):
        return base.startswith(("snap-", "snap."))
    if rel_posix.startswith("etc/udev/rules.d/"):
        return base.startswith("70-snap.")
    return False


def record_snapd_absent(base_rootfs: Path, merged: Path, out_list: Path) -> int:
    """Record snapd runtime files present in ``base_rootfs`` that are absent in ``merged``."""
    absent: list[str] = []
    for prefix in SNAPD_WHITEOUT_PREFIXES:
        src = base_rootfs / prefix
        if not os.path.lexists(src):
            continue
        if os.path.isfile(src) or os.path.islink(src):
            if _is_snapd_managed_rel(prefix) and not os.path.lexists(merged / prefix):
                absent.append(prefix)
            continue
        for cur_root, dirs, files in os.walk(src, followlinks=False):
            dirs.sort()
            rel_root = Path(cur_root).relative_to(base_rootfs).as_posix()
            if rel_root.startswith("var/lib/snapd/seed"):
                dirs[:] = []
                continue
            for name in sorted(files):
                rel = f"{rel_root}/{name}"
                if _is_snapd_managed_rel(rel) and not os.path.lexists(merged / rel):
                    absent.append(rel)
            for dname in list(dirs):
                dpath = Path(cur_root) / dname
                if dpath.is_symlink():
                    rel = f"{rel_root}/{dname}"
                    if _is_snapd_managed_rel(rel) and not os.path.lexists(merged / rel):
                        absent.append(rel)
    out_list.parent.mkdir(parents=True, exist_ok=True)
    out_list.write_text("\n".join(sorted(set(absent))) + ("\n" if absent else ""), encoding="utf-8")
    return len(absent)


def apply_whiteouts(live_delta: Path, in_list: Path) -> int:
    """Ensure explicit overlayfs (0,0) whiteouts exist for recorded absent lowerdir files."""
    if not in_list.is_file():
        return 0
    created = 0
    for line in in_list.read_text(encoding="utf-8").splitlines():
        rel = line.strip()
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            continue
        target = live_delta / rel
        if os.path.lexists(target):
            continue
        # Skip if any ancestor inside live_delta is already a whiteout
        ancestor_blocked = False
        cur = target.parent
        while cur != live_delta and live_delta in cur.parents:
            if _is_whiteout(cur):
                ancestor_blocked = True
                break
            cur = cur.parent
        if ancestor_blocked:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        os.mknod(target, stat.S_IFCHR | 0o000, os.makedev(0, 0))
        created += 1
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="Prune unwanted pre-seeded snaps from NidoOS ISO layers.")
    parser.add_argument("--rootfs", type=Path, help="Target rootfs or overlay mount directory")
    parser.add_argument("--require-installer", action="store_true", help="Require ubuntu-desktop-bootstrap in seed")
    parser.add_argument("--delta-only", action="store_true", help="Only verify live-delta snap file (ubuntu-desktop-bootstrap)")
    parser.add_argument("--reset-state", action="store_true", help="Also remove var/lib/snapd/state.json")
    parser.add_argument(
        "--prune-unused-runtimes",
        action="store_true",
        help="Also prune desktop content/runtime snaps (gnome-*, mesa-*, gtk-common-themes, etc.) unused by kept snaps",
    )
    parser.add_argument("--verify", action="store_true", help="Verify zero unwanted snaps remain and providers are satisfied (read-only)")
    parser.add_argument("--stash-runtimes", type=Path, help="Stash runtime snaps from --rootfs into this directory before base pruning")
    parser.add_argument(
        "--restore-needed-from-stash",
        type=Path,
        help="Restore only stashed runtime snaps actually required by kept snaps in --rootfs",
    )
    parser.add_argument("--dedupe-live-delta", type=Path, help="Unlink byte-identical .snap files from live_delta")
    parser.add_argument("--base-rootfs", type=Path, help="Base rootfs path for --dedupe-live-delta / --record-snapd-absent")
    parser.add_argument("--record-snapd-absent", action="store_true", help="Record lowerdir snapd files absent in --merged")
    parser.add_argument("--merged", type=Path, help="Mounted overlay path for --record-snapd-absent")
    parser.add_argument("--out-list", type=Path, help="Output file for --record-snapd-absent")
    parser.add_argument("--apply-whiteouts", action="store_true", help="Create explicit overlayfs whiteouts from --in-list")
    parser.add_argument("--live-delta", type=Path, help="Unmounted live_delta path for --apply-whiteouts")
    parser.add_argument("--in-list", type=Path, help="Input list file for --apply-whiteouts")
    args = parser.parse_args()

    try:
        if args.dedupe_live_delta is not None:
            if args.base_rootfs is None:
                parser.error("--dedupe-live-delta requires --base-rootfs")
            cnt = dedupe_live_delta(args.dedupe_live_delta, args.base_rootfs)
            print(f"Deduplicated {cnt} identical .snap file(s) from {args.dedupe_live_delta}")
            return 0
        if args.record_snapd_absent:
            if not (args.base_rootfs and args.merged and args.out_list):
                parser.error("--record-snapd-absent requires --base-rootfs, --merged, --out-list")
            cnt = record_snapd_absent(args.base_rootfs, args.merged, args.out_list)
            print(f"Recorded {cnt} absent lowerdir snapd file(s) -> {args.out_list}")
            return 0
        if args.apply_whiteouts:
            if not (args.live_delta and args.in_list):
                parser.error("--apply-whiteouts requires --live-delta and --in-list")
            cnt = apply_whiteouts(args.live_delta, args.in_list)
            print(f"Created {cnt} explicit overlayfs whiteout(s) in {args.live_delta}")
            return 0
        if args.stash_runtimes is not None:
            if args.rootfs is None:
                parser.error("--stash-runtimes requires --rootfs")
            stashed = stash_runtime_snaps(args.rootfs, args.stash_runtimes)
            print(f"Stashed {len(stashed)} runtime snap(s) from {args.rootfs} -> {args.stash_runtimes}: {stashed}")
            return 0
        if args.restore_needed_from_stash is not None:
            if args.rootfs is None:
                parser.error("--restore-needed-from-stash requires --rootfs")
            restored = restore_needed_from_stash(
                args.rootfs,
                args.restore_needed_from_stash,
                require_installer=args.require_installer,
            )
            if restored:
                print(f"Restored {len(restored)} required runtime snap(s) into {args.rootfs}: {restored}")
            else:
                print(
                    f"Live layer {args.rootfs} requires 0 stashed runtime snap(s); "
                    "reclaiming full desktop snap runtime footprint from ISO."
                )
            return 0
        if args.rootfs is None:
            parser.error("Specify --rootfs, --dedupe-live-delta, --record-snapd-absent, or --apply-whiteouts")
        if args.verify:
            verify_rootfs(
                args.rootfs,
                require_installer=args.require_installer,
                delta_only=args.delta_only,
                verify_no_unused_runtimes=args.prune_unused_runtimes,
            )
            print(
                f"Verified clean snap seed in {args.rootfs} "
                f"(installer_required={args.require_installer}, prune_unused_runtimes={args.prune_unused_runtimes})"
            )
            return 0
        removed_names, deleted_count = prune_rootfs(
            args.rootfs,
            require_installer=args.require_installer,
            delta_only=args.delta_only,
            reset_state=args.reset_state,
            prune_unused_runtimes=args.prune_unused_runtimes,
        )
        print(
            f"Pruned snap seed in {args.rootfs}: removed_snaps={removed_names}, deleted_paths={deleted_count}"
        )
        return 0
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
