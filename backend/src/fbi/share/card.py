"""The picture of a shared match (PM-14-09, OP-49; DM-12, the owner's yes of 24-dic-2026): what a chat shows under a link of PrediGol.

1200 x 630, the size a link's picture is asked in. The two teams, the competition, the hour in Colombia or the final score, and nothing else: no
price, no pick, no forecast, and no picture of anybody - a team is the shield with its three letters that the page draws when a crest is missing
(``web/src/components/football/Logos.tsx`` and ``crestCode.ts``: the same letters and the same colour, a test), because this one is public.

NO DRAWING LIBRARY. The usual one brings its readers of every image format, and a new hole of theirs every few months, to write ten words on a
background. The letters come already drawn, once, at a size bigger than the one they are used at (``letters/letters.npz``: Archivo, the page's
titles, in two styles, with each letter's place and the space between each two), and here they are put one after another, brought down to size and laid
on the picture. How that file is made: ``letters/README.md``. Archivo is under the OFL 1.1 (``letters/OFL.txt``).

Pure: a ``Card`` in, the bytes of a PNG out. No database, no clock, no network."""

from __future__ import annotations

import math
import re
import struct
import unicodedata
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

from fbi.share import Card

Pixels = NDArray[np.uint8]
Cover = NDArray[np.float32]
"""How much of each pixel something covers, from 0 to 1."""
Style = Literal["wide", "text"]
Colour = tuple[int, int, int]

WIDTH: Final = 1200
HEIGHT: Final = 630
LETTERS: Final = Path(__file__).resolve().parent / "letters" / "letters.npz"
INK: Final[Colour] = (242, 247, 244)
SOFT: Final[Colour] = (197, 206, 201)
GREEN: Final[Colour] = (63, 224, 127)
GOLD: Final[Colour] = (226, 179, 84)
WHITE: Final[Colour] = (255, 255, 255)
SIDES: Final = (240, 960)
"""Where the middle of each team is."""
MIDDLE: Final = (600, 306)
RING: Final = 175.0
SHIELD: Final = 168
SHIELD_TOP: Final = 190
NAME_WIDTH: Final = 364
"""A name stays out of the circle: at its height the ring is 140 pixels to each side of the middle."""
LINE_END: Final = 536
"""Where the line of halves ends: the day and the round are written under it."""


# ── the letters ────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Letter:
    drawing: Pixels
    left: int
    top: int
    """From the line the letters stand on: negative is above it."""
    advance: float


@dataclass(frozen=True, slots=True)
class Alphabet:
    size: int
    letters: dict[str, Letter]
    pairs: dict[tuple[str, str], float]


@lru_cache(maxsize=2)
def alphabet(style: Style) -> Alphabet:
    with np.load(LETTERS, allow_pickle=False) as file:
        pixels, index, pairs, size = (file[f"{style}_{part}"] for part in ("pixels", "index", "pairs", "size"))
    letters = {chr(code): Letter(pixels[at:at + w * h].reshape(h, w), left, top, advance / 64) for code, at, w, h, left, top, advance in index.tolist()}
    return Alphabet(int(size), letters, {(chr(a), chr(b)): k / 64 for a, b, k in pairs.tolist()})


def known(text: str, style: Style) -> str:
    """The text with the letters there are: one that is missing goes without its accent, or goes."""
    letters = alphabet(style).letters
    return "".join(c if c in letters else base for c in " ".join(text.split()) if c in letters or (base := unicodedata.normalize("NFKD", c)[:1]) in letters)


def steps(text: str, style: Style) -> list[float]:
    """Where each letter starts, and where the last one ends, at the size they are drawn at."""
    abc, at = alphabet(style), [0.0]
    for i, c in enumerate(text, 1):
        at.append(at[-1] + abc.letters[c].advance + abc.pairs.get((c, text[i:i + 1]), 0.0))
    return at


def width(text: str, style: Style, size: int) -> float:
    return steps(known(text, style), style)[-1] * size / alphabet(style).size


def fit(text: str, style: Style, size: int, room: float, *, floor: int) -> tuple[str, int]:
    """The text and the biggest size it fits in, down to ``floor``; past it, cut with an ellipsis."""
    while width(text, style, size) > room and size > floor:
        size -= 2
    if width(text, style, size) <= room:
        return text, size
    while text and width(text + "…", style, size) > room:
        text = text[:-1].rstrip()
    return text + "…", size


def wrap(text: str, style: Style, size: int, room: float) -> list[str]:
    """The words of a name in as few lines as they take."""
    lines: list[str] = []
    for word in text.split():
        if lines and width(f"{lines[-1]} {word}", style, size) <= room:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def _down(drawn: Cover, axis: int, scale: float, start: float, count: int) -> Cover:
    """``count`` pixels of a drawing brought to ``scale``, from ``start`` on: each is the mean of what it covers."""
    total = np.concatenate([np.zeros_like(drawn.take([0], axis)), np.cumsum(drawn, axis)], axis)
    at = np.clip(start + np.arange(count + 1) / scale, 0, drawn.shape[axis])
    low = np.minimum(at.astype(np.int64), drawn.shape[axis] - 1)
    part = (at - low).astype(np.float32)
    part = part[:, None] if axis == 0 else part[None, :]
    first = total.take(low, axis)
    edges = first + (total.take(low + 1, axis) - first) * part
    return np.asarray(np.diff(edges, axis=axis) * scale, dtype=np.float32)


def _written(text: str, style: Style, size: int, shift: float) -> tuple[Cover, int]:
    """A line of text and the row it stands on. ``shift``: the part of a pixel it starts after."""
    abc, at = alphabet(style), steps(text, style)
    above, below, side = round(abc.size * 1.25), round(abc.size * 0.45), 8
    drawn = np.zeros((above + below, int(at[-1]) + abc.size + 2 * side), np.uint8)
    for c, x in zip(text, at, strict=False):
        letter = abc.letters[c]
        h, w = letter.drawing.shape
        row, column = above + letter.top, side + round(x) + letter.left
        place = drawn[max(row, 0):row + h, column:column + w]
        np.maximum(place, letter.drawing[max(-row, 0):], out=place)
    scale = size / abc.size
    stands = math.ceil(above * scale)
    cover = _down(np.asarray(drawn / 255, dtype=np.float32), 0, scale, above - stands / scale, stands + math.ceil(below * scale))
    return _down(cover, 1, scale, side - (1 + shift) / scale, math.ceil(at[-1] * scale) + 4), stands


# ── laying things on the picture ───────────────────────────────────────────────────────────────────────────────────

def _lay(picture: Pixels, cover: Cover, x: int, y: int, colour: Colour | Cover) -> None:
    """A colour (or a drawing in colours) on the picture, as much as ``cover`` says."""
    top, left = max(0, -y), max(0, -x)
    part = cover[top:HEIGHT - y if picture.shape[0] == HEIGHT else None, left:picture.shape[1] - x, None]
    y, x = max(0, y), max(0, x)
    under = picture[y:y + part.shape[0], x:x + part.shape[1]]
    part = part[:under.shape[0], :under.shape[1]]
    ink = np.asarray(colour, np.float32) if isinstance(colour, tuple) else colour[top:top + part.shape[0], left:left + part.shape[1]]
    under[...] = np.rint(under + (ink - under) * part).astype(np.uint8)


def write(picture: Pixels, text: str, style: Style, size: int, x: float, y: int, colour: Colour, *, anchor: Literal["left", "middle", "right"] = "left") -> None:
    """One line standing on the row ``y``."""
    said = known(text, style)
    if not said:
        return
    start = x - width(said, style, size) * {"left": 0.0, "middle": 0.5, "right": 1.0}[anchor]
    cover, stands = _written(said, style, size, start - math.floor(start))
    _lay(picture, np.clip(cover, 0, 1), math.floor(start) - 1, y - stands, colour)


# ── a team without its crest, as the page draws it ─────────────────────────────────────────────────────────────────

_SKIP: Final = re.compile(r"^(fc|cf|sc|ac|cd|ud|club|de|the|y|and)$", re.IGNORECASE)
_YOUTH: Final = re.compile(r"\s+(?:sub|u)[\s-]?\d{2}$", re.IGNORECASE)
_WOMEN: Final = re.compile(r"\s+(?:femenin[oa]|women|w)$", re.IGNORECASE)


def code_of(name: str) -> str:
    """``crestCode``: one word gives its first three letters; several, the first of the first and the first two of the last. A youth side has the letters
    of its country («URU», not «U20»), and a women's side the ones of its club («ARS», not «AFE»: UX-550)."""
    name = _WOMEN.sub("", _YOUTH.sub("", name))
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


def colour_of(name: str, light: float = 0.4, chroma: float = 0.085) -> Colour:
    """``oklch(0.4 0.085 hue)`` as sRGB."""
    angle = math.radians(hue_of(name))
    a, b = chroma * math.cos(angle), chroma * math.sin(angle)
    x, y, z = ((light + 0.3963377774 * a + 0.2158037573 * b) ** 3, (light - 0.1055613458 * a - 0.0638541728 * b) ** 3,
               (light - 0.0894841775 * a - 1.2914855480 * b) ** 3)
    linear = (4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z, -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z,
              -0.0041960863 * x - 0.7034186147 * y + 1.7076147010 * z)
    r, g, b = (round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)) for c in (min(1.0, max(0.0, v)) for v in linear))
    return r, g, b


def _outline(inset: float) -> Cover:
    """The shield, square shoulders and a round base, ``inset`` pixels inside its edge: looked at sixteen times in each pixel."""
    s, k, half = SHIELD, 4, SHIELD / 2
    y, x = np.mgrid[0:s * k, 0:s * k].astype(np.float32) / k + 0.5 / k
    corner = s * 0.29
    aside, up = np.maximum(np.abs(x - half) - (half - corner), 0), np.maximum(corner - y, 0)
    shoulders = (y <= half) & (np.hypot(aside, up) <= corner - inset) & (y >= inset) & (np.abs(x - half) <= half - inset)
    base = (y > half) & (np.hypot(x - half, y - half) <= half - inset)
    return np.asarray((shoulders | base).reshape(s, k, s, k).mean(axis=(1, 3)), dtype=np.float32)


@lru_cache(maxsize=1)
def _shield() -> tuple[Cover, Cover]:
    """The shield, and how much white goes on it: the light from above and the line of its edge."""
    whole = _outline(0)
    light = np.clip(1 - np.arange(SHIELD, dtype=np.float32) / (SHIELD * 0.55), 0, 1)[:, None] * 0.14
    return whole, np.asarray(1 - (1 - light) * (1 - (whole - _outline(3)) * 0.2), dtype=np.float32)


def _team(picture: Pixels, x: int, name: str) -> None:
    whole, white = _shield()
    crest = np.empty((SHIELD, SHIELD, 3), np.uint8)
    crest[...] = colour_of(name)
    _lay(crest, white, 0, 0, WHITE)
    text, size = fit(code_of(name), "wide", 50, SHIELD - 34, floor=24)
    write(crest, text, "wide", size, SHIELD / 2, round(SHIELD * 0.48 + size * 0.35), WHITE, anchor="middle")
    _lay(picture, whole, x - SHIELD // 2, SHIELD_TOP, crest.astype(np.float32))
    for size, most in ((44, 2), (38, 2), (32, 3), (26, 3)):
        lines = wrap(name, "wide", size, NAME_WIDTH)
        if len(lines) <= most and all(width(line, "wide", size) <= NAME_WIDTH for line in lines):
            break
    lines = [*lines[:2], " ".join(lines[2:])] if len(lines) > 3 else lines
    for i, line in enumerate(lines):
        said, use = fit(line, "wide", size, NAME_WIDTH, floor=22)
        write(picture, said, "wide", use, x, 424 + round(i * size * 1.12), INK, anchor="middle")


# ── the pitch behind, the same for every match ─────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _pitch() -> Pixels:
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    down = y[:, :1] / (HEIGHT - 1)
    grass = np.stack([np.interp(down, (0, 0.6, 1), stops) for stops in ((18, 12, 8), (58, 27, 13), (39, 20, 12))], axis=-1)
    picture = np.rint(np.broadcast_to(grass, (HEIGHT, WIDTH, 3))).astype(np.uint8)
    cx, cy = MIDDLE
    away = np.hypot(x - cx, y - cy)
    _lay(picture, np.clip(1 - np.hypot((x - cx) / 540, (y - 50) / 470), 0, 1) * 0.5, 0, 0, (46, 125, 78))
    _lay(picture, np.clip(1 - away / 210, 0, 1) * 0.36, 0, 0, (190, 158, 66))
    ring = np.clip(2 - np.abs(away - RING), 0, 1)
    halves = np.clip(2 - np.abs(x - cx), 0, 1) * (away > RING) * np.clip((LINE_END - y) / 40, 0, 1)
    _lay(picture, np.maximum(ring, halves) * 0.16, 0, 0, (170, 240, 200))
    with np.load(LETTERS, allow_pickle=False) as file:
        mark = file["mark"].astype(np.float32)
    _lay(picture, mark[..., 3] / 255, 52, 40, mark[..., :3])
    write(picture, "Predi", "wide", 36, 130, 84, INK)
    write(picture, "Gol", "wide", 36, 130 + width("Predi", "wide", 36), 84, GOLD)
    write(picture, "predigolai.com", "text", 34, WIDTH - 56, 584, GREEN, anchor="right")
    return picture


# ── the match ──────────────────────────────────────────────────────────────────────────────────────────────────────

def png(picture: Pixels) -> bytes:
    """The picture as a PNG: each row written as what changes from the one above."""
    rows = np.diff(picture, axis=0, prepend=np.zeros_like(picture[:1])).reshape(picture.shape[0], -1)
    body = np.concatenate([np.full((picture.shape[0], 1), 2, np.uint8), rows], axis=1).tobytes()
    head = struct.pack(">IIBBBBB", picture.shape[1], picture.shape[0], 8, 2, 0, 0, 0)
    chunks = ((b"IHDR", head), (b"IDAT", zlib.compress(body, 6)), (b"IEND", b""))
    return b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data)) for kind, data in chunks)


def draw(card: Card) -> bytes:
    """The picture as a PNG."""
    picture = _pitch().copy()
    said, size = fit(card.competition, "text", 36, 640, floor=26)
    write(picture, said, "text", size, WIDTH - 56, 84, SOFT, anchor="right")
    for x, name in zip(SIDES, (card.home, card.away), strict=True):
        _team(picture, x, name)
    said, size = fit(card.big, "wide", 96, 284, floor=48)
    write(picture, said, "wide", size, MIDDLE[0], 300 + round(size * 0.35), INK, anchor="middle")
    said, size = fit(card.small, "text", 32, 292, floor=24)
    write(picture, said, "text", size, MIDDLE[0], 390, SOFT, anchor="middle")
    said, size = fit(card.foot, "text", 34, 800, floor=26)
    write(picture, said, "text", size, 56, 584, SOFT)
    return png(picture)


__all__ = ["HEIGHT", "NAME_WIDTH", "WIDTH", "alphabet", "code_of", "colour_of", "draw", "fit", "hue_of", "known", "png", "width", "wrap"]
