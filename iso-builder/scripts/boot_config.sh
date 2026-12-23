#!/usr/bin/env bash
# Configure GRUB / ISOLINUX branding, locale, and Plymouth splash flags

step_boot_config() {
  local iso_dir="$WORK_DIR/custom"
  local is_debug=false
  [ "${DEBUG_BOOT:-0}" = "1" ] && is_debug=true

  if $is_debug; then
    info "[2.5/7] Configuring debug boot (verbose kernel logs)..."
  else
    info "[2.5/7] Configuring Ubuntu-Nido bootloader branding..."
  fi

  local brand_name="NidoOS"
  local brand_title="Start ${brand_name} ${NIDO_VERSION}"
  local boot_splash="$SCRIPT_DIR/config/includes.chroot/usr/share/backgrounds/ubuntu-nido/splash.png"
  local grub_theme_src="$SCRIPT_DIR/config/includes.chroot/usr/share/grub/themes/nidoos"
  local asset_gen="$SCRIPT_DIR/../branding/generate-assets.py"

  mkdir -p "$iso_dir/boot/grub"
  if [ -f "$boot_splash" ]; then
    cp "$boot_splash" "$iso_dir/boot/grub/splash.png"
    if [ -d "$iso_dir/isolinux" ]; then
      cp "$boot_splash" "$iso_dir/isolinux/splash.png"
    fi
  fi

  # Stage NidoOS Teal-Slate GRUB2 graphical theme into ISO /boot/grub/themes/nidoos/
  if [ -f "$asset_gen" ]; then
    python3 "$asset_gen" \
      --grub-theme-dir "$iso_dir/boot/grub/themes/nidoos" \
      --grub-version "$NIDO_VERSION" >/dev/null
    ok "  Generated NidoOS GRUB2 boot theme (/boot/grub/themes/nidoos)"
  elif [ -d "$grub_theme_src" ] && [ -f "$grub_theme_src/theme.txt" ]; then
    rm -rf "$iso_dir/boot/grub/themes/nidoos"
    mkdir -p "$iso_dir/boot/grub/themes/nidoos"
    cp -a "$grub_theme_src/." "$iso_dir/boot/grub/themes/nidoos/"
    ok "  Copied prebuilt NidoOS GRUB2 boot theme (/boot/grub/themes/nidoos)"
  fi

  # Ensure a GRUB bitmap font is available for gfxterm graphical rendering
  if [ ! -f "$iso_dir/boot/grub/font.pf2" ]; then
    local host_font
    for host_font in /usr/share/grub/unicode.pf2 /boot/grub/fonts/unicode.pf2 /usr/share/grub/ascii.pf2; do
      if [ -f "$host_font" ]; then
        cp "$host_font" "$iso_dir/boot/grub/font.pf2"
        break
      fi
    done
  fi

  if [ -f "$iso_dir/.disk/info" ]; then
    # Ubuntu Desktop's ubuntu-desktop-bootstrap (ProductInfo) expects canonical
    # "<Name> <UbuntuVersion> LTS \"<Codename>\" - Release <Arch> (<YYYYMMDD>)" format.
    local release_codename=""
    release_codename="$(sed -n 's/.*"\([^"]*\)".*/\1/p' "$iso_dir/.disk/info" | head -n1)"
    if [ -z "$release_codename" ]; then
      case "${UBUNTU_CODENAME:-}" in
        resolute) release_codename="Resolute Raccoon" ;;
        noble)    release_codename="Noble Numbat" ;;
        plucky)   release_codename="Plucky Puffin" ;;
        oracular) release_codename="Oracular Oriole" ;;
        questing) release_codename="Questing Quokka" ;;
        *)        release_codename="${UBUNTU_CODENAME:-LTS}" ;;
      esac
    fi
    local build_stamp
    build_stamp="$(date -u +%Y%m%d)"
    printf 'NidoOS %s LTS "%s" - Release %s (%s)\n' \
      "${UBUNTU_VERSION:-26.04}" "$release_codename" "$TARGET_ARCH" "$build_stamp" > "$iso_dir/.disk/info"
    ok "  Updated .disk/info release label ($(cat "$iso_dir/.disk/info"))"
  fi

  local cfg
  while IFS= read -r -d '' cfg; do
    python3 - "$cfg" "$brand_name" "$brand_title" "$NIDO_VERSION" "${DEBUG_BOOT:-0}" "${NIDO_DEFAULT_LOCALE:-en_US.UTF-8}" <<'PY'
import re
import sys
from pathlib import Path

cfg_path = Path(sys.argv[1])
brand_name, brand_title, nido_ver, debug_flag, default_locale = sys.argv[2:7]
is_debug = debug_flag == "1"
if default_locale not in ("en_US.UTF-8", "vi_VN.UTF-8"):
    default_locale = "en_US.UTF-8"
raw = cfg_path.read_text(encoding="utf-8", errors="replace")
is_main_grub = (
    cfg_path.name == "grub.cfg"
    and cfg_path.parent.name == "grub"
    and "menuentry" in raw.lower()
)

# Strip any previous NidoOS theme or secondary locale blocks so repeated runs remain 100% idempotent
raw = re.sub(
    r"(?ms)^# BEGIN NIDOOS GRUB THEME\n.*?^# END NIDOOS GRUB THEME\n*",
    "",
    raw,
)
raw = re.sub(
    r"(?ms)^# BEGIN NIDOOS SECONDARY LOCALE ENTRY\n.*?^# END NIDOOS SECONDARY LOCALE ENTRY\n*",
    "",
    raw,
)
raw = re.sub(
    r"(?ms)^# BEGIN NIDOOS VERIFY USB ENTRY\n.*?^# END NIDOOS VERIFY USB ENTRY\n*",
    "",
    raw,
)

# Drop noisy OEM install menuentry blocks on ISO boot menus (unneeded clutter)
if cfg_path.suffix == ".cfg" and cfg_path.name in ("grub.cfg", "loopback.cfg"):
    raw = re.sub(
        r'(?ms)^[ \t]*menuentry[ \t]+["\']OEM install[^"\']*["\'][^\{]*\{.*?\n[ \t]*\}\n*',
        "",
        raw,
    )

out_lines: list[str] = []
for line in raw.splitlines():
    stripped = line.lstrip()
    low = stripped.lower()

    if is_main_grub and (
        re.match(r"^set\s+timeout\s*=", low)
        or re.match(r"^set\s+timeout_style\s*=", low)
        or re.match(r"^set\s+menu_color_(?:normal|highlight)\s*=", low)
        or re.match(r"^set\s+color_(?:normal|highlight)\s*=", low)
    ):
        # Replaced cleanly by our unified NidoOS theme header block below
        continue

    if low.startswith(("menuentry ", "menuentry\t", "menu label ")):
        # Normalize idempotently so repeated runs never duplicate brand tokens
        norm = re.sub(
            rf"(?:Start\s+)?(?:{re.escape(brand_name)}|Ubuntu-Nido)(?:-Nido)*\s+{re.escape(nido_ver)}(?:\s+\([^)]+\))?",
            "Try or Install Ubuntu",
            line,
        )
        norm = re.sub(rf"(?:{re.escape(brand_name)}|Ubuntu-Nido)(?:-Nido)*", "Ubuntu", norm)
        norm = re.sub(r"Ubuntu(?:-Nido)+", "Ubuntu", norm)

        def _brand_repl(m: re.Match[str]) -> str:
            tok = m.group(0)
            tok_low = tok.lower()
            if tok == "Try or Install Ubuntu":
                return brand_title
            if "safe graphics" in tok_low:
                return f"{brand_name} (Safe Graphics)"
            if tok == "Boot from next volume":
                return "Boot from Existing Drive"
            if tok == "Test memory":
                return "Memory Test"
            return brand_name

        line = re.sub(
            r"Try or Install Ubuntu|Ubuntu \([Ss]afe [Gg]raphics\)|Boot from next volume|Test memory|\bUbuntu\b",
            _brand_repl,
            norm,
        )
    elif low.startswith(("linux ", "linux\t", "linuxefi ", "linuxefi\t", "append ", "append\t")) and (
        "/casper/vmlinuz" in line or "boot=casper" in line
    ):
        if is_debug:
            indent = line[: len(line) - len(stripped)]
            cleaned = re.sub(
                r"(?<!\S)(?:quiet|splash|loglevel=3|rd\.udev\.log_level=3|systemd\.show_status=false|rd\.systemd\.show_status=false|vt\.global_cursor_default=0)(?!\S)",
                "",
                stripped,
            )
            cleaned = re.sub(r" {2,}", " ", cleaned).strip()
            line = f"{indent}{cleaned}"
        else:
            for quiet_arg in (
                "fsck.mode=skip",
                "loglevel=3",
                "rd.udev.log_level=3",
                "systemd.show_status=false",
                "rd.systemd.show_status=false",
                "vt.global_cursor_default=0",
            ):
                if not re.search(rf"(?<!\S){re.escape(quiet_arg)}(?!\S)", line):
                    if re.search(r"(?<!\S)---(?=\s|$)", line):
                        line = re.sub(r"\s+---(?=\s|$)", f" {quiet_arg} ---", line, count=1)
                    else:
                        line = f"{line.rstrip()} {quiet_arg}"
        if not re.search(r"(?<!\S)locale=", line):
            if re.search(r"(?<!\S)---(?=\s|$)", line):
                line = re.sub(r"\s+---(?=\s|$)", f" locale={default_locale} ---", line, count=1)
            else:
                line = f"{line.rstrip()} locale={default_locale}"

    out_lines.append(line)

body = "\n".join(out_lines).lstrip("\n")

if is_main_grub:
    theme_block = (
        "# BEGIN NIDOOS GRUB THEME\n"
        "set timeout_style=menu\n"
        "set timeout=4\n"
        "set menu_color_normal=light-gray/black\n"
        "set menu_color_highlight=white/cyan\n"
        "set color_normal=light-gray/black\n"
        "set color_highlight=white/cyan\n"
        "set nido_font_ok=0\n"
        "if loadfont unicode ; then\n"
        "  set nido_font_ok=1\n"
        "elif loadfont /boot/grub/fonts/unicode.pf2 ; then\n"
        "  set nido_font_ok=1\n"
        "elif loadfont /boot/grub/font.pf2 ; then\n"
        "  set nido_font_ok=1\n"
        "fi\n"
        "if [ \"$nido_font_ok\" = \"1\" ]; then\n"
        "  set gfxmode=auto\n"
        "  set gfxpayload=keep\n"
        "  insmod efi_gop\n"
        "  if [ \"$grub_cpu\" != \"arm64\" ]; then\n"
        "    insmod efi_uga\n"
        "  fi\n"
        "  insmod all_video\n"
        "  insmod gfxterm\n"
        "  insmod png\n"
        "  insmod gfxmenu\n"
        "  terminal_output gfxterm\n"
        "  if [ -f /boot/grub/themes/nidoos/theme.txt ]; then\n"
        "    set theme=/boot/grub/themes/nidoos/theme.txt\n"
        "    export theme\n"
        "  elif [ -f /boot/grub/splash.png ]; then\n"
        "    background_image /boot/grub/splash.png\n"
        "  fi\n"
        "fi\n"
        "# END NIDOOS GRUB THEME\n\n"
    )
    body = theme_block + body
    verify_block = (
        "# BEGIN NIDOOS VERIFY USB ENTRY\n"
        f'menuentry "{brand_name} (Verify USB Integrity)" {{\n'
        "\tset gfxpayload=keep\n"
        f"\tlinux\t/casper/vmlinuz locale={default_locale} quiet splash ---\n"
        "\tinitrd\t/casper/initrd\n"
        "}\n"
        "# END NIDOOS VERIFY USB ENTRY\n"
    )
    efi_marker = re.search(r'(?m)^(?:grub_platform|if\s+\[\s*"\$grub_platform")', body)
    if efi_marker:
        body = body[: efi_marker.start()] + verify_block + body[efi_marker.start() :]
    else:
        body = body.rstrip("\n") + "\n" + verify_block

cfg_path.write_text(body + ("\n" if not body.endswith("\n") else ""), encoding="utf-8")
PY
    ok "  Updated boot config: $(basename "$cfg")"
  done < <(find "$iso_dir" \( -path "*/grub/*.cfg" -o -path "*/EFI/boot/*.cfg" -o -path "*/isolinux/*.cfg" -o -path "*/syslinux/*.cfg" \) -type f -print0 2>/dev/null)

  ok "[2.5/7] Boot config complete."
}
