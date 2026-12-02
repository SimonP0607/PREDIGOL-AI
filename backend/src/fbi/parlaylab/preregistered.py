"""The first pre-registered hypotheses of the parlay laboratory (``parlay-lab-patterns-v1``): pure, no fbi import.

Each is written BEFORE any combination of the laboratory has been settled, from the questions of the plan (how many selections, which odds, which
markets) and from the pending proposals of the research pipeline that point at the same weakness. They are registered once by the worker (the key is
unique: a hypothesis already registered is never rewritten) and only the combinations known afterwards count for them. They are not claims: each is a
question with the direction in which the laboratory expects the answer, and most will probably not be sustained.

``optimism`` is the joint probability the generator gave minus what happened (1 if the combination paid, else 0): positive means the generator was
too hopeful. The control hypothesis ``control_mas_selecciones_aciertan_menos`` states the obvious (more selections pay less often): if the machinery
cannot sustain that with enough clusters it is not ready to be trusted with anything subtler.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Final

ELIGIBLE: Final = {"eligible": True}

PREREGISTERED: Final[tuple[dict[str, Any], ...]] = (
    {"key": "control_mas_selecciones_aciertan_menos", "title": "Control: 3 selecciones aciertan menos que 2",
     "statement": "Las combinaciones elegibles de 3 selecciones aciertan con menor frecuencia que las de 2 (control del método, esperable por construcción).",
     "metric": "hit_rate", "direction": "less", "group": {**ELIGIBLE, "n_legs": 3}, "baseline": {**ELIGIBLE, "n_legs": 2}, "related": []},
    {"key": "optimismo_crece_con_las_selecciones", "title": "El optimismo de la probabilidad conjunta crece con el número de selecciones",
     "statement": "En las combinaciones elegibles de 4 o más selecciones la probabilidad conjunta del generador supera más a lo observado que en las de 2.",
     "metric": "optimism", "direction": "greater", "group": {**ELIGIBLE, "n_legs_gte": 4}, "baseline": {**ELIGIBLE, "n_legs": 2}, "related": []},
    {"key": "optimismo_en_cuotas_combinadas_altas", "title": "Las cuotas combinadas muy altas son las más optimistas",
     "statement": "Las combinaciones elegibles con cuota combinada de 25 o más tienen más optimismo que las de 2,5 a 5.",
     "metric": "optimism", "direction": "greater", "group": {**ELIGIBLE, "band": "ge25"}, "baseline": {**ELIGIBLE, "band": "2_5_to_5"}, "related": []},
    {"key": "mismo_partido_difiere_de_partidos_distintos", "title": "Combinar selecciones del mismo partido cambia la fiabilidad de la conjunta",
     "statement": "El optimismo de las combinaciones elegibles de selecciones del mismo partido difiere del de las de partidos distintos.",
     "metric": "optimism", "direction": "different", "group": {**ELIGIBLE, "structure": "same_match"}, "baseline": {**ELIGIBLE, "structure": "distinct"},
     "related": ["proposal:462"]},
    {"key": "multidia_difiere_del_mismo_dia", "title": "Las combinaciones multidía difieren de las del mismo día",
     "statement": "La frecuencia de acierto de las combinaciones elegibles multidía difiere de la de las del mismo día.",
     "metric": "hit_rate", "direction": "different", "group": {**ELIGIBLE, "scope": "multiday"}, "baseline": {**ELIGIBLE, "scope": "same_day"}, "related": []},
    {"key": "elegibles_menos_optimistas_que_exploratorias", "title": "Las reglas de elegibilidad reducen el optimismo",
     "statement": "Las combinaciones elegibles tienen menos optimismo que las exploratorias (que no cumplen todas las reglas).",
     "metric": "optimism", "direction": "less", "group": {"eligible": True}, "baseline": {"eligible": False}, "related": []},
    {"key": "ambos_marcan_optimista", "title": "Las selecciones de Ambos marcan inflan la conjunta",
     "statement": "Las combinaciones elegibles con una selección de Ambos marcan tienen más optimismo que las que no la llevan.",
     "metric": "optimism", "direction": "greater", "group": {**ELIGIBLE, "has_market": "BTTS"}, "baseline": {**ELIGIBLE, "lacks_market": "BTTS"},
     "related": ["proposal:535", "proposal:559"]},
    {"key": "handicap_asiatico_optimista", "title": "Las selecciones de hándicap asiático inflan la conjunta",
     "statement": "Las combinaciones elegibles con una selección de hándicap asiático tienen más optimismo que las que no la llevan.",
     "metric": "optimism", "direction": "greater", "group": {**ELIGIBLE, "has_market": "AH"}, "baseline": {**ELIGIBLE, "lacks_market": "AH"},
     "related": ["proposal:144", "proposal:462", "proposal:570"]},
    {"key": "goles_totales_optimista", "title": "Las selecciones de goles totales inflan la conjunta",
     "statement": "Las combinaciones elegibles con una selección de goles totales (más/menos) tienen más optimismo que las que no la llevan.",
     "metric": "optimism", "direction": "greater", "group": {**ELIGIBLE, "has_market": "OU"}, "baseline": {**ELIGIBLE, "lacks_market": "OU"},
     "related": ["proposal:144", "proposal:535", "proposal:559", "proposal:570"]},
    {"key": "retorno_hipotetico_elegibles_difiere", "title": "El retorno hipotético de las elegibles difiere del de las exploratorias",
     "statement": "El retorno hipotético por unidad nominal de las combinaciones elegibles difiere del de las exploratorias (sin ninguna consecuencia sobre D8).",
     "metric": "roi", "direction": "different", "group": {"eligible": True}, "baseline": {"eligible": False}, "related": []},
)


def definition_sha(item: dict[str, Any]) -> str:
    """The hash of the part of a hypothesis that defines it (not its title or statement): the same definition always has the same hash."""
    core = {k: item[k] for k in ("key", "metric", "direction", "group", "baseline")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


__all__ = ["PREREGISTERED", "definition_sha"]
