# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
pdf_export.py — ReportLab-based Study Plan PDF renderer.

Generates a multi-page A4 PDF:
  Page 1   : Dark branded cover page
  Page 2   : Student summary (score donut, weakness chips, program stats)
  Pages 3–9: One day per page (resources, goal box, page footer)
  Last page: Closing / motivational page
"""

from __future__ import annotations

import io
import math
import os
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

# ── Constants ─────────────────────────────────────────────────────────────────
PAGE_W, PAGE_H = A4          # 595.28 pt × 841.89 pt
MARGIN = 20 * mm             # 56.69 pt

# Content area limits
CONTENT_LEFT  = MARGIN
CONTENT_RIGHT = PAGE_W - MARGIN
CONTENT_W     = CONTENT_RIGHT - CONTENT_LEFT

# ── Color palette ─────────────────────────────────────────────────────────────
C_BG_VOID      = HexColor("#060912")
C_BG_DARK2     = HexColor("#0D1120")
C_ACCENT_CORE  = HexColor("#4F8EF7")
C_ACCENT_VIOLET= HexColor("#7C5CBF")
C_TEXT_PRIMARY = HexColor("#E8EAF0")
C_TEXT_MUTED   = HexColor("#6B7494")
C_BORDER_DARK  = HexColor("#3A4060")
C_WHITE        = HexColor("#FFFFFF")
C_RULE         = HexColor("#F0F0F0")
C_ROW_ALT      = HexColor("#FAFAFA")
C_SCORE_GREEN  = HexColor("#2DD4A4")
C_SCORE_ORANGE = HexColor("#F5A623")
C_SCORE_RED    = HexColor("#F7556B")
C_PAGE_FOOTER  = HexColor("#C0C4D0")

# ── Font registration (runs once at module import) ────────────────────────────
_FONTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts"
)

_FONT_MAP = {
    "Outfit-Light":    "Outfit-Light.ttf",
    "Outfit-SemiBold": "Outfit-SemiBold.ttf",
    "Outfit-Bold":     "Outfit-Bold.ttf",
    "Inter":           "Inter-Regular.ttf",
    "Inter-Medium":    "Inter-Medium.ttf",
    "JetBrainsMono":   "JetBrainsMono-Regular.ttf",
}

_fonts_registered = False


def _ensure_fonts() -> None:
    """Register custom TTF fonts. Falls back to Helvetica if files are missing."""
    global _fonts_registered
    if _fonts_registered:
        return
    for name, filename in _FONT_MAP.items():
        path = os.path.join(_FONTS_DIR, filename)
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont(name, path))
        else:
            # Graceful fallback — PDF will use Helvetica but won't crash
            pass
    _fonts_registered = True


def _font(name: str) -> str:
    """Return font name if registered, else Helvetica fallback."""
    registered = [f.fontName for f in pdfmetrics.getRegisteredFontNames()
                  if hasattr(f, "fontName")] if False else []
    try:
        pdfmetrics.getFont(name)
        return name
    except Exception:
        return "Helvetica"


# ── Color helpers ─────────────────────────────────────────────────────────────

def score_color(pct: int) -> HexColor:
    if pct >= 80:
        return C_SCORE_GREEN
    if pct >= 60:
        return C_SCORE_ORANGE
    return C_SCORE_RED


def priority_colors(priority: str) -> tuple[str, str, str]:
    """Returns (fill_hex, stroke_hex, text_hex)."""
    return {
        "high":   ("#FFF0F2", "#F7556B", "#F7556B"),
        "medium": ("#FFF8EC", "#F5A623", "#F5A623"),
        "low":    ("#EFF5FF", "#4F8EF7", "#4F8EF7"),
    }.get(priority, ("#EFF5FF", "#4F8EF7", "#4F8EF7"))


def _alpha_color(hex_color: HexColor, alpha: float) -> Color:
    """Return a Color with the given alpha applied to a HexColor."""
    r, g, b = hex_color.red, hex_color.green, hex_color.blue
    return Color(r, g, b, alpha)


# ── Canvas helper utilities ───────────────────────────────────────────────────

def _set_fill(c: canvas.Canvas, color: HexColor | Color) -> None:
    c.setFillColor(color)


def _set_stroke(c: canvas.Canvas, color: HexColor | Color) -> None:
    c.setStrokeColor(color)


def _rounded_rect(
    c: canvas.Canvas,
    x: float, y: float, w: float, h: float,
    radius: float,
    fill: bool = True, stroke: bool = True,
) -> None:
    """Draw a rounded rectangle."""
    c.roundRect(x, y, w, h, radius, fill=int(fill), stroke=int(stroke))


def _text_width(c: canvas.Canvas, text: str, font: str, size: float) -> float:
    """Measure string width in points."""
    c.setFont(font, size)
    return c.stringWidth(text, font, size)


def _truncate_to_width(
    c: canvas.Canvas, text: str, font: str, size: float, max_w: float
) -> str:
    """Truncate text with ellipsis to fit max_w."""
    if _text_width(c, text, font, size) <= max_w:
        return text
    while text and _text_width(c, text + "…", font, size) > max_w:
        text = text[:-1]
    return text + "…"


def _draw_text(
    c: canvas.Canvas,
    text: str, x: float, y: float,
    font: str, size: float,
    color: HexColor | Color,
    align: str = "left",
) -> None:
    """Draw a single line of text at (x, y) with given alignment."""
    c.setFont(font, size)
    c.setFillColor(color)
    if align == "right":
        c.drawRightString(x, y, text)
    elif align == "center":
        c.drawCentredString(x, y, text)
    else:
        c.drawString(x, y, text)


def _draw_top_strip(c: canvas.Canvas, right_label: str) -> float:
    """Draw the dark top strip common to all light pages. Returns bottom y of strip."""
    strip_h = 8 * mm
    strip_y = PAGE_H - strip_h
    c.setFillColor(C_BG_VOID)
    c.rect(0, strip_y, PAGE_W, strip_h, fill=1, stroke=0)
    # Left: "StudyCoach"
    text_y = strip_y + (strip_h - 9) / 2  # vertically center 9pt font
    _draw_text(c, "StudyCoach", CONTENT_LEFT, text_y,
               _font("Outfit-Light"), 9, C_TEXT_MUTED)
    # Right label
    _draw_text(c, right_label, CONTENT_RIGHT, text_y,
               _font("Inter"), 8, C_BORDER_DARK, align="right")
    return strip_y  # = top of content area below strip


def _draw_page_footer(c: canvas.Canvas, current: int, total: int) -> None:
    """Draw footer at 10mm from bottom."""
    y = 10 * mm
    _draw_text(c, "StudyCoach · Personalized Plan", CONTENT_LEFT, y,
               _font("Inter"), 8, C_PAGE_FOOTER)
    _draw_text(c, f"{current} / {total}", CONTENT_RIGHT, y,
               _font("JetBrainsMono"), 8, C_PAGE_FOOTER, align="right")


def _section_label(c: canvas.Canvas, text: str, x: float, y: float) -> None:
    """Draw an uppercase section label (8pt Inter-Medium, muted)."""
    _draw_text(c, text, x, y, _font("Inter-Medium"), 8, C_TEXT_MUTED)


# ── Page 1: COVER PAGE ────────────────────────────────────────────────────────

def _draw_cover(c: canvas.Canvas, plan: dict) -> None:
    """Render the dark full-bleed cover page."""
    # Background
    c.setFillColor(C_BG_VOID)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    # ── Layer 1: Ambient glow blobs ──────────────────────────────────────────
    c.saveState()
    c.setFillColor(_alpha_color(C_ACCENT_CORE, 0.06))
    c.setStrokeColor(_alpha_color(C_ACCENT_CORE, 0.0))
    # Blob A: center (105mm, 200mm), 140mm × 100mm
    c.ellipse(
        105 * mm - 70 * mm, 200 * mm - 50 * mm,
        105 * mm + 70 * mm, 200 * mm + 50 * mm,
        fill=1, stroke=0,
    )
    c.setFillColor(_alpha_color(C_ACCENT_VIOLET, 0.05))
    # Blob B: center (160mm, 100mm), 90mm × 70mm
    c.ellipse(
        160 * mm - 45 * mm, 100 * mm - 35 * mm,
        160 * mm + 45 * mm, 100 * mm + 35 * mm,
        fill=1, stroke=0,
    )
    c.restoreState()

    # ── Layer 2: Sparse dot grid ─────────────────────────────────────────────
    c.saveState()
    c.setFillColor(_alpha_color(C_TEXT_PRIMARY, 0.03))
    step = 14 * mm
    x0, y0 = 7 * mm, 7 * mm
    x = x0
    while x <= PAGE_W:
        y = y0
        while y <= PAGE_H:
            c.circle(x, y, 1, fill=1, stroke=0)
            y += step
        x += step
    c.restoreState()

    # ── Layer 3: Wordmark top-left ───────────────────────────────────────────
    # 20mm from left, 20mm from top → y = PAGE_H - 20mm - font_size
    wordmark_y = PAGE_H - 20 * mm - 11
    _draw_text(c, "StudyCoach", 20 * mm, wordmark_y,
               _font("Outfit-Light"), 11, C_TEXT_MUTED)

    # ── Layer 4: Rotated vertical label (left edge) ──────────────────────────
    c.saveState()
    label_text = " ".join("PERSONALIZED STUDY PLAN")
    c.setFillColor(_alpha_color(C_ACCENT_CORE, 0.40))
    c.setFont(_font("JetBrainsMono"), 7)
    # Rotate 90° CCW — translate to starting position then rotate
    c.translate(8 * mm, 20 * mm)
    c.rotate(90)
    c.drawString(0, 0, label_text)
    c.restoreState()

    # ── Layer 5: Center hero text block ─────────────────────────────────────
    # Vertically center between y=100mm and y=160mm (from bottom)
    hero_mid = (100 * mm + 160 * mm) / 2   # 130 mm from bottom
    x_hero = 20 * mm

    # Line 2 (largest): "Study Plan" — 72pt Outfit-Bold
    line2_size = 72
    line2_y = hero_mid - line2_size / 2
    _draw_text(c, "Study Plan", x_hero, line2_y,
               _font("Outfit-Bold"), line2_size, C_TEXT_PRIMARY)

    # Line 1: "{name}'s" — 52pt Outfit-Light, 30% opacity, above line 2
    student_name = plan.get("student_name", "Your")
    first_name = student_name.split()[0] if student_name else "Your"
    line1_text = f"{first_name}'s"
    line1_size = 52
    line1_y = line2_y + line2_size + 6   # 6pt gap above line 2
    _draw_text(c, line1_text, x_hero, line1_y,
               _font("Outfit-Light"), line1_size,
               _alpha_color(C_TEXT_PRIMARY, 0.30))

    # Line 3: primary topic — 22pt Outfit-SemiBold, accent-core
    topic = plan.get("topic", "Your Subject")
    line3_size = 22
    line3_y = line2_y - 18 - line3_size   # 18pt gap below line 2
    _draw_text(c, topic, x_hero, line3_y,
               _font("Outfit-SemiBold"), line3_size, C_ACCENT_CORE)

    # Line 4: "7-Day Personalized Program" — 13pt Inter, muted
    line4_size = 13
    line4_y = line3_y - 10 - line4_size
    _draw_text(c, "7-Day Personalized Program", x_hero, line4_y,
               _font("Inter"), line4_size, C_TEXT_MUTED)

    # ── Layer 6: Score snapshot card (bottom-left) ───────────────────────────
    card_x = 20 * mm
    card_y = 22 * mm
    card_w = 75 * mm
    card_h = 28 * mm

    c.saveState()
    c.setFillColor(_alpha_color(C_BG_DARK2, 0.80))
    c.setStrokeColor(_alpha_color(C_TEXT_PRIMARY, 0.08))
    c.setLineWidth(1)
    _rounded_rect(c, card_x, card_y, card_w, card_h, radius=10)
    c.restoreState()

    score_pct = plan.get("quiz_score_pct", 0)
    weaknesses = plan.get("weaknesses", [])
    col_w = card_w / 2

    # Left col
    lbl_y = card_y + card_h - 14
    val_y = card_y + 8
    _draw_text(c, "Quiz Score", card_x + 8, lbl_y,
               _font("Inter"), 8, C_TEXT_MUTED)
    _draw_text(c, f"{score_pct}%", card_x + 8, val_y,
               _font("JetBrainsMono"), 22, score_color(score_pct))

    # Right col
    rx = card_x + col_w
    _draw_text(c, "Focus Areas", rx + 8, lbl_y,
               _font("Inter"), 8, C_TEXT_MUTED)
    _draw_text(c, f"{len(weaknesses)} topics", rx + 8, val_y,
               _font("JetBrainsMono"), 22, C_TEXT_PRIMARY)

    # ── Layer 7: Generation metadata (bottom-right) ──────────────────────────
    meta_x = PAGE_W - 20 * mm
    gen_date = plan.get("generated_at", datetime.now().isoformat())
    try:
        dt = datetime.fromisoformat(gen_date)
        date_str = dt.strftime("%d %b %Y")
    except Exception:
        date_str = datetime.now().strftime("%d %b %Y")

    session_id = plan.get("session_id", "")
    session_short = session_id[:8] if session_id else "--------"

    meta_line1_y = 22 * mm + 14
    meta_line2_y = 22 * mm
    _draw_text(c, f"Generated {date_str}", meta_x, meta_line1_y,
               _font("Inter"), 9, C_TEXT_MUTED, align="right")
    _draw_text(c, f"Session #{session_short}", meta_x, meta_line2_y,
               _font("JetBrainsMono"), 8, C_BORDER_DARK, align="right")

    # ── Layer 8: Bottom accent line ──────────────────────────────────────────
    c.saveState()
    c.setStrokeColor(_alpha_color(C_ACCENT_CORE, 0.30))
    c.setLineWidth(1)
    c.line(0, 12 * mm, PAGE_W, 12 * mm)
    c.restoreState()


# ── Page 2: STUDENT SUMMARY ───────────────────────────────────────────────────

def _draw_summary(c: canvas.Canvas, plan: dict) -> None:
    """Render the light student summary page."""
    # Background
    c.setFillColor(C_WHITE)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    strip_y = _draw_top_strip(c, "Personalized Study Plan")

    # ── Page heading ─────────────────────────────────────────────────────────
    heading_y = strip_y - 10 * mm - 22
    _draw_text(c, "Your Learning Profile", CONTENT_LEFT, heading_y,
               _font("Outfit-Bold"), 22, C_BG_VOID)

    rule_y = heading_y - 6
    c.setStrokeColor(C_RULE)
    c.setLineWidth(1)
    c.line(CONTENT_LEFT, rule_y, CONTENT_RIGHT, rule_y)

    # ── Two-column layout ────────────────────────────────────────────────────
    col_gap = 10 * mm
    left_w  = 85 * mm
    right_x = CONTENT_LEFT + left_w + col_gap
    right_w = CONTENT_RIGHT - right_x

    content_top = rule_y - 12

    # ════════ LEFT COLUMN — Quiz performance ════════════════════════════════
    lx = CONTENT_LEFT
    ly = content_top

    _section_label(c, "QUIZ PERFORMANCE", lx, ly)
    ly -= 16

    score_pct  = plan.get("quiz_score_pct", 0)
    correct    = plan.get("correct_count", 0)
    total_q    = plan.get("total_questions", 0)

    # Score donut arc
    circle_diam = 40 * mm
    circle_r    = circle_diam / 2
    cx = lx + left_w / 2
    cy = ly - circle_r - 4

    # Background arc (full circle)
    c.saveState()
    c.setStrokeColor(HexColor("#F0F0F0"))
    c.setLineWidth(6)
    c.circle(cx, cy, circle_r, fill=0, stroke=1)

    # Score arc — drawn as a series of small lines (arc approximation)
    c.setStrokeColor(score_color(score_pct))
    c.setLineCap(1)  # round
    end_angle  = 90 - score_pct * 3.6   # clockwise from 90°
    arc_x1 = cx - circle_r
    arc_y1 = cy - circle_r
    arc_x2 = cx + circle_r
    arc_y2 = cy + circle_r
    c.arc(arc_x1, arc_y1, arc_x2, arc_y2, startAng=end_angle, extent=score_pct * 3.6)
    c.restoreState()

    # Center text
    _draw_text(c, f"{score_pct}%", cx, cy - 10,
               _font("JetBrainsMono"), 20, C_BG_VOID, align="center")

    # Below circle
    below_y = cy - circle_r - 12
    _draw_text(c, f"{correct} of {total_q} questions correct",
               cx, below_y, _font("Inter"), 10, C_TEXT_MUTED, align="center")

    # Per-question breakdown table
    questions = plan.get("question_results", [])
    table_y = below_y - 16
    row_h = 14
    for i, result in enumerate(questions[:15]):   # cap at 15 rows
        row_bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
        c.setFillColor(row_bg)
        c.rect(lx, table_y - row_h, left_w, row_h, fill=1, stroke=0)
        _draw_text(c, f"Q{i+1}", lx + 4, table_y - row_h + 3,
                   _font("JetBrainsMono"), 9, C_TEXT_MUTED)
        if result.get("correct", False):
            marker_text = "✓ Correct"
            marker_color = C_SCORE_GREEN
        else:
            marker_text = "✗ Wrong"
            marker_color = C_SCORE_RED
        _draw_text(c, marker_text, lx + 28, table_y - row_h + 3,
                   _font("Inter"), 9, marker_color)
        table_y -= row_h

    # ════════ RIGHT COLUMN — Focus areas ═════════════════════════════════════
    rx = right_x
    ry = content_top

    _section_label(c, "FOCUS AREAS", rx, ry)
    ry -= 16

    weaknesses = plan.get("weaknesses", [])
    chip_h = 22
    chip_gap = 6

    for weakness in weaknesses:
        topic = weakness.get("topic", "")
        priority = weakness.get("priority", "low")
        fill_hex, stroke_hex, text_hex = priority_colors(priority)

        c.saveState()
        c.setFillColor(HexColor(fill_hex))
        c.setStrokeColor(HexColor(stroke_hex))
        c.setLineWidth(0.5)
        _rounded_rect(c, rx, ry - chip_h, right_w, chip_h, radius=6)
        c.restoreState()

        _draw_text(c, f"● {topic}", rx + 8, ry - chip_h + 6,
                   _font("Inter-Medium"), 10, HexColor(text_hex))
        ry -= chip_h + chip_gap

    # ── Program Overview ─────────────────────────────────────────────────────
    ry -= 20
    _section_label(c, "PROGRAM OVERVIEW", rx, ry)
    ry -= 10

    days = plan.get("days", [])
    durations = [
        d.get("duration_minutes") or d.get("estimated_duration_minutes") or 0
        for d in days
    ]
    avg_dur = int(sum(durations) / len(durations)) if durations else 0
    all_topics = list({
        d.get("topic") or d.get("focus_topic", "") for d in days
        if d.get("topic") or d.get("focus_topic")
    })

    stats = [
        ("Duration",     "7 Days"),
        ("Daily study",  f"{avg_dur} min/day"),
        ("Topics",       f"{len(all_topics)} subjects"),
    ]

    stat_row_h = 18
    for i, (label, value) in enumerate(stats):
        row_bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
        c.setFillColor(row_bg)
        c.rect(rx, ry - stat_row_h, right_w, stat_row_h, fill=1, stroke=0)
        _draw_text(c, label, rx + 4, ry - stat_row_h + 5,
                   _font("Inter"), 9, C_TEXT_MUTED)
        _draw_text(c, value, rx + right_w - 4, ry - stat_row_h + 5,
                   _font("JetBrainsMono"), 10, C_BG_VOID, align="right")
        ry -= stat_row_h


# ── Pages 3–9: DAY PAGES ─────────────────────────────────────────────────────

def _draw_day_page(
    c: canvas.Canvas,
    day: dict,
    day_num: int,
    total_days: int,
    current_page: int,
    total_pages: int,
) -> None:
    """Render a single day page."""
    c.setFillColor(C_WHITE)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    strip_y = _draw_top_strip(c, f"Day {day_num} of {total_days}")
    strip_bottom = strip_y  # y of strip bottom edge

    # ── Day badge (circle overlapping strip) ─────────────────────────────────
    badge_diam = 36
    badge_r = badge_diam / 2
    badge_cx = CONTENT_LEFT + badge_r
    badge_cy = strip_bottom - badge_r   # half overlaps strip

    c.setFillColor(C_ACCENT_CORE)
    c.circle(badge_cx, badge_cy, badge_r, fill=1, stroke=0)
    _draw_text(c, f"D{day_num}", badge_cx, badge_cy - 6,
               _font("JetBrainsMono"), 13, C_WHITE, align="center")

    # ── Topic heading ────────────────────────────────────────────────────────
    topic = day.get("topic") or day.get("focus_topic", f"Day {day_num}")
    objective = (
        day.get("objective")
        or day.get("learning_objective", "")
    )

    topic_x = CONTENT_LEFT + badge_diam + 10
    topic_y = strip_bottom - 8 - 26   # approx below strip + gap
    _draw_text(c, topic, topic_x, topic_y,
               _font("Outfit-Bold"), 26, C_BG_VOID)

    # Objective text (wrapped manually, max 3 lines)
    obj_y = topic_y - 16
    obj_w = CONTENT_RIGHT - topic_x
    obj_lines = _wrap_text(c, objective, _font("Inter"), 12, obj_w, max_lines=3)
    for line in obj_lines:
        _draw_text(c, line, topic_x, obj_y, _font("Inter"), 12, C_TEXT_MUTED)
        obj_y -= 12 * 1.5

    # ── Divider ──────────────────────────────────────────────────────────────
    div_y = obj_y - 12
    c.setStrokeColor(C_RULE)
    c.setLineWidth(1)
    c.line(CONTENT_LEFT, div_y, CONTENT_RIGHT, div_y)

    # ── Info chips ───────────────────────────────────────────────────────────
    chip_y_top = div_y - 12
    chip_h = 20
    chip_gap = 8
    chip_x = CONTENT_LEFT
    chip_radius = 5

    duration = day.get("duration_minutes") or day.get("estimated_duration_minutes", 45)
    difficulty = day.get("difficulty", "medium").lower()
    resources = day.get("resources") or day.get("suggested_resources") or []

    chips = [
        (f"  {duration} min  ", "#EFF5FF", "#4F8EF7", "#4F8EF7"),
        (_difficulty_label(difficulty), *_difficulty_chip_colors(difficulty)),
        (f"  {len(resources)} resources  ", "#F8F0FF", "#7C5CBF", "#7C5CBF"),
    ]

    for chip_text, fill_h, stroke_h, text_h in chips:
        chip_w = _text_width(c, chip_text, _font("Inter-Medium"), 10) + 16
        c.saveState()
        c.setFillColor(HexColor(fill_h))
        c.setStrokeColor(HexColor(stroke_h))
        c.setLineWidth(0.5)
        _rounded_rect(c, chip_x, chip_y_top - chip_h, chip_w, chip_h, chip_radius)
        c.restoreState()
        _draw_text(c, chip_text.strip(), chip_x + 8, chip_y_top - chip_h + 5,
                   _font("Inter-Medium"), 10, HexColor(text_h))
        chip_x += chip_w + chip_gap

    # ── "What you'll learn" section ──────────────────────────────────────────
    learn_y = chip_y_top - chip_h - 16
    _section_label(c, "LEARNING OBJECTIVE", CONTENT_LEFT, learn_y)
    learn_y -= 14
    obj_full_lines = _wrap_text(c, objective, _font("Outfit-SemiBold"), 13, CONTENT_W, max_lines=4)
    for line in obj_full_lines:
        _draw_text(c, line, CONTENT_LEFT, learn_y, _font("Outfit-SemiBold"), 13, C_BG_VOID)
        learn_y -= 13 * 1.6

    # ── Resources section ────────────────────────────────────────────────────
    res_y = learn_y - 20
    _section_label(c, "STUDY RESOURCES", CONTENT_LEFT, res_y)
    res_y -= 10

    row_h = 28
    for i, resource in enumerate(resources[:8]):   # max 8 rows to avoid overflow
        if isinstance(resource, dict):
            title = resource.get("title", "Resource")
            url = resource.get("url") or ""
        else:
            title = str(resource)
            url = title if title.startswith("http") else ""

        row_bg = C_WHITE if i % 2 == 0 else C_ROW_ALT
        c.setFillColor(row_bg)
        c.rect(CONTENT_LEFT, res_y - row_h, CONTENT_W, row_h, fill=1, stroke=0)

        # Dot
        c.setFillColor(C_ACCENT_CORE)
        c.circle(CONTENT_LEFT + 8, res_y - row_h / 2, 4, fill=1, stroke=0)

        # Title (truncated)
        title_x = CONTENT_LEFT + 20
        domain_w = 70 if url else 0
        title_max_w = CONTENT_W - 30 - domain_w
        trunc_title = _truncate_to_width(c, title, _font("Inter-Medium"), 11, title_max_w)
        _draw_text(c, trunc_title, title_x, res_y - row_h / 2 - 5,
                   _font("Inter-Medium"), 11, C_BG_VOID)

        # Domain
        if url:
            try:
                domain = urlparse(url).netloc or url[:30]
            except Exception:
                domain = ""
            if domain:
                _draw_text(c, domain, CONTENT_RIGHT - 4, res_y - row_h / 2 - 5,
                           _font("Inter"), 9, C_ACCENT_CORE, align="right")

        # Row separator
        c.setStrokeColor(C_RULE)
        c.setLineWidth(0.5)
        c.line(CONTENT_LEFT, res_y - row_h, CONTENT_RIGHT, res_y - row_h)

        res_y -= row_h

    # ── "Today's goal" box (anchored at y=40mm from bottom) ──────────────────
    goal_box_y = 40 * mm
    goal_box_h = 36
    goal = day.get("goal", objective[:80] if objective else "Complete today's study session.")

    c.saveState()
    c.setFillColor(HexColor("#F8FAFF"))
    c.setStrokeColor(_alpha_color(C_ACCENT_CORE, 0.20))
    c.setLineWidth(1)
    _rounded_rect(c, CONTENT_LEFT, goal_box_y, CONTENT_W, goal_box_h, radius=10)
    c.restoreState()

    _draw_text(c, "Today's goal", CONTENT_LEFT + 12, goal_box_y + goal_box_h - 14,
               _font("Inter-Medium"), 9, C_TEXT_MUTED)
    goal_lines = _wrap_text(c, goal, _font("Outfit-SemiBold"), 13,
                            CONTENT_W - 40, max_lines=2)
    goal_text_y = goal_box_y + 12
    for line in goal_lines:
        _draw_text(c, line, CONTENT_LEFT + 12, goal_text_y,
                   _font("Outfit-SemiBold"), 13, C_BG_VOID)
        goal_text_y += 15

    # Checkbox (top-right inside box)
    cb_size = 14
    cb_x = CONTENT_RIGHT - 12 - cb_size
    cb_y = goal_box_y + (goal_box_h - cb_size) / 2
    c.setStrokeColor(C_ACCENT_CORE)
    c.setLineWidth(1)
    c.setFillColor(C_WHITE)
    c.roundRect(cb_x, cb_y, cb_size, cb_size, 3, fill=1, stroke=1)

    # ── Page footer ──────────────────────────────────────────────────────────
    _draw_page_footer(c, current_page, total_pages)


# ── Last page: CLOSING PAGE ───────────────────────────────────────────────────

def _draw_closing(c: canvas.Canvas, current_page: int, total_pages: int) -> None:
    """Render the motivational closing page."""
    c.setFillColor(C_WHITE)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    _draw_top_strip(c, "Keep going.")

    # ── Center content ────────────────────────────────────────────────────────
    center_x = PAGE_W / 2
    center_y = PAGE_H / 2

    # Check-circle (filled blue circle + white checkmark lines)
    circle_r = 15  # pt
    c.setFillColor(C_ACCENT_CORE)
    c.circle(center_x, center_y + 60, circle_r, fill=1, stroke=0)
    # Checkmark lines (two segments)
    c.setStrokeColor(C_WHITE)
    c.setLineWidth(2)
    c.setLineCap(1)
    # Left leg of check
    c.line(center_x - 7, center_y + 60,
           center_x - 2, center_y + 54)
    # Right leg
    c.line(center_x - 2, center_y + 54,
           center_x + 8, center_y + 66)

    # "You have a plan."
    _draw_text(c, "You have a plan.", center_x, center_y + 22,
               _font("Outfit-Bold"), 32, C_BG_VOID, align="center")

    # Sub-text
    _draw_text(c, "Stick to it. Review it daily. Adjust as you grow.",
               center_x, center_y,
               _font("Inter"), 14, C_TEXT_MUTED, align="center")

    # ── Bottom strip ─────────────────────────────────────────────────────────
    strip_h = 10 * mm
    strip_y = 15 * mm
    c.setFillColor(C_BG_VOID)
    c.rect(0, strip_y, PAGE_W, strip_h, fill=1, stroke=0)
    _draw_text(c,
               "Generated by StudyCoach · AI-powered adaptive learning",
               center_x, strip_y + (strip_h - 8) / 2,
               _font("Inter"), 8, C_TEXT_MUTED, align="center")

    _draw_page_footer(c, current_page, total_pages)


# ── Text wrapping helper ──────────────────────────────────────────────────────

def _wrap_text(
    c: canvas.Canvas,
    text: str,
    font: str,
    size: float,
    max_w: float,
    max_lines: int = 99,
) -> list[str]:
    """Naively wrap text by words to fit max_w. Returns list of lines."""
    if not text:
        return []
    words = text.split()
    lines: list[str] = []
    current = ""
    c.setFont(font, size)
    for word in words:
        test = (current + " " + word).strip()
        if c.stringWidth(test, font, size) <= max_w:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) >= max_lines - 1:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and lines:
        # truncate last line with ellipsis
        last = lines[-1]
        while last and c.stringWidth(last + "… " + current, font, size) > max_w:
            last = last[:-1]
        lines[-1] = last + "…"
    return lines[:max_lines]


# ── Difficulty helpers ────────────────────────────────────────────────────────

def _difficulty_label(difficulty: str) -> str:
    return {
        "easy":   "  Easy  ",
        "medium": "  Medium  ",
        "hard":   "  Hard  ",
    }.get(difficulty, f"  {difficulty.title()}  ")


def _difficulty_chip_colors(difficulty: str) -> tuple[str, str, str]:
    return {
        "easy":   ("#F0FDF8", "#2DD4A4", "#2DD4A4"),
        "medium": ("#FFF8EC", "#F5A623", "#F5A623"),
        "hard":   ("#FFF0F2", "#F7556B", "#F7556B"),
    }.get(difficulty, ("#FFF8EC", "#F5A623", "#F5A623"))


# ── Main public function ──────────────────────────────────────────────────────

def generate_study_plan_pdf(plan_data: dict[str, Any]) -> bytes:
    """
    Generate a complete Study Plan PDF from plan_data dict.

    Args:
        plan_data: Structured dict with keys:
            student_name, topic, generated_at, quiz_score_pct,
            correct_count, total_questions, weaknesses, days, session_id

    Returns:
        Raw PDF bytes.
    """
    _ensure_fonts()

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Study Plan – {plan_data.get('student_name', 'Student')}")
    c.setAuthor("StudyCoach")
    c.setSubject(plan_data.get("topic", "Personalized Study Plan"))

    days = plan_data.get("days", [])
    total_pages = 2 + len(days) + 1  # cover + summary + days + closing

    # Page 1 — Cover
    _draw_cover(c, plan_data)
    c.showPage()

    # Page 2 — Student summary
    _draw_summary(c, plan_data)
    c.showPage()

    # Pages 3 to 3+N — Day pages
    for i, day in enumerate(days):
        day_num = day.get("day", i + 1)
        _draw_day_page(
            c, day, day_num,
            total_days=len(days),
            current_page=3 + i,
            total_pages=total_pages,
        )
        c.showPage()

    # Last page — Closing
    _draw_closing(c, total_pages, total_pages)
    c.showPage()

    c.save()
    buf.seek(0)
    return buf.read()
