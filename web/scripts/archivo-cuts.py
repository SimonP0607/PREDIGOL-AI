"""The two cuts of Archivo that are not as wide as the rest (UX-370): the names of the teams, a step narrower (92 %), and the big
title of a screen, a step wider (118 %).

The package's file with every width weighs 90 KB (86 more for the letters of Eastern Europe) and every first visit paid for it.
Its file with the normal width weighs 35, and draws all the rest; these cuts, some 15 KB each, arrive only where they are used.
Run it again after updating @fontsource-variable/archivo, or when src/styles.css asks for another width or weight:

    pip install fonttools brotli
    python3 scripts/archivo-cuts.py
"""

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

WEB = Path(__file__).parents[1]
PACKAGE = WEB / "node_modules/@fontsource-variable/archivo/files"
OUT = WEB / "src/assets/fonts"
CUTS = {"narrow-500": (92, 500), "narrow-700": (92, 700), "wide-800": (118, 800)}

for letters in ("latin", "latin-ext", "vietnamese"):
    for name, (width, weight) in CUTS.items():
        font = instancer.instantiateVariableFont(
            TTFont(PACKAGE / f"archivo-{letters}-wdth-normal.woff2", recalcTimestamp=False), {"wdth": width, "wght": weight}
        )
        font.flavor = "woff2"
        font.save(OUT / f"archivo-{letters}-{name}.woff2")
