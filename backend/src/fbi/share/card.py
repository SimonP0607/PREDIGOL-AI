"""The picture of a shared match (PM-14-09, OP-49; DM-12, the owner's yes of 24-dic-2026): what WhatsApp shows under a link of PrediGol.

1200 x 630, the size a link's picture is asked in. The two teams, the competition, the hour in Colombia or the final score, and nothing else: no
price, no pick, no forecast, and no picture of anybody - a team is the shield with its three letters that the page draws when a crest is missing
(``web/src/components/football/Logos.tsx`` and ``crestCode.ts``: the same letters and the same colour, a test), because this one is public.

Pure: a ``Card`` in, the bytes of a JPEG out. No database, no clock, no network. The letters are Archivo's (OFL 1.1, ``fonts/OFL.txt``), the ones of
the page's titles, in the two styles used here. Pillow only draws and writes: it never opens an image that comes from outside."""

from __future__ import annotations

import io
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Final

from PIL import Image, ImageDraw, ImageFont

from fbi.share import Card

SIZE: Final = (1200, 630)
HERE: Final = Path(__file__).resolve().parent
INK: Final = "#f2f7f4"
SOFT: Final = "#c5cec9"
GREEN: Final = "#3fe07f"
GOLD: Final = "#e2b354"
SIDES: Final = (256, 944)
"""Where the middle of each team is."""
SHIELD: Final = 168
NAME_WIDTH: Final = 404


@lru_cache(maxsize=64)
def _font(style: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(HERE / "fonts" / f"archivo-{style}.ttf"), size, layout_engine=ImageFont.Layout.BASIC)


def _fit(text: str, style: str, size: int, width: int, *, floor: int) -> tuple[str, ImageFont.FreeTypeFont]:
    """The text at the biggest size it fits in, down to ``floor``; past it, cut with an ellipsis."""
    while _font(style, size).getlength(text) > width and size > floor:
        size -= 2
    font = _font(style, size)
    if font.getlength(text) <= width:
        return text, font
    while text and font.getlength(text + "…") > width:
        text = text[:-1].rstrip()
    return text + "…", font


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """The words of a name in as few lines as they take."""
    lines: list[str] = []
    for word in text.split():
        if lines and font.getlength(f"{lines[-1]} {word}") <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


# ── a team without its crest, as the page draws it ─────────────────────────────────────────────────────────────────

_SKIP: Final = re.compile(r"^(fc|cf|sc|ac|cd|ud|club|de|the|y|and)$", re.IGNORECASE)


def code_of(name: str) -> str:
    """``crestCode``: one word gives its first three letters; several, the first of the first and the first two of the last."""
    words = [w for w in re.sub(r"[^\w\s]|_", " ", name).split() if not _SKIP.match(w)] or name.split()
    if not words:
        return "?"
    return (words[0][:3] if len(words) == 1 else words[0][:1] + words[-1][:2]).upper()


def hue_of(name: str) -> int:
    """``hue``: the colour drawn from a name, always the same for the same team."""
    units, h = name.encode("utf-16-le"), 0
    for i in range(0, len(units), 2):
        h = (h * 31 + int.from_bytes(units[i:i + 2], "little")) % 360
    return h


def colour_of(name: str, light: float = 0.4, chroma: float = 0.085) -> tuple[int, int, int]:
    """``oklch(0.4 0.085 hue)`` as sRGB."""
    angle = math.radians(hue_of(name))
    a, b = chroma * math.cos(angle), chroma * math.sin(angle)
    x, y, z = ((light + 0.3963377774 * a + 0.2158037573 * b) ** 3, (light - 0.1055613458 * a - 0.0638541728 * b) ** 3,
               (light - 0.0894841775 * a - 1.2914855480 * b) ** 3)
    linear = (4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z, -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z,
              -0.0041960863 * x - 0.7034186147 * y + 1.7076147010 * z)
    out = [round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)) for c in (min(1.0, max(0.0, v)) for v in linear)]
    return out[0], out[1], out[2]


@lru_cache(maxsize=1)
def _shield_masks() -> tuple[Image.Image, Image.Image]:
    """The outline of the shield, filled and as a line of 3 px: drawn four times bigger and brought down, for smooth edges."""
    s, k = SHIELD, 4
    whole = Image.new("L", (s * k, s * k), 0)
    pen = ImageDraw.Draw(whole)
    top, base = round(s * 0.29) * k, s * k // 2
    pen.rounded_rectangle((0, 0, s * k - 1, base), radius=top, fill=255, corners=(True, True, False, False))
    pen.pieslice((0, 0, s * k - 1, s * k - 1), 0, 180, fill=255)
    inner = Image.new("L", whole.size, 0)
    line = 3 * k
    inner.paste(whole.resize((s * k - 2 * line, s * k - 2 * line)), (line, line))
    edge = Image.composite(Image.new("L", whole.size, 0), whole, inner)
    small = (s, s)
    return whole.resize(small, Image.Resampling.LANCZOS), edge.resize(small, Image.Resampling.LANCZOS)


def _shield(name: str) -> Image.Image:
    mask, edge = _shield_masks()
    crest = Image.new("RGB", mask.size, colour_of(name))
    shine = Image.linear_gradient("L").resize((SHIELD, round(SHIELD * 0.55))).point(lambda v: round((255 - v) * 0.14))
    crest.paste("white", (0, 0), shine)
    crest.paste("white", (0, 0), edge.point(lambda v: round(v * 0.2)))
    text, font = _fit(code_of(name), "wide-800", 50, SHIELD - 34, floor=24)
    ImageDraw.Draw(crest).text((SHIELD / 2, SHIELD * 0.48), text, font=font, fill="white", anchor="mm")
    crest.putalpha(mask)
    return crest


# ── the pitch behind, the same for every match ─────────────────────────────────────────────────────────────────────

def _blend(low: tuple[int, int, int], high: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    r, g, b = (round(x + (y - x) * t) for x, y in zip(low, high, strict=True))
    return r, g, b


@lru_cache(maxsize=1)
def _pitch() -> Image.Image:
    w, h = SIZE
    column = Image.new("RGB", (1, h))
    top, middle, low = (18, 58, 39), (12, 27, 20), (8, 13, 12)
    for y in range(h):
        t = y / (h - 1)
        column.putpixel((0, y), _blend(top, middle, t / 0.6) if t < 0.6 else _blend(middle, low, (t - 0.6) / 0.4))
    base = column.resize(SIZE)
    glow = Image.radial_gradient("L").point(lambda v: max(0, 181 - v) * 255 // 181)  # 181 is what it has at the middle of a side: nothing left there
    base.paste((46, 125, 78), (60, -420), glow.resize((1080, 940), Image.Resampling.BICUBIC).point(lambda v: round(v * 0.5)))
    base.paste((190, 158, 66), (390, 96), glow.resize((420, 420), Image.Resampling.BICUBIC).point(lambda v: round(v * 0.36)))
    lines = Image.new("L", (w * 2, h * 2), 0)
    pen = ImageDraw.Draw(lines)
    pen.ellipse((2 * (600 - 176), 2 * (306 - 176), 2 * (600 + 176), 2 * (306 + 176)), outline=255, width=6)
    pen.line((1200, 0, 1200, 2 * 130), fill=255, width=6)
    pen.line((1200, 2 * 482, 1200, 2 * h), fill=255, width=6)
    base.paste((170, 240, 200), (0, 0), lines.resize(SIZE, Image.Resampling.LANCZOS).point(lambda v: round(v * 0.16)))
    mark = Image.open(HERE / "mark.png").convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
    base.paste(mark, (52, 40), mark)
    pen, brand = ImageDraw.Draw(base), _font("wide-800", 36)
    pen.text((130, 84), "Predi", font=brand, fill=INK, anchor="ls")
    pen.text((130 + brand.getlength("Predi"), 84), "Gol", font=brand, fill=GOLD, anchor="ls")
    pen.text((w - 56, 584), "predigolai.com", font=_font("text-600", 30), fill=GREEN, anchor="rs")
    return base


# ── the match ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _name(pen: ImageDraw.ImageDraw, x: int, name: str) -> None:
    """Two lines of 44 px when it fits; smaller, and up to three, when it is a long one."""
    for size, most in ((44, 2), (38, 2), (32, 3), (26, 3)):
        font = _font("wide-800", size)
        lines = wrap(name, font, NAME_WIDTH)
        if len(lines) <= most and all(font.getlength(line) <= NAME_WIDTH for line in lines):
            break
    lines = [*lines[:2], " ".join(lines[2:])] if len(lines) > 3 else lines
    for i, line in enumerate(lines):
        said, use = _fit(line, "wide-800", size, NAME_WIDTH, floor=22)
        pen.text((x, 424 + round(i * size * 1.12)), said, font=use, fill=INK, anchor="ms")


def draw(card: Card) -> bytes:
    """The picture as a JPEG: 6 ms and 85 KB, where a PNG of it takes 50 and 142."""
    image = _pitch().copy()
    pen = ImageDraw.Draw(image)
    said, font = _fit(card.competition, "text-600", 32, 700, floor=22)
    pen.text((SIZE[0] - 56, 84), said, font=font, fill=SOFT, anchor="rs")
    for x, name in zip(SIDES, (card.home, card.away), strict=True):
        crest = _shield(name)
        image.paste(crest, (x - SHIELD // 2, 190), crest)
        _name(pen, x, name)
    said, font = _fit(card.big, "wide-800", 96, 284, floor=48)
    pen.text((600, 300), said, font=font, fill=INK, anchor="mm")
    said, font = _fit(card.small, "text-600", 30, 292, floor=20)
    pen.text((600, 390), said, font=font, fill=SOFT, anchor="ms")
    said, font = _fit(card.foot, "text-600", 30, 780, floor=22)
    pen.text((56, 584), said, font=font, fill=SOFT, anchor="ls")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88, subsampling=0)
    return out.getvalue()


__all__ = ["SIZE", "code_of", "colour_of", "draw", "hue_of", "wrap"]
