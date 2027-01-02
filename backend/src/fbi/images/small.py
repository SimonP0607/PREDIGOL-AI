"""The same crest at the size a list draws it (UX-611).

A crest comes at 150 by 150 and weighs 16 KB; a list draws it at 12 to 24 points, 72 pixels at most on any screen, and a page with sixty of them brought almost one megabyte to
say who plays. Beside each PNG of a club or of a competition the mirror leaves another: 64 pixels on its longer side and a palette of 64 colours, a tenth of the weight. Each of its
pixels is the average of the ones it covers, and the see-through ones weigh nothing in it, so an edge keeps its colour.

The name of whoever made a picture is never taken off it, here either: what says it goes with the small one too, and one that says it at length has no small one.

Pure, and only the standard library, like the rest of the package: it reads what ``picture.clean`` has just written, never what came from outside."""

from __future__ import annotations

import struct
import zlib
from collections import Counter
from collections.abc import Sequence
from typing import Final

from fbi.images.picture import _CHANNELS, _COLOURS, PNG, _chunk, _chunks, _line, _read_line, _signed

SIDE: Final = 64
"""The longer side, in pixels."""
COLOURS: Final = 64
"""A crest has few: from this number on nobody tells them apart at this size, and the file grows."""
MOST_SAID: Final = 4096
"""What the file may say of its colours and of its author besides the picture."""

Pixel = tuple[int, int, int, int]
"""Red, green, blue and how much it covers what is behind it, 0 to 255 each."""


def small(body: bytes, side: int = SIDE) -> bytes | None:
    """The picture at ``side`` pixels, or None where the one there is serves as well: it is small already, it is written in seven passes, or the copy would not weigh less."""
    said = [_chunk(name, data) for name, data in _chunks(body) if (name in _COLOURS and name not in (b"PLTE", b"tRNS")) or _signed(name, data)]
    read = _pixels(body)
    if read is None or sum(map(len, said)) > MOST_SAID:
        return None
    width, height, pixels = read
    longer = max(width, height)
    if longer <= side:
        return None
    columns, rows = max(1, round(width * side / longer)), max(1, round(height * side / longer))
    made = _written(columns, rows, _shrunk(pixels, width, height, columns, rows), b"".join(said))
    return made if len(made) < len(body) else None


def _pixels(body: bytes) -> tuple[int, int, list[Pixel]] | None:
    header, palette, clear, packed = b"", b"", b"", []
    for name, data in _chunks(body):
        if name == b"IHDR":
            header = data
        elif name == b"PLTE":
            palette = data
        elif name == b"tRNS":
            clear = data
        elif name == b"IDAT":
            packed.append(data)
    width, height, depth, colour, _, _, lace = struct.unpack(">IIBBBBB", header)
    if lace or (depth < 8 and colour != 3):
        return None
    bits = depth * _CHANNELS[colour]
    length, step = _line(width, bits), max(1, bits // 8)
    raw = zlib.decompress(b"".join(packed))
    table = [(palette[i], palette[i + 1], palette[i + 2], clear[i // 3] if i // 3 < len(clear) else 255) for i in range(0, len(palette), 3)]
    above, pixels = bytes(length), []
    for y in range(height):
        start = y * (length + 1)
        above = _read_line(raw[start], raw[start + 1:start + 1 + length], above, step)
        pixels.extend(_row(above[::2] if depth == 16 else above, width, depth, colour, table, clear))
    return width, height, pixels


def _row(line: bytes, width: int, depth: int, colour: int, table: Sequence[Pixel], clear: bytes) -> list[Pixel]:
    """The pixels of a line. Of the ones written with 16 bits, only the first eight come here."""
    if colour == 3:
        index = line if depth == 8 else [(line[x * depth // 8] >> (8 - depth - x * depth % 8)) & ((1 << depth) - 1) for x in range(width)]
        return [table[i] for i in index]
    if colour == 6:
        return list(zip(line[0::4], line[1::4], line[2::4], line[3::4], strict=True))
    if colour == 4:
        return [(v, v, v, a) for v, a in zip(line[0::2], line[1::2], strict=True)]
    said = clear[1::2] if depth == 8 else clear[0::2]  # the one colour that is not seen, where there is one
    if colour == 2:
        return [(r, g, b, 0 if said == bytes((r, g, b)) else 255) for r, g, b in zip(line[0::3], line[1::3], line[2::3], strict=True)]
    return [(v, v, v, 0 if said == bytes((v,)) else 255) for v in line]


def _covers(length: int, into: int) -> list[list[tuple[int, float]]]:
    """For each pixel of the small one, the ones of the big one it covers and how much of each."""
    step = length / into
    out = []
    for i in range(into):
        start, end = i * step, (i + 1) * step
        spots = ((at, min(end, at + 1) - max(start, at)) for at in range(int(start), min(length, int(end) + 1)))
        out.append([(at, share) for at, share in spots if share > 1e-9])
    return out


def _shrunk(pixels: Sequence[Pixel], width: int, height: int, columns: int, rows: int) -> list[Pixel]:
    across, out = _covers(width, columns), []
    for lines in _covers(height, rows):
        for spots in across:
            red = green = blue = seen = whole = 0.0
            for y, tall in lines:
                for x, wide in spots:
                    r, g, b, a = pixels[y * width + x]
                    share = tall * wide
                    whole += share
                    if a:
                        share *= a
                        seen += share
                        red += r * share
                        green += g * share
                        blue += b * share
            alpha = round(seen / whole)
            out.append((round(red / seen), round(green / seen), round(blue / seen), alpha) if alpha else (0, 0, 0, 0))
    return out


def _written(width: int, height: int, pixels: Sequence[Pixel], said: bytes) -> bytes:
    palette, index = _few(pixels)
    depth = next(bits for bits in (1, 2, 4, 8) if len(palette) <= 1 << bits)
    each = 8 // depth
    lines = bytearray()
    for y in range(height):
        row = index[y * width:(y + 1) * width]
        row += [0] * (-width % each)
        lines.append(0)
        for start in range(0, len(row), each):
            packed = 0
            for value in row[start:start + each]:
                packed = packed << depth | value
            lines.append(packed)
    clear = bytes(p[3] for p in palette).rstrip(b"\xff")
    return (PNG + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, 3, 0, 0, 0)) + said + _chunk(b"PLTE", b"".join(bytes(p[:3]) for p in palette))
            + (_chunk(b"tRNS", clear) if clear else b"") + _chunk(b"IDAT", zlib.compress(bytes(lines), 9)) + _chunk(b"IEND", b""))


def _few(pixels: Sequence[Pixel]) -> tuple[list[Pixel], list[int]]:
    """At most ``COLOURS`` colours, the clearest first - the file only says how clear those are -, and which one each pixel gets. The colours are cut in two where they differ the
    most, over and over (the median cut)."""
    # what no eye tells apart is one colour from the start: 32 steps of each and 16 of how clear it is
    keys = [(r >> 3, g >> 3, b >> 3, a >> 4) for r, g, b, a in pixels]
    counts = Counter(keys)
    sums = {key: [0, 0, 0, 0] for key in counts}
    for key, pixel in zip(keys, pixels, strict=True):
        total = sums[key]
        for i, value in enumerate(pixel):
            total[i] += value
    boxes = [sorted(counts)]
    while len(boxes) < COLOURS:
        box = max(boxes, key=lambda b: _spread(b)[0] * sum(counts[k] for k in b) ** 0.5)
        spread, side = _spread(box)
        if not spread:
            break
        box.sort(key=lambda k: k[side])
        half, passed, cut = sum(counts[k] for k in box) / 2, 0, 0
        while passed < half and cut < len(box) - 1:
            passed += counts[box[cut]]
            cut += 1
        boxes.remove(box)
        boxes += [box[:cut], box[cut:]]
    made: list[tuple[Pixel, list[Pixel]]] = []
    for box in boxes:
        many = sum(counts[k] for k in box)
        r, g, b, a = (round(sum(sums[k][i] for k in box) / many) for i in range(4))
        made.append(((r, g, b, a), box))
    made.sort(key=lambda m: (m[0][3], m[0]))
    where = {key: at for at, (_, box) in enumerate(made) for key in box}
    return [colour for colour, _ in made], [where[key] for key in keys]


def _spread(box: Sequence[Pixel]) -> tuple[int, int]:
    """How far apart its colours are, and in which of the four; how clear a pixel is counts double, for the edge of a crest is all there."""
    widths = [max(k[i] for k in box) - min(k[i] for k in box) for i in range(4)]
    widths[3] *= 2
    return max((wide, i) for i, wide in enumerate(widths))
