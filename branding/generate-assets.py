#!/usr/bin/env python3
"""Generate deterministic PNG/SVG branding assets for NidoOS.

Uses Python standard library only (zlib + struct) so it runs cleanly on
macOS, Ubuntu chroot, and CI runners without Pillow or ImageMagick.
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import struct
import zlib
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
NATURE_WALLPAPERS_DIR = ROOT_DIR / "branding" / "wallpapers"
NATURE_WALLPAPER_FILES = (
    "wallpaper-halong.jpg",
    "wallpaper-halong-light.jpg",
    "wallpaper-highlands.jpg",
    "wallpaper-highlands-light.jpg",
)
OUT_DIR = (
    ROOT_DIR
    / "iso-builder"
    / "config"
    / "includes.chroot"
    / "usr"
    / "share"
    / "backgrounds"
    / "ubuntu-nido"
)

NIDOOS_LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="nidoBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E293B" />
      <stop offset="100%" stop-color="#0B1120" />
    </linearGradient>
    <linearGradient id="nidoAmber" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FBBF24" />
      <stop offset="100%" stop-color="#EA580C" />
    </linearGradient>
    <linearGradient id="nidoEmerald" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#059669" />
      <stop offset="100%" stop-color="#34D399" />
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="54" fill="url(#nidoBg)" stroke="#334155" stroke-width="4" />
  <rect x="64" y="64" width="28" height="128" rx="14" fill="url(#nidoEmerald)" />
  <rect x="164" y="64" width="28" height="128" rx="14" fill="#E2E8F0" />
  <path d="M78 78 L178 178" stroke="url(#nidoAmber)" stroke-width="30" stroke-linecap="round" />
  <circle cx="178" cy="78" r="11" fill="#FBBF24" />
</svg>
"""


NIDOOS_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16">
  <rect x="2.2" y="2" width="2.4" height="12" rx="1.2" fill="#bebebe" />
  <rect x="11.4" y="2" width="2.4" height="12" rx="1.2" fill="#bebebe" />
  <path d="M3.4 3.2 L12.6 12.8" stroke="#bebebe" stroke-width="2.4" stroke-linecap="round" />
</svg>
"""

NIDOOS_APP_GRID_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16">
  <rect x="2" y="2" width="5" height="5" rx="1.6" fill="#bebebe" />
  <circle cx="11.5" cy="4.5" r="2.5" fill="#bebebe" />
  <rect x="2" y="9" width="5" height="5" rx="1.6" fill="#bebebe" />
  <rect x="9" y="9" width="5" height="5" rx="1.6" fill="#bebebe" />
</svg>
"""

NIDOBOX_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" fill="none">
  <path d="M8 1.6 L13.8 4.8 V11.2 L8 14.4 L2.2 11.2 V4.8 Z" stroke="#bebebe" stroke-width="1.5" stroke-linejoin="round" />
  <path d="M2.4 5.0 L8 8.1 L13.6 5.0 M8 8.1 V14.2" stroke="#bebebe" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
</svg>
"""

NIDOAI_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16">
  <path d="M8 1.5 L9.7 6.3 L14.5 8 L9.7 9.7 L8 14.5 L6.3 9.7 L1.5 8 L6.3 6.3 Z" fill="#bebebe" />
</svg>
"""

NIDOAI_LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="nidoAiBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#182433" />
      <stop offset="100%" stop-color="#0B1117" />
    </linearGradient>
    <linearGradient id="nidoAiStar" x1="15%" y1="10%" x2="85%" y2="90%">
      <stop offset="0%" stop-color="#5EEAD4" />
      <stop offset="52%" stop-color="#14B8A6" />
      <stop offset="100%" stop-color="#0D9488" />
    </linearGradient>
    <linearGradient id="nidoAiSpark" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FDE68A" />
      <stop offset="100%" stop-color="#F59E0B" />
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="54" fill="url(#nidoAiBg)" stroke="#243547" stroke-width="4" />
  <circle cx="128" cy="128" r="82" fill="none" stroke="#14B8A6" stroke-opacity="0.18" stroke-width="3" />
  <path d="M128 50 L147 109 L206 128 L147 147 L128 206 L109 147 L50 128 L109 109 Z" fill="url(#nidoAiStar)" />
  <circle cx="128" cy="128" r="14" fill="#EDF3F2" fill-opacity="0.92" />
  <path d="M180 62 L185.5 76.5 L200 82 L185.5 87.5 L180 102 L174.5 87.5 L160 82 L174.5 76.5 Z" fill="url(#nidoAiSpark)" />
</svg>
"""

NIDOOFFICE_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" fill="none">
  <rect x="2.5" y="1.8" width="11" height="12.4" rx="2.2" stroke="#bebebe" stroke-width="1.45" />
  <line x1="5.2" y1="5.6" x2="10.8" y2="5.6" stroke="#bebebe" stroke-width="1.35" stroke-linecap="round" />
  <line x1="5.2" y1="8.3" x2="10.8" y2="8.3" stroke="#bebebe" stroke-width="1.35" stroke-linecap="round" />
  <line x1="5.2" y1="11.0" x2="8.6" y2="11.0" stroke="#bebebe" stroke-width="1.35" stroke-linecap="round" />
</svg>
"""

SENBOARD_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" fill="none">
  <rect x="1.6" y="3.5" width="12.8" height="9" rx="2" stroke="#bebebe" stroke-width="1.4" />
  <path d="M4.2 6.5 H5.4 M7.4 6.5 H8.6 M10.6 6.5 H11.8 M4.8 9.6 H11.2" stroke="#bebebe" stroke-width="1.45" stroke-linecap="round" />
</svg>
"""

NIDO_SEARCH_SYMBOLIC_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" fill="none">
  <circle cx="7.1" cy="7.1" r="4.6" stroke="#bebebe" stroke-width="1.55" />
  <line x1="10.6" y1="10.6" x2="14.0" y2="14.0" stroke="#bebebe" stroke-width="1.6" stroke-linecap="round" />
</svg>
"""

NIDOFLEET_LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="fleetBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E293B" />
      <stop offset="100%" stop-color="#0B1120" />
    </linearGradient>
    <linearGradient id="fleetTeal" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#2DD4BF" />
      <stop offset="100%" stop-color="#059669" />
    </linearGradient>
    <linearGradient id="fleetAmber" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FBBF24" />
      <stop offset="100%" stop-color="#EA580C" />
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="54" fill="url(#fleetBg)" stroke="#334155" stroke-width="4" />
  <path d="M128 48 L194 74 V124 C194 166 166 196 128 212 C90 196 62 166 62 124 V74 Z" fill="#0F172A" fill-opacity="0.88" stroke="url(#fleetTeal)" stroke-width="10" stroke-linejoin="round" />
  <line x1="128" y1="96" x2="94" y2="152" stroke="#34D399" stroke-width="10" stroke-linecap="round" />
  <line x1="128" y1="96" x2="162" y2="152" stroke="#E2E8F0" stroke-width="10" stroke-linecap="round" />
  <line x1="94" y1="152" x2="162" y2="152" stroke="#14B8A6" stroke-width="8" stroke-linecap="round" stroke-opacity="0.8" />
  <circle cx="128" cy="96" r="16" fill="url(#fleetAmber)" />
  <circle cx="94" cy="152" r="13" fill="#34D399" />
  <circle cx="162" cy="152" r="13" fill="#E2E8F0" />
</svg>
"""


def _nidoos_wordmark_svg(dark: bool) -> str:
    """Pure-geometry NidoOS crest + vector path wordmark (zero <text> tags for flutter_svg)."""
    fg = "#F8FAFC" if dark else "#0F172A"
    accent = "#10B981" if dark else "#0D9488"
    badge_stroke = "#334155" if dark else "#CBD5E1"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 120" width="360" height="120">
  <defs>
    <linearGradient id="wlBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E293B" />
      <stop offset="100%" stop-color="#0B1120" />
    </linearGradient>
    <linearGradient id="wlAmber" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FBBF24" />
      <stop offset="100%" stop-color="#EA580C" />
    </linearGradient>
    <linearGradient id="wlEmerald" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#059669" />
      <stop offset="100%" stop-color="#34D399" />
    </linearGradient>
  </defs>
  <g transform="translate(8 10) scale(0.39)">
    <rect x="12" y="12" width="232" height="232" rx="54" fill="url(#wlBg)" stroke="{badge_stroke}" stroke-width="5" />
    <rect x="64" y="64" width="28" height="128" rx="14" fill="url(#wlEmerald)" />
    <rect x="164" y="64" width="28" height="128" rx="14" fill="#E2E8F0" />
    <path d="M78 78 L178 178" stroke="url(#wlAmber)" stroke-width="30" stroke-linecap="round" />
    <circle cx="178" cy="78" r="11" fill="#FBBF24" />
  </g>
  <!-- Pure vector geometric wordmark: NidoOS -->
  <g fill="none" stroke="{fg}" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round">
    <!-- N -->
    <path d="M128 82 V38 L156 82 V38" />
    <!-- i -->
    <path d="M174 52 V82" />
    <!-- d -->
    <path d="M214 38 V82" />
    <circle cx="201" cy="67" r="13.5" />
    <!-- o -->
    <circle cx="238" cy="67" r="13.5" />
  </g>
  <circle cx="174" cy="40" r="4.2" fill="{accent}" />
  <g fill="none" stroke="{accent}" stroke-width="6.8" stroke-linecap="round" stroke-linejoin="round">
    <!-- O -->
    <circle cx="282" cy="60" r="21" />
    <!-- S -->
    <path d="M342 46 C339 40 331 38 323 39 C315 40 311 45 312 51 C313 57 320 59 329 61 C338 63 344 66 344 73 C344 80 336 83 326 83 C317 83 311 79 309 74" />
  </g>
</svg>
"""


NIDOOS_STORAGE_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#0F172A" stroke="#10B981" stroke-width="2.5" />
  <rect x="17" y="17" width="7" height="30" rx="3.5" fill="#10B981" />
  <rect x="40" y="17" width="7" height="30" rx="3.5" fill="#E2E8F0" />
  <path d="M20.5 20.5 L43.5 43.5" stroke="#F59E0B" stroke-width="7.5" stroke-linecap="round" />
</svg>
"""


INSTALLER_SLIDES = [
    (
        "Chào mừng đến với NidoOS",
        "Hệ điều hành tối giản, hiện đại và tích hợp AI bản địa.",
        "Giao diện GNOME tinh gọn với thanh Dock bên trái, bảng màu Xanh ngọc – Tối dịu mắt và không cài sẵn ứng dụng rác.",
        "Welcome to NidoOS",
        "A clean, modern, AI-native desktop operating system.",
        "Thoughtfully arranged GNOME desktop with left dock, refined Teal-Slate palette, and zero preinstalled bloat.",
    ),
    (
        "Tiếng Việt & 8 ngôn ngữ sẵn sàng ngay từ lần mở máy",
        "Bàn phím SenBoard (Telex, VNI & 7 ngôn ngữ Latin) cùng font Be Vietnam Pro được cấu hình sẵn.",
        "Chuyển nhanh Telex / VNI / 8 ngôn ngữ bằng phím Super+Space trên cả Wayland và X11 mà không cần cài đặt thêm.",
        "Vietnamese & 8 languages ready out of the box",
        "SenBoard (Telex, VNI & 7 global Latin languages) and Be Vietnam Pro typography pre-configured.",
        "Switch seamlessly with Super+Space across native desktop apps, browsers, and terminals.",
    ),
    (
        "NidoAI cục bộ & Từ điển ngoại tuyến",
        "Bật hoặc tắt AI hoàn toàn theo quyền kiểm soát của bạn.",
        "Cửa sổ NidoAI độc lập tích hợp Gateway cục bộ, từ điển và dịch ngoại tuyến đa ngôn ngữ, công cụ MCP và Himalaya CLI an toàn.",
        "Local NidoAI & Offline Translation",
        "Full user control over AI ON/OFF and personal provider accounts.",
        "Dedicated NidoAI companion with local Gateway, offline dictionary and translation packs, MCP tools, and Himalaya CLI.",
    ),
    (
        "NidoOffice & NidoBox sẵn sàng làm việc",
        "Soạn thảo tài liệu Word, Excel, Slide, PDF và công cụ hệ thống Việt hóa.",
        "Hoàn thiện với NidoHub để quản lý ứng dụng bản địa .deb, cập nhật hệ thống và gói ngôn ngữ ngoại tuyến.",
        "NidoOffice & NidoBox ready to work",
        "Native Office documents, OCR capture, LAN sharing, and Vietnamese archive tools.",
        "Manage native apps, updates, and offline language packs from one place in NidoHub.",
    ),
]


def _render_slide_html(title: str, lead: str, body: str) -> str:
    return f"""<html>
  <head>
    <style>
body {{
  height: 600px;
  font-family: "Noto Sans", "Be Vietnam Pro", sans-serif;
}}
img {{
  height: 280px;
  width: 280px;
}}
table {{
  padding: 16% 80px;
  height: 600px;
}}
p {{
  margin-bottom: 12px;
  line-height: 1.5;
}}
.h1 {{
  font-size: 34px;
  font-weight: 700;
}}
.lead {{
  font-size: 18px;
  font-weight: 600;
}}
    </style>
  </head>
  <body>
    <table>
      <tr>
        <td style="padding-right: 36px;">
          <p class="h1">{title}</p>
          <p class="lead">{lead}</p>
          <p>{body}</p>
        </td>
        <td>
          <img src="nidoos-emblem.svg" />
        </td>
      </tr>
    </table>
  </body>
</html>
"""


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_rgb_png(path: Path, width: int, height: int, rgb: bytearray) -> None:
    """Write an RGB24 (color type 2) PNG with valid headers and scanlines."""
    stride = width * 3
    if len(rgb) != stride * height:
        raise ValueError(f"Expected {stride * height} bytes, got {len(rgb)}")

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * stride
        raw.extend(rgb[start : start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def write_rgba_png(path: Path, width: int, height: int, rgba: bytearray) -> None:
    """Write an RGBA32 (color type 6) PNG with valid headers and scanlines."""
    stride = width * 4
    if len(rgba) != stride * height:
        raise ValueError(f"Expected {stride * height} bytes, got {len(rgba)}")

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * stride
        raw.extend(rgba[start : start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def make_gradient_canvas(
    width: int,
    height: int,
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
) -> bytearray:
    """Build a vertical gradient RGB buffer fast by repeating row patterns."""
    buf = bytearray(width * height * 3)
    stride = width * 3
    for y in range(height):
        t = y / max(height - 1, 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        row = bytes((r, g, b)) * width
        buf[y * stride : (y + 1) * stride] = row
    return buf


def blend_pixel(
    buf: bytearray, width: int, x: int, y: int, color: tuple[int, int, int], alpha: float
) -> None:
    if alpha <= 0.0:
        return
    if alpha >= 1.0:
        idx = (y * width + x) * 3
        buf[idx] = color[0]
        buf[idx + 1] = color[1]
        buf[idx + 2] = color[2]
        return
    idx = (y * width + x) * 3
    inv = 1.0 - alpha
    buf[idx] = int(buf[idx] * inv + color[0] * alpha)
    buf[idx + 1] = int(buf[idx + 1] * inv + color[1] * alpha)
    buf[idx + 2] = int(buf[idx + 2] * inv + color[2] * alpha)


def draw_rounded_box(
    buf: bytearray,
    width: int,
    height: int,
    cx: float,
    cy: float,
    half_w: float,
    half_h: float,
    corner_r: float,
    fill_color: tuple[int, int, int] | None = None,
    fill_opacity: float = 1.0,
    stroke_color: tuple[int, int, int] | None = None,
    stroke_width: float = 0.0,
    stroke_opacity: float = 1.0,
) -> None:
    pad = stroke_width + 3.0
    x0 = max(0, int(math.floor(cx - half_w - pad)))
    x1 = min(width - 1, int(math.ceil(cx + half_w + pad)))
    y0 = max(0, int(math.floor(cy - half_h - pad)))
    y1 = min(height - 1, int(math.ceil(cy + half_h + pad)))
    bx = max(0.0, half_w - corner_r)
    by = max(0.0, half_h - corner_r)
    half_sw = stroke_width * 0.5
    for y in range(y0, y1 + 1):
        dy = abs(y - cy) - by
        for x in range(x0, x1 + 1):
            dx = abs(x - cx) - bx
            dist = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - corner_r
            if fill_color is not None and dist <= 1.0:
                cov = max(0.0, min(1.0, 0.5 - dist)) * fill_opacity
                blend_pixel(buf, width, x, y, fill_color, cov)
            if stroke_color is not None and stroke_width > 0.0:
                sdist = abs(dist) - half_sw
                if sdist <= 1.0:
                    scov = max(0.0, min(1.0, 0.5 - sdist)) * stroke_opacity
                    blend_pixel(buf, width, x, y, stroke_color, scov)


def draw_capsule(
    buf: bytearray,
    width: int,
    height: int,
    x_a: float,
    y_a: float,
    x_b: float,
    y_b: float,
    radius: float,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int] | None = None,
    opacity: float = 1.0,
) -> None:
    """Draw an anti-aliased rounded line segment (capsule) with optional linear gradient."""
    c_b = color_b or color_a
    vx = x_b - x_a
    vy = y_b - y_a
    len_sq = vx * vx + vy * vy
    pad = radius + 2.0
    x0 = max(0, int(math.floor(min(x_a, x_b) - pad)))
    x1 = min(width - 1, int(math.ceil(max(x_a, x_b) + pad)))
    y0 = max(0, int(math.floor(min(y_a, y_b) - pad)))
    y1 = min(height - 1, int(math.ceil(max(y_a, y_b) + pad)))
    for y in range(y0, y1 + 1):
        py = y - y_a
        for x in range(x0, x1 + 1):
            px = x - x_a
            t = 0.0 if len_sq <= 1e-6 else max(0.0, min(1.0, (px * vx + py * vy) / len_sq))
            dist = math.hypot(px - vx * t, py - vy * t) - radius
            if dist <= 1.0:
                cov = max(0.0, min(1.0, 0.5 - dist)) * opacity
                col = (
                    int(color_a[0] + (c_b[0] - color_a[0]) * t),
                    int(color_a[1] + (c_b[1] - color_a[1]) * t),
                    int(color_a[2] + (c_b[2] - color_a[2]) * t),
                )
                blend_pixel(buf, width, x, y, col, cov)


def draw_disc(
    buf: bytearray,
    width: int,
    height: int,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, int, int],
    opacity: float = 1.0,
) -> None:
    x0 = max(0, int(math.floor(cx - radius - 2)))
    x1 = min(width - 1, int(math.ceil(cx + radius + 2)))
    y0 = max(0, int(math.floor(cy - radius - 2)))
    y1 = min(height - 1, int(math.ceil(cy + radius + 2)))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            dist = math.hypot(dx, dy) - radius
            if dist <= 1.0:
                cov = max(0.0, min(1.0, 0.5 - dist)) * opacity
                blend_pixel(buf, width, x, y, color, cov)


def draw_nido_emblem(
    buf: bytearray,
    width: int,
    height: int,
    cx: float,
    cy: float,
    scale: float,
    with_badge: bool = True,
) -> None:
    """Draw the distinct geometric NidoOS 'N' crest emblem (zero Ubuntu resemblance)."""
    emerald_bot = (5, 150, 105)
    emerald_top = (52, 211, 153)
    slate_light = (226, 232, 240)
    amber_top = (251, 191, 36)
    amber_bot = (234, 88, 12)
    gold = (251, 191, 36)

    if with_badge:
        draw_rounded_box(
            buf,
            width,
            height,
            cx,
            cy,
            82.0 * scale,
            82.0 * scale,
            22.0 * scale,
            fill_color=(17, 24, 39),
            fill_opacity=0.96,
            stroke_color=(51, 65, 85),
            stroke_width=2.5 * scale,
            stroke_opacity=0.95,
        )

    dx = 36.0 * scale
    dy = 36.0 * scale
    stem_r = 10.0 * scale
    diag_r = 10.8 * scale

    # Left vertical pillar (emerald gradient)
    draw_capsule(buf, width, height, cx - dx, cy + dy, cx - dx, cy - dy, stem_r, emerald_bot, emerald_top, 1.0)
    # Right vertical pillar (crisp silver-slate)
    draw_capsule(buf, width, height, cx + dx, cy - dy, cx + dx, cy + dy, stem_r, slate_light, slate_light, 1.0)
    # Diagonal N crossbar (warm amber-to-orange)
    draw_capsule(buf, width, height, cx - dx, cy - dy, cx + dx, cy + dy, diag_r, amber_top, amber_bot, 1.0)
    # Top-right spark accent
    draw_disc(buf, width, height, cx + dx, cy - dy, 6.2 * scale, gold, 1.0)


def _apply_squircle_badge_rgba(rgb: bytearray, size: int) -> bytearray:
    """Apply rounded-squircle RGBA32 alpha mask and slate rim highlight to a square canvas."""
    w = h = size
    scale = size / 256.0
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    half_box = 114.0 * scale
    corner_r = 27.0 * scale
    rgba = bytearray(w * h * 4)
    for y in range(h):
        dy = abs(y - cy) - (half_box - corner_r)
        for x in range(w):
            dx = abs(x - cx) - (half_box - corner_r)
            dist = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - corner_r
            cov = max(0.0, min(1.0, 0.5 - dist))
            r_val = rgb[(y * w + x) * 3]
            g_val = rgb[(y * w + x) * 3 + 1]
            b_val = rgb[(y * w + x) * 3 + 2]
            if -2.5 * scale <= dist <= 0.6 * scale:
                rim = max(0.0, 1.0 - abs(dist + 0.9 * scale) / max(1.4 * scale, 0.5)) * 0.6
                r_val = int(r_val * (1.0 - rim) + 51 * rim)
                g_val = int(g_val * (1.0 - rim) + 65 * rim)
                b_val = int(b_val * (1.0 - rim) + 85 * rim)
            oi = (y * w + x) * 4
            rgba[oi] = r_val
            rgba[oi + 1] = g_val
            rgba[oi + 2] = b_val
            rgba[oi + 3] = int(cov * 255)
    return rgba


def render_nidoos_badge_rgba(size: int) -> bytearray:
    """Render a transparent RGBA32 rounded squircle NidoOS crest icon."""
    w = h = size
    rgb = make_gradient_canvas(w, h, (30, 41, 59), (11, 17, 32))
    scale = size / 256.0
    draw_nido_emblem(rgb, w, h, w * 0.5, h * 0.5, scale * 1.38, with_badge=False)
    return _apply_squircle_badge_rgba(rgb, size)


def _blend_rgba_px(buf: bytearray, w: int, h: int, x: int, y: int, rgb: tuple[int, int, int], alpha: float) -> None:
    if alpha <= 0.0 or x < 0 or y < 0 or x >= w or y >= h:
        return
    a_src = 1.0 if alpha >= 1.0 else alpha
    off = (y * w + x) * 4
    a_dst = buf[off + 3] / 255.0
    a_out = a_src + a_dst * (1.0 - a_src)
    if a_out <= 1e-6:
        return
    sr, sg, sb = rgb
    dr, dg, db = buf[off], buf[off + 1], buf[off + 2]
    buf[off] = int(round((sr * a_src + dr * a_dst * (1.0 - a_src)) / a_out))
    buf[off + 1] = int(round((sg * a_src + dg * a_dst * (1.0 - a_src)) / a_out))
    buf[off + 2] = int(round((sb * a_src + db * a_dst * (1.0 - a_src)) / a_out))
    buf[off + 3] = int(round(a_out * 255.0))


def _stroke_seg_rgba(
    buf: bytearray,
    w: int,
    h: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color: tuple[int, int, int],
) -> None:
    pad = radius + 1.5
    xmin = max(0, int(math.floor(min(x0, x1) - pad)))
    xmax = min(w - 1, int(math.ceil(max(x0, x1) + pad)))
    ymin = max(0, int(math.floor(min(y0, y1) - pad)))
    ymax = min(h - 1, int(math.ceil(max(y0, y1) + pad)))
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy
    for y in range(ymin, ymax + 1):
        py = y + 0.5
        for x in range(xmin, xmax + 1):
            px = x + 0.5
            if l2 <= 1e-9:
                dist = math.hypot(px - x0, py - y0)
            else:
                t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / l2))
                dist = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
            cov = max(0.0, min(1.0, radius + 0.5 - dist))
            if cov > 0.0:
                _blend_rgba_px(buf, w, h, x, y, color, cov)


def _stroke_ring_rgba(
    buf: bytearray,
    w: int,
    h: int,
    cx: float,
    cy: float,
    r: float,
    half_w: float,
    color: tuple[int, int, int],
) -> None:
    pad = r + half_w + 1.5
    xmin = max(0, int(math.floor(cx - pad)))
    xmax = min(w - 1, int(math.ceil(cx + pad)))
    ymin = max(0, int(math.floor(cy - pad)))
    ymax = min(h - 1, int(math.ceil(cy + pad)))
    for y in range(ymin, ymax + 1):
        dy = (y + 0.5) - cy
        for x in range(xmin, xmax + 1):
            dx = (x + 0.5) - cx
            dist = abs(math.hypot(dx, dy) - r)
            cov = max(0.0, min(1.0, half_w + 0.5 - dist))
            if cov > 0.0:
                _blend_rgba_px(buf, w, h, x, y, color, cov)


def _stroke_cubic_rgba(
    buf: bytearray,
    w: int,
    h: int,
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    radius: float,
    color: tuple[int, int, int],
    steps: int = 24,
) -> None:
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    # Render using exact minimum distance across sampled polyline to avoid double-blending overlaps
    pad = radius + 1.5
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin = max(0, int(math.floor(min(xs) - pad)))
    xmax = min(w - 1, int(math.ceil(max(xs) + pad)))
    ymin = max(0, int(math.floor(min(ys) - pad)))
    ymax = min(h - 1, int(math.ceil(max(ys) + pad)))
    segs = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        segs.append((ax, ay, dx, dy, dx * dx + dy * dy))
    for y in range(ymin, ymax + 1):
        py = y + 0.5
        for x in range(xmin, xmax + 1):
            px = x + 0.5
            best_d2 = 1e9
            for ax, ay, dx, dy, l2 in segs:
                t = 0.0 if l2 <= 1e-9 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
                qx = px - (ax + t * dx)
                qy = py - (ay + t * dy)
                d2 = qx * qx + qy * qy
                if d2 < best_d2:
                    best_d2 = d2
            cov = max(0.0, min(1.0, radius + 0.5 - math.sqrt(best_d2)))
            if cov > 0.0:
                _blend_rgba_px(buf, w, h, x, y, color, cov)


def render_nidoos_wordmark_rgba(dark: bool = True, scale: int = 2) -> tuple[int, int, bytearray]:
    """Render pure-stdlib antialiased RGBA32 NidoOS crest + geometric wordmark PNG.

    Matches ``_nidoos_wordmark_svg(dark)`` (360x120 base viewBox, scaled by ``scale``
    for crisp HiDPI rendering in GNOME Settings -> About on Ubuntu 24.04 noble).
    """
    w, h = 360 * scale, 120 * scale
    buf = bytearray(w * h * 4)
    badge_px = 100 * scale
    badge = render_nidoos_badge_rgba(badge_px)
    bx0, by0 = 8 * scale, 10 * scale
    for y in range(badge_px):
        for x in range(badge_px):
            so = (y * badge_px + x) * 4
            a = badge[so + 3] / 255.0
            if a > 0.0:
                _blend_rgba_px(buf, w, h, bx0 + x, by0 + y, (badge[so], badge[so + 1], badge[so + 2]), a)

    fg = (248, 250, 252) if dark else (15, 23, 42)
    accent = (16, 185, 129) if dark else (13, 148, 136)
    hw_fg = 3.25 * scale
    hw_ac = 3.4 * scale

    # N (exact polyline distance to keep vertex joins seamless)
    _stroke_seg_rgba(buf, w, h, 128 * scale, 82 * scale, 128 * scale, 38 * scale, hw_fg, fg)
    _stroke_seg_rgba(buf, w, h, 128 * scale, 38 * scale, 156 * scale, 82 * scale, hw_fg, fg)
    _stroke_seg_rgba(buf, w, h, 156 * scale, 82 * scale, 156 * scale, 38 * scale, hw_fg, fg)
    # i stem + emerald dot
    _stroke_seg_rgba(buf, w, h, 174 * scale, 52 * scale, 174 * scale, 82 * scale, hw_fg, fg)
    _stroke_seg_rgba(buf, w, h, 174 * scale, 40 * scale, 174 * scale, 40 * scale, 4.2 * scale, accent)
    # d stem + bowl
    _stroke_seg_rgba(buf, w, h, 214 * scale, 38 * scale, 214 * scale, 82 * scale, hw_fg, fg)
    _stroke_ring_rgba(buf, w, h, 201 * scale, 67 * scale, 13.5 * scale, hw_fg, fg)
    # o
    _stroke_ring_rgba(buf, w, h, 238 * scale, 67 * scale, 13.5 * scale, hw_fg, fg)
    # O
    _stroke_ring_rgba(buf, w, h, 282 * scale, 60 * scale, 21.0 * scale, hw_ac, accent)
    # S (three cubic segments matching SVG path)
    _stroke_cubic_rgba(
        buf, w, h,
        (342 * scale, 46 * scale), (339 * scale, 40 * scale),
        (331 * scale, 38 * scale), (323 * scale, 39 * scale),
        hw_ac, accent, steps=14,
    )
    _stroke_cubic_rgba(
        buf, w, h,
        (323 * scale, 39 * scale), (315 * scale, 40 * scale),
        (311 * scale, 45 * scale), (312 * scale, 51 * scale),
        hw_ac, accent, steps=14,
    )
    _stroke_cubic_rgba(
        buf, w, h,
        (312 * scale, 51 * scale), (313 * scale, 57 * scale),
        (320 * scale, 59 * scale), (329 * scale, 61 * scale),
        hw_ac, accent, steps=14,
    )
    _stroke_cubic_rgba(
        buf, w, h,
        (329 * scale, 61 * scale), (338 * scale, 63 * scale),
        (344 * scale, 66 * scale), (344 * scale, 73 * scale),
        hw_ac, accent, steps=14,
    )
    _stroke_cubic_rgba(
        buf, w, h,
        (344 * scale, 73 * scale), (344 * scale, 80 * scale),
        (336 * scale, 83 * scale), (326 * scale, 83 * scale),
        hw_ac, accent, steps=14,
    )
    _stroke_cubic_rgba(
        buf, w, h,
        (326 * scale, 83 * scale), (317 * scale, 83 * scale),
        (311 * scale, 79 * scale), (309 * scale, 74 * scale),
        hw_ac, accent, steps=14,
    )
    return w, h, buf


def generate_desktop_pixmaps(pixmaps_dir: Path) -> list[Path]:
    """Generate NidoOS pixmap logos & light/dark wordmarks for GNOME Settings -> About & GDM."""
    pixmaps_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []
    p_badge = pixmaps_dir / "nidoos-logo.png"
    write_rgba_png(p_badge, 160, 160, render_nidoos_badge_rgba(160))
    generated.append(p_badge)

    p_svg_light = pixmaps_dir / "nidoos-logo-text.svg"
    p_svg_dark = pixmaps_dir / "nidoos-logo-text-dark.svg"
    p_svg_light.write_text(_nidoos_wordmark_svg(dark=False), encoding="utf-8")
    p_svg_dark.write_text(_nidoos_wordmark_svg(dark=True), encoding="utf-8")
    generated.extend([p_svg_light, p_svg_dark])

    wl, hl, rgba_l = render_nidoos_wordmark_rgba(dark=False, scale=1)
    wd, hd, rgba_d = render_nidoos_wordmark_rgba(dark=True, scale=1)
    p_png_light = pixmaps_dir / "nidoos-logo-text.png"
    p_png_dark = pixmaps_dir / "nidoos-logo-text-dark.png"
    write_rgba_png(p_png_light, wl, hl, rgba_l)
    write_rgba_png(p_png_dark, wd, hd, rgba_d)
    generated.extend([p_png_light, p_png_dark])
    return generated


def render_nidoai_badge_rgba(size: int) -> bytearray:
    """Render a transparent RGBA32 rounded squircle NidoAI Obsidian & Jade star icon."""
    w = h = size
    rgb = make_gradient_canvas(w, h, (24, 36, 51), (11, 17, 23))
    scale = size / 256.0
    cx = cy = w * 0.5
    # Subtle outer ring
    ring_r = 82.0 * scale
    for py in range(h):
        dy = py + 0.5 - cy
        for px in range(w):
            dx = px + 0.5 - cx
            dist = math.hypot(dx, dy)
            d_ring = abs(dist - ring_r)
            if d_ring < 2.2 * scale:
                cov = max(0.0, min(1.0, (2.2 * scale - d_ring) / (1.5 * scale))) * 0.20
                idx = (py * w + px) * 3
                rgb[idx] = int(round(rgb[idx] * (1.0 - cov) + 20 * cov))
                rgb[idx + 1] = int(round(rgb[idx + 1] * (1.0 - cov) + 184 * cov))
                rgb[idx + 2] = int(round(rgb[idx + 2] * (1.0 - cov) + 166 * cov))

    # Crisp 4-point astroid star matching NIDOAI_LOGO_SVG
    star_r = 78.0 * scale
    for py in range(h):
        ny = abs(py + 0.5 - cy) / star_r
        if ny > 1.05:
            continue
        for px in range(w):
            nx = abs(px + 0.5 - cx) / star_r
            if nx > 1.05:
                continue
            # Sharp concave 4-point star curve: nx^0.55 + ny^0.55 <= 1.0
            val = (nx ** 0.55) + (ny ** 0.55)
            if val <= 1.04:
                cov = max(0.0, min(1.0, (1.02 - val) / 0.04))
                t = max(0.0, min(1.0, ((px / w) + (py / h)) * 0.5))
                sr = 94 * (1.0 - t) + 13 * t
                sg = 234 * (1.0 - t) + 148 * t
                sb = 212 * (1.0 - t) + 136 * t
                idx = (py * w + px) * 3
                rgb[idx] = int(round(rgb[idx] * (1.0 - cov) + sr * cov))
                rgb[idx + 1] = int(round(rgb[idx + 1] * (1.0 - cov) + sg * cov))
                rgb[idx + 2] = int(round(rgb[idx + 2] * (1.0 - cov) + sb * cov))

    draw_disc(rgb, w, h, cx, cy, 14.0 * scale, (237, 243, 242), 0.92)
    # Warm amber companion spark at upper-right
    sx = 180.0 * scale
    sy = 82.0 * scale
    sp_r = 20.0 * scale
    for py in range(max(0, int(sy - sp_r - 2)), min(h, int(sy + sp_r + 3))):
        ny = abs(py + 0.5 - sy) / sp_r
        for px in range(max(0, int(sx - sp_r - 2)), min(w, int(sx + sp_r + 3))):
            nx = abs(px + 0.5 - sx) / sp_r
            val = (nx ** 0.55) + (ny ** 0.55)
            if val <= 1.08:
                cov = max(0.0, min(1.0, (1.04 - val) / 0.08))
                idx = (py * w + px) * 3
                rgb[idx] = int(round(rgb[idx] * (1.0 - cov) + 245 * cov))
                rgb[idx + 1] = int(round(rgb[idx + 1] * (1.0 - cov) + 178 * cov))
                rgb[idx + 2] = int(round(rgb[idx + 2] * (1.0 - cov) + 46 * cov))

    return _apply_squircle_badge_rgba(rgb, size)


def render_nidofleet_badge_rgba(size: int) -> bytearray:
    """Render a transparent RGBA32 rounded squircle NidoOS Fleet shield & mesh nodes icon."""
    w = h = size
    rgb = make_gradient_canvas(w, h, (30, 41, 59), (11, 17, 32))
    scale = size / 256.0
    cx = w * 0.5
    draw_rounded_box(
        rgb, w, h, cx, h * 0.505, 68.0 * scale, 74.0 * scale, 26.0 * scale,
        fill_color=(15, 23, 42), fill_opacity=0.88,
        stroke_color=(20, 184, 166), stroke_width=8.5 * scale, stroke_opacity=0.98,
    )
    top = (cx, 96.0 * scale)
    left = (94.0 * scale, 152.0 * scale)
    right = (162.0 * scale, 152.0 * scale)
    draw_capsule(rgb, w, h, top[0], top[1], left[0], left[1], 5.0 * scale, (16, 185, 129), (52, 211, 153), 1.0)
    draw_capsule(rgb, w, h, top[0], top[1], right[0], right[1], 5.0 * scale, (226, 232, 240), (203, 213, 225), 1.0)
    draw_capsule(rgb, w, h, left[0], left[1], right[0], right[1], 4.0 * scale, (20, 184, 166), (20, 184, 166), 0.85)
    draw_disc(rgb, w, h, top[0], top[1], 16.0 * scale, (251, 191, 36), 1.0)
    draw_disc(rgb, w, h, left[0], left[1], 13.0 * scale, (52, 211, 153), 1.0)
    draw_disc(rgb, w, h, right[0], right[1], 13.0 * scale, (226, 232, 240), 1.0)
    return _apply_squircle_badge_rgba(rgb, size)


def render_calm_silk_wallpaper(
    width: int,
    height: int,
    *,
    dark: bool = True,
    palette: str = "jade",
) -> bytearray:
    """Render an anti-banded architectural layered silk-wave wallpaper.

    Palettes:
      - ``jade``: Obsidian & Jade (dark) / Mist Slate (light) — primary NidoOS identity.
      - ``slate``: Deep Ocean Slate (dark) / Soft Morning Slate (light) — neutral companion.
    """
    gw, gh = 240, 135
    grid_r = [0.0] * (gw * gh)
    grid_g = [0.0] * (gw * gh)
    grid_b = [0.0] * (gw * gh)
    is_slate = palette == "slate"

    sin = math.sin
    cos = math.cos
    exp = math.exp

    for gy in range(gh):
        v = gy / (gh - 1)
        row_off = gy * gw
        for gx in range(gw):
            u = gx / (gw - 1)

            # Diagonal deep canvas gradient (quiet top edge for floating pills)
            t = 0.58 * v + 0.42 * u
            if dark:
                if is_slate:
                    r = 10.0 + 10.5 * t
                    g = 13.5 + 13.5 * t
                    b = 20.5 + 19.5 * t
                else:
                    r = 8.5 + 8.5 * t
                    g = 14.0 + 14.5 * t
                    b = 20.5 + 16.5 * t
            else:
                if is_slate:
                    r = 238.0 - 18.0 * t
                    g = 242.0 - 16.0 * t
                    b = 247.0 - 13.0 * t
                else:
                    r = 241.0 - 21.0 * t
                    g = 246.0 - 15.0 * t
                    b = 245.0 - 14.0 * t

            # Soft atmospheric horizon bloom (off-center right, keeping top bar & center quiet)
            phase = 0.55 if is_slate else 0.0
            dx1 = (u - (0.68 if is_slate else 0.72)) * 1.05
            dy1 = (v - (0.52 if is_slate else 0.56)) * 1.25
            bloom1 = exp(-(dx1 * dx1 + dy1 * dy1) * 2.6)

            # Secondary cool counterbalance bloom (lower-left)
            dx2 = (u - (0.26 if is_slate else 0.22)) * 1.05
            dy2 = (v - 0.80) * 1.30
            bloom2 = exp(-(dx2 * dx2 + dy2 * dy2) * 2.8)

            # Three overlapping architectural silk strata (calm layered waves matching Stitch spec)
            c1 = 0.48 - 0.11 * sin(u * 2.45 + 0.30 + phase) + 0.03 * cos(u * 4.4)
            d1 = v - c1
            fold1 = 1.0 / (1.0 + exp(-d1 * 28.0))
            rim1 = exp(-(d1 * d1) * 900.0)
            glow1 = exp(-(d1 * d1) * 28.0)

            c2 = 0.67 - 0.12 * sin(u * 2.15 - 0.75 + phase) - 0.025 * sin(u * 4.8 + 0.9)
            d2 = v - c2
            fold2 = 1.0 / (1.0 + exp(-d2 * 26.0))
            rim2 = exp(-(d2 * d2) * 820.0)
            glow2 = exp(-(d2 * d2) * 24.0)

            c3 = 0.84 - 0.08 * cos(u * 2.35 + 0.55 + phase) + 0.018 * sin(u * 4.1)
            d3 = v - c3
            fold3 = 1.0 / (1.0 + exp(-d3 * 24.0))
            rim3 = exp(-(d3 * d3) * 760.0)

            if dark:
                if is_slate:
                    r += 7.5 * bloom1 + 4.5 * bloom2 + 3.0 * glow1 + 3.5 * glow2
                    g += 13.5 * bloom1 + 9.5 * bloom2 + 6.5 * glow1 + 7.5 * glow2
                    b += 24.0 * bloom1 + 17.5 * bloom2 + 11.5 * glow1 + 13.0 * glow2

                    r += 5.0 * fold1 + 1.5 * fold2 + 4.5 * fold3 + 6.5 * rim1 + 7.0 * rim2 + 5.5 * rim3
                    g += 9.0 * fold1 + 7.5 * fold2 + 8.5 * fold3 + 11.0 * rim1 + 12.0 * rim2 + 9.5 * rim3
                    b += 15.5 * fold1 + 12.5 * fold2 + 12.5 * fold3 + 16.5 * rim1 + 17.5 * rim2 + 14.0 * rim3
                else:
                    r += 4.5 * bloom1 + 2.5 * bloom2 + 2.0 * glow1 + 2.5 * glow2
                    g += 22.0 * bloom1 + 14.0 * bloom2 + 9.0 * glow1 + 11.0 * glow2
                    b += 22.0 * bloom1 + 17.0 * bloom2 + 10.0 * glow1 + 12.0 * glow2

                    # Layered deep jade strata + whisper-thin specular ridge (zero bright glare behind UI)
                    r += 3.0 * fold1 - 2.0 * fold2 + 4.0 * fold3 + 4.0 * rim1 + 4.5 * rim2 + 3.5 * rim3
                    g += 13.0 * fold1 + 10.0 * fold2 + 11.0 * fold3 + 15.0 * rim1 + 16.0 * rim2 + 13.0 * rim3
                    b += 14.0 * fold1 + 11.0 * fold2 + 11.0 * fold3 + 14.0 * rim1 + 15.0 * rim2 + 12.0 * rim3

                # Subtle calm vignette keeping top pills & dock ultra-legible
                vx = (u - 0.5) * 2.0
                vy = (v - 0.5) * 2.0
                vig = 1.0 - 0.24 * (vx * vx * 0.55 + vy * vy * 0.80)
                r *= vig
                g *= vig
                b *= vig
            else:
                if is_slate:
                    r += -12.0 * bloom1 - 8.0 * bloom2 - 3.0 * glow1
                    g += -7.5 * bloom1 - 5.0 * bloom2 - 1.0 * glow1
                    b += -1.5 * bloom1 - 1.0 * bloom2 + 2.0 * glow1

                    r += -13.0 * fold1 - 10.5 * fold2 - 8.0 * fold3 + 9.0 * rim1 + 8.5 * rim2 + 7.5 * rim3
                    g += -9.0 * fold1 - 7.5 * fold2 - 6.0 * fold3 + 10.5 * rim1 + 9.5 * rim2 + 8.5 * rim3
                    b += -4.5 * fold1 - 4.0 * fold2 - 3.5 * fold3 + 12.0 * rim1 + 11.0 * rim2 + 9.5 * rim3
                else:
                    r += -16.0 * bloom1 - 10.0 * bloom2 - 4.0 * glow1
                    g += -3.0 * bloom1 - 2.5 * bloom2 + 1.5 * glow1
                    b += -4.0 * bloom1 - 2.0 * bloom2 + 1.0 * glow1

                    r += -15.0 * fold1 - 12.0 * fold2 - 9.0 * fold3 + 10.0 * rim1 + 9.0 * rim2 + 8.0 * rim3
                    g += -5.5 * fold1 - 5.0 * fold2 - 4.5 * fold3 + 12.0 * rim1 + 11.0 * rim2 + 9.0 * rim3
                    b += -6.5 * fold1 - 6.0 * fold2 - 5.0 * fold3 + 11.0 * rim1 + 10.0 * rim2 + 9.0 * rim3

            idx = row_off + gx
            grid_r[idx] = r
            grid_g[idx] = g
            grid_b[idx] = b

    # Fast bilinear upscale with 4x4 Bayer ordered dithering (eliminates 8-bit banding)
    bayer = (
        (-0.46875, 0.03125, -0.34375, 0.15625),
        (0.28125, -0.21875, 0.40625, -0.09375),
        (-0.28125, 0.21875, -0.40625, 0.09375),
        (0.46875, -0.03125, 0.34375, -0.15625),
    )
    sx_map = []
    for x in range(width):
        fx = x * (gw - 1) / (width - 1)
        x0 = int(fx)
        x1 = x0 + 1 if x0 + 1 < gw else x0
        sx_map.append((x0, x1, fx - x0, 1.0 - (fx - x0)))

    out = bytearray(width * height * 3)
    for y in range(height):
        fy = y * (gh - 1) / (height - 1)
        y0 = int(fy)
        y1 = y0 + 1 if y0 + 1 < gh else y0
        wy1 = fy - y0
        wy0 = 1.0 - wy1
        o0 = y0 * gw
        o1 = y1 * gw

        # Pre-interpolate row in grid space (240 points instead of 1920)
        rr = [grid_r[o0 + k] * wy0 + grid_r[o1 + k] * wy1 for k in range(gw)]
        gg = [grid_g[o0 + k] * wy0 + grid_g[o1 + k] * wy1 for k in range(gw)]
        bb = [grid_b[o0 + k] * wy0 + grid_b[o1 + k] * wy1 for k in range(gw)]
        brow = bayer[y & 3]
        base = y * width * 3

        for x, (x0, x1, wx1, wx0) in enumerate(sx_map):
            d = brow[x & 3] * 1.15
            rv = int(rr[x0] * wx0 + rr[x1] * wx1 + d + 0.5)
            gv = int(gg[x0] * wx0 + gg[x1] * wx1 + d + 0.5)
            bv = int(bb[x0] * wx0 + bb[x1] * wx1 + d + 0.5)
            p = base + x * 3
            out[p] = 0 if rv < 0 else (255 if rv > 255 else rv)
            out[p + 1] = 0 if gv < 0 else (255 if gv > 255 else gv)
            out[p + 2] = 0 if bv < 0 else (255 if bv > 255 else bv)

    return out


def generate_all(out_dir: Path = OUT_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    # 1. Plymouth watermark.png (256x256, pure black bg matching BackgroundStartColor=0x000000)
    w, h = 256, 256
    wm = make_gradient_canvas(w, h, (0, 0, 0), (0, 0, 0))
    draw_nido_emblem(wm, w, h, w / 2.0, h / 2.0, 1.15, with_badge=True)
    p_wm = out_dir / "watermark.png"
    write_rgb_png(p_wm, w, h, wm)
    generated.append(p_wm)

    # 2. GRUB/ISOLINUX splash.png (640x480 OLED minimal fallback matching Monolith Horizon theme)
    w, h = 640, 480
    sp = make_gradient_canvas(w, h, (4, 7, 11), (6, 10, 16))
    draw_capsule(
        sp, w, h, w * 0.24, h * 0.18, w * 0.42, h * 0.56, 3.0,
        (16, 185, 129), (245, 158, 11), 0.30,
    )
    draw_nido_emblem(sp, w, h, w / 2.0, h * 0.38, 0.84, with_badge=True)
    p_sp = out_dir / "splash.png"
    write_rgb_png(p_sp, w, h, sp)
    generated.append(p_sp)

    # 3. GNOME desktop wallpapers (1920x1080) — Jade Silk + Deep Slate adaptive light/dark pairs
    w, h = 1920, 1080
    p_wp = out_dir / "wallpaper.png"
    write_rgb_png(p_wp, w, h, render_calm_silk_wallpaper(w, h, dark=True, palette="jade"))
    generated.append(p_wp)

    p_wp_light = out_dir / "wallpaper-light.png"
    write_rgb_png(p_wp_light, w, h, render_calm_silk_wallpaper(w, h, dark=False, palette="jade"))
    generated.append(p_wp_light)

    p_wp_slate = out_dir / "wallpaper-slate.png"
    write_rgb_png(p_wp_slate, w, h, render_calm_silk_wallpaper(w, h, dark=True, palette="slate"))
    generated.append(p_wp_slate)

    p_wp_slate_light = out_dir / "wallpaper-slate-light.png"
    write_rgb_png(p_wp_slate_light, w, h, render_calm_silk_wallpaper(w, h, dark=False, palette="slate"))
    generated.append(p_wp_slate_light)

    # 3b. Curated high-resolution (2560x1440 QHD) optimized nature adaptive wallpaper pairs
    for nat_name in NATURE_WALLPAPER_FILES:
        src_nat = NATURE_WALLPAPERS_DIR / nat_name
        if not src_nat.is_file():
            raise FileNotFoundError(
                f"Missing required nature wallpaper asset: {src_nat} "
                "(check git checkout of branding/wallpapers/*.jpg)"
            )
        dst_nat = out_dir / nat_name
        shutil.copy2(src_nat, dst_nat)
        generated.append(dst_nat)

    # 4. Transparent RGBA32 NidoOS logo (160x160) for initrd Plymouth overlay, GDM & About
    p_logo = out_dir / "nidoos-logo.png"
    write_rgba_png(p_logo, 160, 160, render_nidoos_badge_rgba(160))
    generated.append(p_logo)

    # 5. NidoOS GRUB2 graphical theme (shared by ISO Live Boot & installed dual-boot menu)
    grub_dir = out_dir.parent.parent / "grub" / "themes" / "nidoos"
    generated.extend(generate_grub_theme(grub_dir))

    return generated


def _render_rounded_panel_rgba(
    w: int,
    h: int,
    radius: float,
    fill_rgba: tuple[int, int, int, int],
    border_rgba: tuple[int, int, int, int] | None = None,
    border_width: float = 1.0,
) -> bytearray:
    """Render an antialiased rounded RGBA panel suitable for GRUB2 9-slice pixmap styles."""
    buf = bytearray(w * h * 4)
    cx = (w - 1) / 2.0
    cy = (h - 1) / 2.0
    hx = w / 2.0
    hy = h / 2.0
    r = min(radius, hx, hy)
    fr, fg, fb, fa = fill_rgba
    br, bg, bb, ba = border_rgba if border_rgba is not None else (0, 0, 0, 0)
    idx = 0
    for y in range(h):
        dy = abs(y - cy) - (hy - r)
        for x in range(w):
            dx = abs(x - cx) - (hx - r)
            out_d = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - r
            cov = max(0.0, min(1.0, 0.5 - out_d))
            if cov <= 0.0:
                idx += 4
                continue
            pr, pg, pb, pa = fr, fg, fb, int(round(fa * cov))
            if border_rgba is not None and ba > 0 and out_d > -(border_width + 0.5):
                b_cov = max(0.0, min(1.0, (out_d + border_width + 0.5))) * cov
                a_src = (ba / 255.0) * b_cov
                a_dst = pa / 255.0
                a_out = a_src + a_dst * (1.0 - a_src)
                if a_out > 1e-6:
                    pr = int(round((br * a_src + pr * a_dst * (1.0 - a_src)) / a_out))
                    pg = int(round((bg * a_src + pg * a_dst * (1.0 - a_src)) / a_out))
                    pb = int(round((bb * a_src + pb * a_dst * (1.0 - a_src)) / a_out))
                    pa = int(round(a_out * 255.0))
            buf[idx] = max(0, min(255, pr))
            buf[idx + 1] = max(0, min(255, pg))
            buf[idx + 2] = max(0, min(255, pb))
            buf[idx + 3] = max(0, min(255, pa))
            idx += 4
    return buf


def _write_nine_slice_rgba(
    theme_dir: Path,
    prefix: str,
    corner: int,
    fill_rgba: tuple[int, int, int, int],
    border_rgba: tuple[int, int, int, int] | None = None,
    border_width: float = 1.0,
) -> list[Path]:
    """Emit all 9 GRUB2 pixmap slices (<prefix>_{nw,n,ne,w,c,e,sw,s,se}.png)."""
    mid = 8
    full_w = corner * 2 + mid
    full_h = corner * 2 + mid
    panel = _render_rounded_panel_rgba(full_w, full_h, float(corner), fill_rgba, border_rgba, border_width)

    def crop(x0: int, y0: int, cw: int, ch: int) -> bytearray:
        out = bytearray(cw * ch * 4)
        for row in range(ch):
            src_off = ((y0 + row) * full_w + x0) * 4
            dst_off = (row * cw) * 4
            out[dst_off : dst_off + cw * 4] = panel[src_off : src_off + cw * 4]
        return out

    xs = [(0, corner), (corner, mid), (corner + mid, corner)]
    ys = [(0, corner), (corner, mid), (corner + mid, corner)]
    names = [
        ("nw", "n", "ne"),
        ("w", "c", "e"),
        ("sw", "s", "se"),
    ]
    written: list[Path] = []
    for yi, (y0, ch) in enumerate(ys):
        for xi, (x0, cw) in enumerate(xs):
            p = theme_dir / f"{prefix}_{names[yi][xi]}.png"
            write_rgba_png(p, cw, ch, crop(x0, y0, cw, ch))
            written.append(p)
    return written


def _write_accent_rail_select_slices(theme_dir: Path) -> list[Path]:
    """Emit avant-garde borderless selection bar with a luminous 3px emerald->amber left rail."""
    corner = 6
    left_w = 18  # 3px emerald->amber blade + 15px horizontal breathing room before item text
    mid = 8
    full_w = left_w + mid + corner
    full_h = corner * 2 + mid
    panel = _render_rounded_panel_rgba(
        full_w,
        full_h,
        radius=5.0,
        fill_rgba=(20, 184, 166, 36),
        border_rgba=(45, 212, 191, 72),
        border_width=1.0,
    )
    # Paint a crisp 3px emerald-to-amber vertical accent blade along the inner left edge
    for y in range(2, full_h - 2):
        t = (y - 2) / max(full_h - 5, 1)
        rr = int(round(52 + (251 - 52) * t))
        gg = int(round(211 + (191 - 211) * t))
        bb = int(round(153 + (36 - 153) * t))
        for x in range(0, 3):
            off = (y * full_w + x) * 4
            panel[off] = rr
            panel[off + 1] = gg
            panel[off + 2] = bb
            panel[off + 3] = 245

    def crop(x0: int, y0: int, cw: int, ch: int) -> bytearray:
        out = bytearray(cw * ch * 4)
        for row in range(ch):
            src_off = ((y0 + row) * full_w + x0) * 4
            dst_off = (row * cw) * 4
            out[dst_off : dst_off + cw * 4] = panel[src_off : src_off + cw * 4]
        return out

    xs = [(0, left_w), (left_w, mid), (left_w + mid, corner)]
    ys = [(0, corner), (corner, mid), (corner + mid, corner)]
    names = (("nw", "n", "ne"), ("w", "c", "e"), ("sw", "s", "se"))
    written: list[Path] = []
    for yi, (y0, ch) in enumerate(ys):
        for xi, (x0, cw) in enumerate(xs):
            p = theme_dir / f"select_{names[yi][xi]}.png"
            write_rgba_png(p, cw, ch, crop(x0, y0, cw, ch))
            written.append(p)
    return written


def _grub_blend_rgba_px(buf: bytearray, w: int, h: int, x: int, y: int, r: int, g: int, b: int, a: float) -> None:
    if x < 0 or x >= w or y < 0 or y >= h or a <= 0.0:
        return
    a = min(1.0, a)
    off = (y * w + x) * 4
    da = buf[off + 3] / 255.0
    out_a = a + da * (1.0 - a)
    if out_a <= 1e-6:
        return
    buf[off] = int(round((r * a + buf[off] * da * (1.0 - a)) / out_a))
    buf[off + 1] = int(round((g * a + buf[off + 1] * da * (1.0 - a)) / out_a))
    buf[off + 2] = int(round((b * a + buf[off + 2] * da * (1.0 - a)) / out_a))
    buf[off + 3] = int(round(out_a * 255.0))


def _fill_rounded_rect_rgba(
    buf: bytearray,
    w: int,
    h: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    hx = (x1 - x0) * 0.5
    hy = (y1 - y0) * 0.5
    r = min(radius, hx, hy)
    ix0 = max(0, int(math.floor(x0 - 1.5)))
    ix1 = min(w, int(math.ceil(x1 + 1.5)))
    iy0 = max(0, int(math.floor(y0 - 1.5)))
    iy1 = min(h, int(math.ceil(y1 + 1.5)))
    cr, cg, cb = color
    for y in range(iy0, iy1):
        dy = abs((y + 0.5) - cy) - (hy - r)
        for x in range(ix0, ix1):
            dx = abs((x + 0.5) - cx) - (hx - r)
            d = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - r
            cov = max(0.0, min(1.0, 0.5 - d))
            if cov > 0.0:
                _grub_blend_rgba_px(buf, w, h, x, y, cr, cg, cb, alpha * cov)


def _fill_circle_rgba(
    buf: bytearray,
    w: int,
    h: int,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    ix0 = max(0, int(math.floor(cx - radius - 1.5)))
    ix1 = min(w, int(math.ceil(cx + radius + 1.5)))
    iy0 = max(0, int(math.floor(cy - radius - 1.5)))
    iy1 = min(h, int(math.ceil(cy + radius + 1.5)))
    cr, cg, cb = color
    for y in range(iy0, iy1):
        for x in range(ix0, ix1):
            d = math.hypot((x + 0.5) - cx, (y + 0.5) - cy) - radius
            cov = max(0.0, min(1.0, 0.5 - d))
            if cov > 0.0:
                _grub_blend_rgba_px(buf, w, h, x, y, cr, cg, cb, alpha * cov)


def _stroke_ring_rgba(
    buf: bytearray,
    w: int,
    h: int,
    cx: float,
    cy: float,
    radius: float,
    thickness: float,
    color: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    half_t = thickness * 0.5
    ix0 = max(0, int(math.floor(cx - radius - half_t - 1.5)))
    ix1 = min(w, int(math.ceil(cx + radius + half_t + 1.5)))
    iy0 = max(0, int(math.floor(cy - radius - half_t - 1.5)))
    iy1 = min(h, int(math.ceil(cy + radius + half_t + 1.5)))
    cr, cg, cb = color
    for y in range(iy0, iy1):
        for x in range(ix0, ix1):
            d = abs(math.hypot((x + 0.5) - cx, (y + 0.5) - cy) - radius) - half_t
            cov = max(0.0, min(1.0, 0.5 - d))
            if cov > 0.0:
                _grub_blend_rgba_px(buf, w, h, x, y, cr, cg, cb, alpha * cov)


def _stroke_segment_rgba(
    buf: bytearray,
    w: int,
    h: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color: tuple[int, int, int],
    alpha: float = 1.0,
) -> None:
    vx, vy = x1 - x0, y1 - y0
    vlen2 = max(vx * vx + vy * vy, 1e-6)
    ix0 = max(0, int(math.floor(min(x0, x1) - radius - 1.5)))
    ix1 = min(w, int(math.ceil(max(x0, x1) + radius + 1.5)))
    iy0 = max(0, int(math.floor(min(y0, y1) - radius - 1.5)))
    iy1 = min(h, int(math.ceil(max(y0, y1) + radius + 1.5)))
    cr, cg, cb = color
    for y in range(iy0, iy1):
        py = (y + 0.5) - y0
        for x in range(ix0, ix1):
            px = (x + 0.5) - x0
            t = max(0.0, min(1.0, (px * vx + py * vy) / vlen2))
            d = math.hypot(px - vx * t, py - vy * t) - radius
            cov = max(0.0, min(1.0, 0.5 - d))
            if cov > 0.0:
                _grub_blend_rgba_px(buf, w, h, x, y, cr, cg, cb, alpha * cov)


def _render_grub_os_icon(kind: str, size: int = 36) -> bytearray:
    """Render crisp 36x36 RGBA boot-picker OS icons using pure-Python antialiased geometry."""
    if kind == "nidoos":
        return render_nidoos_badge_rgba(size)

    # Cohesive obsidian tile base matching NidoOS badge silhouette
    border_map = {
        "windows": (56, 189, 248, 92),
        "osx": (226, 232, 240, 82),
        "ubuntu": (249, 115, 22, 92),
        "fedora": (96, 165, 250, 92),
        "debian": (251, 113, 133, 92),
        "arch": (34, 211, 238, 92),
        "recovery": (251, 191, 36, 95),
        "safe": (251, 191, 36, 95),
        "usb": (52, 211, 153, 95),
        "uefi": (148, 163, 184, 88),
        "back": (148, 163, 184, 88),
    }
    border = border_map.get(kind, (45, 212, 191, 86))
    buf = _render_rounded_panel_rgba(
        size,
        size,
        radius=size * 0.24,
        fill_rgba=(15, 23, 38, 242),
        border_rgba=border,
        border_width=1.1,
    )
    s = float(size)

    if kind == "windows":
        # Clean 4-pane Windows 11 emblem
        pad = s * 0.24
        gap = max(2.0, s * 0.055)
        cell = (s - 2.0 * pad - gap) * 0.5
        r_pane = max(1.2, s * 0.04)
        _fill_rounded_rect_rgba(buf, size, size, pad, pad, pad + cell, pad + cell, r_pane, (56, 189, 248), 0.98)
        _fill_rounded_rect_rgba(buf, size, size, pad + cell + gap, pad, pad + 2 * cell + gap, pad + cell, r_pane, (56, 189, 248), 0.92)
        _fill_rounded_rect_rgba(buf, size, size, pad, pad + cell + gap, pad + cell, pad + 2 * cell + gap, r_pane, (14, 165, 233), 0.92)
        _fill_rounded_rect_rgba(buf, size, size, pad + cell + gap, pad + cell + gap, pad + 2 * cell + gap, pad + 2 * cell + gap, r_pane, (2, 132, 199), 0.96)
    elif kind == "osx":
        # Minimalist Apple-style geometric icon (clean silver emblem)
        _fill_circle_rgba(buf, size, size, s * 0.44, s * 0.56, s * 0.19, (226, 232, 240), 0.96)
        _fill_circle_rgba(buf, size, size, s * 0.57, s * 0.56, s * 0.18, (226, 232, 240), 0.96)
        _fill_circle_rgba(buf, size, size, s * 0.50, s * 0.65, s * 0.15, (226, 232, 240), 0.96)
        # Subtle right bite cutout matching tile background
        _fill_circle_rgba(buf, size, size, s * 0.75, s * 0.52, s * 0.11, (15, 23, 38), 1.0)
        # Crisp top leaf stroke
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.34, s * 0.58, s * 0.24, s * 0.042, (203, 213, 225), 0.96)
    elif kind == "ubuntu":
        _stroke_ring_rgba(buf, size, size, s * 0.50, s * 0.50, s * 0.21, s * 0.075, (249, 115, 22), 0.96)
        for deg in (0, 120, 240):
            ang = math.radians(deg)
            nx = s * 0.50 + math.cos(ang) * (s * 0.24)
            ny = s * 0.50 + math.sin(ang) * (s * 0.24)
            _fill_circle_rgba(buf, size, size, nx, ny, s * 0.078, (15, 23, 38), 1.0)
            _fill_circle_rgba(buf, size, size, nx, ny, s * 0.056, (251, 146, 60), 0.98)
    elif kind == "fedora":
        _stroke_ring_rgba(buf, size, size, s * 0.44, s * 0.56, s * 0.14, s * 0.075, (96, 165, 250), 0.96)
        _stroke_ring_rgba(buf, size, size, s * 0.58, s * 0.42, s * 0.14, s * 0.075, (147, 197, 253), 0.96)
        _stroke_segment_rgba(buf, size, size, s * 0.51, s * 0.36, s * 0.51, s * 0.64, s * 0.042, (219, 234, 254), 0.95)
    elif kind == "debian":
        _stroke_ring_rgba(buf, size, size, s * 0.50, s * 0.50, s * 0.23, s * 0.07, (251, 113, 133), 0.96)
        _stroke_ring_rgba(buf, size, size, s * 0.52, s * 0.48, s * 0.11, s * 0.06, (253, 164, 175), 0.96)
    elif kind == "arch":
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.24, s * 0.28, s * 0.74, s * 0.055, (34, 211, 238), 0.96)
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.24, s * 0.72, s * 0.74, s * 0.055, (56, 189, 248), 0.96)
        _stroke_segment_rgba(buf, size, size, s * 0.38, s * 0.58, s * 0.62, s * 0.58, s * 0.045, (103, 232, 249), 0.90)
    elif kind == "recovery":
        # Amber wrench/shield glyph for recovery & older kernels
        _stroke_ring_rgba(buf, size, size, s * 0.50, s * 0.50, s * 0.23, s * 0.065, (251, 191, 36), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.36, s * 0.50, s * 0.64, s * 0.048, (253, 224, 71), 0.98)
        _stroke_segment_rgba(buf, size, size, s * 0.36, s * 0.50, s * 0.64, s * 0.50, s * 0.048, (253, 224, 71), 0.98)
    elif kind == "safe":
        # Amber display monitor glyph for Safe Graphics
        _fill_rounded_rect_rgba(buf, size, size, s * 0.23, s * 0.27, s * 0.77, s * 0.62, s * 0.06, (251, 191, 36), 0.95)
        _fill_rounded_rect_rgba(buf, size, size, s * 0.30, s * 0.34, s * 0.70, s * 0.55, s * 0.03, (15, 23, 38), 1.0)
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.62, s * 0.50, s * 0.72, s * 0.045, (251, 191, 36), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.36, s * 0.73, s * 0.64, s * 0.73, s * 0.04, (251, 191, 36), 0.95)
    elif kind == "usb":
        # Emerald checkmark badge for USB integrity check
        _stroke_ring_rgba(buf, size, size, s * 0.50, s * 0.50, s * 0.24, s * 0.06, (52, 211, 153), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.37, s * 0.52, s * 0.46, s * 0.61, s * 0.048, (110, 231, 183), 0.98)
        _stroke_segment_rgba(buf, size, size, s * 0.46, s * 0.61, s * 0.64, s * 0.40, s * 0.048, (110, 231, 183), 0.98)
    elif kind == "uefi":
        # Slate-silver microchip icon for BIOS / UEFI Firmware
        _fill_rounded_rect_rgba(buf, size, size, s * 0.31, s * 0.31, s * 0.69, s * 0.69, s * 0.07, (148, 163, 184), 0.92)
        _fill_rounded_rect_rgba(buf, size, size, s * 0.40, s * 0.40, s * 0.60, s * 0.60, s * 0.04, (15, 23, 38), 1.0)
        for frac in (0.39, 0.50, 0.61):
            _stroke_segment_rgba(buf, size, size, s * frac, s * 0.21, s * frac, s * 0.29, s * 0.028, (203, 213, 225), 0.92)
            _stroke_segment_rgba(buf, size, size, s * frac, s * 0.71, s * frac, s * 0.79, s * 0.028, (203, 213, 225), 0.92)
            _stroke_segment_rgba(buf, size, size, s * 0.21, s * frac, s * 0.29, s * frac, s * 0.028, (203, 213, 225), 0.92)
            _stroke_segment_rgba(buf, size, size, s * 0.71, s * frac, s * 0.79, s * frac, s * 0.028, (203, 213, 225), 0.92)
    elif kind == "back":
        # Clean left arrow to return to Simple Boot Picker
        _stroke_segment_rgba(buf, size, size, s * 0.68, s * 0.50, s * 0.32, s * 0.50, s * 0.048, (226, 232, 240), 0.96)
        _stroke_segment_rgba(buf, size, size, s * 0.46, s * 0.35, s * 0.32, s * 0.50, s * 0.048, (226, 232, 240), 0.96)
        _stroke_segment_rgba(buf, size, size, s * 0.46, s * 0.65, s * 0.32, s * 0.50, s * 0.048, (226, 232, 240), 0.96)
    else:
        # Generic Linux / OS icon: clean teal-emerald kernel diamond + center dot
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.24, s * 0.74, s * 0.50, s * 0.048, (45, 212, 191), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.74, s * 0.50, s * 0.50, s * 0.76, s * 0.048, (20, 184, 166), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.50, s * 0.76, s * 0.26, s * 0.50, s * 0.048, (20, 184, 166), 0.95)
        _stroke_segment_rgba(buf, size, size, s * 0.26, s * 0.50, s * 0.50, s * 0.24, s * 0.048, (45, 212, 191), 0.95)
        _fill_circle_rgba(buf, size, size, s * 0.50, s * 0.50, s * 0.085, (226, 232, 240), 0.95)

    return buf


def generate_grub_theme(theme_dir: Path, nido_version: str = "") -> list[Path]:
    """Generate the NidoOS GRUB2 Icon Boot Picker theme ('Monolith Horizon').

    Emits both the compact OS Icon Picker (`theme.txt`) and the secondary
    Advanced & Recovery view (`theme-advanced.txt`, revealed on Esc / Shift),
    plus crisp 36x36 RGBA OS icons under `icons/`.
    """
    theme_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    # 1. Background (1280x800 pure OLED obsidian + subtle centered emerald/amber zenith aura)
    w, h = 1280, 800
    bg = bytearray(b"\x04\x07\x0b" * (w * h))

    # Centered subtle ambient halo behind the top emblem + picker stack
    cx, cy = w * 0.50, h * 0.23
    glow_rx, glow_ry = 340.0, 210.0
    x0_g = max(0, int(cx - glow_rx))
    x1_g = min(w, int(cx + glow_rx) + 1)
    y0_g = max(0, int(cy - glow_ry))
    y1_g = min(h, int(cy + glow_ry) + 1)
    for y in range(y0_g, y1_g):
        ny = (y - cy) / glow_ry
        row_off = y * w * 3
        for x in range(x0_g, x1_g):
            nx = (x - cx) / glow_rx
            d = math.hypot(nx, ny)
            if d >= 1.0:
                continue
            f = 1.0 - d
            a = 0.075 * f * f * f
            t = max(0.0, min(1.0, (nx + 1.0) * 0.5))
            cr = 16.0 + (245.0 - 16.0) * t * 0.45
            cg = 185.0 + (158.0 - 185.0) * t * 0.45
            cb = 129.0 + (11.0 - 129.0) * t * 0.45
            off = row_off + x * 3
            bg[off] = min(255, int(bg[off] + (cr - bg[off]) * a))
            bg[off + 1] = min(255, int(bg[off + 1] + (cg - bg[off + 1]) * a))
            bg[off + 2] = min(255, int(bg[off + 2] + (cb - bg[off + 2]) * a))

    # Micro top-center Nido signature dot triad (emerald + amber + silver-slate)
    draw_disc(bg, w, h, w * 0.50 - 10.0, h * 0.11, 2.2, (52, 211, 153), 0.78)
    draw_disc(bg, w, h, w * 0.50, h * 0.11, 2.2, (251, 191, 36), 0.78)
    draw_disc(bg, w, h, w * 0.50 + 10.0, h * 0.11, 2.2, (226, 232, 240), 0.52)

    p_bg = theme_dir / "background.png"
    write_rgb_png(p_bg, w, h, bg)
    generated.append(p_bg)

    # 2. Compact NidoOS emblem badge (64x64 RGBA — crisp & fast decode)
    p_logo = theme_dir / "logo.png"
    write_rgba_png(p_logo, 64, 64, render_nidoos_badge_rgba(64))
    generated.append(p_logo)

    # 2b. Crisp 36x36 OS & utility icons for GRUB2 `--class` icon picker
    icons_dir = theme_dir / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    icon_specs = (
        ("nidoos", ("nidoos",)),
        ("windows", ("windows",)),
        ("osx", ("osx", "darwin", "macos")),
        ("ubuntu", ("ubuntu",)),
        ("fedora", ("fedora",)),
        ("debian", ("debian",)),
        ("arch", ("arch",)),
        ("linux", ("gnu-linux", "linux", "os")),
        ("recovery", ("recovery",)),
        ("safe", ("safe",)),
        ("usb", ("usb",)),
        ("uefi", ("uefi", "efi")),
        ("back", ("back",)),
    )
    for icon_kind, class_names in icon_specs:
        rgba = _render_grub_os_icon(icon_kind, 36)
        for cls_name in class_names:
            p_ic = icons_dir / f"{cls_name}.png"
            write_rgba_png(p_ic, 36, 36, rgba)
            generated.append(p_ic)

    # 3. Transparent borderless 9-slice for floating boot menu (zero clunky card box)
    generated.extend(
        _write_nine_slice_rgba(
            theme_dir,
            "menu",
            corner=2,
            fill_rgba=(0, 0, 0, 0),
            border_rgba=None,
            border_width=0.0,
        )
    )

    # 3b. Subtle obsidian editor frame when user presses E (edit) or C (console)
    generated.extend(
        _write_nine_slice_rgba(
            theme_dir,
            "terminal",
            corner=8,
            fill_rgba=(9, 14, 22, 236),
            border_rgba=(148, 163, 184, 58),
            border_width=1.0,
        )
    )

    # 4. Luminous left-rail selection indicator (9-slice, emerald->amber blade)
    generated.extend(_write_accent_rail_select_slices(theme_dir))

    # 5. Ultra-slim 3px edge-to-edge countdown hairline (9-slice)
    generated.extend(
        _write_nine_slice_rgba(
            theme_dir,
            "progress_frame",
            corner=1,
            fill_rgba=(15, 23, 42, 180),
            border_rgba=None,
            border_width=0.0,
        )
    )
    generated.extend(
        _write_nine_slice_rgba(
            theme_dir,
            "progress_bar",
            corner=1,
            fill_rgba=(20, 184, 166, 245),
            border_rgba=None,
            border_width=0.0,
        )
    )

    # 6. Primary Minimal Icon Boot Picker theme.txt (pure ASCII for 100% firmware font safety)
    ver_clean = nido_version.strip()
    brand_sub = f"NidoOS {ver_clean}" if ver_clean else "NidoOS"
    theme_txt = f"""# NidoOS Monolith Horizon — Minimal Icon Boot Picker
title-text: ""
desktop-color: "#04070B"
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-image-h-align: "center"
desktop-image-v-align: "center"
terminal-left: "10%"
terminal-top: "12%"
terminal-width: "80%"
terminal-height: "76%"
terminal-border: "12"
terminal-box: "terminal_*.png"

# Centered NidoOS crest & clean wordmark
+ image {{
  left = 50%-32
  top = 17%
  width = 64
  height = 64
  file = "logo.png"
}}

+ label {{
  left = 0%
  top = 28%
  width = 100%
  height = 28
  align = "center"
  font = "NidoUI Regular 20"
  color = "#F8FAFC"
  text = "{brand_sub}"
}}

# Compact centered OS icon picker (shows only primary OS choices)
+ boot_menu {{
  left = 30%
  top = 37%
  width = 40%
  height = 38%
  menu_pixmap_style = "menu_*.png"
  item_font = "NidoUI Regular 20"
  selected_item_font = "NidoUI Regular 20"
  item_color = "#94A3B8"
  selected_item_color = "#FFFFFF"
  selected_item_pixmap_style = "select_*.png"
  item_height = 56
  item_padding = 14
  item_spacing = 10
  icon_width = 36
  icon_height = 36
  item_icon_space = 18
  scrollbar = false
}}

# Whisper-quiet keyboard hint (Esc reveals Advanced & Recovery)
+ label {{
  left = 0%
  top = 83%
  width = 100%
  height = 22
  align = "center"
  font = "NidoUI Regular 14"
  color = "#64748B"
  text = "Enter  Boot     Up/Down  Select     Esc  Advanced"
}}

# Razor-thin 3px bottom-edge timeout glide bar (zero box clutter)
+ progress_bar {{
  id = "__timeout__"
  left = 0%
  top = 100%-3
  width = 100%
  height = 3
  show_text = false
  bar_style = "progress_frame_*.png"
  highlight_style = "progress_bar_*.png"
}}
"""
    p_theme = theme_dir / "theme.txt"
    p_theme.write_text(theme_txt, encoding="utf-8")
    generated.append(p_theme)

    # 7. Secondary Advanced & Recovery theme (revealed only on Esc / Shift / recordfail / 1-shot reboot)
    adv_theme_txt = f"""# NidoOS Monolith Horizon — Advanced & Recovery Boot Menu
title-text: ""
desktop-color: "#04070B"
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-image-h-align: "center"
desktop-image-v-align: "center"
terminal-left: "10%"
terminal-top: "12%"
terminal-width: "80%"
terminal-height: "76%"
terminal-border: "12"
terminal-box: "terminal_*.png"

# Centered crest + clear amber Advanced & Recovery header
+ image {{
  left = 50%-28
  top = 12%
  width = 56
  height = 56
  file = "logo.png"
}}

+ label {{
  left = 0%
  top = 22%
  width = 100%
  height = 26
  align = "center"
  font = "NidoUI Regular 20"
  color = "#FBBF24"
  text = "{brand_sub}  -  Advanced & Recovery"
}}

# Full recovery, older kernels & firmware menu
+ boot_menu {{
  left = 22%
  top = 29%
  width = 56%
  height = 50%
  menu_pixmap_style = "menu_*.png"
  item_font = "NidoUI Regular 16"
  selected_item_font = "NidoUI Regular 16"
  item_color = "#94A3B8"
  selected_item_color = "#FFFFFF"
  selected_item_pixmap_style = "select_*.png"
  item_height = 46
  item_padding = 12
  item_spacing = 6
  icon_width = 28
  icon_height = 28
  item_icon_space = 14
  scrollbar = true
}}

# Keyboard hint for Advanced & Recovery screen
+ label {{
  left = 0%
  top = 84%
  width = 100%
  height = 22
  align = "center"
  font = "NidoUI Regular 14"
  color = "#64748B"
  text = "Enter  Boot     E  Edit     C  Console     B  Back to Picker"
}}
"""
    p_adv_theme = theme_dir / "theme-advanced.txt"
    p_adv_theme.write_text(adv_theme_txt, encoding="utf-8")
    generated.append(p_adv_theme)
    return generated


def generate_hub_icons(hicolor_dir: Path) -> list[Path]:
    """Generate scalable SVG and 256x256 RGBA PNG app & OS brand icons."""
    generated: list[Path] = []
    rgba_256 = render_nidoos_badge_rgba(256)
    for icon_name in ("com.nidoholdings.NidoHub", "nidoos-logo", "distributor-logo"):
        svg_path = hicolor_dir / "scalable" / "apps" / f"{icon_name}.svg"
        png_path = hicolor_dir / "256x256" / "apps" / f"{icon_name}.png"
        svg_path.parent.mkdir(parents=True, exist_ok=True)
        svg_path.write_text(NIDOOS_LOGO_SVG, encoding="utf-8")
        write_rgba_png(png_path, 256, 256, rgba_256)
        generated.extend([svg_path, png_path])

    ai_svg_path = hicolor_dir / "scalable" / "apps" / "com.nidoholdings.NidoAI.svg"
    ai_png_path = hicolor_dir / "256x256" / "apps" / "com.nidoholdings.NidoAI.png"
    ai_svg_path.parent.mkdir(parents=True, exist_ok=True)
    ai_svg_path.write_text(NIDOAI_LOGO_SVG, encoding="utf-8")
    write_rgba_png(ai_png_path, 256, 256, render_nidoai_badge_rgba(256))
    generated.extend([ai_svg_path, ai_png_path])

    sym_path = hicolor_dir / "scalable" / "apps" / "nidoos-symbolic.svg"
    sym_path.write_text(NIDOOS_SYMBOLIC_SVG, encoding="utf-8")
    wm_light_path = hicolor_dir / "scalable" / "apps" / "nidoos-logo-text.svg"
    wm_dark_path = hicolor_dir / "scalable" / "apps" / "nidoos-logo-text-dark.svg"
    wm_light_path.write_text(_nidoos_wordmark_svg(dark=False), encoding="utf-8")
    wm_dark_path.write_text(_nidoos_wordmark_svg(dark=True), encoding="utf-8")
    grid_path = hicolor_dir / "scalable" / "actions" / "nidoos-app-grid-symbolic.svg"
    grid_path.parent.mkdir(parents=True, exist_ok=True)
    grid_path.write_text(NIDOOS_APP_GRID_SYMBOLIC_SVG, encoding="utf-8")
    generated.extend([sym_path, wm_light_path, wm_dark_path, grid_path])
    return generated


def generate_desktop_icons(hicolor_dir: Path) -> list[Path]:
    """Generate monochrome desktop top-bar symbolic icons and preinstalled app icons into hicolor icon theme."""
    import base64

    generated: list[Path] = []
    symbolic_map = {
        "nidobox-symbolic.svg": NIDOBOX_SYMBOLIC_SVG,
        "nidoai-symbolic.svg": NIDOAI_SYMBOLIC_SVG,
        "nidooffice-symbolic.svg": NIDOOFFICE_SYMBOLIC_SVG,
        "senboard-symbolic.svg": SENBOARD_SYMBOLIC_SVG,
        "nido-search-symbolic.svg": NIDO_SEARCH_SYMBOLIC_SVG,
    }
    for subdir in ("status", "apps"):
        for fname, svg_body in symbolic_map.items():
            icon_path = hicolor_dir / "scalable" / subdir / fname
            icon_path.parent.mkdir(parents=True, exist_ok=True)
            icon_path.write_text(svg_body, encoding="utf-8")
            generated.append(icon_path)
    edu_b64 = Path(__file__).resolve().with_name("edutype_icon.b64")
    if edu_b64.is_file():
        edu_png_bytes = base64.b64decode(edu_b64.read_text(encoding="ascii"))
        if edu_png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            edu_icon_path = hicolor_dir / "192x192" / "apps" / "nido-webapp-edutype.png"
            edu_icon_path.parent.mkdir(parents=True, exist_ok=True)
            edu_icon_path.write_bytes(edu_png_bytes)
            generated.append(edu_icon_path)
    return generated


def generate_fleet_icons(hicolor_dir: Path) -> list[Path]:
    """Generate scalable SVG and 256x256 RGBA PNG launcher icons for NidoOS Fleet."""
    svg_path = hicolor_dir / "scalable" / "apps" / "com.nidoholdings.NidoFleet.svg"
    png_path = hicolor_dir / "256x256" / "apps" / "com.nidoholdings.NidoFleet.png"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(NIDOFLEET_LOGO_SVG, encoding="utf-8")
    write_rgba_png(png_path, 256, 256, render_nidofleet_badge_rgba(256))
    return [svg_path, png_path]


def generate_desktop_provision_assets(provision_dir: Path) -> list[Path]:
    """Generate white-label SVG logos & localized HTML slides for ubuntu-desktop-bootstrap."""
    generated: list[Path] = []
    images_dir = provision_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    image_files = {
        "nidoos-logo-light.svg": _nidoos_wordmark_svg(dark=False),
        "nidoos-logo-dark.svg": _nidoos_wordmark_svg(dark=True),
        "nidoos-mascot-light.svg": NIDOOS_LOGO_SVG,
        "nidoos-mascot-dark.svg": NIDOOS_LOGO_SVG,
        "nidoos-storage-icon.svg": NIDOOS_STORAGE_ICON_SVG,
    }
    for fname, svg_text in image_files.items():
        p = images_dir / fname
        p.write_text(svg_text, encoding="utf-8")
        generated.append(p)

    for idx, (vi_title, vi_lead, vi_body, en_title, en_lead, en_body) in enumerate(
        INSTALLER_SLIDES, start=1
    ):
        sdir = provision_dir / "slides" / str(idx)
        sdir.mkdir(parents=True, exist_ok=True)
        emblem = sdir / "nidoos-emblem.svg"
        emblem.write_text(NIDOOS_LOGO_SVG, encoding="utf-8")
        vi_html_text = _render_slide_html(vi_title, vi_lead, vi_body)
        vi_html = sdir / "slide_vi_VN.html"
        vi_html.write_text(vi_html_text, encoding="utf-8")
        # Also write slide_vi.html because ubuntu-desktop-bootstrap's slides_provider
        # looks up slide_${Intl.defaultLocale}.html, which is 'vi' when selected in UI.
        vi_short_html = sdir / "slide_vi.html"
        vi_short_html.write_text(vi_html_text, encoding="utf-8")
        en_html_text = _render_slide_html(en_title, en_lead, en_body)
        en_html = sdir / "slide_en_US.html"
        en_html.write_text(en_html_text, encoding="utf-8")
        # Provide slide_en.html and generic slide.html fallback so English ('en')
        # and every other installer language never fall back to stock Ubuntu slides.
        en_short_html = sdir / "slide_en.html"
        en_short_html.write_text(en_html_text, encoding="utf-8")
        fallback_html = sdir / "slide.html"
        fallback_html.write_text(en_html_text, encoding="utf-8")
        generated.extend([emblem, vi_html, vi_short_html, en_html, en_short_html, fallback_html])

    return generated


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate NidoOS branding PNG/SVG assets.")
    parser.add_argument(
        "--hub-icon-dir",
        type=Path,
        default=None,
        help="Optional hicolor icon theme root to write NidoHub & NidoOS icons into.",
    )
    parser.add_argument(
        "--desktop-icon-dir",
        type=Path,
        default=None,
        help="Optional hicolor icon theme root to write NidoOS desktop top-bar icons into.",
    )
    parser.add_argument(
        "--fleet-icon-dir",
        type=Path,
        default=None,
        help="Optional hicolor icon theme root to write NidoOS Fleet launcher icons into.",
    )
    parser.add_argument(
        "--desktop-provision-dir",
        type=Path,
        default=None,
        help="Optional /usr/share/desktop-provision staging dir for installer white-label SVGs & slides.",
    )
    parser.add_argument(
        "--grub-theme-dir",
        type=Path,
        default=None,
        help="Optional GRUB2 theme destination directory (writes NidoOS Teal-Slate theme.txt + PNG slices).",
    )
    parser.add_argument(
        "--pixmaps-dir",
        type=Path,
        default=None,
        help="Optional /usr/share/pixmaps staging dir for NidoOS About/GDM logos & wordmarks.",
    )
    parser.add_argument(
        "--grub-version",
        type=str,
        default="",
        help="Optional NidoOS version label embedded in GRUB2 theme.txt.",
    )
    args = parser.parse_args()

    if args.hub_icon_dir is not None:
        files = generate_hub_icons(args.hub_icon_dir)
    elif args.desktop_icon_dir is not None:
        files = generate_desktop_icons(args.desktop_icon_dir)
    elif args.pixmaps_dir is not None:
        files = generate_desktop_pixmaps(args.pixmaps_dir)
    elif args.fleet_icon_dir is not None:
        files = generate_fleet_icons(args.fleet_icon_dir)
    elif args.desktop_provision_dir is not None:
        files = generate_desktop_provision_assets(args.desktop_provision_dir)
    elif args.grub_theme_dir is not None:
        files = generate_grub_theme(args.grub_theme_dir, nido_version=args.grub_version)
    else:
        target = Path(os.environ.get("NIDO_ASSETS_DIR", str(OUT_DIR)))
        files = generate_all(target)
    for f in files:
        print(f"Generated {f} ({f.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
