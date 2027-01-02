"""SEG-039: the crests, the flags and the photos of the site, from the site itself (``fbi.images``, ``scripts.image_mirror`` and the worker's job).

What an address may be, what is let in as an image and how it is written again, what the book remembers, and the pass itself against a provider made of memory: no network, no
database, no process started. The front door and the container that reads the files are in test_vps_caddyfile.py and test_vps_containers.py."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import re
import shutil
import stat
import struct
import subprocess
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar

import httpx
import pytest

from fbi.images import address, book, mirror, picture, small
from fbi.images.address import Address, of_path, parse, small_of
from fbi.images.picture import RefusedError
from fbi.ops.run_watchdog import timeout_for

# --- the address ----------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("url", "kind", "key"), [
    ("https://media.api-sports.io/football/teams/33.png", "teams", "33"), ("https://media.api-sports.io/football/leagues/39.png", "leagues", "39"),
    ("https://media.api-sports.io/football/players/698530.png", "players", "698530"), ("https://media.api-sports.io/football/coachs/1.png", "coachs", "1"),
    ("https://media.api-sports.io/flags/es.svg", "flags", "es"), ("https://media.api-sports.io/flags/gb-eng.svg", "flags", "gb-eng"),
])  # fmt: skip
def test_the_five_forms_of_an_address(url: str, kind: str, key: str) -> None:
    a = parse(url)
    assert a == Address(kind, key) and a.source == url and of_path(a.path) == a


@pytest.mark.parametrize("url", [
    None, "", "https://media.api-sports.io/football/venues/1.png", "http://media.api-sports.io/football/teams/33.png", "https://media.api-sports.io.evil.com/football/teams/33.png",
    "https://evil.com/football/teams/33.png", "https://media.api-sports.io/football/teams/0.png", "https://media.api-sports.io/football/teams/33.png?x=1",
    "https://media.api-sports.io/football/teams/33.png\n", "https://media.api-sports.io/football/teams/../../flags/es.svg", "https://media.api-sports.io/flags/ES.svg",
    "https://media.api-sports.io/flags/es.png", "https://media.api-sports.io/football/teams/33.svg", "https://user@media.api-sports.io/football/teams/33.png",
    "https://media.api-sports.io/football/teams/٣٣.png", "https://media.api-sports.io/football/teams/1234567890.png", "file:///etc/passwd",
])  # fmt: skip
def test_nothing_else_is_an_image_of_the_site(url: str | None) -> None:
    assert parse(url) is None


# --- what is let in: PNG --------------------------------------------------------------------------------------------------------------------


def _chunk(name: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def _png(width: int = 7, height: int = 5, *, colour: int = 6, depth: int = 8, ways: tuple[int, ...] = (0,), extra: tuple[tuple[bytes, bytes], ...] = (), lace: int = 0,
         raw: bytes | None = None, seed: int = 7) -> bytes:
    """A picture of noise and flat colour, each line written in one of ``ways``."""
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    line, step, rnd = (width * channels * depth + 7) // 8, max(1, channels * depth // 8), random.Random(seed)
    rows = [bytes(rnd.randrange(4 if colour == 3 else 256) if rnd.random() < 0.3 else 1 for _ in range(line)) for _ in range(height)]
    if raw is None:
        blank = bytes(line)
        raw = b"".join(_filtered(ways[y % len(ways)], row, rows[y - 1] if y else blank, step) for y, row in enumerate(rows))
    plte = ((b"PLTE", bytes(range(12))), (b"tRNS", b"\x00\x80\xff")) if colour == 3 else ()
    head = struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, lace)
    return picture.PNG + _chunk(b"IHDR", head) + b"".join(_chunk(n, d) for n, d in (*plte, *extra)) + _chunk(b"IDAT", zlib.compress(raw, 1)) + _chunk(b"IEND", b"")


def _filtered(way: int, row: bytes, above: bytes, step: int) -> bytes:
    if way != 3:
        return picture._write_line(way, row, above, step)
    left = bytes(step) + row[:-step]
    return b"\3" + bytes((x - ((a + b) >> 1)) & 255 for x, a, b in zip(row, left, above, strict=True))


def _parts(png: bytes) -> dict[bytes, bytes]:
    return dict(picture._chunks(png))


def _pixels(png: bytes) -> tuple[bytes, list[bytes]]:
    """What a picture looks like, read line by line: the header and the lines without the way each was written."""
    parts = _parts(png)
    width, height, depth, colour = struct.unpack(">IIBB", parts[b"IHDR"][:10])
    bits = depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    line, step, raw = (width * bits + 7) // 8, max(1, bits // 8), zlib.decompress(parts[b"IDAT"])
    above, rows = bytes(line), []
    for y in range(height):
        above = picture._read_line(raw[y * (line + 1)], raw[y * (line + 1) + 1:(y + 1) * (line + 1)], above, step)
        rows.append(above)
    return parts[b"IHDR"], rows


@pytest.mark.parametrize("colour", [0, 2, 3, 4, 6])
@pytest.mark.parametrize("ways", [(0,), (1,), (2,), (3,), (4,), (4, 3, 2, 1, 0)])
def test_a_png_is_written_again_with_the_same_pixels(colour: int, ways: tuple[int, ...]) -> None:
    before = _png(31, 17, colour=colour, ways=ways)
    after = picture.clean("teams", before)
    assert after.extension == "png" and _pixels(after.body) == _pixels(before) and len(after.body) <= len(before) * 1.05
    assert set(_parts(after.body)) == {b"IHDR", b"IDAT", b"IEND"} | ({b"PLTE", b"tRNS"} if colour == 3 else set())


def test_the_lines_are_written_in_the_way_that_packs_best() -> None:
    """The provider's do not come so: forty logos of its competitions, on 23-dec-2026, went from 107 KB each to 19 without a pixel changing."""
    width, height = 120, 120
    raw = b"".join(b"\0" + bytes(v for x in range(width) for v in (x * 2 & 255, y * 2 & 255, (x + y) & 255, 255)) for y in range(height))
    before = _png(width, height, raw=raw)
    after = picture.clean("teams", before).body
    assert _pixels(after) == _pixels(before) and len(after) < len(zlib.compress(raw, 9)) / 4


@pytest.mark.parametrize(("colour", "depth"), [(0, 1), (0, 4), (3, 2), (2, 16), (6, 16)])
def test_the_pictures_of_other_depths_keep_theirs(colour: int, depth: int) -> None:
    before = _png(13, 6, colour=colour, depth=depth)
    assert _pixels(picture.clean("teams", before).body) == _pixels(before)


def test_a_png_written_in_seven_passes_is_measured_as_such() -> None:
    size = picture._expected(9, 9, 32, True)
    before = _png(9, 9, lace=1, raw=bytes(size))
    assert zlib.decompress(_parts(picture.clean("teams", before).body)[b"IDAT"]) == bytes(size)
    with pytest.raises(RefusedError, match="roto"):
        picture.clean("teams", _png(9, 9, lace=1, raw=bytes(size - 1)))


def test_nothing_that_is_not_the_picture_goes_with_it() -> None:
    note = b"Comment\0<script>alert(1)</script>"
    before = _png(extra=((b"tEXt", note), (b"iTXt", b"xmp:CreatorTool\0\0\0\0\0paint"), (b"tIME", bytes(7)), (b"gAMA", struct.pack(">I", 45455)), (b"acTL", bytes(8)))) + b"<?php y algo detras"
    after = picture.clean("teams", before).body
    assert set(_parts(after)) == {b"IHDR", b"gAMA", b"IDAT", b"IEND"} and after.endswith(_chunk(b"IEND", b""))
    assert not any(word in after for word in (b"script", b"paint", b"php"))


@pytest.mark.parametrize(("name", "data"), [
    (b"tEXt", b"Author\0Guilherme"), (b"tEXt", b"Comment\0Copyright 2017 DFL"), (b"tEXt", b"Description\0\xa9 un fotografo"), (b"zTXt", b"Raw profile type iptc\0\0" + zlib.compress(b"By-line: Boris")),
    (b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0<dc:creator>Bruno</dc:creator>"), (b"iTXt", b"XML:com.adobe.xmp\0\1\0\0\0" + zlib.compress(b"<dc:rights>Bruno</dc:rights>")),
    (b"eXIf", b"MM\0*Boris Streubel"), (b"iCCP", b"un perfil"),
])  # fmt: skip
def test_the_name_of_who_made_it_is_never_taken_off(name: bytes, data: bytes) -> None:
    after = picture.clean("players", _png(extra=((name, data),))).body
    assert _parts(after)[name] == data and picture.clean("players", after).body == after


def test_what_is_said_is_not_opened_without_end() -> None:
    long, broken = (b"zTXt", b"x\0\0" + zlib.compress(b" " * 90_000_000 + b"copyright")), (b"zTXt", b"x\0\0nada")
    assert b"zTXt" not in _parts(picture.clean("players", _png(extra=(long,))).body) and b"zTXt" not in _parts(picture.clean("players", _png(extra=(broken,))).body)
    assert b"tEXt" not in _parts(picture.clean("players", _png(extra=((b"tEXt", b"Author\0" + b"a" * 70_000),))).body)


@pytest.mark.parametrize(("body", "word"), [
    (b"", "formato"), (b"<html>We are working on it</html>", "formato"), (b"GIF89a....", "medidas"), (b"\0\0\0 ftypavif\0\0\0\0avifmif1", "formato"), (picture.PNG, "roto"), (_png()[:-20], "roto"), (_png()[:40] + b"x" + _png()[41:], "roto"),
    (_png(raw=b""), "roto"), (_png(raw=bytes(10)), "roto"), (_png(picture.MAX_SIDE + 1, 1), "medidas"), (_png(ways=(0,)).replace(b"IDAT", b"IDAT", 1)[:33], "roto"),
    (_png(extra=((b"XXXX", b"quien sabe"),)), "formato"), (bytes(picture.MAX_BYTES + 1), "grande"),
    (picture.PNG + _chunk(b"IDAT", b"") + _chunk(b"IEND", b""), "roto"), (picture.PNG + _chunk(b"IHDR", bytes(13)) + _chunk(b"IEND", b""), "medidas"),
    (picture.PNG + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 7, 6, 0, 0, 0)) + _chunk(b"IEND", b""), "formato"),
    (picture.PNG + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 3, 0, 0, 0)) + _chunk(b"IEND", b""), "formato"),
    (_png(raw=b"\7" + bytes(28) + bytes(29 * 4)), "roto"),
])  # fmt: skip
def test_what_is_not_a_whole_picture_is_refused_with_one_word(body: bytes, word: str) -> None:
    with pytest.raises(RefusedError, match=f"^{word}$"):
        picture.clean("teams", body)


def test_a_small_file_that_opens_into_a_huge_one_is_not_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    most: list[int] = []

    class Unpack:
        def __init__(self) -> None:
            self._real = _real()

        def decompress(self, data: bytes, at_most: int) -> bytes:
            most.append(at_most)
            return self._real.decompress(data, at_most)

    _real = zlib.decompressobj
    monkeypatch.setattr(zlib, "decompressobj", Unpack)
    bomb = _png(3, 3, raw=bytes(200_000_000))
    assert len(bomb) < picture.MAX_BYTES
    assert picture.clean("teams", bomb).extension == "png" and most == [3 * 13], "never more than a picture of its measures takes"


# --- what is let in: GIF --------------------------------------------------------------------------------------------------------------------

# 40 x 30, sixteen colours, the fifth is not seen, with a comment; written straight and in four passes
STRAIGHT = base64.b64decode(
    "R0lGODlhKAAeAIMAAAD/ABDvByDfDjDPFUC/HFCvI2CfKnCPMYB/OJBvP6BfRrBPTcA/VNAvW+AfYvAPaSH+CHVuYSBub3RhACH5BAEAAAUALAAAAAAoAB4AAAj/AAEIHEhw4ICDCBMqXLiwoMAAECMSKECxYgEDGDMaOMCx4wEE"
    "IEESjCigpICDGzuGTMAygYKXC2IuYECzgc0GDgZCLImQwEQELWHOrInTwYOjDwOYPJiUp0+KGBXEJGr0QdODTy9yBJngoVOoWxnYrApA6cmnKYG6HFrU64CJGD+6JKv0LVigUmfitLrzbdmzWvHO/Gt3o2CxRgnDlatA8cXDDQIUlqs3"
    "seTFQCvzPal1LQOjAwJL/czXLmPEhAv8nfhxtNEABSiTrvs4gV6rnDe6LPtW98zXAg64FIubNQKpDXCHNnB8Ac6Hy48TV0rA9mfesaUnv8zcdnIAAiZi/xfuPGd4A+XBE2CO/IHk7Aquh49tWz17+esRbA9Nfj995+7x55179kkXIH0O"
    "vNdfgfEdSJ5569nnnYQLACDgdRfmlKGF9DGgnnCfvXdcAwJ0mOAA7CUX3oMcGhgAeLE1uGICnxEA4okG2KZhAQg4B+MBCqhoI4wjtuhjjgvgSGOC69Hono1OrhgfkUkG0CQDDwjQYwMW5oillUByGVqPTIKYZZdR8lglAUGiiWWJ"
    "ZILZJoppIuBmll5mWcACesapZplrhimnmDmKGSYANkZmowJM+tljn2/mOUCXQVpJZokJPEAnlzZWySOWmyJ6gKd2DgBkggXQaCGQsCEAqgGMtlUK6qmyrsroqkkKAGtkn5rKKKaKuqrpqA7omgCvrlqI67C5wupAqh4SkGynzOL5666w"
    "dSVttNMmO2q1pvIZLrjfjotot7weG4B+2fJ67a/lfrstogEBADs=")  # fmt: skip
IN_PASSES = base64.b64decode(
    "R0lGODlhKAAeAIMAAAD/ABDvByDfDjDPFUC/HFCvI2CfKnCPMYB/OJBvP6BfRrBPTcA/VNAvW+AfYvAPaSH+CHVuYSBub3RhACH5BAEAAAUALAAAAAAoAB4AQAj/AAEIHEhw4ICDCBMqXLgQQAABAwgUMIAggYIFDBoEiDjxQEWM"
    "DRw8cMjRgMcEIEUCEEDAAMoGK1uiBDCgwIEEDBzQtIlTZ82bOXcCpWlAgUYCCBY4EFAgwYMBLmESOKA0QAEEDJ5GBTC16lWBAR5CJCBxYtEFGDOGfDDS4cODZAt09FiR5EQECjI+eEgAZdCNNvHq3djyY4ORLAusvFpVZlYBSWFC"
    "xbl3qtGdSR0EmEpZAFesnxmEBkD1aekBp1MvML0a9WqCYcUKgAj1gG26FRPoVsAbLVoGwBsIDwl2rNmTCkSOfFvWZMWLKZczd5jY48WcewP7Ffn2rt/DK2ua/7QYk2JenSwpHgZ8c8H6ny/3wne/d/GBvA9YAnXAOedGl0ph5p59"
    "RuU3FVGdufRYAasxlZlVD3almWVH3ScZVUsVpdFVDKCWHFMJHIUVaxmGCKFoAxQEVmxhlSXXiwbEKKNJt92GwI03DhTWbAjFlZtF0AGnlgPKtbUjjylSZ9xcWAmnnJIRSURjbtdlRCR1JSGHEZZSamnlcsY5R153410nknjWYaQS"
    "YdrlRVx3JLXUHnYP3eQmYhKlCR5Ed11EnF3tEZeee+gV5qd8gZ0XE08LlCcYojdpNh9M6T3KHkqFGhDTfoDh1QBTnELlqYHt+XQVfgEs5qmAMAEoqYITKltYGVCk5oXgghFeNhmujVl4a35fTXbhZVNVmNxmDzIG7IgCyJqih5o1"
    "heJ9J2p1LIemXQsatDSplmFy0o7WFWv5FfXthgmIiwC6Gq1rlYkFfGiuAKo9gJRoBAQEADs=")  # fmt: skip


@pytest.mark.parametrize("gif", [STRAIGHT, IN_PASSES])
def test_a_gif_becomes_a_png_with_the_same_pixels(gif: bytes) -> None:
    done = picture.clean("teams", gif)
    header, rows = _pixels(done.body)
    assert done.extension == "png" and header == struct.pack(">IIBBBBB", 40, 30, 8, 3, 0, 0, 0)
    assert rows == [bytes((x * y // 7 + (x > 12) * 3) % 16 for x in range(40)) for y in range(30)]
    parts = _parts(done.body)
    assert parts[b"PLTE"] == bytes(v for i in range(16) for v in (min(i * 16, 255), max(255 - i * 16, 0), i * 7)) and parts[b"tRNS"] == b"\xff" * 5 + b"\0"
    assert set(parts) == {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"} and b"una nota" not in done.body


def test_of_a_gif_that_moves_only_its_first_picture_stays() -> None:
    first, picture_at = picture.clean("teams", STRAIGHT), STRAIGHT.index(b",\0\0\0\0\x28\0")
    loops = b"!\xff\x0bNETSCAPE2.0\x03\x01\0\0\0"
    moving = STRAIGHT[:picture_at] + loops + STRAIGHT[picture_at:-1] + IN_PASSES[IN_PASSES.index(b"!\xf9"):] + b"<script>"
    assert picture.clean("teams", moving) == first
    seen = STRAIGHT.replace(b"!\xf9\x04\x01", b"!\xf9\x04\0")
    assert b"tRNS" not in _parts(picture.clean("teams", seen).body), "every colour is seen"


def _gif(at: int, *new: int) -> bytes:
    return STRAIGHT[:at] + bytes(new) + STRAIGHT[at + len(new):]


@pytest.mark.parametrize(("body", "word"), [
    (STRAIGHT[:12], "roto"), (STRAIGHT[:60], "roto"), (STRAIGHT[:-30], "roto"), (_gif(6, 0, 0), "medidas"), (_gif(6, 0, 16), "medidas"), (_gif(8, 31), "formato"),
    (_gif(STRAIGHT.index(b",\0\0\0\0\x28\0") + 1, 1), "formato"), (_gif(STRAIGHT.index(b",\0\0\0\0\x28\0"), 0x3B), "roto"),
    (_gif(STRAIGHT.index(b",\0\0\0\0\x28\0") + 10, 12), "roto"), (_gif(STRAIGHT.index(b",\0\0\0\0\x28\0") + 10, 0), "roto"),
])  # fmt: skip
def test_a_gif_that_is_not_whole_is_refused(body: bytes, word: str) -> None:
    with pytest.raises(RefusedError, match=f"^{word}$"):
        picture.clean("teams", body)


# --- what is let in: JPEG -------------------------------------------------------------------------------------------------------------------


def _part(mark: int, data: bytes) -> bytes:
    return bytes((0xFF, mark)) + struct.pack(">H", len(data) + 2) + data


JFIF, TABLES = _part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0"), _part(0xDB, bytes(65))
SIZE = _part(0xC0, struct.pack(">BHHB", 8, 150, 150, 1) + b"\1\x11\0")
SCAN = _part(0xDA, b"\1\1\0\0\x3f\0") + b"\x12\xff\x00\x34\xff\xd0\x56\xff\xd7\x78"
END = b"\xff\xd9"


def _jpeg(*parts: bytes) -> bytes:
    return b"\xff\xd8" + b"".join(parts) + END


def test_a_jpeg_stays_as_it_is_but_for_what_comes_after_its_end() -> None:
    camera, profile, colours = _part(0xE1, b"Exif\0\0MM\0*Boris Streubel/DFL"), _part(0xE2, b"ICC_PROFILE"), _part(0xEE, b"Adobe\0\x64\0\0\0\0\1")
    second = _part(0xC4, bytes(20)) + _part(0xDA, b"\1\1\0\0\x3f\0") + b"\x9a\xff\x00"
    whole = b"\xff\xd8" + JFIF + camera + profile + colours + TABLES + b"\xff\xff" + SIZE[1:] + SCAN + b"\xff" + second + b"\xff" + END
    assert picture.clean("players", whole + b"<?php detras") == picture.clean("players", whole) == picture.Picture(whole, "jpg")


@pytest.mark.parametrize(("body", "word"), [
    (b"\xff\xd8\xff", "roto"), (_jpeg(JFIF, TABLES, SIZE), "roto"), (_jpeg(JFIF, SCAN), "roto"), (_jpeg(SIZE, SCAN)[:-2], "roto"), (_jpeg(SIZE, SIZE, SCAN), "roto"),
    (_jpeg(_part(0xC2, struct.pack(">BHHB", 8, 5000, 150, 1) + b"\1\x11\0"), SCAN), "medidas"), (_jpeg(b"\xff\xe1\0\1", SIZE, SCAN), "roto"), (_jpeg(SIZE, SCAN, b"basura"), "roto"),
    (b"\xff\xd8\xff\xe0\xff\xff" + bytes(20), "roto"),
])  # fmt: skip
def test_a_jpeg_that_is_not_whole_is_refused(body: bytes, word: str) -> None:
    if word == "roto" and body == _jpeg(SIZE, SCAN, b"basura"):  # it is part of the data of the scan: a picture with some noise, and nothing after its end
        assert picture.clean("players", body).body == body
        return
    with pytest.raises(RefusedError, match=f"^{word}$"):
        picture.clean("players", body)


# --- what is let in: WebP -------------------------------------------------------------------------------------------------------------------


def _bit(name: bytes, data: bytes) -> bytes:
    return name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2)


def _webp(*bits: bytes) -> bytes:
    inside = b"WEBP" + b"".join(bits)
    return b"RIFF" + struct.pack("<I", len(inside)) + inside


def _frame(width: int, height: int) -> bytes:
    return _bit(b"VP8X", b"\x10\0\0\0" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little"))


def _lossy(width: int, height: int) -> bytes:
    return _bit(b"VP8 ", b"\x10\0\0\x9d\x01\x2a" + struct.pack("<HH", width | 0x4000, height) + bytes(9))


def _whole(width: int, height: int) -> bytes:
    return _bit(b"VP8L", b"\x2f" + struct.pack("<I", width - 1 | height - 1 << 14 | 1 << 28) + bytes(8))


@pytest.mark.parametrize("body", [
    _webp(_lossy(150, 150)), _webp(_whole(150, 149)), _webp(_frame(150, 150), _bit(b"ICCP", b"perfil"), _bit(b"ALPH", bytes(11)), _lossy(150, 150), _bit(b"EXIF", b"MM\0*Boris Streubel/DFL")),
])  # fmt: skip
def test_a_webp_stays_as_it_is_but_for_what_comes_after_its_end(body: bytes) -> None:
    assert picture.clean("players", body + b"<?php detras") == picture.clean("players", body) == picture.Picture(body, "webp")


@pytest.mark.parametrize(("body", "word"), [
    (_webp(_lossy(150, 150))[:-1], "roto"), (_webp(), "roto"), (_webp(_frame(150, 150)), "roto"), (_webp(_lossy(9, 9), _lossy(9, 9)), "roto"), (_webp(_lossy(9, 9), _whole(9, 9)), "roto"),
    (_webp(_bit(b"VP8 ", bytes(20))), "medidas"), (_webp(_bit(b"VP8 ", b"\x10\0\0abc" + struct.pack("<HH", 9, 9))), "roto"), (_webp(_bit(b"VP8L", b"\x2e" + bytes(12))), "roto"),
    (_webp(_lossy(5000, 9)), "medidas"), (_webp(_whole(9, 5000)), "medidas"), (_webp(_frame(9000, 9), _lossy(9, 9)), "medidas"), (_webp(_bit(b"VP8 ", b"")), "medidas"),
    (_webp(_frame(9, 9), _bit(b"ANIM", bytes(6)), _bit(b"ANMF", bytes(40))), "formato"), (_webp(_lossy(9, 9), _bit(b"nada", b"x")), "formato"), (_webp(_lossy(9, 9), b"EXIF\xff\xff\0\0"), "roto"),
    (b"RIFF\x24\0\0\0WAVEfmt " + bytes(28), "formato"), (b"RIFF", "formato"), (b"RIFF\xff\xff\xff\xffWEBP", "roto"),
])  # fmt: skip
def test_a_webp_that_moves_or_is_not_whole_is_refused(body: bytes, word: str) -> None:
    with pytest.raises(RefusedError, match=f"^{word}$"):
        picture.clean("players", body)


# --- what is let in: the flags --------------------------------------------------------------------------------------------------------------

FLAG = b"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
 xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" inkscape:version="0.91" id="flag" viewBox="0 0 640 480"><title>tj</title>
 <metadata><rdf:RDF/></metadata><defs><clipPath id="a"><path d="M0 0h640v480H0z"/></clipPath><style>.r{fill:#c00;clip-path:url(#a)}</style></defs>
 <g clip-path="url(#a)" xml:space="preserve"><rect class="r" width="640" height="160"/><use xlink:href="#a"/><use href="#a"/><text x="1"><tspan>LIBERTAS</tspan></text></g></svg>"""


def test_a_flag_is_let_in_as_it_came() -> None:
    assert picture.clean("flags", FLAG) == picture.Picture(FLAG, "svg")


@pytest.mark.parametrize("bad", [
    b"<script>alert(1)</script>", b"<g onload='x()'/>", b"<g ONCLICK='x()'/>", b"<foreignObject/>", b"<image href='#a'/>", b"<a href='#a'/>", b"<use href='https://evil.example/x.svg#a'/>",
    b"<use xlink:href='data:image/svg+xml;base64,AAAA'/>", b"<rect fill='url(https://evil.example/)'/>", b"<rect style='fill:url( \"//evil.example\")'/>", b"<set attributeName='href' to='x'/>",
    b"<style>@import 'https://evil.example/a.css';</style>", b"<style>.a{background:url(https://evil.example/)}</style>", b"<style>.a{background:u\\72l(//evil)}</style>",
    b"<h:script xmlns:h='http://www.w3.org/1999/xhtml'>alert(1)</h:script>", b"<g xmlns:e='http://www.w3.org/2001/xml-events' e:event='load'/>", b"<?xml-stylesheet href='x'?>", b"<animate/>",
    b"<iframe/>", b"<g><script/></g>",
])  # fmt: skip
def test_a_flag_that_does_something_else_than_draw_is_refused(bad: bytes) -> None:
    with pytest.raises(RefusedError, match=r"^dibujo$"):
        picture.clean("flags", FLAG.replace(b"</svg>", bad + b"</svg>"))


@pytest.mark.parametrize("body", [
    b"<html xmlns='http://www.w3.org/1999/xhtml'/>", b"<svg/>", b"<g xmlns='http://www.w3.org/2000/svg'/>", b"<!DOCTYPE svg [<!ENTITY a 'x'>]><svg xmlns='http://www.w3.org/2000/svg'>&a;</svg>",
    b"<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'/>", FLAG.replace(b"UTF-8", b"UTF-7"), FLAG.replace(b"UTF-8", b"ISO-8859-1"), FLAG.replace(b"UTF-8", b"nada"),
])  # fmt: skip
def test_what_is_not_a_drawing_is_not_a_flag(body: bytes) -> None:
    with pytest.raises(RefusedError, match=r"^dibujo$"):
        picture.clean("flags", body)


@pytest.mark.parametrize("body", [b"", FLAG[:-6], b"no es nada", _png()])
def test_a_flag_that_is_not_whole_is_refused(body: bytes) -> None:
    with pytest.raises(RefusedError, match=r"^roto$"):
        picture.clean("flags", body)


def test_whatever_comes_is_let_in_or_refused_and_never_breaks_the_pass() -> None:
    rnd = random.Random(39)
    seeds = [("teams", _png(9, 9, ways=(4, 1))), ("teams", _png(9, 9, colour=3)), ("players", _jpeg(JFIF, TABLES, SIZE, SCAN)), ("flags", FLAG), ("teams", STRAIGHT), ("teams", IN_PASSES),
             ("players", _webp(_frame(9, 9), _bit(b"ALPH", bytes(7)), _lossy(9, 9)))]  # fmt: skip
    let_in = 0
    for turn in range(7000):
        kind, body = seeds[turn % len(seeds)]
        new = bytearray(body)
        for _ in range(rnd.randrange(1, 5)):
            at = rnd.randrange(len(new) or 1)
            change = rnd.randrange(4)
            if change == 0:
                new[at:at + 1] = bytes((rnd.randrange(256),))
            elif change == 1:
                del new[at:at + rnd.randrange(1, 40)]
            else:
                new[at:at] = rnd.randbytes(rnd.randrange(1, 9)) if change == 2 else new[at:at + rnd.randrange(1, 60)]
        try:
            picture.clean(kind, bytes(new))
            let_in += 1
        except RefusedError as no:
            assert str(no) in ("roto", "formato", "medidas", "dibujo", "grande")
    assert 0 < let_in < 7000


# --- the small one of a list (UX-611) -------------------------------------------------------------------------------------------------------

RED, BLUE, NOTHING = (200, 10, 20, 255), (10, 20, 200, 255), (0, 255, 0, 0)


def _crest(width: int, height: int, colour_of: Callable[[int, int], tuple[int, int, int, int]], *extra: tuple[bytes, bytes]) -> bytes:
    raw = b"".join(b"\0" + bytes(v for x in range(width) for v in colour_of(x, y)) for y in range(height))
    return _png(width, height, raw=raw, extra=extra)


def _seen(png: bytes) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    read = small._pixels(png)
    assert read
    return read


def test_a_crest_is_written_again_at_the_size_of_a_list() -> None:
    """Half red and half blue, on nothing: the same picture at 64, in a tenth of the weight, and none of the green that nobody sees comes to the edge."""
    noise = random.Random(3)

    def colour(x: int, y: int) -> tuple[int, int, int, int]:
        r, g, b, a = NOTHING if min(x, y, 149 - x, 149 - y) < 20 else RED if x < 75 else BLUE
        return (max(0, r - noise.randrange(6)), max(0, g - noise.randrange(6)), max(0, b - noise.randrange(6)), a)

    whole = _crest(150, 150, colour)
    made = small.small(whole)
    assert made and len(made) < len(whole) / 10
    width, height, pixels = _seen(made)
    assert (width, height) == (64, 64) and _parts(made)[b"IHDR"][9] == 3 and len(_parts(made)[b"PLTE"]) <= 3 * small.COLOURS
    middle = [pixels[32 * 64 + x] for x in range(64)]
    assert middle[0][3] == middle[63][3] == 0 and {p[3] for p in middle[12:52]} == {255}
    assert all(p[0] > 180 and p[2] < 40 for p in middle[12:30]) and all(p[2] > 180 and p[0] < 40 for p in middle[34:52])
    assert all(p[1] < 40 for p in pixels if p[3]), "what is not seen weighs nothing in the average"


@pytest.mark.parametrize(("size", "becomes"), [((150, 150), (64, 64)), ((78, 150), (33, 64)), ((200, 103), (64, 33)), ((65, 65), (64, 64)), ((700, 4), (64, 1))])
def test_it_keeps_its_shape(size: tuple[int, int], becomes: tuple[int, int]) -> None:
    rnd = random.Random(1)
    made = small.small(_crest(*size, lambda _x, _y: (rnd.randrange(256), rnd.randrange(256), rnd.randrange(256), 255)))
    assert made and _seen(made)[:2] == becomes


@pytest.mark.parametrize(("colour", "depth"), [(0, 8), (0, 16), (2, 8), (2, 16), (3, 1), (3, 2), (3, 4), (3, 8), (4, 8), (4, 16), (6, 8), (6, 16)])
def test_it_reads_the_pictures_of_every_kind(colour: int, depth: int) -> None:
    """A flat picture of each: what is read is its colour."""
    line = (90 * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour] * depth + 7) // 8
    value = 0 if colour == 3 else 77
    whole = _png(90, 90, colour=colour, depth=depth, raw=(b"\0" + bytes((value,)) * line) * 90, extra=((b"zzzz", bytes(400)),))
    made = small.small(whole)
    assert made
    width, height, pixels = _seen(made)
    wanted = {0: (77, 77, 77, 255), 2: (77, 77, 77, 255), 3: (0, 1, 2, 0), 4: (77, 77, 77, 77), 6: (77, 77, 77, 77)}[colour]
    assert (width, height) == (64, 64) and set(pixels) == {wanted if wanted[3] else (0, 0, 0, 0)}
    assert _parts(made)[b"IHDR"][8] == 1, "one colour takes one bit"


def test_the_one_colour_that_is_not_seen_is_not_seen_small_either() -> None:
    for colour, clear in ((0, b"\x00\x4d"), (2, b"\x00\x4d" * 3)):
        rows = (b"\0" + bytes((77,)) * 45 * (3 if colour else 1) + bytes((9,)) * 45 * (3 if colour else 1)) * 90
        made = small.small(_png(90, 90, colour=colour, raw=rows, extra=((b"tRNS", clear), (b"zzzz", bytes(400)))))
        assert made and [_seen(made)[2][i] for i in (0, 63)] == [(0, 0, 0, 0), (9, 9, 9, 255)]


def test_there_is_none_where_there_is_nothing_to_gain() -> None:
    assert small.small(_png(64, 64)) is None, "it is small already"
    assert small.small(_png(90, 90, lace=1, raw=bytes(picture._expected(90, 90, 32, True)))) is None, "in seven passes"
    assert small.small(_png(90, 90, colour=0, depth=4)) is None, "greys of less than a byte: nobody has sent a crest so"
    dots = random.Random(4).randbytes(12 * 90)
    assert small.small(_png(90, 90, colour=3, depth=1, raw=b"".join(b"\0" + dots[y * 12:y * 12 + 12] for y in range(90)))) is None, "two colours in dots: it would not weigh less"


def test_the_name_of_its_author_and_its_colours_go_with_it() -> None:
    rnd = random.Random(2)
    whole = lambda *extra: _crest(150, 150, lambda _x, _y: (rnd.randrange(256), 1, 2, 255), *extra)  # noqa: E731
    made = small.small(whole((b"gAMA", b"\0\0\xb1\x8f"), (b"tEXt", b"Author\0Maria Perez"), (b"tEXt", b"Software\0Editor")))
    assert made and _parts(made)[b"gAMA"] == b"\0\0\xb1\x8f" and _parts(made)[b"tEXt"] == b"Author\0Maria Perez", "the program it was made with stays behind"
    assert list(_parts(made)) == [b"IHDR", b"gAMA", b"tEXt", b"PLTE", b"IDAT", b"IEND"], "what is said of the colours goes before them, as a PNG has it"
    assert small.small(whole((b"tEXt", b"Copyright\0" + b"x" * small.MOST_SAID))) is None, "one that says it at length has no small one"


def test_its_name_is_beside_the_other_and_only_a_crest_has_it() -> None:
    assert small_of("football/teams/33.png") == "football/teams/33.s.png" and small_of("football/leagues/39.png") == "football/leagues/39.s.png"
    assert [small_of(name) for name in ("football/players/7.png", "football/coachs/7.png", "flags/es.svg", "football/teams/33.jpg")] == [None] * 4


# --- the book -------------------------------------------------------------------------------------------------------------------------------

AT = 1_800_000_000


@pytest.fixture
def pages(tmp_path: Path) -> Iterator[book.Book]:
    it = book.Book(tmp_path / "book.sqlite")
    yield it
    it.close()


def _teams(*numbers: int) -> list[Address]:
    return [Address("teams", str(n)) for n in numbers]


def test_the_ones_that_never_came_go_first_and_in_their_order(pages: book.Book) -> None:
    assert pages.want(5, [Address("players", "9"), Address("players", "8")]) == 2 and pages.want(2, _teams(3, 4)) == 2
    assert pages.want(1, _teams(4)) == 0, "one that it knew, which now goes before"
    assert pages.want(4, _teams(4)) == 0, "and which never goes back"
    assert [d.address.key for d in pages.due(AT, 10)] == ["4", "3", "8", "9"] and [d.address.key for d in pages.due(AT, 1)] == ["4"]
    pages.here(_teams(4)[0], AT, file="football/teams/4.png", sha="a", size=2048, etag='"e"', modified=None)
    pages.without(Address("players", "8"), AT, "missing")
    assert [d.address.key for d in pages.due(AT, 10)] == ["3", "9"] and pages.waiting() == 2 and pages.waiting(4) == 1
    later = AT + book.AGAIN["teams"]
    assert [(d.address.key, d.state, d.etag) for d in pages.due(later, 10)][-1] == ("4", "here", '"e"'), "a week later, after the ones that never came"
    assert "8" not in [d.address.key for d in pages.due(later, 10)] and "8" in [d.address.key for d in pages.due(AT + book.AGAIN["players"], 10)]
    assert pages.summary()["teams"] == {"here": 1, "kib": 2, "waiting": 1}


def test_a_failure_waits_twice_as_much_each_time_and_takes_nothing_off(pages: book.Book) -> None:
    new, had = _teams(1, 2)
    pages.want(1, [new, had])
    pages.here(had, AT, file="football/teams/2.png", sha="a", size=1, etag=None, modified=None)
    at, waits = AT, []
    for _ in range(12):
        pages.failed(new, at, "ReadTimeout")
        pages.failed(had, at, "ReadTimeout")
        wait = next(s for s in range(0, 8 * book.DAY, 1800) if pages.due(at + s, 1))
        waits.append(wait // 3600)
        at += wait
    assert waits == [1, 2, 4, 8, 16, 32, 64, 128, 168, 168, 168, 168]
    assert {d.address.key: d.state for d in pages.due(at, 10)} == {"1": "failed", "2": "here"} and pages.words() == {"failed: ReadTimeout": 1, "here: ReadTimeout": 1}
    pages.same(had, at)
    assert pages.due(at, 10)[0].address == new and len(pages.due(at, 10)) == 1


def test_a_file_that_is_no_longer_there_is_asked_for_again_whole(pages: book.Book) -> None:
    pages.want(1, _teams(1, 2))
    for a in _teams(1, 2):
        pages.here(a, AT, file=f"football/teams/{a.key}.png", sha=a.key, size=1, etag='"e"', modified="x")
    assert pages.lost({"football/teams/1.png"}) == 1
    assert pages.due(AT, 10) == [book.Due(_teams(2)[0], "waiting", None, None, None, 0)]


# --- the pass -------------------------------------------------------------------------------------------------------------------------------


class Provider:
    """The provider's server, made of memory: what it has, what it was asked and with what."""

    def __init__(self) -> None:
        self.has: dict[str, Any] = {}
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.at = float(AT)
        self.starts: list[float] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url.host == address.HOST and request.url.scheme == "https" and request.method == "GET" and not request.url.query
        self.asked.append((request.url.path.lstrip("/"), dict(request.headers)))
        self.starts.append(self.at)
        self.at += 0.1
        what = self.has.get(request.url.path.lstrip("/"), 404)
        if isinstance(what, Exception):
            raise what
        if isinstance(what, int):
            return httpx.Response(what, content=b"<html>", headers={"content-type": "text/html"})
        if isinstance(what, httpx.Response):
            return what
        tag = f'"{zlib.crc32(what):x}"'
        if request.headers.get("if-none-match") == tag:
            return httpx.Response(304)
        return httpx.Response(200, content=what, headers={"etag": tag, "last-modified": "Thu, 01 Jan 2026 00:00:00 GMT", "content-type": "image/png"})

    def paths(self) -> list[str]:
        out = [path for path, _ in self.asked]
        self.asked.clear()
        return out


@pytest.fixture
def provider() -> Provider:
    return Provider()


Pass = Callable[..., mirror.Report]


@pytest.fixture
def one_pass(tmp_path: Path, provider: Provider) -> Pass:
    def run(*wants: tuple[int, list[Address]], after: float = 0, seconds: float = 600) -> mirror.Report:
        provider.at += after

        def sleep(s: float) -> None:
            provider.at += s

        with httpx.Client(transport=httpx.MockTransport(provider), follow_redirects=False, headers=mirror.HEADERS) as client:
            return mirror.run(tmp_path, iter(wants), client=client, max_seconds=seconds, clock=lambda: provider.at, sleep=sleep)

    return run


def _all_files(root: Path) -> set[str]:
    return {str(p.relative_to(root / "files")) for p in (root / "files").rglob("*") if p.is_file()}


def _files(root: Path) -> set[str]:
    """What came from the provider: the small crests are ours, and each has its own beside it."""
    there = _all_files(root)
    ours = {name for name in there if name.endswith(address.SMALL)}
    assert ours == {beside for name in there - ours if (beside := small_of(name))}, "one for each crest, and none without its crest"
    return there - ours


def test_a_pass_brings_what_is_missing_in_its_order_and_two_a_second(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    before = os.umask(0)  # as a container may have it
    try:
        _brings(tmp_path, provider, one_pass)
    finally:
        os.umask(before)


def _brings(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    provider.has = {"football/teams/33.png": _png(), "football/players/7.png": _jpeg(JFIF, TABLES, SIZE, SCAN), "football/players/8.png": _webp(_lossy(150, 150)), "flags/es.svg": FLAG,
                    "football/leagues/2.png": b"<html>"}  # fmt: skip
    done = one_pass((0, [Address("flags", "es"), Address("leagues", "2")]), (1, _teams(33, 34)), (5, [Address("players", "7"), Address("players", "8")]))
    assert provider.paths() == ["flags/es.svg", "football/leagues/2.png", "football/teams/33.png", "football/teams/34.png", "football/players/7.png", "football/players/8.png"]
    assert [round(b - a, 3) for a, b in zip(provider.starts, provider.starts[1:], strict=False)] == [0.5] * 5
    assert _files(tmp_path) == {"flags/es.svg", "football/teams/33.png", "football/players/7.jpg", "football/players/8.webp"}, "a JPEG and a WebP keep their own names"
    assert (done.new, done.asked, done.saved, done.missing, done.refused, done.failed, done.left, done.left_shown, done.error) == (6, 6, 4, 1, 1, 0, 0, 0, None)
    assert done.kinds["players"]["here"] == 2 and json.dumps(done.as_json())
    for file in (tmp_path / "files").rglob("*"):
        assert stat.S_IMODE(file.stat().st_mode) == (0o755 if file.is_dir() else 0o644), "the container that gives them out is nobody"
    assert not list((tmp_path / "new").iterdir())
    again = one_pass((1, _teams(33, 34)))
    assert again.asked == again.new == 0 and provider.paths() == [], "nothing is asked twice"


def test_when_its_time_comes_it_asks_only_whether_it_has_changed(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    provider.has["football/teams/33.png"] = _png()
    one_pass((1, _teams(33)))
    provider.asked.clear()
    before = (tmp_path / "files/football/teams/33.png").read_bytes()
    done = one_pass(after=book.AGAIN["teams"])
    (path, headers), = provider.asked
    assert path == "football/teams/33.png" and headers["if-none-match"].startswith('"') and headers["if-modified-since"] and (done.same, done.saved) == (1, 0)
    assert headers["user-agent"] == "PrediGol" and headers["accept-encoding"] == "identity"
    provider.has["football/teams/33.png"] = _jpeg(JFIF, TABLES, SIZE, SCAN)
    done = one_pass(after=book.AGAIN["teams"])
    assert done.saved == 1 and _files(tmp_path) == {"football/teams/33.jpg"}, "the new crest is a JPEG: the old one goes"
    assert (tmp_path / "files/football/teams/33.jpg").read_bytes() != before
    (tmp_path / "files/football/teams/33.jpg").unlink()
    provider.asked.clear()
    assert one_pass().saved == 1 and "if-none-match" not in provider.asked[0][1], "one that is lost is asked for whole, without waiting for its time"


def test_a_crest_brings_its_small_one_and_leaves_with_it(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    """UX-611: a club's and a competition's. A photo and a flag have none."""
    crest = _crest(150, 150, lambda x, y: RED if x < y else BLUE)
    provider.has = {"football/teams/33.png": crest, "football/teams/34.png": _png(), "football/leagues/39.png": crest, "football/players/7.png": crest, "flags/es.svg": FLAG}
    done = one_pass((0, [Address("flags", "es"), Address("leagues", "39")]), (1, [*_teams(33, 34), Address("players", "7")]))
    assert done.saved == 5 and (done.small, done.left_small) == (0, 0)
    assert _all_files(tmp_path) - _files(tmp_path) == {"football/leagues/39.s.png", "football/teams/33.s.png", "football/teams/34.s.png"}
    files = tmp_path / "files/football/teams"
    assert _seen((files / "33.s.png").read_bytes())[:2] == (64, 64) and (files / "34.s.png").read_bytes() == (files / "34.png").read_bytes(), "a tiny one is its own small one"
    assert stat.S_IMODE((files / "33.s.png").stat().st_mode) == 0o644 and not list((tmp_path / "new").iterdir())
    before = (files / "33.s.png").read_bytes()
    provider.has["football/teams/33.png"] = _crest(150, 150, lambda x, y: BLUE if x < y else RED)
    assert one_pass(after=book.AGAIN["teams"] + 1).saved == 1 and (files / "33.s.png").read_bytes() != before, "a new crest, a new small one"
    del provider.has["football/teams/33.png"]
    for _ in range(mirror.GONE_AFTER + 1):
        one_pass(after=8 * book.DAY)
    assert not (files / "33.png").exists() and not (files / "33.s.png").exists()


def test_the_small_ones_that_are_missing_are_written_before_anything_is_asked(tmp_path: Path, provider: Provider, one_pass: Pass, monkeypatch: pytest.MonkeyPatch) -> None:
    """The crests that were there before: as many in each pass as fit in its time, and one that is broken on the disk stops nothing."""
    crest = _crest(150, 150, lambda x, y: RED if x < y else BLUE)
    provider.has = {f"football/teams/{n}.png": crest for n in range(1, 6)}
    assert one_pass((1, _teams(1, 2, 3, 4, 5))).saved == 5
    files = tmp_path / "files/football/teams"
    for n in range(1, 6):
        (files / f"{n}.s.png").unlink()
    (files / "2.png").write_bytes(crest[:200])
    provider.asked.clear()
    shrink = mirror.Shelf.shrink

    def slow(shelf: mirror.Shelf, name: str) -> None:
        provider.at += mirror.SHRINKING / 3
        shrink(shelf, name)

    monkeypatch.setattr(mirror.Shelf, "shrink", slow)
    first, then = one_pass(), one_pass()
    assert [(done.small, done.left_small, done.error) for done in (first, then)] == [(3, 2, None), (2, 0, None)] and not provider.asked
    assert (files / "2.s.png").read_bytes() == crest[:200] and _seen((files / "5.s.png").read_bytes())[:2] == (64, 64)


@pytest.mark.parametrize("wrong", [ValueError, KeyError, IndexError, MemoryError, zlib.error, struct.error, picture.RefusedError])
def test_a_file_that_should_not_be_there_does_not_leave_the_shelf_without_its_new_pictures(
        tmp_path: Path, provider: Provider, one_pass: Pass, monkeypatch: pytest.MonkeyPatch, wrong: type[Exception]) -> None:
    """Whatever is wrong with what is on the disk (Seguridad, on #1330): its small one is the same picture, and the pass goes on to ask."""
    provider.has = {f"football/teams/{n}.png": _png() for n in (1, 2)}
    assert one_pass((1, _teams(1))).saved == 1
    files = tmp_path / "files/football/teams"
    (files / "1.s.png").unlink()

    def breaks(_body: bytes) -> bytes | None:
        raise wrong("no whole picture")

    monkeypatch.setattr(mirror, "small", breaks)
    done = one_pass((1, _teams(1, 2)))
    assert (done.small, done.error, done.saved) == (1, None, 1)
    assert (files / "1.s.png").read_bytes() == (files / "1.png").read_bytes() and (files / "2.png").exists()


def test_what_the_provider_no_longer_has_leaves_only_when_it_says_so_for_more_than_a_day(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    provider.has["football/players/7.png"] = _png()
    one_pass((3, [Address("players", "7")]))
    del provider.has["football/players/7.png"]
    started = provider.at + book.AGAIN["players"]
    one_pass(after=book.AGAIN["players"])
    while _files(tmp_path):
        assert provider.at < started + 3 * book.DAY
        one_pass(after=1800)
    assert provider.at - started > book.DAY and len(provider.paths()) == 1 + mirror.GONE_AFTER + 1
    assert one_pass(after=2 * book.DAY).asked == 0


@pytest.mark.parametrize("answer", [b"<html>We are working on it</html>", 500, 503, httpx.Response(302, headers={"location": "https://elsewhere.example/a.png"}), httpx.ReadTimeout("x"), bytes(3_000_000)])
def test_an_answer_that_is_not_a_picture_never_takes_off_the_one_there_is(tmp_path: Path, provider: Provider, one_pass: Pass, answer: Any) -> None:
    provider.has["football/teams/33.png"] = _png()
    one_pass((1, _teams(33)))
    before = (tmp_path / "files/football/teams/33.png").read_bytes()
    provider.has["football/teams/33.png"] = answer
    provider.paths()
    done = one_pass(after=book.AGAIN["teams"])
    assert provider.paths() == ["football/teams/33.png"] and done.saved == done.missing == 0 and done.refused + done.failed == 1
    assert (tmp_path / "files/football/teams/33.png").read_bytes() == before
    provider.has["football/teams/33.png"] = _png(seed=8)
    assert one_pass(after=book.FIRST_WAIT).saved == 1, "and it is asked again soon, not in a week"


def test_the_same_picture_for_too_many_is_a_picture_of_none(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    nobody = [Address("players", str(n)) for n in range(1, book.SAME_FOR + 1)]
    provider.has = {a.path: _png(seed=1) for a in nobody} | {"football/players/900.png": _png(seed=2), "football/players/901.png": _png(seed=1), "football/teams/1.png": _png(seed=1)}
    done = one_pass((3, [*nobody[:-1], Address("players", "900")]))
    assert len(_files(tmp_path)) == book.SAME_FOR and done.drawings == 0
    done = one_pass((3, nobody))
    assert _files(tmp_path) == {"football/players/900.png"} and done.drawings == book.SAME_FOR and done.kinds["players"] == {"drawing": book.SAME_FOR, "here": 1, "kib": 0}
    done = one_pass((3, [Address("players", "901"), *_teams(1)]))
    assert done.drawings == 2 and done.saved == 0 and _files(tmp_path) == {"football/players/900.png"}, "from then on it is known at once, whoever it is for"
    provider.has[nobody[0].path] = _png(seed=3)
    assert one_pass(after=book.AGAIN["players"]).saved == 1 and "football/players/1.png" in _files(tmp_path), "the day he has his own photo, it comes"


def test_a_drawing_that_is_known_is_never_shown(tmp_path: Path, provider: Provider, one_pass: Pass, monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(set(book.KNOWN)) == len(book.KNOWN) and all(re.fullmatch("[0-9a-f]{64}", sha) for sha in book.KNOWN)
    provider.has = {f"football/teams/{n}.png": _png(seed=n % 3) for n in range(1, 7)}
    assert one_pass((1, _teams(1, 2, 3))).saved == 3
    monkeypatch.setattr(book, "KNOWN", (hashlib.sha256(_png(seed=1)).hexdigest(),))  # somebody looked at it afterwards
    done = one_pass((1, _teams(4, 5, 6)))
    assert done.saved == 2 and done.drawings == 2, "the new one is not saved, and the one there was leaves"
    assert _files(tmp_path) == {f"football/teams/{n}.png" for n in (2, 3, 5, 6)}


@pytest.mark.parametrize(("status", "says", "rests"), [(429, "120", 120), (429, "5", 60), (429, "9999999", book.DAY), (403, "", mirror.REST), (429, "Wed, 21 Oct 2026 07:28:00 GMT", mirror.REST)])
def test_the_first_too_many_ends_the_pass_and_it_rests(provider: Provider, one_pass: Pass, status: int, says: str, rests: int) -> None:
    provider.has = {"football/teams/1.png": _png(), "football/teams/2.png": httpx.Response(status, headers={"retry-after": says} if says else {}), "football/teams/3.png": _png()}
    done = one_pass((1, _teams(1, 2, 3)))
    assert provider.paths() == ["football/teams/1.png", "football/teams/2.png"] and str(status) in (done.error or "") and done.left == 2
    provider.has["football/teams/2.png"] = _png()
    early = one_pass(after=rests - 30)
    assert early.asked == 0 and early.resting and early.error is None and provider.paths() == [], "said once: it is not a failure of every half hour"
    late = one_pass(after=40)
    assert late.saved == 2 and not late.resting


def test_a_provider_that_does_not_answer_is_left_alone(provider: Provider, one_pass: Pass) -> None:
    teams = _teams(*range(1, 40))
    provider.has = {a.path: httpx.ConnectError("no route") for a in teams}
    done = one_pass((1, teams))
    assert done.asked == done.failed == mirror.SILENCE and "ConnectError" in (done.error or "")
    provider.has |= {a.path: _png(seed=int(a.key)) for a in teams if int(a.key) % 5 == 0}
    assert one_pass(after=book.LAST_WAIT).asked == len(teams), "some answer: the ones that do not are theirs alone"


def test_a_pass_ends_when_its_time_is_over_and_the_next_goes_on(provider: Provider, one_pass: Pass) -> None:
    teams = _teams(*range(1, 31))
    provider.has = {a.path: _png(seed=int(a.key)) for a in teams}
    first, second = one_pass((1, teams), seconds=5), one_pass(seconds=60)
    assert (first.asked, first.left, first.error) == (10, 20, None) and (second.asked, second.left) == (20, 0) and len(set(provider.paths())) == 30


def test_nothing_is_written_when_there_is_little_disk_left(provider: Provider, one_pass: Pass, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "disk_usage", lambda _root: SimpleNamespace(free=mirror.FREE - 1))
    done = one_pass((1, _teams(1)))
    assert provider.paths() == [] and "disco" in (done.error or "") and done.left == 1


def test_what_a_cut_pass_left_half_written_is_never_given_out(tmp_path: Path, provider: Provider, one_pass: Pass) -> None:
    one_pass()
    (tmp_path / "new" / "teams-1").write_bytes(b"medio")
    one_pass()
    assert not list((tmp_path / "new").iterdir()) and _files(tmp_path) == set()


def test_the_addresses_are_read_before_anything_is_asked_and_the_database_is_let_go() -> None:
    steps: list[str] = []

    class Rows:
        def __enter__(self) -> Rows:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def execute(self, query: str) -> list[tuple[str | None]]:
            steps.append(query)
            return [("https://media.api-sports.io/football/teams/33.png",), (None,), ("https://elsewhere.example/x.png",)]

    @contextmanager
    def connect() -> Iterator[Any]:
        yield SimpleNamespace(cursor=lambda name: Rows())
        steps.append("closed")

    got = [(turn, list(addresses)) for turn, addresses in mirror.wanted(connect)]  # type: ignore[arg-type]
    assert got == [(turn, _teams(33)) for turn, _ in mirror.TURNS] and steps == [*(q for _, q in mirror.TURNS), "closed"]
    assert [turn for turn, _ in mirror.TURNS] == sorted({turn for turn, _ in mirror.TURNS}) and mirror.TURNS[-1][0] == mirror.SHOWN + 1
    assert not [q for _, q in mirror.TURNS if any(word in q.upper() for word in ("UPDATE ", "INSERT ", "DELETE "))]


# --- the switch, the script and the worker ----------------------------------------------------------------------------------------------------


def test_it_is_off_unless_said_and_needs_a_folder() -> None:
    assert not mirror.on({}) and not mirror.on({mirror.SWITCH: "0"}) and not mirror.on({mirror.SWITCH: "maybe"})
    assert all(mirror.on({mirror.SWITCH: w}) for w in ("1", "on", " TRUE ", "yes"))
    assert mirror.folder({}) is None and mirror.folder({mirror.FOLDER: " "}) is None and mirror.folder({mirror.FOLDER: "/x"}) == Path("/x")


class _Ledger:
    rows: ClassVar[list[dict[str, Any]]] = []

    def __init__(self, conn: object) -> None:
        pass

    def open(self, job_type: str, *, params: dict[str, Any], scheduled_for: object) -> int:
        _Ledger.rows.append({"job": job_type, "params": params, "from": scheduled_for})
        return 1

    def close(self, run_id: int, counters: Any) -> None:
        _Ledger.rows[-1] |= {"status": counters.status, "rows": counters.rows_inserted}


@pytest.fixture
def script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    from scripts import capture_odds, image_mirror

    from fbi.ingestion import ledger

    _Ledger.rows = []
    monkeypatch.setattr(ledger, "RunLedger", _Ledger)
    monkeypatch.setattr(capture_odds, "_connect", lambda: contextmanager(lambda: iter([None]))())
    monkeypatch.setenv(mirror.SWITCH, "1")
    monkeypatch.setenv(mirror.FOLDER, str(tmp_path))
    return image_mirror


def _said(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    said: dict[str, Any] = json.loads(capsys.readouterr().out)
    return said


def test_the_script_writes_its_row_when_it_asked_for_something(script: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    done = mirror.Report()
    monkeypatch.setattr(mirror, "run", lambda *_a, **_k: done)
    assert script.run_once() == 0 and _Ledger.rows == [] and _said(capsys)["asked"] == 0
    done.asked, done.saved, done.left = 4, 3, 9
    assert script.run_once() == 0 and _said(capsys)["saved"] == 3
    assert _Ledger.rows[0] | {"from": 0, "params": 0} == {"job": "image_mirror", "status": "completed", "rows": 3, "from": 0, "params": 0} and _Ledger.rows[0]["params"]["left"] == 9
    done.error = "el proveedor pide parar (429)"
    assert script.run_once() == 1 and _Ledger.rows[1]["status"] == "partial" and _said(capsys)["error"] == done.error

    def breaks(*_a: object, **_k: object) -> mirror.Report:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(mirror, "run", breaks)
    assert script.run_once() == 1 and "No space left" in _said(capsys)["error"] and _Ledger.rows[2]["status"] == "failed"


def test_a_load_by_hand_goes_faster_and_never_too_fast(script: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    paces: list[tuple[float, float]] = []

    def run(*_a: object, max_seconds: float, per_second: float) -> mirror.Report:
        paces.append((max_seconds, per_second))
        return mirror.Report()

    monkeypatch.setattr(mirror, "run", run)
    monkeypatch.setattr(script, "cap_memory", lambda _mib: None)
    for words in ([], ["--per-second", "4", "--max-seconds", "60"], ["--per-second", "500"]):
        assert script.main(["run", *words]) == 0 and _said(capsys)["asked"] == 0
    assert paces == [(mirror.MAX_SECONDS, 2.0), (60.0, 4.0), (mirror.MAX_SECONDS, 5.0)]


def test_the_script_says_why_it_did_nothing(script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(mirror, "run", lambda *_a, **_k: pytest.fail("nothing runs"))
    with mirror.alone(tmp_path) as mine:
        assert mine and script.run_once() == 0 and _said(capsys) == {"skipped": "ya_hay_una_pasada"}
    monkeypatch.setenv(mirror.SWITCH, "0")
    assert script.run_once() == 2 and _said(capsys)["skipped"] == "interruptor_apagado"
    monkeypatch.setenv(mirror.SWITCH, "1")
    monkeypatch.delenv(mirror.FOLDER)
    assert script.run_once() == 2 and _said(capsys)["skipped"] == "sin_carpeta" and script.main(["status"]) == 2


def test_the_script_says_how_it_goes(script: Any, one_pass: Pass, provider: Provider, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["status"]) == 2 and _said(capsys)["skipped"] == "sin_carpeta", "no pass yet"
    provider.has["football/teams/1.png"] = _png()
    one_pass((1, _teams(1, 2)), (5, [Address("players", "3")]), seconds=0.9)
    assert script.main(["status"]) == 0
    assert _said(capsys) == {"on": True, "left_shown": 0, "left": 1, "kinds": {"players": {"waiting": 1}, "teams": {"here": 1, "kib": 0, "missing": 1}}, "words": {}}


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    from apps.worker import scheduler

    monkeypatch.setenv(mirror.SWITCH, "1")
    monkeypatch.setenv(mirror.FOLDER, str(tmp_path))
    return scheduler


def test_the_worker_only_starts_a_process_with_its_cap(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    calls: list[tuple[list[str], dict[str, Any]]] = []

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kw))
        return subprocess.CompletedProcess(args, 0, "{}\n", "")

    monkeypatch.setattr(worker.subprocess, "run", run)
    monkeypatch.setattr(worker, "_connect", lambda: pytest.fail("nothing is written down when there is no room"))
    monkeypatch.setattr(job, "headroom_mib", lambda: 10.0)
    worker._image_mirror_now()
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    monkeypatch.setenv(mirror.SWITCH, "0")
    worker._image_mirror_now()
    monkeypatch.setenv(mirror.SWITCH, "1")
    folder = os.environ[mirror.FOLDER]
    monkeypatch.delenv(mirror.FOLDER)
    worker._image_mirror_now()
    assert calls == []
    monkeypatch.setenv(mirror.FOLDER, folder)
    worker._image_mirror_now()
    (args, kw), = calls
    assert args[1:] == ["-m", "scripts.image_mirror", "run", "--max-memory-mib", str(worker.IMAGE_MIRROR_MEMORY_MIB)]
    assert kw["env"]["MALLOC_ARENA_MAX"] == "2" and kw["timeout"] == worker.IMAGE_MIRROR_TIMEOUT

    def overruns(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(args, kw["timeout"])

    monkeypatch.setattr(worker.subprocess, "run", overruns)
    worker._image_mirror_now()  # it never breaks the worker


def test_a_pass_ends_before_the_worker_loses_patience_and_before_the_next_one(worker: Any) -> None:
    assert mirror.MAX_SECONDS + 2 * mirror.TIMEOUT < worker.IMAGE_MIRROR_TIMEOUT < timeout_for(mirror.JOB).total_seconds() <= mirror.EVERY_MINUTES * 60
    assert mirror.JOB in worker.WORKER_JOB_TYPES
