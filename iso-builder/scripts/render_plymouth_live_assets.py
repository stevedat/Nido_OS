#!/usr/bin/env python3
"""Render graphical Plymouth Live assets for NidoOS (OLED obsidian + Teal-Slate).

Generates:
  - nidoos-logo.png          (96x96 RGBA crisp NidoOS emblem)
  - spinner-01.png..24.png   (48x48 RGBA smooth emerald-teal loading ring frames)
  - remove-medium-card.png   (760x390 RGBA graphical "Remove USB & Press Enter" card)
  - restarting-card.png      (460x110 RGBA clean "Restarting NidoOS..." caption)

Primary text/vector backend uses PangoCairo (available in Ubuntu chroot/NidoOS
with Be Vietnam Pro static TTFs), with automatic fallback to Pillow or pure
Python stdlib so CI and macOS self-tests succeed with zero extra dependencies.
"""

from __future__ import annotations

import argparse
import math
import struct
import sys
import tempfile
import zlib
from pathlib import Path

BG_OBSIDIAN_RGB = (4, 7, 11)  # #04070B (matches Monolith Horizon GRUB theme)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_rgba_png(path: Path, width: int, height: int, rgba: bytearray | bytes) -> None:
    stride = width * 4
    if len(rgba) != stride * height:
        raise ValueError(f"Expected {stride * height} RGBA bytes, got {len(rgba)}")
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


def _blend_px(buf: bytearray, w: int, h: int, x: int, y: int, r: int, g: int, b: int, a: float) -> None:
    if x < 0 or y < 0 or x >= w or y >= h or a <= 0.0:
        return
    a = min(1.0, a)
    off = (y * w + x) * 4
    da = buf[off + 3] / 255.0
    oa = a + da * (1.0 - a)
    if oa <= 1e-6:
        return
    buf[off] = int(round((r * a + buf[off] * da * (1.0 - a)) / oa))
    buf[off + 1] = int(round((g * a + buf[off + 1] * da * (1.0 - a)) / oa))
    buf[off + 2] = int(round((b * a + buf[off + 2] * da * (1.0 - a)) / oa))
    buf[off + 3] = int(round(oa * 255.0))


def _dist_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> tuple[float, float]:
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 <= 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + vx * t), py - (ay + vy * t)), t


def render_nidoos_badge_rgba(size: int = 96) -> bytearray:
    """Render antialiased NidoOS geometric crest badge into RGBA buffer."""
    buf = bytearray(size * size * 4)
    s = size / 256.0
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    half = 116.0 * s
    rad = 54.0 * s

    for y in range(size):
        dy = abs(y - cy) - (half - rad)
        for x in range(size):
            dx = abs(x - cx) - (half - rad)
            sd = math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - rad
            cov = max(0.0, min(1.0, 0.5 - sd))
            if cov <= 0.0:
                continue
            t = max(0.0, min(1.0, (x + y) / max(2.0 * size, 1.0)))
            r = int(round(30 + (11 - 30) * t))
            g = int(round(41 + (17 - 41) * t))
            b = int(round(59 + (32 - 59) * t))
            if sd > -(4.0 * s + 0.5):
                bc = max(0.0, min(1.0, sd + 4.0 * s + 0.5))
                r = int(round(r * (1.0 - bc) + 51 * bc))
                g = int(round(g * (1.0 - bc) + 65 * bc))
                b = int(round(b * (1.0 - bc) + 85 * bc))
            _blend_px(buf, size, size, x, y, r, g, b, cov)

    # Left emerald vertical bar
    lx = 78.0 * s
    y0, y1 = 78.0 * s, 178.0 * s
    bar_r = 14.0 * s
    # Right silver vertical bar
    rx = 178.0 * s
    diag_r = 15.0 * s
    dot_x, dot_y, dot_r = 178.0 * s, 78.0 * s, 11.0 * s

    for y in range(size):
        for x in range(size):
            dl, tl = _dist_seg(x, y, lx, y0, lx, y1)
            cl = max(0.0, min(1.0, 0.5 - (dl - bar_r)))
            if cl > 0.0:
                er = int(round(52 + (5 - 52) * tl))
                eg = int(round(211 + (150 - 211) * tl))
                eb = int(round(153 + (105 - 153) * tl))
                _blend_px(buf, size, size, x, y, er, eg, eb, cl)

            dr, _ = _dist_seg(x, y, rx, y0, rx, y1)
            cr = max(0.0, min(1.0, 0.5 - (dr - bar_r)))
            if cr > 0.0:
                _blend_px(buf, size, size, x, y, 226, 232, 240, cr)

            dd, td = _dist_seg(x, y, lx, y0, rx, y1)
            cd = max(0.0, min(1.0, 0.5 - (dd - diag_r)))
            if cd > 0.0:
                ar = int(round(251 + (234 - 251) * td))
                ag = int(round(191 + (88 - 191) * td))
                ab = int(round(36 + (12 - 36) * td))
                _blend_px(buf, size, size, x, y, ar, ag, ab, cd)

            dc = max(0.0, min(1.0, 0.5 - (math.hypot(x - dot_x, y - dot_y) - dot_r)))
            if dc > 0.0:
                _blend_px(buf, size, size, x, y, 251, 191, 36, dc)
    return buf


def render_spinner_frames(out_dir: Path, count: int = 24, size: int = 44) -> list[Path]:
    """Render smooth antialiased emerald-teal ring spinner frames (stdlib only)."""
    generated: list[Path] = []
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    ring_r = size * 0.36
    half_w = 1.65
    arc_span = math.radians(105.0)

    for idx in range(count):
        buf = bytearray(size * size * 4)
        head_ang = (2.0 * math.pi * idx / count) - (math.pi / 2.0)
        for y in range(size):
            for x in range(size):
                dx = x - cx
                dy = y - cy
                dist = math.hypot(dx, dy)
                ring_cov = max(0.0, min(1.0, 0.5 - (abs(dist - ring_r) - half_w)))
                if ring_cov <= 0.0:
                    continue
                # Subtle dark slate track
                _blend_px(buf, size, size, x, y, 51, 65, 85, ring_cov * 0.35)

                ang = math.atan2(dy, dx)
                delta = (head_ang - ang) % (2.0 * math.pi)
                if delta <= arc_span:
                    t = 1.0 - (delta / arc_span)
                    # Smooth tapered intensity along the arc
                    glow = (t * t) * 0.96
                    r = int(round(13 + (52 - 13) * t))
                    g = int(round(148 + (211 - 148) * t))
                    b = int(round(136 + (153 - 136) * t))
                    _blend_px(buf, size, size, x, y, r, g, b, ring_cov * glow)

        # Rounded leading tip dot for polished look
        tip_x = cx + ring_r * math.cos(head_ang)
        tip_y = cy + ring_r * math.sin(head_ang)
        for y in range(max(0, int(tip_y - 4)), min(size, int(tip_y + 5))):
            for x in range(max(0, int(tip_x - 4)), min(size, int(tip_x + 5))):
                tc = max(0.0, min(1.0, 0.5 - (math.hypot(x - tip_x, y - tip_y) - half_w)))
                if tc > 0.0:
                    _blend_px(buf, size, size, x, y, 94, 234, 212, tc)

        p = out_dir / f"spinner-{idx + 1:02d}.png"
        write_rgba_png(p, size, size, buf)
        generated.append(p)
    return generated


def _cairo_rounded_rect(ctx, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2.0, h / 2.0)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    ctx.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3.0 * math.pi / 2.0)
    ctx.close_path()


def _cairo_draw_nido_emblem_mini(ctx, cx: float, cy: float, size: float) -> None:
    s = size / 256.0
    x0 = cx - size / 2.0
    y0 = cy - size / 2.0
    ctx.save()
    ctx.translate(x0, y0)
    ctx.scale(s, s)

    # Background rounded badge
    _cairo_rounded_rect(ctx, 12, 12, 232, 232, 54)
    import cairo

    bg_grad = cairo.LinearGradient(12, 12, 244, 244)
    bg_grad.add_color_stop_rgb(0.0, 30 / 255, 41 / 255, 59 / 255)
    bg_grad.add_color_stop_rgb(1.0, 11 / 255, 17 / 255, 32 / 255)
    ctx.set_source(bg_grad)
    ctx.fill_preserve()
    ctx.set_source_rgba(71 / 255, 85 / 255, 105 / 255, 0.85)
    ctx.set_line_width(5.0)
    ctx.stroke()

    # Left emerald bar
    _cairo_rounded_rect(ctx, 64, 64, 28, 128, 14)
    em_grad = cairo.LinearGradient(64, 192, 92, 64)
    em_grad.add_color_stop_rgb(0.0, 5 / 255, 150 / 255, 105 / 255)
    em_grad.add_color_stop_rgb(1.0, 52 / 255, 211 / 255, 153 / 255)
    ctx.set_source(em_grad)
    ctx.fill()

    # Right silver bar
    _cairo_rounded_rect(ctx, 164, 64, 28, 128, 14)
    ctx.set_source_rgb(226 / 255, 232 / 255, 240 / 255)
    ctx.fill()

    # Amber diagonal bar
    am_grad = cairo.LinearGradient(78, 78, 178, 178)
    am_grad.add_color_stop_rgb(0.0, 251 / 255, 191 / 255, 36 / 255)
    am_grad.add_color_stop_rgb(1.0, 234 / 255, 88 / 255, 12 / 255)
    ctx.set_source(am_grad)
    ctx.set_line_width(30.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(78, 78)
    ctx.line_to(178, 178)
    ctx.stroke()

    # Top-right amber dot
    ctx.arc(178, 78, 11.5, 0, 2.0 * math.pi)
    ctx.set_source_rgb(251 / 255, 191 / 255, 36 / 255)
    ctx.fill()
    ctx.restore()


def _cairo_draw_usb_eject_icon(ctx, cx: float, cy: float) -> None:
    """Draw a minimalist circular Teal halo + crisp USB-unplug / eject glyph."""
    import cairo

    # Soft radial ambient glow behind icon
    glow = cairo.RadialGradient(cx, cy, 8, cx, cy, 56)
    glow.add_color_stop_rgba(0.0, 20 / 255, 184 / 255, 166 / 255, 0.22)
    glow.add_color_stop_rgba(1.0, 20 / 255, 184 / 255, 166 / 255, 0.0)
    ctx.set_source(glow)
    ctx.arc(cx, cy, 56, 0, 2.0 * math.pi)
    ctx.fill()

    # Crisp glass circle badge
    ctx.arc(cx, cy, 38, 0, 2.0 * math.pi)
    ctx.set_source_rgba(13 / 255, 148 / 255, 136 / 255, 0.14)
    ctx.fill_preserve()
    ctx.set_source_rgba(45 / 255, 212 / 255, 191 / 255, 0.42)
    ctx.set_line_width(1.6)
    ctx.stroke()

    # Eject triangle pointing up (centered slightly above middle)
    ctx.save()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    # Top chevron/eject triangle filled in bright teal-emerald
    tri_grad = cairo.LinearGradient(cx, cy - 20, cx, cy + 4)
    tri_grad.add_color_stop_rgb(0.0, 94 / 255, 234 / 255, 212 / 255)
    tri_grad.add_color_stop_rgb(1.0, 16 / 255, 185 / 255, 129 / 255)
    ctx.set_source(tri_grad)
    ctx.move_to(cx, cy - 17.5)
    ctx.line_to(cx + 15.5, cy + 1.5)
    ctx.line_to(cx - 15.5, cy + 1.5)
    ctx.close_path()
    ctx.fill()

    # Sleek rounded eject bar beneath triangle (representing removable media slot)
    _cairo_rounded_rect(ctx, cx - 15.5, cy + 8.0, 31.0, 6.2, 3.1)
    ctx.set_source_rgb(226 / 255, 232 / 255, 240 / 255)
    ctx.fill()
    ctx.restore()


def _render_cards_pangocairo(out_dir: Path) -> tuple[Path, Path]:
    import cairo
    import gi

    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    def _draw_centered_text(
        ctx,
        text: str,
        font_desc_str: str,
        cx: float,
        y: float,
        rgba: tuple[float, float, float, float],
        max_width: int = 660,
    ) -> tuple[float, float]:
        layout = PangoCairo.create_layout(ctx)
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_width(max_width * Pango.SCALE)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        desc = Pango.FontDescription.from_string(font_desc_str)
        layout.set_font_description(desc)
        layout.set_text(text, -1)
        ink, logical = layout.get_pixel_extents()
        ctx.save()
        ctx.set_source_rgba(*rgba)
        ctx.move_to(cx - max_width / 2.0, y)
        PangoCairo.show_layout(ctx, layout)
        ctx.restore()
        return float(logical.width), float(logical.height)

    def _measure_text(ctx, text: str, font_desc_str: str) -> tuple[float, float]:
        layout = PangoCairo.create_layout(ctx)
        layout.set_font_description(Pango.FontDescription.from_string(font_desc_str))
        layout.set_text(text, -1)
        _, logical = layout.get_pixel_extents()
        return float(logical.width), float(logical.height)

    def _draw_left_text(
        ctx,
        text: str,
        font_desc_str: str,
        x: float,
        y: float,
        rgba: tuple[float, float, float, float],
    ) -> None:
        layout = PangoCairo.create_layout(ctx)
        layout.set_font_description(Pango.FontDescription.from_string(font_desc_str))
        layout.set_text(text, -1)
        ctx.save()
        ctx.set_source_rgba(*rgba)
        ctx.move_to(x, y)
        PangoCairo.show_layout(ctx, layout)
        ctx.restore()

    def _configure_crisp_text(ctx) -> None:
        fo = cairo.FontOptions()
        fo.set_antialias(cairo.ANTIALIAS_GRAY)
        fo.set_hint_style(cairo.HINT_STYLE_SLIGHT)
        ctx.set_font_options(fo)

    def _draw_return_arrow(ctx, x: float, cy: float) -> None:
        """Draw a crisp vector return-key glyph (↵) matched to Enter label weight."""
        ctx.save()
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.96)
        ctx.set_line_width(1.75)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        # Hook: vertical stem down from top-right, then left to arrow tip
        ctx.move_to(x + 9.0, cy - 3.6)
        ctx.line_to(x + 9.0, cy + 1.8)
        ctx.line_to(x + 0.8, cy + 1.8)
        ctx.stroke()
        # Arrowhead pointing left
        ctx.move_to(x + 3.8, cy - 1.2)
        ctx.line_to(x + 0.5, cy + 1.8)
        ctx.line_to(x + 3.8, cy + 4.8)
        ctx.stroke()
        ctx.restore()

    # 1. Remove installation medium GUI card (760x390 RGBA)
    cw, ch = 760, 390
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, cw, ch)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    _configure_crisp_text(ctx)

    # Outer soft shadow / obsidian glass card
    pad = 12
    card_x, card_y, card_w, card_h = pad, pad, cw - 2 * pad, ch - 2 * pad
    _cairo_rounded_rect(ctx, card_x, card_y, card_w, card_h, 24)
    card_bg = cairo.LinearGradient(card_x, card_y, card_x, card_y + card_h)
    card_bg.add_color_stop_rgba(0.0, 15 / 255, 23 / 255, 36 / 255, 0.96)
    card_bg.add_color_stop_rgba(1.0, 9 / 255, 14 / 255, 22 / 255, 0.98)
    ctx.set_source(card_bg)
    ctx.fill_preserve()

    # Subtle 1.2px slate border
    ctx.set_source_rgba(148 / 255, 163 / 255, 184 / 255, 0.18)
    ctx.set_line_width(1.25)
    ctx.stroke()

    # Delicate luminous top teal->emerald hairline accent
    ctx.save()
    _cairo_rounded_rect(ctx, card_x + 1, card_y + 1, card_w - 2, card_h - 2, 23)
    ctx.clip()
    bar_grad = cairo.LinearGradient(card_x + 90, card_y, card_x + card_w - 90, card_y)
    bar_grad.add_color_stop_rgba(0.0, 20 / 255, 184 / 255, 166 / 255, 0.0)
    bar_grad.add_color_stop_rgba(0.30, 20 / 255, 184 / 255, 166 / 255, 0.85)
    bar_grad.add_color_stop_rgba(0.70, 52 / 255, 211 / 255, 153 / 255, 0.85)
    bar_grad.add_color_stop_rgba(1.0, 52 / 255, 211 / 255, 153 / 255, 0.0)
    ctx.set_source(bar_grad)
    ctx.rectangle(card_x, card_y, card_w, 3.0)
    ctx.fill()
    ctx.restore()

    mid_x = cw / 2.0

    # Top brand header row: mini NidoOS crest + "NidoOS" wordmark
    brand_font = "Be Vietnam Pro, Noto Sans, Sans Bold 11.5"
    bw, bh = _measure_text(ctx, "NidoOS", brand_font)
    badge_sz = 22.0
    gap = 8.0
    brand_total = badge_sz + gap + bw
    bx0 = mid_x - brand_total / 2.0
    brand_cy = card_y + 34.0
    _cairo_draw_nido_emblem_mini(ctx, bx0 + badge_sz / 2.0, brand_cy, badge_sz)
    _draw_left_text(
        ctx,
        "NidoOS",
        brand_font,
        bx0 + badge_sz + gap,
        brand_cy - bh / 2.0 - 0.5,
        (203 / 255, 213 / 255, 225 / 255, 0.90),
    )

    # Centerpiece USB-eject icon
    _cairo_draw_usb_eject_icon(ctx, mid_x, card_y + 108.0)

    # Main headline (EN universal)
    _draw_centered_text(
        ctx,
        "Remove Installation Medium",
        "Be Vietnam Pro, Noto Sans, Sans Bold 20",
        mid_x,
        card_y + 168.0,
        (248 / 255, 250 / 255, 252 / 255, 0.98),
        max_width=640,
    )

    # Concise bilingual instructions (EN + VI)
    _draw_centered_text(
        ctx,
        "Unplug your USB drive or remove the disc, then press Enter to restart.",
        "Be Vietnam Pro, Noto Sans, Sans 11.5",
        mid_x,
        card_y + 212.0,
        (203 / 255, 213 / 255, 225 / 255, 0.90),
        max_width=640,
    )
    _draw_centered_text(
        ctx,
        "Rút USB cài đặt khỏi máy, sau đó nhấn Enter để khởi động lại.",
        "Be Vietnam Pro, Noto Sans, Sans 11",
        mid_x,
        card_y + 239.0,
        (148 / 255, 163 / 255, 184 / 255, 0.92),
        max_width=640,
    )

    # Bottom interactive-style action pill:  Press  [ Enter ↵ ]  to restart
    pill_font = "Be Vietnam Pro, Noto Sans, Sans Medium 11.5"
    key_font = "Be Vietnam Pro, Noto Sans, Sans Bold 11.5"
    t1 = "Press"
    tk = "Enter"
    t2 = "to restart"
    w1, h1 = _measure_text(ctx, t1, pill_font)
    wk, hk = _measure_text(ctx, tk, key_font)
    w2, h2 = _measure_text(ctx, t2, pill_font)

    arrow_gap = 7.0
    arrow_w = 10.0
    key_pad_x = 14.0
    key_w = wk + arrow_gap + arrow_w + 2.0 * key_pad_x
    key_h = 30.0
    inner_gap = 12.0
    pill_pad_x = 22.0
    pill_w = pill_pad_x * 2 + w1 + inner_gap + key_w + inner_gap + w2
    pill_h = 46.0
    pill_x = mid_x - pill_w / 2.0
    pill_y = card_y + 292.0

    _cairo_rounded_rect(ctx, pill_x, pill_y, pill_w, pill_h, 14)
    ctx.set_source_rgba(20 / 255, 184 / 255, 166 / 255, 0.11)
    ctx.fill_preserve()
    ctx.set_source_rgba(45 / 255, 212 / 255, 191 / 255, 0.36)
    ctx.set_line_width(1.3)
    ctx.stroke()

    pill_cy = pill_y + pill_h / 2.0
    cur_x = pill_x + pill_pad_x
    _draw_left_text(ctx, t1, pill_font, cur_x, pill_cy - h1 / 2.0 - 0.5, (203 / 255, 213 / 255, 225 / 255, 0.92))
    cur_x += w1 + inner_gap

    # Keycap button [ Enter ↵ ]
    key_y = pill_cy - key_h / 2.0
    _cairo_rounded_rect(ctx, cur_x, key_y, key_w, key_h, 8)
    kgrad = cairo.LinearGradient(cur_x, key_y, cur_x, key_y + key_h)
    kgrad.add_color_stop_rgb(0.0, 20 / 255, 184 / 255, 166 / 255)
    kgrad.add_color_stop_rgb(1.0, 13 / 255, 148 / 255, 136 / 255)
    ctx.set_source(kgrad)
    ctx.fill_preserve()
    ctx.set_source_rgba(94 / 255, 234 / 255, 212 / 255, 0.45)
    ctx.set_line_width(1.0)
    ctx.stroke()
    _draw_left_text(
        ctx,
        tk,
        key_font,
        cur_x + key_pad_x,
        pill_cy - hk / 2.0 - 0.5,
        (1.0, 1.0, 1.0, 0.99),
    )
    _draw_return_arrow(ctx, cur_x + key_pad_x + wk + arrow_gap, pill_cy)
    cur_x += key_w + inner_gap

    _draw_left_text(ctx, t2, pill_font, cur_x, pill_cy - h2 / 2.0 - 0.5, (203 / 255, 213 / 255, 225 / 255, 0.92))

    remove_path = out_dir / "remove-medium-card.png"
    surf.write_to_png(str(remove_path))

    # 2. Restarting caption card (480x104 RGBA)
    rw, rh = 480, 104
    rsurf = cairo.ImageSurface(cairo.FORMAT_ARGB32, rw, rh)
    rctx = cairo.Context(rsurf)
    rctx.set_antialias(cairo.ANTIALIAS_BEST)
    _configure_crisp_text(rctx)
    _draw_centered_text(
        rctx,
        "Restarting NidoOS...",
        "Be Vietnam Pro, Noto Sans, Sans Bold 16",
        rw / 2.0,
        18.0,
        (248 / 255, 250 / 255, 252 / 255, 0.96),
        max_width=440,
    )
    _draw_centered_text(
        rctx,
        "Đang khởi động lại hệ thống...",
        "Be Vietnam Pro, Noto Sans, Sans 11",
        rw / 2.0,
        56.0,
        (148 / 255, 163 / 255, 184 / 255, 0.90),
        max_width=440,
    )
    restart_path = out_dir / "restarting-card.png"
    rsurf.write_to_png(str(restart_path))
    return remove_path, restart_path


def _render_cards_fallback(out_dir: Path) -> tuple[Path, Path]:
    """Dependency-free fallback renderer for macOS / minimal CI containers."""
    # Draw crisp obsidian rounded card + teal eject icon (text rendered by Pillow if present)
    try:
        from PIL import Image, ImageDraw, ImageFont

        has_pil = True
    except Exception:
        has_pil = False

    cw, ch = 760, 390
    if has_pil:
        img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([12, 12, cw - 12, ch - 12], radius=24, fill=(13, 20, 32, 248), outline=(148, 163, 184, 48), width=2)
        draw.line([(120, 14), (cw - 120, 14)], fill=(20, 184, 166, 220), width=3)
        cx, cy = cw // 2, 120
        draw.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=(13, 148, 136, 40), outline=(45, 212, 191, 120), width=2)
        draw.polygon([(cx, cy - 17), (cx + 15, cy + 2), (cx - 15, cy + 2)], fill=(52, 211, 153, 255))
        draw.rounded_rectangle([cx - 15, cy + 8, cx + 15, cy + 14], radius=3, fill=(226, 232, 240, 255))
        font_lg = font_sm = ImageFont.load_default()
        for cand in (
            "/usr/share/fonts/truetype/be-vietnam-pro/BeVietnamPro-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ):
            if Path(cand).is_file():
                try:
                    font_lg = ImageFont.truetype(cand, 26)
                    font_sm = ImageFont.truetype(cand, 15)
                    break
                except Exception:
                    pass
        draw.text((cx, 196), "Remove Installation Medium", fill=(248, 250, 252, 255), font=font_lg, anchor="mm")
        draw.text((cx, 238), "Unplug your USB drive, then press Enter to restart.", fill=(203, 213, 225, 235), font=font_sm, anchor="mm")
        draw.text((cx, 266), "Rút USB cài đặt khỏi máy, sau đó nhấn Enter để khởi động lại.", fill=(148, 163, 184, 235), font=font_sm, anchor="mm")
        draw.rounded_rectangle([cx - 125, 302, cx + 125, 348], radius=14, fill=(20, 184, 166, 36), outline=(45, 212, 191, 110), width=2)
        draw.text((cx, 325), "Press  [ Enter ]  to restart", fill=(248, 250, 252, 255), font=font_sm, anchor="mm")
        remove_path = out_dir / "remove-medium-card.png"
        img.save(remove_path)

        rimg = Image.new("RGBA", (480, 104), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(rimg)
        rdraw.text((240, 38), "Restarting NidoOS...", fill=(248, 250, 252, 250), font=font_lg, anchor="mm")
        rdraw.text((240, 72), "Đang khởi động lại hệ thống...", fill=(148, 163, 184, 230), font=font_sm, anchor="mm")
        restart_path = out_dir / "restarting-card.png"
        rimg.save(restart_path)
        return remove_path, restart_path

    # Pure-stdlib minimal valid fallback (guarantees non-empty RGBA PNGs even without Cairo/PIL)
    buf = bytearray(cw * ch * 4)
    for y in range(12, ch - 12):
        for x in range(12, cw - 12):
            off = (y * cw + x) * 4
            buf[off : off + 4] = bytes((13, 20, 32, 245))
    remove_path = out_dir / "remove-medium-card.png"
    write_rgba_png(remove_path, cw, ch, buf)

    rbuf = bytearray(480 * 104 * 4)
    restart_path = out_dir / "restarting-card.png"
    write_rgba_png(restart_path, 480, 104, rbuf)
    return remove_path, restart_path


def render_all(out_dir: Path, preview_canvas: Path | None = None) -> tuple[str, list[Path]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    logo_path = out_dir / "nidoos-logo.png"
    write_rgba_png(logo_path, 96, 96, render_nidoos_badge_rgba(96))
    generated.append(logo_path)

    generated.extend(render_spinner_frames(out_dir, count=24, size=44))

    backend = "pangocairo"
    try:
        remove_path, restart_path = _render_cards_pangocairo(out_dir)
    except Exception:
        backend = "fallback"
        remove_path, restart_path = _render_cards_fallback(out_dir)
    generated.extend([remove_path, restart_path])

    if preview_canvas is not None:
        _compose_preview(remove_path, preview_canvas)

    return backend, generated


def _compose_preview(card_png: Path, out_path: Path) -> None:
    """Compose a 1280x800 simulated framebuffer screenshot of the eject screen."""
    try:
        import cairo

        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 800)
        ctx = cairo.Context(surf)
        ctx.set_source_rgb(*(c / 255.0 for c in BG_OBSIDIAN_RGB))
        ctx.paint()
        card = cairo.ImageSurface.create_from_png(str(card_png))
        x = (1280 - card.get_width()) / 2.0
        y = (800 - card.get_height()) / 2.0
        ctx.set_source_surface(card, x, y)
        ctx.paint()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        surf.write_to_png(str(out_path))
        return
    except Exception:
        pass
    try:
        from PIL import Image

        bg = Image.new("RGB", (1280, 800), BG_OBSIDIAN_RGB)
        card = Image.open(card_png).convert("RGBA")
        bg.paste(card, ((1280 - card.width) // 2, (800 - card.height) // 2), card)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bg.save(out_path)
    except Exception:
        pass


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="nidoos-plymouth-live-") as td:
        out = Path(td)
        backend, files = render_all(out)
        assert len(files) == 27, f"Expected 27 assets (1 logo + 24 spinner + 2 cards), got {len(files)}"
        for name in ("nidoos-logo.png", "spinner-01.png", "spinner-24.png", "remove-medium-card.png", "restarting-card.png"):
            p = out / name
            assert p.is_file(), f"Missing generated asset: {name}"
            raw = p.read_bytes()
            assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG signature in {name}"
            assert len(raw) > 200, f"Unexpectedly tiny PNG {name}: {len(raw)} bytes"
    print(f"render_plymouth_live_assets.py self-test passed (27 assets, backend={backend}).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Render NidoOS Live Plymouth GUI splash assets.")
    parser.add_argument("--out-dir", type=Path, help="Output directory for Plymouth Live PNG assets")
    parser.add_argument("--preview-canvas", type=Path, default=None, help="Optional 1280x800 preview PNG path")
    parser.add_argument("--self-test", action="store_true", help="Run headless unit tests")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if not args.out_dir:
        parser.error("Provide --out-dir or --self-test")

    backend, files = render_all(args.out_dir, preview_canvas=args.preview_canvas)
    print(f"Rendered {len(files)} NidoOS Live Plymouth asset(s) into {args.out_dir} (backend={backend}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
