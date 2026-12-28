#!/usr/bin/env python3
"""Dos PR abiertas no pueden traer dos migraciones con el mismo número (CI-028).

Git no ve ese choque, porque los ficheros se llaman distinto: las dos pasan su CI, las dos se fusionan, y `main` se queda con dos cabezas de Alembic, en rojo y
sin poder desplegar. El 27-dic-2026 estuvo a punto de pasar con la 0209 (el bot de los lectores y las carreras de los jugadores).

Falla la PR más nueva: la otra llegó antes y ya tiene ese número. También falla una que repite un número que `main` ya tiene. Si es la otra la más nueva, solo avisa.
Una rama que ya contiene a la otra (las PR apiladas) no choca con ella, aunque le haya cambiado el número: cuando entre, entra con las dos.

Entrada (variables de entorno): GH_REPO, PR_NUMBER y GH_TOKEN, que lee `gh`. Lo que ve del checkout es la PR ya mezclada con su base.
Si GitHub no contesta, avisa y no frena a nadie: el CI de la fusión lo vería igual, solo que más tarde.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

VERSIONS = "backend/migrations/versions"
FILE = re.compile(rf"^{VERSIONS}/(?P<num>\d{{4}})_[A-Za-z0-9_]+\.py$")


def migrations(paths: Iterable[str]) -> dict[str, set[str]]:
    """Número -> los ficheros que lo llevan."""
    out: dict[str, set[str]] = {}
    for path in paths:
        if m := FILE.match(path):
            out.setdefault(m["num"], set()).add(path.rsplit("/", 1)[1])
    return out


def repeated(here: Mapping[str, set[str]]) -> list[str]:
    """Los números que, mezclada con su base, la PR deja en dos ficheros."""
    return [f"La migración {num} está dos veces: {' y '.join(sorted(files))}. Una ya está en la rama de destino: la tuya pasa al siguiente número libre."
            for num, files in sorted(here.items()) if len(files) > 1]


def clashes(mine: Mapping[str, set[str]], others: Mapping[int, Mapping[str, set[str]]], number: int) -> tuple[list[str], list[str]]:
    """(errores, avisos): los números de esta PR que otra abierta lleva en un fichero con otro nombre."""
    errors, warnings = [], []
    for num in sorted(mine):
        same = {other: theirs[num] for other, theirs in others.items() if other != number and num in theirs and not mine[num] & theirs[num]}
        for before in (True, False):  # las ramas apiladas traen el mismo fichero: se dicen juntas
            who = sorted(other for other in same if (other < number) is before)
            if not who:
                continue
            files = ", ".join(sorted(set().union(*(same[other] for other in who))))
            what = f"a migración {num} también la trae {', '.join(f'#{other}' for other in who)} ({files})"
            if before:
                errors.append(f"L{what}, de antes. Trae esa rama o espera a que esté en main, y pon la tuya detrás. Si esa PR ya no va a entrar, ciérrala.")
            else:
                warnings.append(f"Ojo: l{what}, de después: es quien tiene que cambiar la suya.")
    return errors, warnings


def _api(*args: str) -> str:
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60, check=True).stdout


def _gh(path: str) -> list[dict[str, object]]:
    return [item for page in json.loads(_api("--paginate", "--slurp", path)) for item in page]


def _added(repo: str, number: int) -> dict[str, set[str]]:
    return migrations(str(f["filename"]) for f in _gh(f"repos/{repo}/pulls/{number}/files?per_page=100") if f["status"] in ("added", "renamed"))


def _stacked(repo: str, theirs: str, mine: str) -> bool:
    """¿Una de las dos ramas contiene entera a la otra?"""
    return "0" in _api(f"repos/{repo}/compare/{theirs}...{mine}", "--jq", '"\\(.ahead_by) \\(.behind_by)"').split()


def main() -> int:
    errors = repeated(migrations(f"{VERSIONS}/{p.name}" for p in Path(VERSIONS).glob("*.py")))
    warnings: list[str] = []
    try:
        repo, number = os.environ["GH_REPO"], int(os.environ["PR_NUMBER"])
        mine = _added(repo, number)
        if mine:
            heads = {int(str(pr["number"])): str(pr["head"]["sha"])  # type: ignore[index]
                     for pr in _gh(f"repos/{repo}/pulls?state=open&per_page=100") if not str(pr["head"]["ref"]).startswith("dependabot/")}  # type: ignore[index]
            others = {pr: _added(repo, pr) for pr in heads if pr != number}
            others = {pr: theirs for pr, theirs in others.items() if set(theirs) & set(mine) and not _stacked(repo, heads[pr], heads[number])}
            more, warnings = clashes(mine, others, number)
            errors += more
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
        warnings.append(f"No se pudo mirar qué migraciones traen las demás PR ({type(exc).__name__}): comprueba a mano que tu número no lo lleve otra.")
    for w in warnings:
        print(f"::warning::{w}")
    for e in errors:
        print(f"::error::{e}")
    if not errors:
        print("Migraciones: ningún número repetido.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
