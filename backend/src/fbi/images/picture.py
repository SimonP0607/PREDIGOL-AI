"""What is let in as an image, and how it is written again (SEG-039).

What comes from the provider is served later from our own address, so it is not kept as it came: only the picture is. A PNG is taken apart and written again - its pixels and its
colours, and nothing else: no text, no place where the photo was taken, nothing after its end -, which also makes it weigh half as much for the reader. A JPEG loses its notes and
what comes after its end. A flag is an SVG, which is a document: it is let in as it came only when everything in it is on the list of what draws. What is not one of these three, or
is not whole, is refused with a word that says why, and the page shows the initials.

Pure: no network, no disk, no database, and nothing but the standard library."""

from __future__ import annotations

import re
import struct
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final
from xml.parsers import expat

from fbi.images.address import FLAGS

MAX_BYTES: Final = 2 * 1024 * 1024
"""The most that is read of one image: the biggest crest of the provider weighs 300 KB."""
MAX_SIDE: Final = 1024

PNG: Final = b"\x89PNG\r\n\x1a\n"
JPEG: Final = b"\xff\xd8\xff"


class RefusedError(ValueError):
    """An image that is not let in; the message is one word."""


@dataclass(frozen=True, slots=True)
class Picture:
    body: bytes
    extension: str
    """What it is: the address says .png of every one, and one in four of the players' photos is a JPEG."""


def clean(kind: str, body: bytes) -> Picture:
    if len(body) > MAX_BYTES:
        raise RefusedError("grande")
    if kind == FLAGS:
        look_at_svg(body)
        return Picture(body, "svg")
    if body.startswith(PNG):
        return Picture(rewrite_png(body), "png")
    if body.startswith(JPEG):
        return Picture(strip_jpeg(body), "jpg")
    raise RefusedError("formato")


# --- PNG ------------------------------------------------------------------------------------------------------------------------------------

_CHANNELS: Final = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
_DEPTHS: Final = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
_COLOURS: Final = (b"PLTE", b"tRNS", b"sRGB", b"gAMA", b"cHRM")
"""What says how the pixels look. Everything else a PNG may carry (texts, dates, camera data, animations, colour profiles) is left out."""
_ORDER: Final = (b"cHRM", b"gAMA", b"sRGB", b"PLTE", b"tRNS")
_ADAM7: Final = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _chunk(name: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def _chunks(body: bytes) -> Iterator[tuple[bytes, bytes]]:
    at = len(PNG)
    while at + 12 <= len(body):
        size = int.from_bytes(body[at:at + 4])
        name, data = body[at + 4:at + 8], body[at + 8:at + 8 + size]
        if len(data) != size or body[at + 8 + size:at + 12 + size] != struct.pack(">I", zlib.crc32(name + data)):
            raise RefusedError("roto")
        yield name, data
        if name == b"IEND":
            return
        at += 12 + size
    raise RefusedError("roto")


def _line(width: int, bits: int) -> int:
    return (width * bits + 7) // 8


def _expected(width: int, height: int, bits: int, interlaced: bool) -> int:
    """The bytes the pixels take: one more for each line, which says how it was written."""
    if not interlaced:
        return height * (1 + _line(width, bits))
    passes = (((width - x + dx - 1) // dx, (height - y + dy - 1) // dy) for x, y, dx, dy in _ADAM7)
    return sum(rows * (1 + _line(columns, bits)) for columns, rows in passes if columns > 0)


def rewrite_png(body: bytes) -> bytes:
    """The same picture, pixel for pixel, in a file that holds nothing else."""
    header, colours, pixels = b"", {}, []
    for number, (name, data) in enumerate(_chunks(body)):
        if (number == 0) != (name == b"IHDR"):
            raise RefusedError("roto")
        if name == b"IHDR":
            header = data
        elif name == b"IDAT":
            pixels.append(data)
        elif name in _COLOURS:
            colours[name] = data
        elif name != b"IEND" and not name[0] & 0x20:  # a chunk that whoever draws the picture must understand, and nobody knows
            raise RefusedError("formato")
    if len(header) != 13:
        raise RefusedError("roto")
    width, height, depth, colour, packing, filtering, lace = struct.unpack(">IIBBBBB", header)
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise RefusedError("medidas")
    palette = colours.get(b"PLTE", b"")
    if depth not in _DEPTHS.get(colour, ()) or packing or filtering or lace > 1 or len(palette) % 3 or len(palette) > 768 or (colour == 3) > bool(palette):
        raise RefusedError("formato")
    bits = depth * _CHANNELS[colour]
    wanted = _expected(width, height, bits, bool(lace))
    unpack = zlib.decompressobj()
    try:
        raw = unpack.decompress(b"".join(pixels), wanted)  # never more than a picture of these measures takes
    except zlib.error:
        raise RefusedError("roto") from None
    if len(raw) != wanted:
        raise RefusedError("roto")
    best = zlib.compress(raw, 9)
    if depth == 8 and not lace:
        for other in _written_again(raw, height, width * _CHANNELS[colour], _CHANNELS[colour]):
            best = min(best, zlib.compress(other, 9), key=len)
    return PNG + _chunk(b"IHDR", header) + b"".join(_chunk(n, colours[n]) for n in _ORDER if n in colours) + _chunk(b"IDAT", best) + _chunk(b"IEND", b"")


def _written_again(raw: bytes, height: int, line: int, step: int) -> Iterator[bytes]:
    """The same lines, written in the other ways a PNG has (its filters), whole and one by one: the provider's files use one that packs badly."""
    rows: list[bytes] = []
    above = bytes(line)
    for y in range(height):
        start = y * (line + 1)
        above = _read_line(raw[start], raw[start + 1:start + 1 + line], above, step)
        rows.append(above)
    blank = bytes(line)
    ways: list[list[bytes]] = [[_write_line(way, row, rows[y - 1] if y else blank, step) for y, row in enumerate(rows)] for way in (0, 1, 2, 4)]
    for lines in ways:
        yield b"".join(lines)
    yield b"".join(min(options, key=_weight) for options in zip(*ways, strict=True))


def _weight(line: bytes) -> int:
    return sum(value if value < 128 else 256 - value for value in line[1:])


def _paeth(left: int, up: int, corner: int) -> int:
    guess = left + up - corner
    a, b, c = abs(guess - left), abs(guess - up), abs(guess - corner)
    return left if a <= b and a <= c else up if b <= c else corner


def _read_line(way: int, data: bytes, above: bytes, step: int) -> bytes:
    if way == 0:
        return data
    line = bytearray(data)
    if way == 1:
        for i in range(step, len(line)):
            line[i] = (line[i] + line[i - step]) & 255
    elif way == 2:
        for i, up in enumerate(above):
            line[i] = (line[i] + up) & 255
    elif way == 3:
        for i, up in enumerate(above):
            line[i] = (line[i] + (((line[i - step] if i >= step else 0) + up) >> 1)) & 255
    elif way == 4:
        for i, up in enumerate(above):
            line[i] = (line[i] + (_paeth(line[i - step], up, above[i - step]) if i >= step else up)) & 255
    else:
        raise RefusedError("roto")
    return bytes(line)


def _write_line(way: int, line: bytes, above: bytes, step: int) -> bytes:
    if way == 0:
        return b"\0" + line
    left = bytes(step) + line[:-step]
    if way == 1:
        return b"\1" + bytes((x - a) & 255 for x, a in zip(line, left, strict=True))
    if way == 2:
        return b"\2" + bytes((x - b) & 255 for x, b in zip(line, above, strict=True))
    corner = bytes(step) + above[:-step]
    return b"\4" + bytes((x - _paeth(a, b, c)) & 255 for x, a, b, c in zip(line, left, above, corner, strict=True))


# --- JPEG -----------------------------------------------------------------------------------------------------------------------------------

_ALONE: Final = frozenset({0x00, 0x01, *range(0xD0, 0xDA)})
"""Marks without a body: one of them between two parts of the file is a broken file, but for the end."""
_SIZES: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
_NOTES: Final = frozenset({*range(0xE1, 0xEE), 0xEF, 0xFE})
"""The camera's data (the place among them), the colour profiles, the editor's own and the comments. 0xE0 (JFIF) and 0xEE (how the colours are written) stay."""
_AFTER_A_SCAN: Final = re.compile(rb"\xff+[^\x00\xff\xd0-\xd7]")


def strip_jpeg(body: bytes) -> bytes:
    """The same picture without its notes and without what comes after its end."""
    out, at, measured, drawn = [body[:2]], 2, False, False
    while body[at:at + 1] == b"\xff" and at + 1 < len(body):
        mark = body[at + 1]
        if mark == 0xFF:  # filling
            at += 1
            continue
        if mark == 0xD9 and drawn:
            return b"".join([*out, b"\xff\xd9"])
        size = int.from_bytes(body[at + 2:at + 4])
        part = body[at:at + 2 + size]
        if mark in _ALONE or size < 2 or len(part) != 2 + size:
            break
        at += len(part)
        if mark in _SIZES:
            height, width = int.from_bytes(part[5:7]), int.from_bytes(part[7:9])
            if measured or not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
                raise RefusedError("medidas")
            measured = True
        if mark not in _NOTES:
            out.append(part)
        if mark == 0xDA:  # a scan: its data goes up to the next mark that is not part of it
            end = _AFTER_A_SCAN.search(body, at)
            if end is None or not measured:
                break
            out.append(body[at:end.start()])
            at, drawn = end.start(), True
    raise RefusedError("roto")


# --- SVG ------------------------------------------------------------------------------------------------------------------------------------

_SVG: Final = "http://www.w3.org/2000/svg"
_DRAWS: Final = frozenset({
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polygon", "polyline", "text", "tspan", "defs", "use", "symbol", "clipPath", "mask", "linearGradient",
    "radialGradient", "stop", "pattern", "title", "desc", "style", "metadata",
})  # fmt: skip
_OF_EDITORS: Final = frozenset({
    "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd", "http://www.inkscape.org/namespaces/inkscape", "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "http://creativecommons.org/ns#", "http://purl.org/dc/elements/1.1/",
})  # fmt: skip
"""What a drawing program leaves in its files about itself and the author: no browser does anything with it."""
_ATTRIBUTES: Final = _OF_EDITORS | {"", "http://www.w3.org/1999/xlink", "http://www.w3.org/XML/1998/namespace"}
_OUTSIDE: Final = re.compile(r"url\(\s*['\"]?(?!#)|@import|expression\(|javascript:|\\", re.I)


def look_at_svg(body: bytes) -> None:
    """Refuses a drawing with something that is not drawing: a script, an event, a document inside, or an address that is not of a part of itself."""
    parser = expat.ParserCreate("utf-8", " ")
    inside = 0
    text: list[str] = []

    def refuse(*_: object) -> None:
        raise RefusedError("dibujo")

    def opens(name: str, attributes: dict[str, str]) -> None:
        nonlocal inside
        space, _, local = name.rpartition(" ")
        known = local in _DRAWS if space == _SVG else space in _OF_EDITORS
        if not known or (not inside and (space, local) != (_SVG, "svg")):
            refuse()
        inside += 1
        for key, value in attributes.items():
            where, _, word = key.rpartition(" ")
            if where not in _ATTRIBUTES or word.lower().startswith("on") or (word.lower() == "href" and not value.startswith("#")) or _OUTSIDE.search(value):
                refuse()

    def closes(_name: str) -> None:
        nonlocal inside
        inside -= 1

    def declares(_version: str, letters: str | None, _alone: int) -> None:
        if (letters or "utf-8").lower() != "utf-8":  # the browser would read something else than what is looked at here
            refuse()

    parser.StartElementHandler, parser.EndElementHandler, parser.CharacterDataHandler = opens, closes, text.append
    parser.XmlDeclHandler = declares
    parser.StartDoctypeDeclHandler = parser.EntityDeclHandler = parser.ProcessingInstructionHandler = refuse
    try:
        parser.Parse(body, True)
    except expat.ExpatError:
        raise RefusedError("roto") from None
    if _OUTSIDE.search("".join(text)):
        refuse()
