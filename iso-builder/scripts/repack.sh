#!/usr/bin/env bash
# Repack remastered SquashFS, sync install-sources.yaml, and build bootable hybrid ISO

clean_virtual_dirs() {
  local sfs="$WORK_DIR/squashfs"
  rm -rf "$sfs/tmp"/* "$sfs/var/tmp"/* 2>/dev/null || true
  # Restore systemd-resolved symlink so host CI DNS config never leaks into the ISO
  ln -snf ../run/systemd/resolve/stub-resolv.conf "$sfs/etc/resolv.conf"

  local dir
  for dir in proc sys dev run; do
    if [ -d "$sfs/$dir" ]; then
      find "$sfs/$dir" -mindepth 1 -delete 2>/dev/null || true
    else
      mkdir -p "$sfs/$dir"
    fi
  done
}

_run_snap_preseed_in_target() {
  local snap_preseed_bin="$1"
  local target_dir="$2"
  shift 2

  local mounted=()
  local rc=0

  mkdir -p "${target_dir}/dev" "${target_dir}/proc" "${target_dir}/sys"
  if ! mountpoint -q "${target_dir}/dev" 2>/dev/null; then
    mount --bind /dev "${target_dir}/dev"
    mounted+=("${target_dir}/dev")
  fi
  if ! mountpoint -q "${target_dir}/proc" 2>/dev/null; then
    mount -t proc proc "${target_dir}/proc"
    mounted+=("${target_dir}/proc")
  fi
  if ! mountpoint -q "${target_dir}/sys" 2>/dev/null; then
    mount --bind /sys "${target_dir}/sys"
    mounted+=("${target_dir}/sys")
  fi
  if [ -d /sys/kernel/security ] && ! mountpoint -q "${target_dir}/sys/kernel/security" 2>/dev/null; then
    mkdir -p "${target_dir}/sys/kernel/security" 2>/dev/null || true
    if mount --bind /sys/kernel/security "${target_dir}/sys/kernel/security" 2>/dev/null; then
      mounted+=("${target_dir}/sys/kernel/security")
    fi
  fi

  "$snap_preseed_bin" "$@" "$target_dir" || rc=$?

  local idx
  for (( idx=${#mounted[@]}-1; idx>=0; idx-- )); do
    umount "${mounted[$idx]}" 2>/dev/null || umount -l "${mounted[$idx]}" 2>/dev/null || true
  done
  return "$rc"
}

reset_and_prune_snap_seed() {
  local target_dir="$1"
  local require_installer="${2:-0}"
  local seed_yaml="${target_dir}/var/lib/snapd/seed/seed.yaml"
  if [ ! -f "$seed_yaml" ]; then
    return 0
  fi

  local snap_preseed=""
  if [ -x /usr/lib/snapd/snap-preseed ]; then
    snap_preseed="/usr/lib/snapd/snap-preseed"
  elif [ -x "${target_dir}/usr/lib/snapd/snap-preseed" ]; then
    snap_preseed="${target_dir}/usr/lib/snapd/snap-preseed"
  fi

  local extra_flags=()
  if [ "$require_installer" = "1" ]; then
    extra_flags+=(--require-installer)
  fi
  if [ "${NIDO_PRUNE_SNAP_RUNTIMES:-1}" = "1" ]; then
    extra_flags+=(--prune-unused-runtimes)
  fi

  if [ -n "$snap_preseed" ] && [ -f "${target_dir}/var/lib/snapd/state.json" ]; then
    info "  → Resetting pre-seeded snapd state in ${target_dir}..."
    _run_snap_preseed_in_target "$snap_preseed" "$target_dir" --reset || warn "snap-preseed --reset returned non-zero for ${target_dir}; continuing with deterministic cleanup."
  fi

  info "  → Pruning unwanted pre-seeded snaps (+ unused desktop content runtimes=${NIDO_PRUNE_SNAP_RUNTIMES:-1}) in ${target_dir}..."
  python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
    --rootfs "$target_dir" \
    --reset-state \
    ${extra_flags[@]+"${extra_flags[@]}"}

  if [ -n "$snap_preseed" ] && [ "${NIDO_SKIP_SNAP_RESEED:-0}" != "1" ]; then
    info "  → Re-preseeding clean snap seed in ${target_dir}..."
    if ! _run_snap_preseed_in_target "$snap_preseed" "$target_dir"; then
      warn "snap-preseed re-preseed failed for ${target_dir}; resetting to clean un-preseeded state (snapd.seeded.service will seed on first boot)."
      _run_snap_preseed_in_target "$snap_preseed" "$target_dir" --reset || true
      python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
        --rootfs "$target_dir" \
        --reset-state \
        ${extra_flags[@]+"${extra_flags[@]}"}
    fi
  fi

  rm -rf "${target_dir}/var/lib/snapd/cache"/* 2>/dev/null || true

  python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
    --rootfs "$target_dir" \
    --verify \
    ${extra_flags[@]+"${extra_flags[@]}"}

  if [ -d "${target_dir}/var/lib/snapd/seed/snaps" ]; then
    info "  → Remaining snap seed in ${target_dir} ($(du -sh "${target_dir}/var/lib/snapd/seed/snaps" 2>/dev/null | cut -f1)):"
    du -sh "${target_dir}/var/lib/snapd/seed/snaps"/*.snap 2>/dev/null | sed 's/^/      /' || true
  fi
}

repack_layered_live_overlays() {
  local casper_dir="$WORK_DIR/custom/casper"
  info "  → Creating pass-through minimal.standard.squashfs layer..."
  rm -rf "${WORK_DIR:?}/empty_standard" "${WORK_DIR:?}/live_delta" \
    "${WORK_DIR:?}/live_work" "${WORK_DIR:?}/live_merged"
  mkdir -p "$WORK_DIR/empty_standard" "$WORK_DIR/live_work" "$WORK_DIR/live_merged"

  mksquashfs "$WORK_DIR/empty_standard" "$casper_dir/minimal.standard.squashfs" \
    -comp "$SQUASHFS_COMP" "${SQUASHFS_OPTS[@]}"
  printf '0' > "$casper_dir/minimal.standard.size"
  rm -rf "${WORK_DIR:?}/empty_standard"

  info "  → Reconciling minimal.standard.live.squashfs against customized rootfs..."
  unsquashfs -d "$WORK_DIR/live_delta" "$WORK_DIR/orig_live.squashfs"
  python3 "$SCRIPT_DIR/scripts/reconcile_live_layer.py" \
    --base-rootfs "$WORK_DIR/squashfs" \
    --live-delta "$WORK_DIR/live_delta"

  if [ -f "$WORK_DIR/live_delta/var/lib/snapd/seed/seed.yaml" ]; then
    python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
      --rootfs "$WORK_DIR/live_delta" \
      --require-installer \
      --delta-only
  fi

  mount -t overlay overlay \
    -o "lowerdir=$WORK_DIR/squashfs,upperdir=$WORK_DIR/live_delta,workdir=$WORK_DIR/live_work" \
    "$WORK_DIR/live_merged"

  if [ "${NIDO_PRUNE_SNAP_RUNTIMES:-1}" = "1" ] && [ -d "$WORK_DIR/live-snap-stash" ]; then
    python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
      --restore-needed-from-stash "$WORK_DIR/live-snap-stash" \
      --rootfs "$WORK_DIR/live_merged" \
      --require-installer
  fi

  reset_and_prune_snap_seed "$WORK_DIR/live_merged" 1

  mount --bind /dev "$WORK_DIR/live_merged/dev"
  mount --bind /dev/pts "$WORK_DIR/live_merged/dev/pts"
  mount -t proc proc "$WORK_DIR/live_merged/proc"
  mount -t sysfs sysfs "$WORK_DIR/live_merged/sys"

  # Stage 100%-Vietnamese Flutter installer bundle ONLY inside the Live ISO delta layer
  # (0 bytes added to the installed minimal.squashfs target system).
  local installer_vi_dir="${NIDO_INSTALLER_VI_DIR:-$WORK_DIR/installer-vi-bundle}"
  if [ -x "${installer_vi_dir}/ubuntu_bootstrap" ] \
    && [ -f "${installer_vi_dir}/lib/libapp.so" ] \
    && [ -d "${installer_vi_dir}/data/flutter_assets" ]; then
    info "  → Staging 100%-Vietnamese Live Installer bundle into minimal.standard.live.squashfs..."
    rm -rf "$WORK_DIR/live_merged/usr/libexec/nido-installer/bundle"
    mkdir -p "$WORK_DIR/live_merged/usr/libexec/nido-installer/bundle"
    cp -a "${installer_vi_dir}/ubuntu_bootstrap" \
      "${installer_vi_dir}/lib" \
      "${installer_vi_dir}/data" \
      "$WORK_DIR/live_merged/usr/libexec/nido-installer/bundle/"
    [ -f "${installer_vi_dir}/manifest.json" ] && cp "${installer_vi_dir}/manifest.json" "$WORK_DIR/live_merged/usr/libexec/nido-installer/bundle/"
    chmod 755 "$WORK_DIR/live_merged/usr/libexec/nido-installer/bundle/ubuntu_bootstrap"
  fi

  # Stage NidoOS Live Plymouth GUI theme & clean casper-stop handler into Live delta ONLY
  # (installed OS in minimal.squashfs keeps its two-step nidoos theme untouched).
  local ply_live_src="$SCRIPT_DIR/config/plymouth-live"
  local ply_live_renderer="$SCRIPT_DIR/scripts/render_plymouth_live_assets.py"
  if [ -d "$ply_live_src" ] && [ -f "$ply_live_renderer" ]; then
    info "  → Staging NidoOS Live Plymouth GUI remove-medium screen into minimal.standard.live.squashfs..."
    mkdir -p "$WORK_DIR/live_merged/usr/share/plymouth/themes/nidoos-live" \
      "$WORK_DIR/live_merged/etc/systemd/system/casper.service.d" \
      "$WORK_DIR/live_merged/tmp/nido-ply-live"
    cp "$ply_live_src/nidoos-live.plymouth" "$WORK_DIR/live_merged/usr/share/plymouth/themes/nidoos-live/"
    cp "$ply_live_src/nidoos-live.script" "$WORK_DIR/live_merged/usr/share/plymouth/themes/nidoos-live/"
    cp "$ply_live_src/nido-casper-stop" "$WORK_DIR/live_merged/tmp/nido-ply-live/nido-casper-stop"
    cp "$ply_live_renderer" "$WORK_DIR/live_merged/tmp/nido-ply-live/render_plymouth_live_assets.py"
    chmod 0644 "$WORK_DIR/live_merged/usr/share/plymouth/themes/nidoos-live/nidoos-live.plymouth" \
      "$WORK_DIR/live_merged/usr/share/plymouth/themes/nidoos-live/nidoos-live.script"
    chmod 0755 "$WORK_DIR/live_merged/tmp/nido-ply-live/nido-casper-stop" \
      "$WORK_DIR/live_merged/tmp/nido-ply-live/render_plymouth_live_assets.py"
  fi

  chroot "$WORK_DIR/live_merged" /bin/bash -c '
    set -eE
    trap '\''echo "ERROR: live_merged verification failed at line ${LINENO}: ${BASH_COMMAND}" >&2'\'' ERR
    export DEBIAN_FRONTEND=noninteractive
    mapfile -t LIVE_PURGE < <(
      dpkg-query -W -f="\${db:Status-Abbrev}\t\${Package}\n" \
        "libreoffice*" "python3-uno" "uno-libs-private" "ure" "ure-java" "liblibreoffice*" "mythes-*" "hyphen-*" \
        "fcitx5" "fcitx5-*" \
        "aisleriot" "gnome-mahjongg" "gnome-mines" "gnome-sudoku" "quadrapassel" \
        "transmission-gtk" "transmission-common" "rhythmbox" "rhythmbox-data" "rhythmbox-plugins" \
        "shotwell" "shotwell-common" "remmina" "remmina-common" "remmina-plugin-*" "deja-dup" "thunderbird" "ibus-unikey" \
        "ubuntu-docs" "whoopsie" "apport-gtk" 2>/dev/null \
        | awk "\$1 ~ /^i/ && \$2 != \"vielotus\" { print \$2 }" \
        | sort -u || true
    )
    if dpkg -s ptyxis >/dev/null 2>&1; then
      mapfile -t TERM_PURGE < <(
        dpkg-query -W -f="\${db:Status-Abbrev}\t\${Package}\n" \
          "gnome-terminal" "gnome-terminal-data" "nautilus-extension-gnome-terminal" "xterm" 2>/dev/null \
          | awk "\$1 ~ /^i/ { print \$2 }" \
          | sort -u || true
      )
      LIVE_PURGE+=("${TERM_PURGE[@]}")
    fi
    if [ "${#LIVE_PURGE[@]}" -gt 0 ]; then
      apt-get purge -y "${LIVE_PURGE[@]}" || true
      apt-get autoremove -y --purge || true
    fi
    if dpkg -s ptyxis >/dev/null 2>&1; then
      rm -f \
        /usr/share/applications/org.gnome.Terminal.desktop \
        /usr/share/applications/debian-xterm.desktop \
        /usr/share/applications/debian-uxterm.desktop
    fi
    rm -rf /usr/lib/libreoffice /etc/libreoffice /usr/share/libreoffice \
      /usr/share/applications/libreoffice*.desktop \
      /usr/share/applications/*fcitx*.desktop \
      /etc/xdg/autostart/*fcitx*.desktop \
      /usr/share/applications/thunderbird*.desktop \
      /usr/share/applications/ibus-setup-Unikey.desktop \
      /var/lib/snapd/desktop/applications/thunderbird_*.desktop \
      /var/lib/snapd/desktop/applications/snap-store_*.desktop \
      /var/lib/snapd/desktop/applications/desktop-security-center_*.desktop \
      /var/lib/snapd/desktop/applications/firefox_*.desktop \
      /var/lib/snapd/desktop/applications/prompting-client_*.desktop \
      /var/lib/snapd/desktop/applications/firmware-updater_*.desktop \
      /var/lib/snapd/desktop/applications/mimeinfo.cache \
      /usr/share/applications/transmission*.desktop \
      /usr/share/applications/org.gnome.Rhythmbox3*.desktop \
      /usr/share/applications/org.gnome.Shotwell*.desktop \
      /usr/share/applications/org.remmina.Remmina*.desktop \
      /usr/share/applications/org.gnome.DejaDup*.desktop \
      /etc/xdg/autostart/org.gnome.DejaDup*.desktop \
      /etc/xdg/autostart/ubuntu-report-on-upgrade.desktop
    if [ -f /etc/casper.conf ]; then
      # Keep BUILD_SYSTEM="Ubuntu" so /scripts/casper-helpers sets MP_QUIET="-q"
      # (any other value sets MP_QUIET="" and breaks quoted `modprobe "${MP_QUIET}"`).
      cat > /etc/casper.conf <<CASPERCONF
export USERNAME="nidoos"
export USERFULLNAME="NidoOS Live"
export HOST="nidoos"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="NidoOS"
CASPERCONF
      chmod 0644 /etc/casper.conf
    fi
    if [ -x /tmp/nido-ply-live/render_plymouth_live_assets.py ]; then
      python3 /tmp/nido-ply-live/render_plymouth_live_assets.py \
        --out-dir /usr/share/plymouth/themes/nidoos-live
      chmod 0644 /usr/share/plymouth/themes/nidoos-live/*.png
      mkdir -p /etc/plymouth
      cat > /etc/plymouth/plymouthd.conf <<PLYCONF
[Daemon]
Theme=nidoos-live
ShowDelay=0
DeviceTimeout=5
PLYCONF
      chmod 0644 /etc/plymouth/plymouthd.conf
      ln -snf /usr/share/plymouth/themes/nidoos-live/nidoos-live.plymouth \
        /usr/share/plymouth/themes/default.plymouth
      CASPER_STOP="/sbin/casper-stop"
      [ -f "$CASPER_STOP" ] || CASPER_STOP="/usr/sbin/casper-stop"
      if [ -f "$CASPER_STOP" ] && [ -x /tmp/nido-ply-live/nido-casper-stop ]; then
        if [ "$(dpkg-divert --truename "$CASPER_STOP" 2>/dev/null || true)" = "$CASPER_STOP" ]; then
          dpkg-divert --local --rename --divert "${CASPER_STOP}.ubuntu" --add "$CASPER_STOP" 2>/dev/null || true
        fi
        cp -f /tmp/nido-ply-live/nido-casper-stop "$CASPER_STOP"
        chmod 0755 "$CASPER_STOP"
      fi
      cat > /etc/systemd/system/casper.service.d/10-nidoos-gui.conf <<CASPERDROP
[Service]
StandardOutput=null
StandardError=null
CASPERDROP
      chmod 0644 /etc/systemd/system/casper.service.d/10-nidoos-gui.conf
      rm -rf /tmp/nido-ply-live
    fi
    for sys_mf in /usr/share/applications/ubuntu-mimeapps.list /usr/share/applications/gnome-mimeapps.list; do
      if [ -f "$sys_mf" ]; then
        sed -i -E \
          -e "s/libreoffice-(writer|calc|impress)\.desktop/nidooffice.desktop/g" \
          -e "s/libreoffice-[A-Za-z0-9_.-]+\.desktop;?//g" \
          -e "s/thunderbird_thunderbird\.desktop;?//g" \
          -e "s/thunderbird\.desktop;?//g" \
          -e "s/snap-store[^;]*\.desktop;?//g" \
          -e "/^[^=[]+=$/d" \
          "$sys_mf" || true
        ! grep -q "libreoffice-" "$sys_mf"
        ! grep -q "thunderbird" "$sys_mf"
        ! grep -q "snap-store" "$sys_mf"
      fi
    done
    ldconfig
    if [ -f /usr/lib/systemd/system/nido-installer-fonts.service ]; then
      mkdir -p /etc/systemd/system/graphical.target.wants
      ln -snf /usr/lib/systemd/system/nido-installer-fonts.service \
        /etc/systemd/system/graphical.target.wants/nido-installer-fonts.service
    fi
    if [ -f /usr/lib/systemd/system/nido-offline-netplan-fix.service ]; then
      mkdir -p /etc/systemd/system/multi-user.target.wants
      ln -snf /usr/lib/systemd/system/nido-offline-netplan-fix.service \
        /etc/systemd/system/multi-user.target.wants/nido-offline-netplan-fix.service
    fi
    if [ -f /usr/lib/systemd/system/nido-broadcom-wl-detect.service ]; then
      mkdir -p /etc/systemd/system/multi-user.target.wants
      ln -snf /usr/lib/systemd/system/nido-broadcom-wl-detect.service \
        /etc/systemd/system/multi-user.target.wants/nido-broadcom-wl-detect.service
    fi
    # Live ISO layer ONLY (minimal.standard.live.squashfs; never copied to /target):
    # Prevent background APT/fwupd/fstrim timers from downloading/unpacking gigabytes
    # of upgrades into the RAM-backed Live overlay (/cow tmpfs) during Wi-Fi sessions,
    # and disable on-disk APT binary cache writes so Curtin host-side `apt-cache pkgnames`
    # never hits ENOSPC (28: No space left on device / IO Error saving source cache).
    mkdir -p /etc/systemd/system /etc/apt/apt.conf.d
    for live_mask_unit in \
      apt-daily.timer \
      apt-daily.service \
      apt-daily-upgrade.timer \
      apt-daily-upgrade.service \
      unattended-upgrades.service \
      fwupd-refresh.timer \
      fwupd-refresh.service \
      fstrim.timer \
      fstrim.service; do
      ln -snf /dev/null "/etc/systemd/system/${live_mask_unit}"
    done
    cat > /etc/apt/apt.conf.d/99-nido-live-nocache <<LIVENOCACHE
// NidoOS Live ISO only (minimal.standard.live.squashfs; never installed to /target).
// Prevents background APT periodic jobs and binary cache writes from filling Live tmpfs.
APT::Periodic::Enable "0";
APT::Periodic::Update-Package-Lists "0";
APT::Periodic::Download-Upgradeable-Packages "0";
APT::Periodic::Unattended-Upgrade "0";
Dir::Cache::pkgcache "";
Dir::Cache::srcpkgcache "";
LIVENOCACHE
    chmod 0644 /etc/apt/apt.conf.d/99-nido-live-nocache
    rm -f /var/cache/apt/*.bin
    for inst_desk in /var/lib/snapd/desktop/applications/ubuntu-desktop-bootstrap*.desktop; do
      if [ -f "$inst_desk" ]; then
        sed -i \
          -e "/^Name\[vi\]=/d" \
          -e "/^Comment\[vi\]=/d" \
          -e "s/^Name=.*/Name=Install NidoOS\nName[vi]=Cài đặt NidoOS/" \
          -e "s/^Comment=.*/Comment=Install NidoOS on your computer\nComment[vi]=Cài đặt NidoOS lên máy tính của bạn/" \
          -e "s/^Icon=.*/Icon=nidoos-logo/" \
          "$inst_desk" || true
      fi
    done
    if [ -d /usr/share/glib-2.0/schemas ]; then
      glib-compile-schemas /usr/share/glib-2.0/schemas/
    fi
    if [ -d /etc/dconf/db/local.d ]; then
      dconf compile /etc/dconf/db/local /etc/dconf/db/local.d || dconf update || true
    fi
    if [ -d /etc/dconf/db/gdm.d ]; then
      dconf compile /etc/dconf/db/gdm /etc/dconf/db/gdm.d || dconf update || true
    fi
    if command -v ibus >/dev/null 2>&1; then
      ibus write-cache --system >/dev/null 2>&1 || true
    fi
    if command -v fc-cache >/dev/null 2>&1; then
      fc-cache -rf >/dev/null 2>&1 || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
      gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
    fi
    if command -v update-desktop-database >/dev/null 2>&1; then
      update-desktop-database -q /usr/share/applications || true
      if [ -d /var/lib/snapd/desktop/applications ]; then
        update-desktop-database -q /var/lib/snapd/desktop/applications || true
      fi
    fi
    apt-get check
    rm -f /var/cache/apt/*.bin
    test -f /etc/apt/apt.conf.d/99-nido-live-nocache
    grep -q "^APT::Periodic::Enable \"0\";\$" /etc/apt/apt.conf.d/99-nido-live-nocache
    grep -q "^Dir::Cache::srcpkgcache \"\";\$" /etc/apt/apt.conf.d/99-nido-live-nocache
    test "$(readlink /etc/systemd/system/apt-daily.timer 2>/dev/null || true)" = "/dev/null"
    test "$(readlink /etc/systemd/system/apt-daily-upgrade.timer 2>/dev/null || true)" = "/dev/null"
    test "$(readlink /etc/systemd/system/unattended-upgrades.service 2>/dev/null || true)" = "/dev/null"
    test -x /sbin/init
    test -f /etc/fonts/conf.d/52-ubuntu-nido-vietnamese.conf
    test -f /usr/share/fonts/truetype/be-vietnam-pro/BeVietnamPro-Regular.ttf
    ! ls /usr/share/fonts/truetype/be-vietnam-pro/*\[wght\]*.ttf >/dev/null 2>&1
    fc-match -f "%{family}\n" ":charset=1ec7" | grep -Eq "Be Vietnam Pro|Noto Sans"
    fc-match -f "%{family}\n" "Ubuntu:charset=1ec7" | grep -Eq "Be Vietnam Pro|Noto Sans"
    fc-match -f "%{family}\n" "Ubuntu Mono" | grep -Eq "Noto Mono|Liberation Mono"
    fc-match -f "%{family}\n" "Ubuntu Mono:charset=1ec3" | grep -Eq "Noto Mono|Liberation Mono"
    fc-match -f "%{family}\n" "monospace:charset=1ec3" | grep -Eq "Noto Mono|Liberation Mono"
    ! fc-list : file | grep -q "/usr/share/fonts/truetype/ubuntu/"
    test -x /usr/libexec/ubuntu-nido/ensure-vietnamese-ime
    /usr/libexec/ubuntu-nido/ensure-vietnamese-ime --self-test >/dev/null
    test -x /usr/libexec/ubuntu-nido/bind-installer-fonts
    /usr/libexec/ubuntu-nido/bind-installer-fonts --self-test >/dev/null
    /usr/libexec/ubuntu-nido/bind-installer-fonts --verify-system >/dev/null
    test -L /etc/systemd/system/graphical.target.wants/nido-installer-fonts.service
    test -x /usr/libexec/ubuntu-nido/fix-offline-netplan
    /usr/libexec/ubuntu-nido/fix-offline-netplan --self-test >/dev/null
    test -L /etc/systemd/system/multi-user.target.wants/nido-offline-netplan-fix.service
    test -x /usr/libexec/ubuntu-nido/detect-broadcom-wl
    /usr/libexec/ubuntu-nido/detect-broadcom-wl --self-test >/dev/null
    test -L /etc/systemd/system/multi-user.target.wants/nido-broadcom-wl-detect.service
    command -v cloud-init >/dev/null
    test -f /usr/share/desktop-provision/whitelabel.yaml
    test -f /usr/share/desktop-provision/images/nidoos-logo-dark.svg
    test -f /usr/share/desktop-provision/slides/1/slide_vi_VN.html
    test -f /usr/share/desktop-provision/slides/1/slide_vi.html
    test -f /usr/share/desktop-provision/slides/1/slide_en.html
    test -f /usr/share/desktop-provision/slides/1/slide.html
    test -f /usr/share/plymouth/themes/nidoos-live/nidoos-live.plymouth
    test -f /usr/share/plymouth/themes/nidoos-live/nidoos-live.script
    test -f /usr/share/plymouth/themes/nidoos-live/remove-medium-card.png
    test -f /usr/share/plymouth/themes/nidoos-live/restarting-card.png
    grep -q "^Theme=nidoos-live\$" /etc/plymouth/plymouthd.conf
    grep -q "NIDOOS_EJECT_PROMPT" /sbin/casper-stop
    if [ -x /usr/libexec/nido-installer/bundle/ubuntu_bootstrap ]; then
      test -f /usr/libexec/nido-installer/bundle/lib/libapp.so
      test -d /usr/libexec/nido-installer/bundle/data/flutter_assets
      ! LD_LIBRARY_PATH="/usr/libexec/nido-installer/bundle/lib" ldd /usr/libexec/nido-installer/bundle/ubuntu_bootstrap | grep -q "not found"
    fi
    test -x /usr/local/bin/himalaya
    test -f /etc/goa.conf
    grep -q "^disable=exchange;kerberos$" /etc/goa.conf
    dpkg -s gnome-calendar >/dev/null
    test -f /etc/xdg/autostart/ubuntu-nido-ime-sync.desktop
    grep -q "vielotus-vni" /etc/dconf/db/local.d/00-ubuntu-nido-settings
    grep -q "vielotus" /usr/share/glib-2.0/schemas/90_nidoos-input-sources.gschema.override
    test -x /usr/bin/nidoai
    test -x /usr/bin/nidoagent
    test -x /usr/bin/nido-hub
    /usr/libexec/ubuntu-nido/ensure-apt-mirrors --fix >/dev/null
    /usr/libexec/ubuntu-nido/ensure-apt-mirrors --check >/dev/null
    test -x /usr/bin/nido-security-verify
    test -f /etc/apparmor.d/nidoai-gateway
    if [ -x /usr/libexec/nidoai/nidoai-sea ]; then
      test ! -d /usr/lib/nidoai/src
      ls /usr/lib/nido-hub/_*_native*.so >/dev/null
    fi
    test -x /usr/bin/nidobox
    test -x /usr/bin/nidooffice
    test -x /usr/bin/nidooffice-desktop
    test -x /usr/local/bin/genoffice
    test -x /opt/NidoOffice/genoffice
    grep -q "^StartupWMClass=nidooffice$" /usr/share/applications/nidooffice.desktop
    grep -q "{nidooffice,genoffice}" /etc/apparmor.d/nidooffice
    grep -q -- "--enable-wayland-ime" /usr/bin/nidooffice-desktop
    ! grep -q "libreoffice-" /etc/xdg/ubuntu-mimeapps.list
    dpkg -s nido-desktop >/dev/null
    dpkg -s nidooffice-desktop >/dev/null
    dpkg -s ubuntu-desktop-minimal >/dev/null
    dpkg -s vielotus >/dev/null
    dpkg -s nido-ime-bridge >/dev/null
    test -x /usr/lib/ibus/nido-ibus-vielotus
    /usr/lib/ibus/nido-ibus-vielotus --self-test >/dev/null
    dpkg -s nidobox >/dev/null
    dpkg --compare-versions "$(dpkg-query -W -f="\${Version}" nidobox)" ge "1.5.0"
    dpkg -s showtime >/dev/null 2>&1 || dpkg -s totem >/dev/null 2>&1
    dpkg -s casper >/dev/null
    ! dpkg -s fcitx5 >/dev/null 2>&1
    ! dpkg -s libreoffice-core >/dev/null 2>&1
    ! dpkg -s rhythmbox >/dev/null 2>&1
    ! dpkg -s transmission-gtk >/dev/null 2>&1
    ! dpkg -s shotwell >/dev/null 2>&1
    if dpkg -s ptyxis >/dev/null 2>&1; then
      test -x /usr/bin/ptyxis
      ! dpkg -s gnome-terminal >/dev/null 2>&1
    fi
  '

  python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
    --record-snapd-absent \
    --base-rootfs "$WORK_DIR/squashfs" \
    --merged "$WORK_DIR/live_merged" \
    --out-list "$WORK_DIR/live-snapd-absent.txt"

  umount_layers
  python3 "$SCRIPT_DIR/scripts/reconcile_live_layer.py" \
    --strip-overlay-xattrs "$WORK_DIR/live_delta"
  python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
    --apply-whiteouts \
    --live-delta "$WORK_DIR/live_delta" \
    --in-list "$WORK_DIR/live-snapd-absent.txt"
  python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
    --dedupe-live-delta "$WORK_DIR/live_delta" \
    --base-rootfs "$WORK_DIR/squashfs"
  rm -f "$WORK_DIR/live-snapd-absent.txt"

  rm -rf "${WORK_DIR:?}/live_delta/tmp/"* "${WORK_DIR:?}/live_delta/var/tmp/"* 2>/dev/null || true

  mksquashfs "$WORK_DIR/live_delta" "$casper_dir/minimal.standard.live.squashfs" \
    -comp "$SQUASHFS_COMP" "${SQUASHFS_OPTS[@]}"
  local live_bytes
  live_bytes="$(du -sxb "$WORK_DIR/live_delta" | cut -f1)"
  printf '%s' "$live_bytes" > "$casper_dir/minimal.standard.live.size"

  rm -rf "${WORK_DIR:?}/live_delta" "${WORK_DIR:?}/live_work" \
    "${WORK_DIR:?}/live_merged" "${WORK_DIR:?}/live-snap-stash" "$WORK_DIR/orig_live.squashfs"
  ok "Layered Casper stack packed and verified cleanly."
}

step_repack_squashfs() {
  ensure_work_tree
  umount_chroot
  clean_virtual_dirs

  local casper_mode="classic"
  local squashfs_target="filesystem.squashfs"
  local has_live_layer=0
  if [ -f "$WORK_DIR/casper-layout.env" ]; then
    # shellcheck disable=SC1090
    source "$WORK_DIR/casper-layout.env"
    casper_mode="${CASPER_MODE:-classic}"
    squashfs_target="${SQUASHFS_TARGET:-filesystem.squashfs}"
    has_live_layer="${HAS_LIVE_LAYER:-0}"
  fi

  rm -rf "${WORK_DIR:?}/live-snap-stash"
  if [ "$casper_mode" = "layered" ] && [ "$has_live_layer" = "1" ] && [ "${NIDO_PRUNE_SNAP_RUNTIMES:-1}" = "1" ]; then
    python3 "$SCRIPT_DIR/scripts/prune_snap_seed.py" \
      --stash-runtimes "$WORK_DIR/live-snap-stash" \
      --rootfs "$WORK_DIR/squashfs"
  fi

  reset_and_prune_snap_seed "$WORK_DIR/squashfs" 0

  # Export sorted Debian package manifest (Package<TAB>Version) for DistroWatch & release auditing
  local pkg_manifest="${OUTPUT_DIR}/${OUTPUT_ISO%.iso}.manifest"
  mkdir -p "$OUTPUT_DIR"
  if [ -d "$WORK_DIR/squashfs/var/lib/dpkg" ] && command -v dpkg-query >/dev/null 2>&1; then
    dpkg-query --admindir="$WORK_DIR/squashfs/var/lib/dpkg" -W -f='${Package}\t${Version}\n' \
      | LC_ALL=C sort > "$pkg_manifest"
    cp "$pkg_manifest" "$WORK_DIR/custom/casper/filesystem.manifest"
    if [ -f "$WORK_DIR/custom/casper/minimal.manifest" ]; then
      cp "$pkg_manifest" "$WORK_DIR/custom/casper/minimal.manifest"
    fi
    info "  → Wrote Debian package manifest ($(wc -l < "$pkg_manifest" | tr -d ' ') packages) -> $(basename "$pkg_manifest")"
  fi

  local out_sfs="$WORK_DIR/custom/casper/${squashfs_target}"
  info "  → Packing ${squashfs_target} (${SQUASHFS_COMP})..."
  mksquashfs "$WORK_DIR/squashfs" "$out_sfs" -comp "$SQUASHFS_COMP" "${SQUASHFS_OPTS[@]}"
  ok "SquashFS packed."

  local root_bytes
  root_bytes="$(du -sxb "$WORK_DIR/squashfs" | cut -f1)"
  info "  → Rootfs apparent size: $(awk -v b="$root_bytes" 'BEGIN { printf "%.2f GiB", b / 1073741824 }') (Subiquity min disk ≈ $(awk -v b="$root_bytes" 'BEGIN { printf "%.2f GiB", (b * 1.5 + 2443182080) / 1073741824 }'))"
  info "  → Top 12 rootfs directories before squashfs:"
  du -sh "$WORK_DIR/squashfs/usr/lib"/* "$WORK_DIR/squashfs/usr/share"/* "$WORK_DIR/squashfs/opt"/* "$WORK_DIR/squashfs/var/lib/snapd" 2>/dev/null \
    | sort -rh | head -n 12 | sed 's/^/      /' || true
  if [ "$casper_mode" = "layered" ]; then
    printf '%s' "$root_bytes" > "$WORK_DIR/custom/casper/minimal.size"
    if [ "$has_live_layer" = "1" ] && [ -f "$WORK_DIR/orig_live.squashfs" ]; then
      repack_layered_live_overlays
    fi
    if [ -f "$WORK_DIR/custom/casper/install-sources.yaml" ]; then
      python3 "$SCRIPT_DIR/scripts/update_install_sources.py" \
        --yaml "$WORK_DIR/custom/casper/install-sources.yaml" \
        --squashfs "$out_sfs" \
        --size-bytes "$root_bytes" \
        --name "NidoOS Desktop"
    fi
  else
    printf '%s' "$root_bytes" > "$WORK_DIR/custom/casper/filesystem.size"
  fi

  # IMPORTANT: Never replace casper/initrd with /boot/initrd.img-* from the
  # rootfs (that strips Casper live-boot hooks). Instead, preserve 100% of
  # casper/initrd intact and append a tiny 4-byte-aligned uncompressed CPIO
  # overlay replacing Ubuntu's Plymouth boot logos with NidoOS assets.
  local nido_logo="$SCRIPT_DIR/config/includes.chroot/usr/share/backgrounds/ubuntu-nido/nidoos-logo.png"
  if [ -f "$WORK_DIR/custom/casper/initrd" ] && [ -f "$nido_logo" ] && [ -f "$SCRIPT_DIR/scripts/patch_initrd_branding.py" ]; then
    info "  → Appending NidoOS Plymouth branding CPIO overlay to casper/initrd..."
    python3 "$SCRIPT_DIR/scripts/patch_initrd_branding.py" \
      --initrd "$WORK_DIR/custom/casper/initrd" \
      --logo "$nido_logo"
  else
    warn "Skipping casper/initrd branding overlay (missing initrd or nidoos-logo.png)."
  fi

  if [ "${CLEAN_OUTPUT:-false}" = "true" ]; then
    rm -rf "${WORK_DIR:?}/squashfs"
    info "Removed unpacked squashfs tree to free disk space before ISO mastering."
  fi
}

step_repack_iso() {
  if [ ! -d "$WORK_DIR/custom" ]; then
    error "Missing $WORK_DIR/custom directory for ISO repack."
  fi

  local source_iso=""
  [ -f "$WORK_DIR/source-iso.path" ] && source_iso="$(cat "$WORK_DIR/source-iso.path")"

  cd "${WORK_DIR:?}/custom" || return 1
  if [ -f ".disk/info" ]; then
    grep -Eq '^NidoOS [0-9]+\.[0-9]+(\.[0-9]+)? LTS "[^"]+" - Release (amd64|arm64) \([0-9]{8}\)$' ".disk/info" || {
      err "Invalid .disk/info format (breaks ubuntu-desktop-bootstrap): $(cat .disk/info)"
      return 1
    }
  fi
  find . -type f ! -name 'md5sum.txt' \
    ! -path './isolinux/isolinux.bin' ! -path './isolinux/boot.cat' \
    ! -path './boot/boot.cat' ! -path './boot.catalog' \
    ! -path './boot/grub/i386-pc/eltorito.img' -print0 \
    | sort -z | xargs -0 md5sum > md5sum.txt 2>/dev/null || true

  info "  → Building hybrid bootable ISO ($TARGET_ARCH)..."

  local eltorito_dump=""
  if [ -s "$WORK_DIR/eltorito.args" ]; then
    eltorito_dump="$(cat "$WORK_DIR/eltorito.args")"
  elif [ -n "$source_iso" ] && [ -f "$source_iso" ]; then
    eltorito_dump="$(xorriso -indev "$source_iso" -report_el_torito as_mkisofs 2>/dev/null || true)"
  fi

  local xorriso_args=()
  if [ -n "$eltorito_dump" ]; then
    mapfile -d '' -t xorriso_args < <(python3 -c '
import shlex, sys
tokens = shlex.split(sys.stdin.read())
out = []
i = 0
while i < len(tokens):
    tok = tokens[i]
    if tok in ("-V", "-volid") and i + 1 < len(tokens):
        out.extend([tok, "NidoOS"])
        i += 2
        continue
    out.append(tok)
    i += 1
sys.stdout.buffer.write(b"\0".join(t.encode() for t in out) + b"\0")
' <<< "$eltorito_dump")
  fi

  if [ "${#xorriso_args[@]}" -eq 0 ]; then
    xorriso_args=(-as mkisofs -r -J -joliet-long -iso-level 3 -full-iso9660-filenames -volid "NidoOS")
    if [ -f "boot/grub/i386-pc/eltorito.img" ]; then
      xorriso_args+=(-b boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table)
    elif [ -f "isolinux/isolinux.bin" ]; then
      xorriso_args+=(-b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table)
    fi
    if [ -f "EFI/boot/efiboot.img" ]; then
      xorriso_args+=(-eltorito-alt-boot -e EFI/boot/efiboot.img -no-emul-boot -append_partition 2 0xef EFI/boot/efiboot.img)
    fi
  else
    xorriso_args=(-as mkisofs "${xorriso_args[@]}")
  fi

  mkdir -p "$OUTPUT_DIR"
  xorriso "${xorriso_args[@]}" -output "$OUTPUT_DIR/$OUTPUT_ISO" .
  info "  → ISO Size Breakdown ($TARGET_ARCH, comp=$SQUASHFS_COMP):"
  du -sh casper/*.squashfs casper/initrd casper/vmlinuz pool 2>/dev/null | sed 's/^/      /' || true
  du -sh "$OUTPUT_DIR/$OUTPUT_ISO" 2>/dev/null | sed 's/^/      TOTAL ISO: /' || true
  cd "$SCRIPT_DIR" || return 1

  if [ "${CI:-}" = "true" ] && [ "${KEEP_BASE_ISO:-0}" != "1" ] && [ -n "$source_iso" ] && [ -f "$source_iso" ]; then
    rm -f "$source_iso"
    info "Removed base ISO after xorriso to free runner disk space."
  fi
}

step_repack() {
  info "[7/7] Repacking SquashFS and ISO..."
  step_repack_squashfs
  step_repack_iso
}

step_repack_and_clean() {
  step_repack
  safe_remove_work_dirs
}
