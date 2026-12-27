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

  # Optional crisp anti-aliased UI fonts for GRUB2 Icon Picker when grub-mkfont is available
  if command -v grub-mkfont >/dev/null 2>&1 && [ -d "$iso_dir/boot/grub/themes/nidoos" ]; then
    local ttf_src=""
    local cand_ttf
    for cand_ttf in \
      "$SCRIPT_DIR/config/includes.chroot/usr/share/fonts/truetype/be-vietnam-pro/BeVietnamPro-Medium.ttf" \
      /usr/share/fonts/truetype/be-vietnam-pro/BeVietnamPro-Medium.ttf \
      /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf \
      /usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf; do
      if [ -f "$cand_ttf" ]; then
        ttf_src="$cand_ttf"
        break
      fi
    done
    if [ -n "$ttf_src" ]; then
      grub-mkfont -s 20 -n "NidoUI" -o "$iso_dir/boot/grub/themes/nidoos/nido-ui-20.pf2" "$ttf_src" >/dev/null 2>&1 || true
      grub-mkfont -s 16 -n "NidoUI" -o "$iso_dir/boot/grub/themes/nidoos/nido-ui-16.pf2" "$ttf_src" >/dev/null 2>&1 || true
      grub-mkfont -s 14 -n "NidoUI" -o "$iso_dir/boot/grub/themes/nidoos/nido-ui-14.pf2" "$ttf_src" >/dev/null 2>&1 || true
    fi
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
raw = re.sub(
    r"(?ms)^# BEGIN NIDOOS BACK TO PICKER ENTRY\n.*?^# END NIDOOS BACK TO PICKER ENTRY\n*",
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

def _ensure_menu_class(menu_line: str, cls_name: str) -> str:
    if "--class " in menu_line or "{" not in menu_line:
        return menu_line
    head, tail = menu_line.split("{", 1)
    return f"{head.rstrip()} --class {cls_name} {{{tail}"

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
        if is_main_grub and stripped.lower().startswith("menuentry"):
            l_low = line.lower()
            if brand_title.lower() in l_low:
                line = _ensure_menu_class(line, "nidoos")
            elif "safe graphics" in l_low:
                line = _ensure_menu_class(line, "safe")
            elif "verify usb" in l_low:
                line = _ensure_menu_class(line, "usb")
            elif "uefi firmware" in l_low:
                line = _ensure_menu_class(line, "uefi")
            elif "memory test" in l_low:
                line = _ensure_menu_class(line, "recovery")
            elif "existing drive" in l_low:
                line = _ensure_menu_class(line, "os")
    elif low.startswith(("linux ", "linux\t", "linuxefi ", "linuxefi\t", "append ", "append\t")) and (
        "/casper/vmlinuz" in line or "boot=casper" in line
    ):
        if is_debug:
            indent = line[: len(line) - len(stripped)]
            cleaned = re.sub(
                r"(?<!\S)(?:quiet|splash|loglevel=[0-7]|udev\.log_level=[0-7]|rd\.udev\.log_level=[0-7]|systemd\.show_status=false|rd\.systemd\.show_status=false|vt\.global_cursor_default=0|plymouth\.ignore-serial-consoles)(?!\S)",
                "",
                stripped,
            )
            cleaned = re.sub(r" {2,}", " ", cleaned).strip()
            line = f"{indent}{cleaned}"
        else:
            line = re.sub(r"(?<!\S)(?:loglevel=3|udev\.log_level=3|rd\.udev\.log_level=3)(?!\S)\s*", "", line)
            for quiet_arg in (
                "quiet",
                "splash",
                "fsck.mode=skip",
                "loglevel=0",
                "udev.log_level=0",
                "rd.udev.log_level=0",
                "systemd.show_status=false",
                "rd.systemd.show_status=false",
                "vt.global_cursor_default=0",
                "plymouth.ignore-serial-consoles",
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
    # Extract primary "Start NidoOS ..." menuentry block to power the ultra-clean Live Icon Picker
    primary_match = re.search(
        rf'(?ms)^[ \t]*menuentry[ \t]+["\']{re.escape(brand_title)}["\'][^\{{\n]*\{{.*?\n[ \t]*\}}',
        body,
    )
    picker_cfg_path = cfg_path.parent / "nido-live-picker.cfg"
    if primary_match is not None:
        primary_block = primary_match.group(0).strip()
        picker_cfg = (
            "# NidoOS Live Simple Icon Boot Picker (press Esc for Safe Graphics, USB Verify & UEFI)\n"
            "set default=0\n"
            "set timeout_style=menu\n"
            "set timeout=4\n"
            "if [ -f /boot/grub/themes/nidoos/theme.txt ]; then\n"
            "  set theme=/boot/grub/themes/nidoos/theme.txt\n"
            "  export theme\n"
            "fi\n\n"
            f"{primary_block}\n"
        )
        picker_cfg_path.write_text(picker_cfg, encoding="utf-8")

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
        "for _nido_pf2 in /boot/grub/themes/nidoos/nido-ui-20.pf2 /boot/grub/themes/nidoos/nido-ui-16.pf2 /boot/grub/themes/nidoos/nido-ui-14.pf2 ; do\n"
        "  if [ -f \"$_nido_pf2\" ]; then\n"
        "    loadfont \"$_nido_pf2\"\n"
        "  fi\n"
        "done\n"
        "if [ \"$nido_font_ok\" = \"1\" ]; then\n"
        "  set gfxmode=1920x1080x32,1920x1080,1440x900,1280x800,auto\n"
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
        "insmod keystatus\n"
        "set _nido_live_adv=0\n"
        "if keystatus --shift; then\n"
        "  set _nido_live_adv=1\n"
        "elif keystatus --alt; then\n"
        "  set _nido_live_adv=1\n"
        "fi\n"
        "if [ \"$_nido_live_adv\" = \"0\" ]; then\n"
        "  if [ -f /boot/grub/nido-live-picker.cfg ]; then\n"
        "    configfile /boot/grub/nido-live-picker.cfg\n"
        "  fi\n"
        "fi\n"
        "# Advanced Live troubleshooting view (reached via Esc in Simple Picker or Shift/Alt at boot)\n"
        "set timeout_style=menu\n"
        "set timeout=-1\n"
        "if [ -f /boot/grub/themes/nidoos/theme-advanced.txt ]; then\n"
        "  set theme=/boot/grub/themes/nidoos/theme-advanced.txt\n"
        "  export theme\n"
        "fi\n"
        "# END NIDOOS GRUB THEME\n\n"
    )
    body = theme_block + body
    verify_block = (
        "# BEGIN NIDOOS VERIFY USB ENTRY\n"
        f'menuentry "{brand_name} (Verify USB Integrity)" --class usb {{\n'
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
    back_block = (
        "\n# BEGIN NIDOOS BACK TO PICKER ENTRY\n"
        'if [ -f /boot/grub/nido-live-picker.cfg ]; then\n'
        'menuentry "Back to Boot Picker" --class back --hotkey=b {\n'
        "\tconfigfile /boot/grub/nido-live-picker.cfg\n"
        "}\n"
        "fi\n"
        "# END NIDOOS BACK TO PICKER ENTRY\n"
    )
    body = body.rstrip("\n") + back_block

cfg_path.write_text(body + ("\n" if not body.endswith("\n") else ""), encoding="utf-8")
PY
    ok "  Updated boot config: $(basename "$cfg")"
  done < <(find "$iso_dir" \( -path "*/grub/*.cfg" -o -path "*/EFI/boot/*.cfg" -o -path "*/isolinux/*.cfg" -o -path "*/syslinux/*.cfg" \) -type f -print0 2>/dev/null)

  ok "[2.5/7] Boot config complete."
}
