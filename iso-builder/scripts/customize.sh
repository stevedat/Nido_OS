#!/usr/bin/env bash
# Chroot customization: APT packages, Node.js, Nido .deb installation, overlay, and hooks

cleanup_chroot_package_state() {
  info "  → Cleaning stale apt/dpkg locks inside chroot..."
  chroot "$WORK_DIR/squashfs" /bin/bash -c '
    export DEBIAN_FRONTEND=noninteractive
    rm -f /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/cache/apt/archives/lock 2>/dev/null || true
    timeout 60 dpkg --configure -a --force-confdef --force-confold >/dev/null 2>&1 || true
  '
}

sanitize_chroot_apt_sources() {
  info "  → Sanitizing chroot APT sources (stashing cdrom.sources & enabling universe)..."
  # Ubuntu 26.04+ embeds the per-ISO ephemeral Ed25519 signing key inline inside
  # /etc/apt/sources.list.d/cdrom.sources. Stash it on the host while chroot
  # apt-get runs (when /cdrom is unmounted) and restore it before repacking so
  # Subiquity can verify file:/cdrom without NO_PUBKEY failures.
  local cdrom_stash="$WORK_DIR/stashed-cdrom-sources"
  mkdir -p "$cdrom_stash"
  local cdrom_src
  shopt -s nullglob
  for cdrom_src in "$WORK_DIR/squashfs/etc/apt/sources.list.d"/*cdrom*; do
    if [ -f "$cdrom_src" ]; then
      cp -a "$cdrom_src" "$cdrom_stash/$(basename "$cdrom_src")"
      rm -f "$cdrom_src"
      info "  → Stashed ISO pool APT source for Subiquity: $(basename "$cdrom_src")"
    fi
  done
  shopt -u nullglob

  chroot "$WORK_DIR/squashfs" python3 - <<'PY'
import glob
from pathlib import Path

for list_path_str in ["/etc/apt/sources.list", *glob.glob("/etc/apt/sources.list.d/*.list")]:
    lp = Path(list_path_str)
    if not lp.is_file():
        continue
    out_lines = []
    for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
        if "file:/cdrom" in line or "cdrom:" in line:
            if not line.lstrip().startswith("#"):
                out_lines.append("# disabled-in-chroot: " + line)
                continue
        out_lines.append(line)
    lp.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

for src_path_str in glob.glob("/etc/apt/sources.list.d/*.sources"):
    sp = Path(src_path_str)
    if not sp.is_file():
        continue
    raw = sp.read_text(encoding="utf-8", errors="replace")
    stanzas = [s.strip() for s in raw.split("\n\n") if s.strip()]
    kept = []
    for stanza in stanzas:
        low = stanza.lower()
        if "file:/cdrom" in low or "cdrom:" in low:
            continue
        lines = stanza.splitlines()
        is_ubuntu = any(
            ("ubuntu.com" in ln.lower() or "bizflycloud.vn" in ln.lower())
            and ln.lower().startswith("uris:")
            for ln in lines
        )
        if is_ubuntu:
            new_lines = []
            for ln in lines:
                if ln.startswith("Components:"):
                    comps = ln.split(":", 1)[1].split()
                    if "universe" not in comps:
                        comps.append("universe")
                    new_lines.append("Components: " + " ".join(comps))
                else:
                    new_lines.append(ln)
            lines = new_lines
        kept.append("\n".join(lines))
    sp.write_text("\n\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
PY
}

restore_and_verify_cdrom_sources() {
  local cdrom_stash="$WORK_DIR/stashed-cdrom-sources"
  if [ -d "$cdrom_stash" ]; then
    local stashed_src
    shopt -s nullglob
    for stashed_src in "$cdrom_stash"/*; do
      if [ -f "$stashed_src" ]; then
        cp -a "$stashed_src" "$WORK_DIR/squashfs/etc/apt/sources.list.d/$(basename "$stashed_src")"
        chmod 0644 "$WORK_DIR/squashfs/etc/apt/sources.list.d/$(basename "$stashed_src")"
        info "  → Restored ISO pool APT source: $(basename "$stashed_src")"
      fi
    done
    shopt -u nullglob
  fi

  if [ -d "$WORK_DIR/custom/dists" ] && [ -f "$SCRIPT_DIR/scripts/verify_cdrom_signature.py" ]; then
    info "  → Verifying ISO dists/*/Release.gpg against rootfs APT keyrings..."
    python3 "$SCRIPT_DIR/scripts/verify_cdrom_signature.py" \
      --iso-tree "$WORK_DIR/custom" \
      --rootfs "$WORK_DIR/squashfs"
  fi

  local has_cdrom_sources=0
  local src_candidate
  shopt -s nullglob
  for src_candidate in "$WORK_DIR/squashfs/etc/apt/sources.list.d"/*cdrom*; do
    if [ -f "$src_candidate" ]; then
      has_cdrom_sources=1
      break
    fi
  done
  shopt -u nullglob

  if [ -d "$WORK_DIR/custom/dists" ] && [ "$has_cdrom_sources" -eq 1 ]; then
    info "  → Verifying offline chroot apt-get update against file:/cdrom..."
    local cdrom_mount="$WORK_DIR/squashfs/cdrom"
    local cdrom_existed=0
    [ -d "$cdrom_mount" ] && cdrom_existed=1
    mkdir -p "$cdrom_mount"
    mount --bind "$WORK_DIR/custom" "$cdrom_mount"
    mount -o remount,ro,bind "$cdrom_mount" 2>/dev/null || true

    local apt_rc=0
    local apt_out=""
    set +e
    apt_out="$(HOME=/root chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -euo pipefail
      export DEBIAN_FRONTEND=noninteractive
      TMP_APT="$(mktemp -d /tmp/nido-cdrom-apt.XXXXXX)"
      trap '\''rm -rf "${TMP_APT:-}"'\'' EXIT
      mkdir -p "$TMP_APT/sources.list.d" "$TMP_APT/lists/partial"
      cp -a /etc/apt/sources.list.d/*cdrom* "$TMP_APT/sources.list.d/"
      chmod 0755 "$TMP_APT" "$TMP_APT/sources.list.d" "$TMP_APT/lists" "$TMP_APT/lists/partial"
      chown _apt:root "$TMP_APT/lists/partial" 2>/dev/null || true
      apt-get \
        -o APT::Update::Error-Mode=any \
        -o Dir::Etc::sourcelist=/dev/null \
        -o Dir::Etc::sourceparts="$TMP_APT/sources.list.d" \
        -o Dir::State::Lists="$TMP_APT/lists" \
        -o Dir::Cache::pkgcache="$TMP_APT/pkgcache.bin" \
        -o Dir::Cache::srcpkgcache="$TMP_APT/srcpkgcache.bin" \
        update 2>&1
    ')"
    apt_rc=$?
    set -e

    umount "$cdrom_mount" 2>/dev/null || umount -lf "$cdrom_mount" 2>/dev/null || true
    if [ "$cdrom_existed" -eq 0 ]; then
      rmdir "$cdrom_mount" 2>/dev/null || true
    fi

    if [ "$apt_rc" -ne 0 ]; then
      printf '%s\n' "$apt_out" >&2
      error "Offline chroot apt-get update against file:/cdrom failed (exit ${apt_rc})."
    fi
    if printf '%s\n' "$apt_out" | grep -qiE "NO_PUBKEY|is not signed|OpenPGP signature verification failed|UnitMasked"; then
      printf '%s\n' "$apt_out" >&2
      error "Offline chroot apt-get update against file:/cdrom emitted signature/DBus errors."
    fi
    ok "Offline chroot apt-get update verified against file:/cdrom (0 signature/UnitMasked errors)."
  fi
}

ensure_chroot_nodejs_22() {
  info "  → Ensuring Node.js >= 22 inside chroot..."
  chroot "$WORK_DIR/squashfs" /bin/bash -c '
    set -e
    export DEBIAN_FRONTEND=noninteractive
    APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
    if command -v node >/dev/null 2>&1; then
      NODE_MAJOR="$(node -p "process.versions.node.split(\".\")[0]" 2>/dev/null || echo 0)"
      if [ "$NODE_MAJOR" -ge 22 ]; then
        exit 0
      fi
    fi

    CAND="$(apt-cache policy nodejs 2>/dev/null | awk "/Candidate:/ {print \$2}" || true)"
    CAND_MAJOR="${CAND%%.*}"
    CAND_MAJOR="${CAND_MAJOR#*:}"
    if [[ "$CAND_MAJOR" =~ ^[0-9]+$ ]] && [ "$CAND_MAJOR" -ge 22 ]; then
      apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends nodejs
    else
      curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
      apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends nodejs
    fi
  '
}

step_customize() {
  info "[4/7] Mounting chroot..."
  mount_chroot
  cleanup_chroot_package_state

  info "[5/7] Customizing Ubuntu-Nido rootfs..."

  # Ensure branding PNG assets exist before overlay runs
  if [ -f "$SCRIPT_DIR/../branding/generate-assets.py" ]; then
    python3 "$SCRIPT_DIR/../branding/generate-assets.py"
  fi

  sanitize_chroot_apt_sources

  # Enforce dual-arch APT mirror policy BEFORE running chroot apt-get update:
  # - amd64 (with USE_VN_MIRROR=1): rewrite archive.ubuntu.com -> mirror.bizflycloud.vn (keep security.ubuntu.com untouched).
  # - arm64: guarantee ports.ubuntu.com/ubuntu-ports (repair any accidental x86/VN mirror URIs).
  chroot "$WORK_DIR/squashfs" /bin/bash -c '
    ARCH="$(dpkg --print-architecture)"
    for f in /etc/apt/sources.list /etc/apt/sources.list.d/ubuntu.sources; do
      [ -f "$f" ] || continue
      if [ "$ARCH" = "amd64" ] && [ "${USE_VN_MIRROR:-1}" = "1" ]; then
        sed -i "s|http://archive.ubuntu.com/ubuntu|https://mirror.bizflycloud.vn/ubuntu|g" "$f"
      elif [ "$ARCH" = "arm64" ]; then
        sed -i -E \
          -e "s|https?://([a-z0-9-]+\\.)?archive\\.ubuntu\\.com/ubuntu|http://ports.ubuntu.com/ubuntu-ports|g" \
          -e "s|https?://security\\.ubuntu\\.com/ubuntu|http://ports.ubuntu.com/ubuntu-ports|g" \
          -e "s|https?://mirror\\.bizflycloud\\.vn/ubuntu|http://ports.ubuntu.com/ubuntu-ports|g" \
          "$f"
      fi
    done
  '

  chroot "$WORK_DIR/squashfs" /bin/bash -c '
    set -e
    export DEBIAN_FRONTEND=noninteractive
    APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
    apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" update
  '

  if [ -f "$SCRIPT_DIR/config/packages.txt" ]; then
    info "  → Installing base packages from config/packages.txt..."
    cp "$SCRIPT_DIR/config/packages.txt" "$WORK_DIR/squashfs/tmp/packages.txt"
    chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -e
      export DEBIAN_FRONTEND=noninteractive
      APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
      grep -v "^#" /tmp/packages.txt | grep -v "^[[:space:]]*$" | \
        xargs apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends
      rm -f /tmp/packages.txt
    '
    ok "Base packages installed."
  fi

  # Install x86_64 laptop hardware essentials missing from stock Ubuntu minimal ISO:
  # - intel-media-va-driver (Broadwell Gen 5 -> Core Ultra Gen 15 VA-API GPU video decode)
  # - i965-va-driver (Ivy Bridge / Haswell 2012-2014 VA-API GPU video decode)
  # - thermald (Intel DPTF active thermal & fan envelope management)
  # - mbpfan (19 KB Apple SMC fan daemon; strictly hardware-gated via
  #   50-nidoos-apple-only.conf + masked mbpfan.depend.conf so non-Apple PCs/VMs skip cleanly)
  if [ "$TARGET_ARCH" = "amd64" ]; then
    info "  → Installing amd64 Intel VA-API drivers, thermald & Apple SMC fan daemon..."
    chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -euo pipefail
      export DEBIAN_FRONTEND=noninteractive
      APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
      apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends \
        intel-media-va-driver i965-va-driver thermald mbpfan
      mkdir -p /etc/modules-load.d
      ln -snf /dev/null /etc/modules-load.d/mbpfan.depend.conf
      systemctl enable mbpfan.service >/dev/null 2>&1 || true
      systemctl enable thermald.service >/dev/null 2>&1 || true
    '
    ok "amd64 VA-API video drivers, thermald & hardware-gated mbpfan installed."
  fi

  # Precompile hardware-gated Broadcom STA (wl.ko) on amd64 directly from the ISO's
  # /cdrom/pool/restricted/b/broadcom-sta/ (e.g. MacBook Air 2013-2017 BCM4360 14e4:43a0)
  # and purge temporary compiler packages afterward (~1.8 MB added; 0 conflict on other PCs
  # because /etc/modprobe.d/nido-broadcom-wl.conf keeps wl blacklisted until
  # nido-broadcom-wl-detect.service matches /usr/share/nido-broadcom-sta/broadcom-sta.ids).
  if [ "$TARGET_ARCH" = "amd64" ]; then
    local bcm_pool_deb=""
    local bcm_cand
    shopt -s nullglob
    for bcm_cand in "$WORK_DIR/custom/pool/restricted/b/broadcom-sta/broadcom-sta-dkms_"*"_amd64.deb"; do
      if [ -f "$bcm_cand" ]; then
        bcm_pool_deb="$bcm_cand"
        break
      fi
    done
    shopt -u nullglob
    if [ -n "$bcm_pool_deb" ]; then
      cp "$bcm_pool_deb" "$WORK_DIR/squashfs/tmp/nido-broadcom-sta-dkms.deb"
    fi
    info "  → Prebuilding hardware-gated Broadcom STA (wl) Wi-Fi kernel module for amd64..."
    HOME=/root chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -euo pipefail
      export DEBIAN_FRONTEND=noninteractive
      APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
      if [ ! -f /tmp/nido-broadcom-sta-dkms.deb ]; then
        # Enable restricted temporarily if downloading from archive mirror
        for _sf in /etc/apt/sources.list.d/*.sources; do
          [ -f "$_sf" ] && sed -i -E "s/^(Components:.*)/\1 restricted/" "$_sf" || true
        done
        apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" update
        (cd /tmp && apt-get download broadcom-sta-dkms && mv -f broadcom-sta-dkms_*_amd64.deb /tmp/nido-broadcom-sta-dkms.deb)
      fi
      _tmp_bcm_pkgs=()
      for _bp in gcc make zstd; do
        if ! dpkg-query -W -f="\${db:Status-Abbrev}\n" "$_bp" 2>/dev/null | grep -q "^ii"; then
          _tmp_bcm_pkgs+=("$_bp")
        fi
      done
      if ! compgen -G "/lib/modules/*/build/Makefile" >/dev/null; then
        for _mdir in /lib/modules/*; do
          [ -d "$_mdir" ] || continue
          _kv="$(basename "$_mdir")"
          if apt-cache show "linux-headers-${_kv}" >/dev/null 2>&1; then
            _tmp_bcm_pkgs+=("linux-headers-${_kv}")
          fi
        done
      fi
      if [ "${#_tmp_bcm_pkgs[@]}" -gt 0 ]; then
        apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends "${_tmp_bcm_pkgs[@]}"
      fi
      rm -rf /tmp/nido-bcm-build
      mkdir -p /tmp/nido-bcm-build
      dpkg-deb -x /tmp/nido-broadcom-sta-dkms.deb /tmp/nido-bcm-build
      install -d -m 0755 /usr/share/nido-broadcom-sta /usr/share/doc/nido-broadcom-sta
      install -m 0644 /tmp/nido-bcm-build/usr/share/broadcom-sta/broadcom-sta.ids /usr/share/nido-broadcom-sta/broadcom-sta.ids
      if [ -f /tmp/nido-bcm-build/usr/share/doc/broadcom-sta-dkms/copyright ]; then
        install -m 0644 /tmp/nido-bcm-build/usr/share/doc/broadcom-sta-dkms/copyright /usr/share/doc/nido-broadcom-sta/copyright
      fi
      _bcm_src="$(find /tmp/nido-bcm-build/usr/src -mindepth 1 -maxdepth 1 -type d -name "broadcom-sta-*" | head -n1)"
      test -n "$_bcm_src" && test -f "$_bcm_src/Makefile"
      _built_wl=0
      for _kbuild in /lib/modules/*/build; do
        [ -f "$_kbuild/Makefile" ] || continue
        _kver="$(basename "$(dirname "$_kbuild")")"
        rm -rf /tmp/nido-bcm-kwork
        cp -a "$_bcm_src" /tmp/nido-bcm-kwork
        make -C "$_kbuild" M=/tmp/nido-bcm-kwork KERNELRELEASE="$_kver" modules
        test -f /tmp/nido-bcm-kwork/wl.ko
        _dst_dir="/lib/modules/${_kver}/kernel/drivers/net/wireless/nido-wl"
        install -d -m 0755 "$_dst_dir"
        if find "/lib/modules/${_kver}/kernel" -name "*.ko.zst" -print -quit 2>/dev/null | grep -q .; then
          zstd -q -19 -f /tmp/nido-bcm-kwork/wl.ko -o "${_dst_dir}/wl.ko.zst"
          chmod 0644 "${_dst_dir}/wl.ko.zst"
        else
          install -m 0644 /tmp/nido-bcm-kwork/wl.ko "${_dst_dir}/wl.ko"
        fi
        depmod -a "$_kver"
        modinfo -k "$_kver" wl | grep -q "^filename:.*nido-wl/wl\.ko"
        modinfo -k "$_kver" wl | grep -q "^depends:.*cfg80211"
        _built_wl=$((_built_wl + 1))
        rm -rf /tmp/nido-bcm-kwork
      done
      test "$_built_wl" -ge 1
      rm -rf /tmp/nido-bcm-build /tmp/nido-broadcom-sta-dkms.deb
      if [ "${#_tmp_bcm_pkgs[@]}" -gt 0 ]; then
        apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" purge -y "${_tmp_bcm_pkgs[@]}"
        apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" autoremove -y --purge
      fi
    '
    ok "Prebuilt hardware-gated Broadcom STA (wl) Wi-Fi module for amd64."
  fi

  # Stage and install Ubuntu-Nido .deb packages (prefer Stage 2 native debs on resolute when present)
  local pkg_dist="$SCRIPT_DIR/../packages/dist"
  local pkg_native="$SCRIPT_DIR/../packages/dist/native"
  local pkg_vendor="$SCRIPT_DIR/../packages/vendor"
  if [ "${NIDO_SKIP_PACKAGE_BUILD:-0}" = "1" ]; then
    compgen -G "${pkg_dist}/nido-desktop_*.deb" >/dev/null || {
      error "NIDO_SKIP_PACKAGE_BUILD=1 set, but no prebuilt nido-desktop_*.deb found in ${pkg_dist}."
      exit 1
    }
    compgen -G "${pkg_dist}/nidooffice-desktop_*.deb" >/dev/null || {
      error "NIDO_SKIP_PACKAGE_BUILD=1 set, but no prebuilt nidooffice-desktop_*.deb found in ${pkg_dist}."
      exit 1
    }
    info "  → Reusing prebuilt signed NidoOS .deb packages in ${pkg_dist} (NIDO_SKIP_PACKAGE_BUILD=1)."
  elif [ -x "$SCRIPT_DIR/../packages/build-all.sh" ]; then
    info "  → Building Ubuntu-Nido .deb packages..."
    bash "$SCRIPT_DIR/../packages/build-all.sh"
  elif [ -f "$SCRIPT_DIR/../scripts/fetch_signed_apt_packages.py" ]; then
    info "  → Fetching GPG-verified NidoOS .deb packages from signed APT repository..."
    python3 "$SCRIPT_DIR/../scripts/fetch_signed_apt_packages.py" \
      --arch "$TARGET_ARCH" \
      --suite "$UBUNTU_CODENAME" \
      --keyring "$SCRIPT_DIR/../keyrings/ubuntu-nido.asc" \
      --dist-dir "$pkg_dist" \
      --native-dir "$pkg_native" \
      --vendor-dir "$pkg_vendor"
  fi

  mkdir -p "$WORK_DIR/squashfs/tmp/nido-debs" "$WORK_DIR/squashfs/tmp/nido-meta-debs"
  local deb_count=0
  local meta_count=0
  local native_used=0
  local has_native_gateway=0
  local deb
  for deb in "$pkg_dist"/*.deb; do
    if [ -f "$deb" ]; then
      local base pkg_name native_match=""
      base="$(basename "$deb")"
      case "$base" in
        nidoagent-desktop_*.deb|nido-fleet-agent_*.deb|nido-fleet-server_*.deb)
          # Optional APT-only packages (never preinstalled in the minimal Desktop ISO;
          # nido-fleet-server generates initial-admin.txt on install, and
          # nidoagent-desktop is an optional IDE wrapper with no arm64 release asset).
          info "  → Skipping optional APT-only package from ISO preinstall: $base"
          continue
          ;;
      esac
      pkg_name="${base%%_*}"
      if [ "$UBUNTU_CODENAME" = "resolute" ] && [ -d "$pkg_native" ]; then
        for cand in "$pkg_native/${pkg_name}_"*"_${TARGET_ARCH}.deb"; do
          if [ -f "$cand" ]; then
            native_match="$cand"
            break
          fi
        done
      fi
      local chosen="$deb"
      if [ -n "$native_match" ]; then
        chosen="$native_match"
        native_used=$((native_used + 1))
        if [ "$pkg_name" = "nidoai-gateway" ]; then
          has_native_gateway=1
        fi
        info "  → Using Stage 2 native package: $(basename "$chosen")"
      elif [[ "$base" == *"_${TARGET_ARCH}.deb" ]]; then
        native_used=$((native_used + 1))
        if [ "$pkg_name" = "nidoai-gateway" ]; then
          has_native_gateway=1
        fi
        info "  → Using signed native (${TARGET_ARCH}) package: $base"
      fi
      case "$base" in
        nido-desktop_*.deb)
          cp "$chosen" "$WORK_DIR/squashfs/tmp/nido-meta-debs/"
          meta_count=$((meta_count + 1))
          ;;
        *)
          cp "$chosen" "$WORK_DIR/squashfs/tmp/nido-debs/"
          deb_count=$((deb_count + 1))
          ;;
      esac
    fi
  done
  if [ "$native_used" -gt 0 ]; then
    ok "Selected $native_used Stage 2 native (${TARGET_ARCH}) package(s) for ISO."
  fi
  if [ -d "$pkg_vendor" ]; then
    mkdir -p "$WORK_DIR/squashfs/tmp/nido-ime-debs"
    for deb in "$pkg_vendor"/*_"${TARGET_ARCH}".deb "$pkg_vendor"/*_all.deb; do
      if [ -f "$deb" ]; then
        case "$(basename "$deb")" in
          nido-ime-bridge_*.deb)
            # Installed by hook 0150 right after upstream `vielotus` is present
            cp "$deb" "$WORK_DIR/squashfs/tmp/nido-ime-debs/"
            ;;
          nidocut_*.deb|hylki_*.deb)
            info "  → Skipping optional frozen vendor package from ISO preinstall: $(basename "$deb")"
            ;;
          *)
            cp "$deb" "$WORK_DIR/squashfs/tmp/nido-debs/"
            deb_count=$((deb_count + 1))
            ;;
        esac
      fi
    done
  fi

  if [ "$has_native_gateway" -eq 1 ]; then
    info "  → Stage 2 native nidoai-sea selected — skipping redundant 230 MB system nodejs preinstall."
  else
    ensure_chroot_nodejs_22
  fi

  if [ "$deb_count" -gt 0 ]; then
    info "  → Installing $deb_count base Ubuntu-Nido .deb package(s) into chroot..."
    chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -e
      export DEBIAN_FRONTEND=noninteractive
      APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
      apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends /tmp/nido-debs/*.deb
      rm -rf /tmp/nido-debs
    '
    ok "Base Ubuntu-Nido packages installed."
  else
    rm -rf "$WORK_DIR/squashfs/tmp/nido-debs"
  fi

  step_overlay

  local hook
  for hook in "$SCRIPT_DIR/config/hooks/live/"*.hook.chroot; do
    if [ -f "$hook" ]; then
      local hook_name
      hook_name="$(basename "$hook")"
      info "  → Running hook: $hook_name"
      cp "$hook" "$WORK_DIR/squashfs/tmp/$hook_name"
      chmod 755 "$WORK_DIR/squashfs/tmp/$hook_name"
      HOME=/root \
      NIDO_VERSION="$NIDO_VERSION" \
      UBUNTU_VERSION="$UBUNTU_VERSION" \
      UBUNTU_CODENAME="$UBUNTU_CODENAME" \
      TARGET_ARCH="$TARGET_ARCH" \
      chroot "$WORK_DIR/squashfs" /bin/bash "/tmp/$hook_name"
      rm -f "$WORK_DIR/squashfs/tmp/$hook_name"
      ok "Hook $hook_name completed."
    fi
  done

  if [ "$meta_count" -gt 0 ]; then
    info "  → Installing $meta_count Nido Minimal Desktop metapackage(s) into chroot..."
    HOME=/root chroot "$WORK_DIR/squashfs" /bin/bash -c '
      set -e
      export DEBIAN_FRONTEND=noninteractive
      APT_LOCK_TIMEOUT="${APT_LOCK_TIMEOUT:-600}"
      apt-get -o DPkg::Lock::Timeout="$APT_LOCK_TIMEOUT" install -y --no-install-recommends /tmp/nido-meta-debs/*.deb
      apt-mark manual nido-desktop >/dev/null 2>&1 || true
      rm -rf /tmp/nido-meta-debs
    '
    ok "Nido Minimal Desktop metapackage installed."
  else
    rm -rf "$WORK_DIR/squashfs/tmp/nido-meta-debs"
  fi

  info "[6/7] Verifying customized rootfs and cleaning apt cache..."
  HOME=/root chroot "$WORK_DIR/squashfs" /bin/bash -c '
    set -eE
    trap '\''echo "ERROR: [6/7] rootfs verification failed at line ${LINENO}: ${BASH_COMMAND}" >&2'\'' ERR
    test -f /etc/dconf/db/local
    test -f /etc/fonts/conf.d/52-ubuntu-nido-vietnamese.conf
    test -f /usr/share/fonts/truetype/be-vietnam-pro/BeVietnamPro-Regular.ttf
    ! ls /usr/share/fonts/truetype/be-vietnam-pro/*\[wght\]*.ttf >/dev/null 2>&1
    fc-match -f "%{family}\n" ":charset=1ec7" | grep -Eq "Be Vietnam Pro|Noto Sans"
    fc-match -f "%{family}\n" "Ubuntu:charset=1ec7" | grep -Eq "Be Vietnam Pro|Noto Sans"
    fc-match -f "%{family}\n" "Ubuntu Mono" | grep -Eq "Noto Mono|Liberation Mono"
    fc-match -f "%{family}\n" "Ubuntu Mono:charset=1ec3" | grep -Eq "Noto Mono|Liberation Mono"
    fc-match -f "%{family}\n" "Ubuntu Mono:charset=1ecd" | grep -Eq "Noto Mono|Liberation Mono"
    fc-match -f "%{family}\n" "monospace:charset=1ec3" | grep -Eq "Noto Mono|Liberation Mono"
    ! fc-list : file | grep -q "/usr/share/fonts/truetype/ubuntu/"
    test -x /usr/libexec/ubuntu-nido/ensure-vietnamese-ime
    /usr/libexec/ubuntu-nido/ensure-vietnamese-ime --self-test >/dev/null
    test -x /usr/libexec/ubuntu-nido/bind-installer-fonts
    /usr/libexec/ubuntu-nido/bind-installer-fonts --self-test >/dev/null
    /usr/libexec/ubuntu-nido/bind-installer-fonts --verify-system >/dev/null
    python3 -c "import struct; from pathlib import Path
def check_vi(p):
    data=Path(p).read_bytes(); nt=struct.unpack(\">H\",data[4:6])[0]
    off=next(o for i in range(nt) for tag,_,o,_ in [struct.unpack(\">4sIII\",data[12+i*16:28+i*16])] if tag==b\"cmap\")
    ns=struct.unpack(\">H\",data[off+2:off+4])[0]; chars=set()
    for i in range(ns):
        _,_,so=struct.unpack(\">HHI\",data[off+4+i*8:off+12+i*8]); so2=off+so; fmt=struct.unpack(\">H\",data[so2:so2+2])[0]
        if fmt==4:
            sc=struct.unpack(\">H\",data[so2+6:so2+8])[0]//2
            for s,e in zip(struct.unpack(f\">{sc}H\",data[so2+16+sc*2:so2+16+sc*4]),struct.unpack(f\">{sc}H\",data[so2+14:so2+14+sc*2])):
                if s!=0xFFFF: chars.update(range(s,e+1))
        elif fmt==12:
            for g in range(struct.unpack(\">I\",data[so2+12:so2+16])[0]):
                s,e,_=struct.unpack(\">III\",data[so2+16+g*12:so2+28+g*12]); chars.update(range(s,e+1))
    missing=[hex(cp) for cp in (0x1ECD,0x1EC3,0x1EC7,0x1EA3,0x1EED,0x1EBF,0x1EEF,0x1EB5) if cp not in chars]
    assert not missing, f\"{p} missing {missing}\"
check_vi(\"/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf\")
check_vi(\"/usr/share/fonts/truetype/noto/NotoMono-Regular.ttf\")"
    test -f /usr/lib/systemd/system/nido-installer-fonts.service
    test -L /etc/systemd/system/graphical.target.wants/nido-installer-fonts.service
    test -x /usr/libexec/ubuntu-nido/fix-offline-netplan
    test -f /usr/lib/systemd/system/nido-offline-netplan-fix.service
    test -L /etc/systemd/system/multi-user.target.wants/nido-offline-netplan-fix.service
    test -x /usr/libexec/ubuntu-nido/detect-broadcom-wl
    /usr/libexec/ubuntu-nido/detect-broadcom-wl --self-test >/dev/null
    test -f /usr/lib/systemd/system/nido-broadcom-wl-detect.service
    test -L /etc/systemd/system/multi-user.target.wants/nido-broadcom-wl-detect.service
    test -x /usr/bin/nido-hw-probe
    /usr/bin/nido-hw-probe --self-test >/dev/null
    test -x /usr/libexec/ubuntu-nido/nido-hw-tune
    test -f /usr/share/nido-hw/profiles.json
    test -f /usr/lib/systemd/system/nido-hw-tune.service
    test -L /etc/systemd/system/multi-user.target.wants/nido-hw-tune.service
    test -f /etc/modprobe.d/nido-broadcom-wl.conf
    dpkg -s mesa-va-drivers >/dev/null 2>&1
    dpkg -s mesa-vulkan-drivers >/dev/null 2>&1
    command -v cloud-init >/dev/null
    if [ "$(dpkg --print-architecture)" = "amd64" ]; then
      test -f /usr/share/nido-broadcom-sta/broadcom-sta.ids
      ls /lib/modules/*/kernel/drivers/net/wireless/nido-wl/wl.ko* >/dev/null
      dpkg -s intel-media-va-driver >/dev/null 2>&1
      dpkg -s i965-va-driver >/dev/null 2>&1
      dpkg -s thermald >/dev/null 2>&1
      dpkg -s mbpfan >/dev/null 2>&1
      test -L /etc/modules-load.d/mbpfan.depend.conf
    fi
    test -f /usr/share/desktop-provision/whitelabel.yaml
    grep -q "^app-name: \"NidoOS\"\$" /usr/share/desktop-provision/whitelabel.yaml
    test -f /usr/share/desktop-provision/images/nidoos-logo-dark.svg
    test -f /usr/share/desktop-provision/images/nidoos-logo-light.svg
    test -f /usr/share/desktop-provision/slides/1/slide_vi_VN.html
    test -f /usr/share/desktop-provision/slides/1/slide_vi.html
    test -f /usr/share/desktop-provision/slides/1/slide_en.html
    test -f /usr/share/desktop-provision/slides/1/slide.html
    test -f /usr/share/ubuntu-nido/skills/ubuntu-nido-email/SKILL.md
    test -f /usr/local/share/applications/thunderbird_thunderbird.desktop
    test -f /usr/local/share/applications/gnome-initial-setup.desktop
    test -f /usr/local/share/applications/org.gnome.Yelp.desktop
    test -f /etc/skel/.config/gnome-initial-setup-done
    test ! -e /usr/share/applications/gnome-ubuntu-panel.desktop
    test ! -e /etc/xdg/autostart/update-notifier.desktop
    test ! -e /etc/xdg/autostart/ubuntu-advantage-notification.desktop
    test ! -e /etc/xdg/autostart/localsearch-3.desktop
    test -f /etc/goa.conf
    grep -q "^disable=exchange;kerberos$" /etc/goa.conf
    test ! -e /etc/xdg/autostart/org.gnome.Evolution-alarm-notify.desktop
    test -f /etc/xdg/autostart/nido-evolution-alarm-notify.desktop
    test -x /usr/libexec/ubuntu-nido/evolution-alarm-if-configured
    test ! -e /etc/xdg/autostart/snap-userd-autostart.desktop
    test ! -e /etc/apt/apt.conf.d/20packagekit
    test ! -e /etc/apt/apt.conf.d/20packagekit.nido-disabled
    test ! -e /usr/share/dbus-1/system-services/org.freedesktop.PackageKit.service
    test -L /etc/systemd/system/packagekit.service
    test -L /etc/systemd/system/ubuntu-advantage.service
    test -L /etc/systemd/system/ua-timer.timer
    test -L /etc/systemd/system/ua-reboot-cmds.service
    test -L /etc/systemd/system/apport-autoreport.timer
    test -L /etc/systemd/system/motd-news.timer
    test -L /etc/systemd/user/localsearch-3.service
    test -L /etc/systemd/user/gnome-initial-setup-first-login.service
    test -L /etc/systemd/user/update-notifier-release.path
    test -f /etc/systemd/zram-generator.conf
    test -f /usr/lib/systemd/zram-generator.conf.d/50-nidoos.conf
    test -f /usr/lib/systemd/system/earlyoom.service.d/10-nidoos.conf
    test -f /usr/lib/systemd/oomd.conf.d/50-nidoos.conf
    test -f /usr/lib/systemd/system/user@.service.d/50-nidoos-oomd.conf
    test -f /etc/udev/rules.d/60-nido-io-scheduler.rules
    test -f /etc/default/grub.d/60-nidoos.cfg
    test -f /etc/default/grub.d/zz-nidoos-kdump-guard.cfg
    test -x /etc/grub.d/09_nido_picker
    test -x /etc/grub.d/95_nido_picker_sync
    test -x /usr/libexec/ubuntu-nido/nido-boot-picker
    /usr/libexec/ubuntu-nido/nido-boot-picker --self-test >/dev/null
    test -x /usr/bin/nido-boot-ctl
    test -f /usr/share/grub/themes/nidoos/theme.txt
    test -L /usr/share/distro-info/nidoos.csv
    dpkg -s os-prober >/dev/null 2>&1
    dpkg -s python3-nautilus >/dev/null 2>&1
    dpkg -s earlyoom >/dev/null 2>&1
    dpkg -s systemd-zram-generator >/dev/null 2>&1
    grep -q "^Prompt=never$" /etc/update-manager/release-upgrades
    test -f /etc/xdg/autostart/ubuntu-nido-ime-sync.desktop
    grep -q "vielotus-vni" /etc/dconf/db/local.d/00-ubuntu-nido-settings
    grep -q "accent-color='\''teal'\''" /etc/dconf/db/local.d/00-ubuntu-nido-settings
    grep -q "dock-position='\''LEFT'\''" /etc/dconf/db/local.d/00-ubuntu-nido-settings
    test -x /usr/local/bin/himalaya
    dpkg -s gnome-calendar >/dev/null 2>&1
    test -f /usr/share/plymouth/themes/spinner/bgrt-fallback.png
    test -x /usr/bin/nidoai
    test -x /usr/libexec/nidoai/gateway-daemon
    test -f /usr/lib/systemd/user/nidoai-gateway.socket
    test -L /etc/systemd/user/sockets.target.wants/nidoai-gateway.socket
    test ! -e /etc/systemd/user/default.target.wants/nidoai-gateway.service
    test -f /etc/apparmor.d/nidoai-gateway
    test -f /etc/apparmor.d/nido-pkg-helper
    test -f /etc/sysctl.d/90-nidoos-hardening.conf
    test -f /etc/sysctl.d/91-nidoos-memory.conf
    test -f /etc/ufw/applications.d/nidoos
    test -x /usr/libexec/ubuntu-nido/configure-firewall
    /usr/libexec/ubuntu-nido/configure-firewall --self-test >/dev/null
    test -x /usr/bin/nido-security-verify
    /usr/bin/nido-security-verify --self-test >/dev/null
    /usr/bin/nido-security-verify --verify >/dev/null
    test -x /usr/bin/nidoagent
    test -x /usr/bin/nido-hub
    if [ -x /usr/libexec/nidoai/nidoai-sea ]; then
      test ! -d /usr/lib/nidoai/src
      test ! -d /usr/lib/nidoagent-cli
      ls /usr/lib/nido-hub/_*_native*.so >/dev/null
      /usr/bin/nidoagent --version | grep -q "^nidoagent "
    fi
    test -x /usr/bin/nido-doctor
    /usr/bin/nido-doctor --self-test >/dev/null
    test -x /usr/libexec/ubuntu-nido/ensure-apt-mirrors
    /usr/libexec/ubuntu-nido/ensure-apt-mirrors --self-test >/dev/null
    /usr/libexec/ubuntu-nido/ensure-apt-mirrors --check >/dev/null
    test -x /usr/lib/systemd/user-environment-generators/60-nido-vm-gsk
    /usr/lib/systemd/user-environment-generators/60-nido-vm-gsk --self-test >/dev/null
    test -x /usr/bin/nidooffice
    test -x /usr/bin/nidooffice-desktop
    test -x /usr/bin/pkcs11-helper
    /usr/bin/pkcs11-helper --self-test >/dev/null
    test -x /usr/libexec/nido-hub/nido-pkg-helper
    test -f /usr/lib/nido-hub/ai_discovery.py
    test -f /usr/lib/nido-hub/agent_accounts.py
    test -f /usr/lib/nido-hub/app_store.py
    test -f /usr/lib/nido-hub/markdown_render.py
    test -f /usr/lib/nido-hub/printer_probe.py
    test -f /usr/lib/nido-hub/self_test.py
    test -f /usr/lib/systemd/system/nido-native-first-cleanup.service
    /usr/bin/nido-hub --self-test >/dev/null
    test -x /usr/local/bin/genoffice
    test -x /opt/NidoOffice/genoffice
    test -f /usr/share/applications/nidooffice.desktop
    grep -q "^StartupWMClass=nidooffice$" /usr/share/applications/nidooffice.desktop
    grep -q "{nidooffice,genoffice}" /etc/apparmor.d/nidooffice
    grep -q -- "--enable-wayland-ime" /usr/bin/nidooffice-desktop
    dpkg -s nido-desktop >/dev/null 2>&1
    dpkg -s nidooffice-desktop >/dev/null 2>&1
    dpkg -s pcscd >/dev/null 2>&1
    dpkg -s libccid >/dev/null 2>&1
    dpkg -s opensc >/dev/null 2>&1
    dpkg -s opensc-pkcs11 >/dev/null 2>&1
    dpkg -s libnss3-tools >/dev/null 2>&1
    dpkg -s libsecret-tools >/dev/null 2>&1
    dpkg -s ubuntu-desktop-minimal >/dev/null 2>&1
    dpkg -s unattended-upgrades >/dev/null 2>&1
    dpkg -s fwupd >/dev/null 2>&1
    dpkg -s flatpak >/dev/null 2>&1
    dpkg -s brave-browser >/dev/null 2>&1
    test -f /etc/brave/policies/managed/00-nidoos-defaults.json
    dpkg -s vielotus >/dev/null 2>&1
    dpkg --compare-versions "$(dpkg-query -W -f="\${Version}" vielotus)" ge "2.0.11+senboard1"
    dpkg -s nido-ime-bridge >/dev/null 2>&1
    test -x /usr/lib/ibus/nido-ibus-vielotus
    test -x /usr/bin/nido-vielotus-settings
    /usr/lib/ibus/nido-ibus-vielotus --self-test >/dev/null
    dpkg -s nidobox >/dev/null 2>&1
    dpkg --compare-versions "$(dpkg-query -W -f="\${Version}" nidobox)" ge "1.5.0"
    dpkg -s showtime >/dev/null 2>&1 || dpkg -s totem >/dev/null 2>&1
    ! dpkg -s fcitx5 >/dev/null 2>&1
    ! dpkg -s libreoffice-core >/dev/null 2>&1
    ! dpkg -s rhythmbox >/dev/null 2>&1
    ! dpkg -s transmission-gtk >/dev/null 2>&1
    ! dpkg -s shotwell >/dev/null 2>&1
    test -x /usr/bin/nidobox
    test -x /usr/lib/nidobox/nidobox-engine
    test -x /usr/bin/ffmpeg
    test -f /usr/share/plymouth/themes/nidoos/nidoos.plymouth
    test -f /usr/share/pixmaps/nidoos-logo.png
    test -f /etc/dconf/db/gdm
    test -f /usr/share/ubuntu-nido/51nidoos-unattended-upgrades.conf
    ! grep -q -- "-updates" /usr/share/ubuntu-nido/51nidoos-unattended-upgrades.conf
    test ! -e /etc/apt/apt.conf.d/51nidoos-unattended-upgrades
    grep -q "^NAME=\"NidoOS\"\$" /etc/os-release
    grep -q "^LOGO=nidoos-logo\$" /etc/os-release
    dpkg-divert --list /usr/lib/os-release | grep -q "/usr/lib/os-release.ubuntu"
    dpkg-divert --list /etc/lsb-release | grep -q "/etc/lsb-release.ubuntu"
    # Safe, license-compliant ISO rootfs slimming pass (~200-350 MB unpacked reclaimed):
    # 1. Keep major Chromium/Electron UI locales (VI/EN/CJK/EU) and drop ~50 unused .pak files + 20 MB HTML notice
    for _loc_dir in /opt/NidoOffice/locales /opt/brave.com/brave/locales; do
      if [ -d "$_loc_dir" ]; then
        find "$_loc_dir" -maxdepth 1 -type f -name "*.pak" \
          ! -name "en-US.pak" ! -name "en-GB.pak" ! -name "vi.pak" \
          ! -name "zh-CN.pak" ! -name "zh-TW.pak" ! -name "ja.pak" \
          ! -name "ko.pak" ! -name "fr.pak" ! -name "de.pak" ! -name "es.pak" \
          -delete 2>/dev/null || true
      fi
    done
    rm -f /opt/NidoOffice/LICENSES.chromium.html
    # 2. Trim bulky non-copyright docs/changelogs/examples while preserving every copyright file and NidoOS package docs
    if [ -d /usr/share/doc ]; then
      find /usr/share/doc -type f ! -name "copyright*" ! -path "/usr/share/doc/nido*/*" -delete 2>/dev/null || true
      find /usr/share/doc -type d -empty -delete 2>/dev/null || true
    fi
    if [ -d /usr/share/help ]; then
      find /usr/share/help -mindepth 1 -maxdepth 1 -type d \
        ! -name "C" ! -name "en" ! -name "en_*" ! -name "vi" ! -name "vi_*" \
        -exec rm -rf {} + 2>/dev/null || true
    fi
    rm -rf /var/cache/man/* /var/lib/snapd/cache/* /usr/share/lintian/* /usr/share/linda/* 2>/dev/null || true
    /usr/bin/nido-security-verify --verify >/dev/null
    apt-get autoremove -y --purge || true
    apt-get clean
    rm -rf /var/lib/apt/lists/* /var/cache/apt/*.bin \
      /var/cache/debconf/*-old /var/lib/dpkg/*-old \
      /var/log/*.log /var/log/apt/* /root/.cache \
      /tmp/* /var/tmp/*
    date -u +"%Y-%m-%dT%H:%M:%SZ" > /etc/ubuntu-nido-customized
  '

  restore_and_verify_cdrom_sources
  umount_chroot
  ok "Customization verified and chroot unmounted."
}
