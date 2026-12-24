"""What is let in as an image, and how it is written again (SEG-039).

What comes from the provider is served later from our own address, so it is looked at before. A PNG is taken apart and written again - its pixels, its colours and, when it says so,
whose it is; nothing else, and nothing after its end -, which also makes it weigh half as much for the reader. A GIF, which is what the provider has for many national teams, becomes
a PNG. A JPEG, and a WebP, which a few photos are, stay as they are but for what comes after their end. A flag is an SVG, which is a document: it is let in as it came only when
everything in it is on the list of what draws. What is not one of these five, or is not whole, is refused with a word that says why, and the page shows the initials.

The name of whoever made a picture is never taken off it.

Pure: no network, no disk, no database, and nothing but the standard library."""

from __future__ import annotations

import contextlib
import re
import struct
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final
from xml.parsers import expat

from fbi.images.address import FLAGS

MAX_BYTES: Final = 2 * 1024 * 1024
"""The most that is read of one image: the biggest logo of the provider weighs 766 KB."""
MAX_SIDE: Final = 2048
MAX_PIXELS: Final = 1024 * 1024

PNG: Final = b"\x89PNG\r\n\x1a\n"
JPEG: Final = b"\xff\xd8\xff"
GIF: Final = (b"GIF87a", b"GIF89a")
WEBP: Final = b"WEBP"
"""After the four letters of its container (RIFF) and the size of it."""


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
    if body.startswith(GIF):
        return Picture(gif_to_png(body), "png")
    if body.startswith(JPEG):
        return Picture(look_at_jpeg(body), "jpg")
    if body.startswith(b"RIFF") and body[8:12] == WEBP:
        return Picture(look_at_webp(body), "webp")
    raise RefusedError("formato")


def _measured(width: int, height: int) -> None:
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE and width * height <= MAX_PIXELS):
        raise RefusedError("medidas")


# --- PNG ------------------------------------------------------------------------------------------------------------------------------------

_CHANNELS: Final = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
_DEPTHS: Final = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
_COLOURS: Final = (b"cHRM", b"gAMA", b"iCCP", b"sRGB", b"PLTE", b"tRNS")
"""What says how the pixels look, in the order they are written. With them stays what says whose the picture is (``_signed``); everything else a PNG may carry (the program it was
made with, dates, comments, animations) is left out."""
_WORDS: Final = (b"tEXt", b"zTXt", b"iTXt")
_WHOSE: Final = re.compile(rb"author|artist|copyright|\xa9|creator(?!tool)|credit|rights|by-?line", re.I)
_SAID: Final = 65_536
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
    header, colours, words, pixels = b"", {}, [], []
    for number, (name, data) in enumerate(_chunks(body)):
        if (number == 0) != (name == b"IHDR"):
            raise RefusedError("roto")
        if name == b"IHDR":
            header = data
        elif name == b"IDAT":
            pixels.append(data)
        elif name in _COLOURS:
            colours[name] = data
        elif _signed(name, data):
            words.append(_chunk(name, data))
        elif name != b"IEND" and not name[0] & 0x20:  # a chunk that whoever draws the picture must understand, and nobody knows
            raise RefusedError("formato")
    if len(header) != 13:
        raise RefusedError("roto")
    width, height, depth, colour, packing, filtering, lace = struct.unpack(">IIBBBBB", header)
    _measured(width, height)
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
    ways = _written_again(raw, height, width * _CHANNELS[colour], _CHANNELS[colour]) if depth == 8 and not lace else ()
    return _png(header, colours, b"".join(words), raw, *ways)


def _png(header: bytes, colours: dict[bytes, bytes], words: bytes, *ways: bytes) -> bytes:
    """The file, with its lines in the way that packs best."""
    best = min((zlib.compress(raw, 9) for raw in ways), key=len)
    return PNG + _chunk(b"IHDR", header) + b"".join(_chunk(n, colours[n]) for n in _COLOURS if n in colours) + words + _chunk(b"IDAT", best) + _chunk(b"IEND", b"")


def _signed(name: bytes, data: bytes) -> bool:
    """Whether these words of a PNG may name who made it or whose it is. What a camera wrote (``eXIf``) says it in its own way, and stays whole."""
    if len(data) > _SAID:
        return False
    if name not in _WORDS:
        return name == b"eXIf"
    said, packed = data, data.partition(b"\0")[2]
    if name == b"zTXt" or (name == b"iTXt" and packed[:1] == b"\1"):
        with contextlib.suppress(zlib.error):
            said = data + zlib.decompressobj().decompress(packed[1:] if name == b"zTXt" else packed[2:].split(b"\0", 2)[-1], _SAID)
    return _WHOSE.search(said) is not None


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


# --- GIF ------------------------------------------------------------------------------------------------------------------------------------

_FOUR_PASSES: Final = ((0, 8), (4, 8), (2, 4), (1, 2))


def gif_to_png(body: bytes) -> bytes:
    """The first picture of a GIF, as a PNG with the same pixels. The others of one that moves, its comments and its programs are left out."""
    width, height, flags = struct.unpack("<HHB", body[6:11].ljust(5, b"\0"))
    _measured(width, height)
    at, common = _colours_of_gif(body, 13, flags)
    clear: int | None = None
    while (kind := body[at:at + 1]) == b"!":  # what is said before the picture: only which colour is not seen
        said, end = _pieces(body, at + 2)
        if body[at + 1:at + 2] == b"\xf9" and len(said) == 4 and said[0] & 1:
            clear = said[3]
        at = end
    if kind != b"," or at + 11 > len(body):
        raise RefusedError("roto")
    left, top, wide, high, flags = struct.unpack("<HHHHB", body[at + 1:at + 10])
    at, own = _colours_of_gif(body, at + 10, flags)
    if (left, top, wide, high) != (0, 0, width, height):  # a picture smaller than its frame: nobody has sent one
        raise RefusedError("formato")
    packed, _ = _pieces(body, at + 1)
    pixels = _unpack_gif(packed, body[at], width * height)
    rows = [pixels[y * width:(y + 1) * width] for y in range(height)]
    if flags & 0x40:
        order = [y for first, step in _FOUR_PASSES for y in range(first, height, step)]
        rows = [row for _, row in sorted(zip(order, rows, strict=True))]
    palette = (own or common)[:768].ljust(3 * max(max(pixels), clear or 0) + 3, b"\0")
    colours = {b"PLTE": palette} | ({} if clear is None else {b"tRNS": b"\xff" * clear + b"\0"})
    raw = b"".join(b"\0" + row for row in rows)
    return _png(struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0), colours, b"", raw, *_written_again(raw, height, width, 1))


def _colours_of_gif(body: bytes, at: int, flags: int) -> tuple[int, bytes]:
    size = 3 << ((flags & 7) + 1) if flags & 0x80 else 0
    return at + size, body[at:at + size]


def _pieces(body: bytes, at: int) -> tuple[bytes, int]:
    """The data of a GIF comes in pieces of up to 255 bytes, each with its size before it, until one of none."""
    out = bytearray()
    while size := body[at] if at < len(body) else -1:
        if size < 0 or at + 1 + size >= len(body):
            raise RefusedError("roto")
        out += body[at + 1:at + 1 + size]
        at += 1 + size
    return bytes(out), at + 1


def _unpack_gif(packed: bytes, smallest: int, wanted: int) -> bytes:
    """The colour of each pixel (LZW)."""
    if not 2 <= smallest <= 8:
        raise RefusedError("roto")
    clear = 1 << smallest
    known = [bytes((i,)) for i in range(clear)] + [b"", b""]
    out, last, wide, bits, have = bytearray(), b"", smallest + 1, 0, 0
    for byte in packed:
        bits |= byte << have
        have += 8
        while have >= wide:
            code, bits, have = bits & ((1 << wide) - 1), bits >> wide, have - wide
            if code == clear:
                del known[clear + 2:]
                last, wide = b"", smallest + 1
                continue
            if code == clear + 1 or len(out) >= wanted:
                break
            if code < len(known):
                run = known[code]
            elif code == len(known) and last:
                run = last + last[:1]
            else:
                raise RefusedError("roto")
            out += run
            if last and len(known) < 4096:
                known.append(last + run[:1])
                wide += len(known) == 1 << wide and wide < 12
            last = run
        else:
            continue
        break
    if len(out) < wanted:
        raise RefusedError("roto")
    return bytes(out[:wanted])


# --- JPEG -----------------------------------------------------------------------------------------------------------------------------------

_ALONE: Final = frozenset({0x00, 0x01, *range(0xD0, 0xDA)})
"""Marks without a body: one of them between two parts of the file is a broken file, but for the end."""
_SIZES: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
_AFTER_A_SCAN: Final = re.compile(rb"\xff+[^\x00\xff\xd0-\xd7]")


def look_at_jpeg(body: bytes) -> bytes:
    """The same picture, without what comes after its end. Refuses one that is not whole."""
    at, measured, drawn = 2, False, False
    while body[at:at + 1] == b"\xff" and at + 1 < len(body):
        mark = body[at + 1]
        if mark == 0xFF:  # filling
            at += 1
            continue
        if mark == 0xD9 and drawn:
            return body[:at + 2]
        size = int.from_bytes(body[at + 2:at + 4])
        part = body[at:at + 2 + size]
        if mark in _ALONE or size < 2 or len(part) != 2 + size:
            break
        at += len(part)
        if mark in _SIZES:
            height, width = int.from_bytes(part[5:7]), int.from_bytes(part[7:9])
            if measured:
                raise RefusedError("roto")
            _measured(width, height)
            measured = True
        if mark == 0xDA:  # a scan: its data goes up to the next mark that is not part of it
            end = _AFTER_A_SCAN.search(body, at)
            if end is None or not measured:
                break
            at, drawn = end.start(), True
    raise RefusedError("roto")


# --- WebP -----------------------------------------------------------------------------------------------------------------------------------

_OF_WEBP: Final = frozenset({b"VP8X", b"ALPH", b"VP8 ", b"VP8L", b"ICCP", b"EXIF", b"XMP "})
"""What a picture that does not move is made of: its frame, its transparency, the picture itself in one of its two ways, its colours, and what is said of it."""


def look_at_webp(body: bytes) -> bytes:
    """The same picture, without what comes after its end. Refuses one that moves and one that is not whole."""
    end, at, drawn = 8 + int.from_bytes(body[4:8], "little"), 12, 0
    while at < end:
        name, size = body[at:at + 4], int.from_bytes(body[at + 4:at + 8], "little")
        data = body[at + 8:at + 8 + size]
        at += 8 + size + size % 2
        if at > end or end > len(body):
            raise RefusedError("roto")
        if name not in _OF_WEBP:
            raise RefusedError("formato")
        if name == b"VP8X":
            _measured(1 + int.from_bytes(data[4:7], "little"), 1 + int.from_bytes(data[7:10], "little"))
        elif name == b"VP8L":
            sides = int.from_bytes(data[1:5], "little")
            _measured(1 + (sides & 0x3FFF), 1 + (sides >> 14 & 0x3FFF))
        elif name == b"VP8 ":
            _measured(int.from_bytes(data[6:8], "little") & 0x3FFF, int.from_bytes(data[8:10], "little") & 0x3FFF)
        if name in (b"VP8 ", b"VP8L"):
            drawn += 1
            if (data[3:6] != b"\x9d\x01\x2a") if name == b"VP8 " else (data[:1] != b"\x2f"):
                raise RefusedError("roto")
    if drawn != 1:
        raise RefusedError("roto")
    return body[:end]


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
