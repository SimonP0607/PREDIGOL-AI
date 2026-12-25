"""IA-543 (the owner's fourth axis): the provider's reason of an absence, in the reader's words.

The provider writes why a player is out in English and in a few shapes - a part of the body and «Injury» («Ankle Injury», «Knee Injury
- ACL»), what happened to the part («Sprained Ankle», «Achilles Tendon Problems», «Broken Leg») or a phrase («Knock», «Jumpers Knee»,
«Yellow Cards», «Inactive»). The page of a match and of a player already shows it in the reader's language
(``web/src/product/shared/injury.ts``, UX-342 and UX-410, by the owner's decision of 21-dic-2026: the reason of an absence is shown as
the data provider gives it). This module is that same reading for the chronicle: the same tables and the same words
(``tests/unit/test_absence_words_ia543.py`` holds the two together), so a chronicle and the page beside it never tell one absence in
two ways, and the chronicle no longer depends on how a model translates «Jumpers Knee».

Why: the reasons a model has no Spanish for were lost or shown half in English. In the laboratory samples of 23-dic-2026 (100 real
matches, written twice) a sentence was refused 42 times for calling an injury what the code had read as «other» - «Onana está de
baja por una lesión en el rótula (jumpers knee)» - and others were shown as «…por un problema de jumpers knee» or «…por una herida
(wound)». In thirteen days of packets (24-dic-2026, 941 named absences) 110 carried one of those reasons: «Wound» 39, «Jumpers Knee»
30, «Muscle Bruise» 20, «Broken …» 18 and «Concussion» 3 - 83 of them in League One (England), whose matches of 26-dic had them in
12 of 12. Measured before and after on those matches and two of the Championship (LAB, 24-dic-2026): with today's instruction 4 of
the 14 chronicles were refused whole and 17 sentences told an absence; with this reading, 3 and 28, none refused for the reason and
none with the provider's English (``backend/docs/owner/IA_543_LOS_MOTIVOS_DE_UNA_BAJA.md``).

``read``   what the provider's text says, without guessing: a phrase it knows, parts of the body in a shape, or nothing
``label``  the page's label in Spanish and in English («Lesión de tobillo», "Ankle injury")
``said``   the cause as a sentence tells it, with its preposition («por una lesión de tobillo», "with an ankle injury"); None for a
           reason that names no cause («Inactive») and for one this module does not read
``kind``   injury | suspension | illness | fitness | other, or None for a reason it does not read - what a sentence may call it
           (``fbi.narrative.job``: a sentence never calls an injury what the reason does not)

Pure: no database, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Final

PARTS: Final[dict[str, str]] = {
    "ankle": "ankle", "foot": "foot", "heel": "heel", "hip": "hip", "knee": "knee", "groin": "groin", "thigh": "thigh",
    "hamstring": "hamstring", "hamstring muscle": "hamstring", "calf": "calf", "shin": "shin", "back": "back", "shoulder": "shoulder",
    "head": "head", "neck": "neck", "chest": "chest", "achilles tendon": "achilles", "achilles": "achilles", "wrist": "wrist",
    "hand": "hand", "finger": "finger", "arm": "arm", "elbow": "elbow", "toe": "toe", "leg": "leg", "rib": "rib", "ribs": "rib",
    "face": "face", "facial": "face", "abdominal": "abdominal", "adductor": "adductor", "gluteal": "gluteal",
    "lower back": "lowerBack", "collarbone": "collarbone", "nose": "nose", "fibula": "fibula", "calfbone": "fibula",
    "shinbone": "tibia", "jawbone": "jaw", "jaw": "jaw", "pelvis": "pelvis",
}
"""The provider's word for a part of the body -> its key (the page's ``PARTS``)."""

PART_SAID: Final[dict[str, tuple[str, str, str]]] = {
    "ankle": ("tobillo", "el tobillo", "ankle"), "foot": ("pie", "el pie", "foot"), "heel": ("talón", "el talón", "heel"),
    "hip": ("cadera", "la cadera", "hip"), "knee": ("rodilla", "la rodilla", "knee"), "groin": ("ingle", "la ingle", "groin"),
    "thigh": ("muslo", "el muslo", "thigh"), "hamstring": ("isquiotibiales", "los isquiotibiales", "hamstring"),
    "calf": ("gemelo", "el gemelo", "calf"), "shin": ("espinilla", "la espinilla", "shin"), "back": ("espalda", "la espalda", "back"),
    "lowerBack": ("zona lumbar", "la zona lumbar", "lower back"), "shoulder": ("hombro", "el hombro", "shoulder"),
    "head": ("cabeza", "la cabeza", "head"), "neck": ("cuello", "el cuello", "neck"), "chest": ("pecho", "el pecho", "chest"),
    "achilles": ("tendón de Aquiles", "el tendón de Aquiles", "Achilles tendon"), "wrist": ("muñeca", "la muñeca", "wrist"),
    "hand": ("mano", "la mano", "hand"), "finger": ("dedo de la mano", "un dedo de la mano", "finger"), "arm": ("brazo", "el brazo", "arm"),
    "elbow": ("codo", "el codo", "elbow"), "toe": ("dedo del pie", "un dedo del pie", "toe"), "leg": ("pierna", "la pierna", "leg"),
    "rib": ("costilla", "las costillas", "rib"), "face": ("cara", "la cara", "face"), "abdominal": ("abdomen", "el abdomen", "abdominal"),
    "adductor": ("aductor", "el aductor", "adductor"), "gluteal": ("glúteo", "el glúteo", "gluteal"),
    "collarbone": ("clavícula", "la clavícula", "collarbone"), "nose": ("nariz", "la nariz", "nose"), "fibula": ("peroné", "el peroné", "fibula"),
    "tibia": ("tibia", "la tibia", "shinbone"), "jaw": ("mandíbula", "la mandíbula", "jaw"), "pelvis": ("pelvis", "la pelvis", "pelvis"),
}
"""A part's key -> its Spanish name bare («Lesión de tobillo»), its Spanish name with its article («Esguince en el tobillo») and
its English name: the page's ``matchsheets.injury.part.*`` and ``matchsheets.injury.at.*``."""

WORDS: Final[dict[str, str]] = {
    "injury": "injury", "injured": "injury", "injured doubtful": "doubtful", "muscle injury": "muscle", "muscular injury": "muscle",
    "muscle bruise": "muscleBruise", "contusion": "contusion", "knock": "knock", "dead leg": "deadLeg", "gashed leg": "gashedLeg",
    "wound": "wound", "lower-body injury": "lowerBody", "face injury": "facial", "facial injury": "facial",
    "abdominal injury": "abdominalInjury", "achilles injury": "achillesInjury", "achilles tendon injury": "achillesInjury",
    "lower back injury": "lumbar", "finger injury": "finger", "toe injury": "toe", "rib injury": "ribs", "ribs injury": "ribs",
    "eye injury": "eye", "tooth injury": "tooth", "acl knee injury": "acl", "lcl knee injury": "lcl", "mcl knee injury": "mcl",
    "cruciate ligament rupture": "cruciate", "jumpers knee": "jumpersKnee", "jumper's knee": "jumpersKnee", "concussion": "concussion",
    "hernia": "hernia", "tendonitis": "tendonitis", "tendon irritation": "tendon", "surgery": "surgery", "operation": "surgery",
    "illness": "illness", "sick": "illness", "virus": "virus", "appendicitis": "appendicitis", "tonsillitis": "tonsillitis",
    "stomach disorder": "stomach", "health problems": "health", "medical condition": "medical", "yellow card": "yellowCards",
    "yellow cards": "yellowCards", "red card": "redCard", "red card suspended": "redCard", "suspended": "suspended",
    "suspension": "suspended", "personal reasons": "personal", "disciplinary reasons": "disciplinary", "doping": "doping",
    "escape clause": "contract", "coach's decision": "coach", "fitness": "fitness", "lack of fitness": "fitness",
    "lacking match fitness": "fitness", "rest": "rest", "inactive": "inactive", "international duty": "nationalTeam",
    "national selection": "nationalTeam", "loan agreement": "loan", "transfer negotiations": "transfer", "unknown": "unknown",
}
"""The provider's whole phrase -> its key (the page's ``WORDS``)."""

WORD_SAID: Final[dict[str, tuple[str, str]]] = {
    "injury": ("Lesión", "Injury"), "doubtful": ("Lesión, en duda", "Injured, doubtful"), "muscle": ("Lesión muscular", "Muscle injury"),
    "muscleBruise": ("Contusión muscular", "Muscle bruise"), "contusion": ("Contusión", "Contusion"), "knock": ("Golpe", "Knock"),
    "deadLeg": ("Contusión en el muslo", "Dead leg"), "gashedLeg": ("Corte en la pierna", "Gashed leg"), "wound": ("Herida", "Wound"),
    "lowerBody": ("Lesión en el tren inferior", "Lower-body injury"),
    "acl": ("Lesión del ligamento cruzado anterior", "ACL knee injury"),
    "lcl": ("Lesión del ligamento lateral externo de la rodilla", "LCL knee injury"),
    "mcl": ("Lesión del ligamento lateral interno de la rodilla", "MCL knee injury"),
    "cruciate": ("Rotura del ligamento cruzado", "Cruciate ligament rupture"), "jumpersKnee": ("Tendinitis rotuliana", "Jumper's knee"),
    "concussion": ("Conmoción cerebral", "Concussion"), "hernia": ("Hernia", "Hernia"), "tendonitis": ("Tendinitis", "Tendonitis"),
    "tendon": ("Irritación del tendón", "Tendon irritation"), "surgery": ("Operación", "Surgery"), "illness": ("Enfermedad", "Illness"),
    "virus": ("Virus", "Virus"), "appendicitis": ("Apendicitis", "Appendicitis"), "tonsillitis": ("Amigdalitis", "Tonsillitis"),
    "stomach": ("Trastorno estomacal", "Stomach disorder"), "health": ("Problemas de salud", "Health problems"),
    "medical": ("Problema médico", "Medical condition"), "yellowCards": ("Sanción por amarillas", "Yellow card suspension"),
    "redCard": ("Sanción por roja", "Red card suspension"), "suspended": ("Sancionado", "Suspended"),
    "personal": ("Motivos personales", "Personal reasons"), "coach": ("Decisión técnica", "Coach's decision"),
    "fitness": ("Falta de forma física", "Lack of fitness"), "rest": ("Descanso", "Rest"), "inactive": ("Inactivo", "Inactive"),
    "nationalTeam": ("Con su selección", "With his national team"), "loan": ("Acuerdo de cesión", "Loan agreement"),
    "transfer": ("Negociaciones de traspaso", "Transfer negotiations"), "unknown": ("Motivo sin especificar", "Reason not given"),
    "facial": ("Lesión facial", "Facial injury"), "abdominalInjury": ("Lesión abdominal", "Abdominal injury"),
    "achillesInjury": ("Lesión del tendón de Aquiles", "Achilles tendon injury"), "lumbar": ("Lesión lumbar", "Lower back injury"),
    "finger": ("Lesión en un dedo de la mano", "Finger injury"), "toe": ("Lesión en un dedo del pie", "Toe injury"),
    "ribs": ("Lesión en las costillas", "Rib injury"), "eye": ("Lesión en un ojo", "Eye injury"), "tooth": ("Lesión dental", "Tooth injury"),
    "disciplinary": ("Motivos disciplinarios", "Disciplinary reasons"), "doping": ("Suspensión por dopaje", "Doping suspension"),
    "contract": ("Cláusula de su contrato", "Contract clause"),
}
"""A phrase's key -> the page's label in Spanish and in English (``matchsheets.injury.word.*``)."""

SHAPES: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (re.compile(r"^bruise on the (.+)$"), "bruise"), (re.compile(r"^(.+) bruise$"), "bruise"), (re.compile(r"^(.+) problems?$"), "problems"),
    (re.compile(r"^broken (.+)$"), "broken"), (re.compile(r"^sprained (.+)$"), "sprained"), (re.compile(r"^(.+) strain$"), "strain"),
    (re.compile(r"^(.+?)(?: injury)?$"), "injury"),
)
"""What happened to the part, by the shape of the phrase; the bare part and «… Injury» come last (the page's ``SHAPES``)."""

SHAPE_SAID: Final[dict[str, tuple[str, str]]] = {
    "injury": ("Lesión de {parts}", "{parts} injury"), "bruise": ("Contusión en {parts}", "{parts} bruise"),
    "problems": ("Molestias en {parts}", "{parts} problems"), "broken": ("Fractura en {parts}", "broken {parts}"),
    "sprained": ("Esguince en {parts}", "sprained {parts}"), "strain": ("Distensión en {parts}", "{parts} strain"),
}
"""A shape -> the page's label in Spanish and in English (``matchsheets.injury.shape.*``)."""
OR: Final = (" o ", " or ")

SHAPE_LEAD: Final[dict[str, tuple[str, str]]] = {
    "injury": ("por una ", "with {a} "), "bruise": ("por una ", "with {a} "), "problems": ("por ", "with "),
    "broken": ("por una ", "with a "), "sprained": ("por un ", "with a "), "strain": ("por una ", "with {a} "),
}
"""What a sentence puts before a shape's label: «por una» lesión de tobillo, "with an" ankle injury."""

WORD_TOLD: Final[dict[str, tuple[str, str] | None]] = {
    "injury": ("por lesión", "through injury"), "doubtful": ("por lesión", "through injury"),
    "muscle": ("por una lesión muscular", "with a muscle injury"), "muscleBruise": ("por una contusión muscular", "with a muscle bruise"),
    "contusion": ("por una contusión", "with a contusion"), "knock": ("por un golpe", "with a knock"),
    "deadLeg": ("por una contusión en el muslo", "with a dead leg"), "gashedLeg": ("por un corte en la pierna", "with a gashed leg"),
    "wound": ("por una herida", "with a wound"), "lowerBody": ("por una lesión en el tren inferior", "with a lower-body injury"),
    "acl": ("por una lesión del ligamento cruzado anterior", "with an ACL knee injury"),
    "lcl": ("por una lesión del ligamento lateral externo de la rodilla", "with an LCL knee injury"),
    "mcl": ("por una lesión del ligamento lateral interno de la rodilla", "with an MCL knee injury"),
    "cruciate": ("por una rotura del ligamento cruzado", "with a cruciate ligament rupture"),
    "jumpersKnee": ("por una tendinitis rotuliana", "with jumper's knee"), "concussion": ("por una conmoción cerebral", "with a concussion"),
    "hernia": ("por una hernia", "with a hernia"), "tendonitis": ("por una tendinitis", "with tendonitis"),
    "tendon": ("por una irritación del tendón", "with a tendon irritation"), "surgery": ("tras una operación", "after surgery"),
    "illness": ("por enfermedad", "through illness"), "virus": ("por un virus", "with a virus"),
    "appendicitis": ("por una apendicitis", "with appendicitis"), "tonsillitis": ("por una amigdalitis", "with tonsillitis"),
    "stomach": ("por un trastorno estomacal", "with a stomach disorder"), "health": ("por problemas de salud", "with health problems"),
    "medical": ("por un problema médico", "with a medical condition"),
    "yellowCards": ("por acumulación de tarjetas amarillas", "through a yellow card suspension"),
    "redCard": ("por sanción tras una tarjeta roja", "through a red card suspension"), "suspended": ("por sanción", "through suspension"),
    "personal": ("por motivos personales", "for personal reasons"), "coach": ("por decisión técnica", "by the coach's decision"),
    "fitness": ("por falta de forma física", "for lack of fitness"), "rest": ("por descanso", "being rested"), "inactive": None,
    "nationalTeam": ("por estar con su selección", "on national team duty"), "loan": ("por el acuerdo de cesión", "under the loan agreement"),
    "transfer": ("por negociaciones de traspaso", "over transfer negotiations"), "unknown": None,
    "facial": ("por una lesión facial", "with a facial injury"), "abdominalInjury": ("por una lesión abdominal", "with an abdominal injury"),
    "achillesInjury": ("por una lesión del tendón de Aquiles", "with an Achilles tendon injury"),
    "lumbar": ("por una lesión lumbar", "with a lower back injury"), "finger": ("por una lesión en un dedo de la mano", "with a finger injury"),
    "toe": ("por una lesión en un dedo del pie", "with a toe injury"), "ribs": ("por una lesión en las costillas", "with a rib injury"),
    "eye": ("por una lesión en un ojo", "with an eye injury"), "tooth": ("por una lesión dental", "with a tooth injury"),
    "disciplinary": ("por motivos disciplinarios", "for disciplinary reasons"), "doping": ("por una suspensión por dopaje", "through a doping suspension"),
    "contract": ("por una cláusula de su contrato", "under a contract clause"),
}
"""A phrase's key -> the cause as a sentence tells it, in Spanish and in English; None when the provider's phrase names no cause
(«Inactive», «Unknown»): the sentence says he is out, and nothing more. The page's label with what a sentence needs before it - but
for the few a sentence says otherwise than a label: «Sanción por amarillas» is «por acumulación de tarjetas amarillas», a player
«injured, doubtful» is told as injured (his doubt is the fact's ``status``), and no English phrase says «his»."""

INJURY: Final = frozenset({"injury", "doubtful", "muscle", "muscleBruise", "contusion", "knock", "deadLeg", "gashedLeg", "wound", "lowerBody",
                           "acl", "lcl", "mcl", "cruciate", "jumpersKnee", "concussion", "hernia", "tendonitis", "tendon", "facial",
                           "abdominalInjury", "achillesInjury", "lumbar", "finger", "toe", "ribs", "eye", "tooth"})
ILLNESS: Final = frozenset({"illness", "virus", "appendicitis", "tonsillitis", "stomach", "health", "medical"})
SUSPENSION: Final = frozenset({"yellowCards", "redCard", "suspended", "doping"})
FITNESS: Final = frozenset({"fitness", "rest"})
"""What each phrase is. Every shape of a part of the body is an injury; whatever is in none of the four is ``other`` (an operation, a
personal reason, the coach's decision, a clause, a loan, «Inactive»): a sentence may tell its cause, never as an injury."""


@dataclass(frozen=True)
class Reading:
    """What a provider's reason says: a phrase (``word``), or parts of the body in a ``shape``."""

    word: str | None = None
    shape: str | None = None
    parts: tuple[str, ...] = ()


def read(raw: Any) -> Reading | None:
    """What the provider's text says, read without guessing; None for no text and for one this module does not know."""
    text = str(raw or "").strip()
    if not text:
        return None
    low = re.sub(r"\s+", " ", text.lower().replace("\u2019", "'").replace("`", "'"))
    low = re.sub(r"^(.+ injury) - ([a-z]+)$", r"\2 \1", low)  # the ligament after the part: «Knee Injury - ACL» is «ACL Knee Injury»
    if (word := WORDS.get(low)) is not None:
        return Reading(word=word)
    for pattern, shape in SHAPES:
        found = pattern.match(low)
        if found is None or not found.group(1):
            continue
        parts = [PARTS.get(p) for p in re.split(r"\s*/\s*", found.group(1))]
        if all(p is not None for p in parts):
            return Reading(shape=shape, parts=tuple(p for p in parts if p is not None))
    return None


def _shaped(reading: Reading, lang: int, *, capital: bool) -> str:
    template = SHAPE_SAID[str(reading.shape)][lang]
    form = 2 if lang == 1 else 0 if reading.shape == "injury" else 1  # «Lesión de tobillo», but «Molestias en el muslo»
    said = template.format(parts=OR[lang].join(PART_SAID[p][form] for p in reading.parts))
    return said[0].upper() + said[1:] if capital else said[0].lower() + said[1:] if lang == 0 else said


def label(raw: Any) -> tuple[str, str] | None:
    """The page's label of a reason, in Spanish and in English («Lesión de tobillo», "Ankle injury"); None when it is not read."""
    reading = read(raw)
    if reading is None:
        return None
    if reading.word is not None:
        return WORD_SAID[reading.word]
    return _shaped(reading, 0, capital=True), _shaped(reading, 1, capital=True)


def said(raw: Any) -> tuple[str, str] | None:
    """The cause as a sentence tells it, with its preposition, in Spanish and in English («por una lesión de tobillo», "with an
    ankle injury"); None for a reason that names no cause and for one that is not read."""
    reading = read(raw)
    if reading is None:
        return None
    if reading.word is not None:
        return WORD_TOLD[reading.word]
    es, en = _shaped(reading, 0, capital=False), _shaped(reading, 1, capital=False)
    lead_es, lead_en = SHAPE_LEAD[str(reading.shape)]
    return lead_es + es, lead_en.format(a="an" if en[:1].lower() in "aeiou" else "a") + en


def kind(raw: Any) -> str | None:
    """What a reason is - injury, suspension, illness, fitness or other -, or None when it is not read."""
    reading = read(raw)
    if reading is None:
        return None
    if reading.word is None or reading.word in INJURY:
        return "injury"
    return next((name for name, keys in (("illness", ILLNESS), ("suspension", SUSPENSION), ("fitness", FITNESS)) if reading.word in keys), "other")
