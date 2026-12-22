"""The test files of one of the parts the CI splits the backend's suite in (CI-023).

    python scripts/ci_part.py 1 4        # the files of part 1 of 4, one per line, for pytest

The whole suite took 23 to 39 minutes on one GitHub machine, twice for every change that reaches production: in its pull request and again on
``main``, where the automatic deploy waits for it. The same tests, in four machines at once, take what the slowest of the four takes.

Every ``test_*.py`` under ``tests`` is in exactly one part, always the same one while the files do not change: the largest first, each to the part
with the least work so far. The work of a file is its size - a file of ``tests/integration`` counts four times, it clones a database of its own - and
part 1 starts with the share of the ``serial`` files, which only it runs, one after the other. Nothing is chosen, skipped or repeated: a test asks
that the parts together are the suite (``tests/unit/test_ci_part.py``).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
INTEGRATION_WORK: Final = 4
SERIAL_SHARE: Final = 0.10
"""What the ``serial`` step takes of the whole: 139 of 1,624 seconds on 22-dec-2026."""


def files(root: Path = ROOT) -> list[Path]:
    """Every file pytest collects under ``tests``, relative to the backend's folder."""
    return sorted(p.relative_to(root) for p in (root / "tests").rglob("test_*.py"))


def work(file: Path, root: Path = ROOT) -> int:
    return (root / file).stat().st_size * (INTEGRATION_WORK if "integration" in file.parts else 1)


def split(parts: int, root: Path = ROOT) -> list[list[Path]]:
    """The suite in ``parts`` parts of about the same work."""
    sized = sorted(((work(f, root), f) for f in files(root)), key=lambda x: (-x[0], x[1]))
    out: list[list[Path]] = [[] for _ in range(parts)]
    load = [0.0] * parts
    load[0] = SERIAL_SHARE * sum(w for w, _ in sized)
    for weight, file in sized:
        least = min(range(parts), key=lambda i: (load[i], i))
        out[least].append(file)
        load[least] += weight
    return [sorted(p) for p in out]


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not all(a.isdigit() for a in argv) or not 1 <= int(argv[0]) <= int(argv[1]):
        print("usage: python scripts/ci_part.py PART PARTS", file=sys.stderr)
        return 2
    part, parts = (int(a) for a in argv)
    print("\n".join(str(f) for f in split(parts)[part - 1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
