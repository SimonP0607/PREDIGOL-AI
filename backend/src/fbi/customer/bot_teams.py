"""When a team plays, for whoever asks PrediGol's bot in Telegram (UX-578): «¿cuándo juega Nacional?», «a qué hora juega el Junior», «cómo quedó Millonarios», «¿cuándo
juega Luis Díaz?». It is the first thing the owner asked it, and it was answered with what happens when a membership ends.

THE QUESTION. ``asked`` reads it with no database: whether it is about the next match or about how the last one ended, and the name it gives, also with a letter
changed («cuanod juega»). What is about PrediGol (a payment, the picks, the pool, the challenge) is never a team's name.

THE NAME. ``find`` looks for it in the page's own search (``core.search_entries``: every name of every team and player, with its nicknames), and puts first the team the
reader follows and then the one of their country: in Colombia «Nacional» is Atlético Nacional, and the ones of Portugal and Uruguay are offered behind a button.

THE ANSWER. ``card``: the next match with its day and its hour in the reader's time, and how the last one ended. Of a match that is being played it says that, and never a
price, a probability nor who will win.

Nothing here writes, calls Telegram or loads anything of PrediGol Intelligence.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cache
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core import match_state
from fbi.core.country_names import COUNTRY_NAMES, team_names
from fbi.core.suggestions import KNOWN_LEAGUES
from fbi.customer.bot_help import fold, nearly
from fbi.messaging import push_texts
from fbi.messaging.clock import Locale, TimeFormat
from fbi.messaging.templates import MONTHS

DASH: Final = "\u2013"
OTHERS: Final = 5
"""How many other teams of the same name are offered: what a button can carry, and a person read."""
LASTS: Final = timedelta(hours=3, minutes=30)
"""The longest a match can last, with extra time and penalties: one that began before is over, whatever its stored state says (``fbi.core.match_state``)."""


# ── the question ──────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Question:
    names: tuple[str, ...]
    """What the team is called in it; two, when it is about a match («Nacional vs Junior»)."""
    last: bool = False
    """It asks how it ended, not when it is played."""
    where: bool = False
    """It asks where it is played too."""
    sure: bool = False
    """It is about a team, whether or not one is found: it says «juega»."""


SAID: Final = ("cuando", "juega", "juegan", "jugar", "partido", "partidos", "proximo", "siguiente", "contra", "resultado", "marcador", "plays", "match", "score")
"""The words of the question that are understood with a letter changed, left out or swapped."""
ALREADY: Final = frozenset({*SAID, "cuanto", "cuantos", "cuanta", "juego", "juegos", "proxima", "proximos", "partida", "watch", "place", "plane"})
"""Words that look like one of them and are not."""
OURS: Final = re.compile(
    r"\b(membresia|suscripcion|cuenta|pag(o|os|ar|ue)|plan|prueba|picks?|parlays?|polla|pollas|reto|retos|grupo|bot|avisos?|notificacion(es)?|cuotas?|pagina|app|aplicacion|"
    r"telegram|whatsapp|correo|contrasena|clave|apuest[ao]s?|apostar|apuesto|casas?|bono|pronosticos?|prediccion(es)?|recomiendas?|recomiendan|probabilidad(es)?|"
    r"membership|account|pay|paid|payments?|trial|pool|challenge|odds|bet|bets|betting|tips?|password|notices?|forecasts?|predictions?)\b|"
    r"\b(gana|ganan|ganar|ganara|ganaran|ganador|favorito|wins|winning|will win)\b|\b(mal|equivocad[oa]|error|errad[oa]|falta|faltan|wrong|missing)\b")
"""What is about PrediGol, asks who will win or tells of a mistake: the menu, the help or a person's to answer."""
NOT_A_NAME: Final = re.compile(
    r"^(la |el |los |las |una? |the )?(final(es)?|semifinal(es)?|cuartos|octavos|fase|jornada|fecha|clasicos?|derbi|derby|ida|vuelta|liga|copa|torneo|campeonato|mundial|champions|libertadores|"
    r"sudamericana|eliminatorias?|seleccion(es)?|equipos?|favoritos?|ellos|ellas|tod[oa]s?|algo|nada|eso|esto|alguien|nadie|gente|jugador(es)?|futbol|deporte|tv|tele|television|canal|league|cup|"
    r"world cup|teams?|everyone|football|soccer|tournament)( .*)?$")
MINE: Final = re.compile(r"\b(mi|mis|my|nuestro|nuestros)\b")

WHEN: Final = (
    re.compile(r"\b(cuando|a que horas?|que horas?|que dia|que fecha|contra quien|con quien|donde|cual)\b.*\b(juegan?|jugara?n?|juego|partidos?|enfrentan?|toca)\b"),
    re.compile(r"\bjuegan?\b.*\b(hoy|manana|ahora|esta (noche|tarde|semana)|este|el (lunes|martes|miercoles|jueves|viernes|sabado|domingo)|cuando|a que horas?|contra quien)\b"),
    re.compile(r"^(hoy |manana |ya |y |si |oye |hola )*juegan? .+"),
    re.compile(r"\b(proximos?|siguientes?) (partidos?|juegos?|rival(es)?)\b"),
    re.compile(r"^(el |los |que )?(partidos?|juegos?|calendario) (hoy |manana )?(de|del|tiene) .+"),
    re.compile(r"\b(when|what time|where|who)\b.*\b(plays?|playing|match|game)\b|\bnext\b.*\b(match|game)\b|\bplays? (today|tomorrow|tonight|next)\b"),
)
LAST: Final = (
    re.compile(r"\b(como|cuanto) (quedo|quedaron|va|van|salio|salieron|termino|terminaron|le fue|les fue|acabo)\b"),
    re.compile(r"\b(resultados?|marcador|ultimo partido) (de|del|entre)\b|\b(quien )?(gano|perdio|empato|ganaron|perdieron)\b"),
    re.compile(r"\bhow did\b.*\b(do|play|get on)\b|\bdid\b.*\b(win|lose|draw)\b|\b(score|result)s?\b"),
)
_AROUND: Final = """
a acabo ahora al alguien algun am ayer bien bot buen buena buenas bueno buenos cada calendario can canal como con contra cual cuales cuando cuanto dan de del dia dias
dice dices diciembre digame dime disculpa domingo donde e el ella empato en encuentro enero enfrenta enfrentan entre equipo es esa ese esta estan este favor febrero
fecha fin fue ganaron gano gracias ha hasta hay hola hora horario horas hoy juega juegan juego juegos jueves jugar jugara jugaran k la las le les lo los lunes manana
marcador martes me mes miercoles noche noches o ojala oye para partido partidos pasan perdieron perdio pm por porfa porfavor proximo proximos puede puedes pues q que
quedaron quedo quien quienes quiero quisiera resultado resultados rival rivales sabado saber salieron salio se seleccion semana sera si siguiente siguientes su tarde
tardes televisan television terminaron termino tiene tienen toca transmite transmiten tu tv ultimo un una va van vemos veo ver verlo vez viernes vuelve vuelven y ya
against and are at channel did do does draw game games get going has have hello hey hi how i in is it lose match matches next now of on play playing plays please result
results score scores tell the they this time to today tomorrow tonight watch we what when where who will win with
"""
AROUND: Final = frozenset(_AROUND.split())
"""What surrounds the name: it goes from both ends, and stays in the middle («Atlético de Madrid», «Defensa y Justicia»)."""
ARTICLES: Final = frozenset({"el", "la", "los", "las", "al"})
"""They may begin a name («La Equidad», «El Nacional», «Al Nassr»): it is looked for with it and without it."""
PLAYS: Final = re.compile(r"\b(juegan?|jugar|plays?|playing)\b")
WHERE: Final = re.compile(r"\b(donde|estadio|where|stadium)\b")
BETWEEN: Final = re.compile(r" (?:vs|versus|contra|v) ")
AND: Final = re.compile(r" (?:y|o|con|and|or|with) ")
NAME: Final = re.compile(r"^[a-z0-9 ]{3,40}$")


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", fold(text)) if w]


def _spelt(word: str) -> str:
    """The word of the question it was meant to be: «cuanod» is «cuando»."""
    if len(word) < 5 or word in ALREADY:
        return word
    return next((w for w in SAID if nearly(word, w)), word)


def _name(text: str) -> str | None:
    """What is left of a piece of the question without what surrounds the name, with its article if it has one."""
    words = text.split()
    start, end = 0, len(words)
    while start < end and words[start] in AROUND:
        start += 1
    while end > start and words[end - 1] in AROUND:
        end -= 1
    name = " ".join(words[start:end])
    if NAME.match(name) is None or len(words[start:end]) > 6 or NOT_A_NAME.match(name):
        return None
    return f"{words[start - 1]} {name}" if start and words[start - 1] in ARTICLES else name


def asked(text: str) -> Question | None:
    """What a message asks of a team, or None when it asks for something else."""
    said = " ".join(_spelt(w) for w in _words(text))
    if not said or OURS.search(said) or MINE.search(said):
        return None
    last = any(r.search(said) for r in LAST)
    names = [n for n in (_name(p) for p in BETWEEN.split(said)) if n is not None]
    if not names or not (last or len(names) == 2 or any(r.search(said) for r in WHEN)):
        return None
    return Question(tuple(names[:2]), last=last, where=WHERE.search(said) is not None, sure=PLAYS.search(said) is not None)


def only_a_name(text: str) -> str | None:
    """A message that may be nothing but a team's name («Millonarios», «el Junior»)."""
    said = " ".join(_words(text))
    return said if NAME.match(said) and len(said.split()) <= 4 and not OURS.search(said) and not MINE.search(said) and _name(said) is not None else None


def halves(name: str) -> tuple[str, str] | None:
    """The two teams of a name that is none's: «Nacional y Junior»."""
    parts = [n for n in (_name(p) for p in AND.split(name)) if n is not None]
    return (parts[0], parts[1]) if len(parts) == 2 else None


# ── whose name it is ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Team:
    id: int
    name: str
    national: bool
    country: str | None = None
    player: str | None = None
    """The player who was asked for: this is their team."""


BUILT_SQL: Final = "SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'core' AND c.relname = 'search_entries' AND c.relispopulated"
KEY_SQL: Final = "SELECT core.search_key(%s)"
HITS_SQL: Final = """
WITH words AS (
    SELECT to_tsquery('simple', string_agg(quote_literal(w) || ':*', ' & ')) AS tq FROM regexp_split_to_table(%(key)s, ' ') AS w WHERE w <> ''
), hits AS (
    SELECT e.entity_id, e.name_key, e.alias_rank, e.popularity, 1.0::real AS close
      FROM core.search_entries e WHERE e.kind = ANY(%(kinds)s) AND e.name_key LIKE %(prefix)s
    UNION ALL
    SELECT e.entity_id, e.name_key, e.alias_rank, e.popularity, 0.9::real
      FROM core.search_entries e, words WHERE e.kind = ANY(%(kinds)s) AND to_tsvector('simple'::regconfig, e.name_key) @@ words.tq
    UNION ALL
    SELECT e.entity_id, e.name_key, e.alias_rank, e.popularity, (0.8 * public.word_similarity(%(key)s, e.name_key))::real
      FROM core.search_entries e
     WHERE e.kind = ANY(%(kinds)s) AND e.name_key OPERATOR(public.%%>) %(key)s AND public.word_similarity(%(key)s, e.name_key) >= %(alike)s
), said AS (
    SELECT h.*, position(' ' || %(key)s || ' ' IN ' ' || h.name_key || ' ') > 0 AS whole FROM hits h
), best AS (
    SELECT DISTINCT ON (h.entity_id) h.entity_id, h.close, h.popularity, h.whole,
           h.close + CASE WHEN h.name_key = %(key)s THEN 0.15 WHEN h.whole THEN 0.1 ELSE 0 END - 0.03 * h.alias_rank AS fits
      FROM said h ORDER BY h.entity_id, fits DESC
)
SELECT entity_id, close, (fits + 0.35 * least(1.0, ln(1 + popularity) / ln(101.0)))::float AS points, whole FROM best ORDER BY points DESC, entity_id LIMIT 30
"""
"""The three ways the page's search finds a name (``fbi.api.repositories.search_v2``): it begins so, its words do, or it is written almost so."""
ALIKE: Final = 0.5
"""How alike a misspelt name has to be («nacinal», 0.55): lower than on the page, where the hits are a list to choose from; here the answer says whose it is."""
WRITTEN: Final = 0.89
"""A name found by its beginning or by its words is written as it is; below, only almost so."""
TEAMS_SQL: Final = """
SELECT t.id, t.name, COALESCE(t.is_national, false) AS national, t.country,
       EXISTS (SELECT 1 FROM customer.favorites v WHERE v.user_id = %(user)s AND v.kind = 'team' AND v.team_id = t.id) AS followed,
       (SELECT min(c.tier) FROM (SELECT f.competition_season_id FROM core.fixtures f WHERE f.home_team_id = t.id AND f.kickoff_at > %(since)s
                                 UNION SELECT f.competition_season_id FROM core.fixtures f WHERE f.away_team_id = t.id AND f.kickoff_at > %(since)s) x
          JOIN core.competition_seasons cs ON cs.id = x.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id) AS tier
  FROM core.teams t WHERE t.id = ANY(%(ids)s)
"""
CLUB_OF_SQL: Final = """
SELECT p.name AS player, t.id, t.name, COALESCE(t.is_national, false) AS national, t.country
  FROM core.players p
  JOIN core.squad_members s ON s.provider_player_id = p.provider_player_id AND s.last_seen_at > %(since)s
  JOIN core.teams t ON t.id = s.team_id
 WHERE p.id = %(id)s ORDER BY COALESCE(t.is_national, false), s.last_seen_at DESC, t.id LIMIT 1
"""
SIDE: Final = re.compile(r" (W|U\d\d|B|II|III)$")
"""A club's women's, age-group or second side: it goes after the first team unless it is asked for."""
ASKS_WOMEN: Final = re.compile(r"\b(femenin[oa]|femenil|women|womens|ladies)\b")
ASKS_AGE: Final = re.compile(r"\b(?:sub|u) ?(\d\d)\b")
OF_A_COUNTRY: Final = re.compile(r"^(?P<name>.{3,}?) (?:de|del|of|from) (?P<country>[a-z ]{4,})$")
COMMON: Final = frozenset({"atletico", "deportivo", "deportes", "club", "independiente", "real", "sporting", "racing", "union", "cd", "fc", "cf", "ac", "sc", "ca", "cs", "de", "del", "la", "el"})
"""The words clubs share: «el Cali» is the Deportivo Cali, and «el América» the América de Cali."""
HOME: Final[dict[str, str]] = {
    "America/Bogota": "Colombia", "America/Mexico_City": "Mexico", "America/Monterrey": "Mexico", "America/Tijuana": "Mexico", "America/Cancun": "Mexico",
    "America/Argentina/Buenos_Aires": "Argentina", "America/Buenos_Aires": "Argentina", "America/Santiago": "Chile", "America/Lima": "Peru", "America/Guayaquil": "Ecuador",
    "America/Caracas": "Venezuela", "America/Montevideo": "Uruguay", "America/Asuncion": "Paraguay", "America/La_Paz": "Bolivia", "America/Sao_Paulo": "Brazil",
    "America/Costa_Rica": "Costa-Rica", "America/Panama": "Panama", "America/Guatemala": "Guatemala", "America/Tegucigalpa": "Honduras", "America/El_Salvador": "El-Salvador",
    "Europe/Madrid": "Spain", "Europe/London": "England", "Europe/Rome": "Italy", "Europe/Paris": "France", "Europe/Berlin": "Germany", "Europe/Lisbon": "Portugal",
}
"""The country of a reader by their time zone, as the catalogue of teams writes it; the rest have none."""
FIRST_SQL: Final = "SELECT min(tier) FROM core.competitions WHERE is_tracked AND country = %s AND competition_type = 'domestic_league'"
"""The tier of a country's first division: 2 in Colombia, whose second one is 7."""
FAR: Final = 0.6
"""How far behind the first another team of the same name still is worth offering."""


@cache
def _countries() -> dict[str, str]:
    """A country as it is typed, in Spanish or in English, and how the catalogue of teams writes it."""
    return {" ".join(_words(name)): english[0].replace(" ", "-") for spanish, english in COUNTRY_NAMES.values() for name in (*spanish, *english)}


def _hits(conn: psycopg.Connection[Any], name: str, kinds: Sequence[str], *, exactly: bool = False) -> dict[int, tuple[float, float, bool]]:
    """Each team or player whose name is like this one: how it was found, its points and whether it is a whole word of theirs («inter» is not of «Internacional»).
    ``exactly``: written as it is, and not almost so."""
    found: dict[int, tuple[float, float, bool]] = {}
    for said in dict.fromkeys((name, name.split(" ", 1)[1] if name.split(" ", 1)[0] in ARTICLES and " " in name else name)):
        row = conn.execute(KEY_SQL, (said,)).fetchone()
        key = row[0] if row else None
        if not key or len(key) < 3:
            continue
        conn.execute("SELECT set_config('pg_trgm.word_similarity_threshold', %s, true)", (str(1.0 if exactly else ALIKE),))
        for entity, close, points, whole in conn.execute(HITS_SQL, {"key": key, "prefix": key + "%", "kinds": list(kinds), "alike": 1.0 if exactly else ALIKE}).fetchall():
            if points > found.get(int(entity), (0.0, -1.0, False))[1] and (close >= WRITTEN or not exactly):
                found[int(entity)] = (float(close), float(points), bool(whole))
    return found


def find(conn: psycopg.Connection[Any], name: str, *, user_id: int | None, zone: str | None, at: datetime, exactly: bool = False) -> list[Team]:
    """The teams a name may be, the likeliest first; the club of a player when no team is called so. Nobody, when none is or while there is no search."""
    if conn.execute(BUILT_SQL).fetchone() is None:
        return []
    women, age = ASKS_WOMEN.search(name) is not None, ASKS_AGE.search(name)
    plain = " ".join(ASKS_AGE.sub(" ", ASKS_WOMEN.sub(" ", name)).split())
    of = OF_A_COUNTRY.match(plain)
    country = _countries().get(of["country"]) if of else None
    if of is not None and country is not None:
        plain = of["name"]
    hits = _hits(conn, plain, ("team", "national_team"), exactly=exactly)
    if country is None and max((close for close, *_ in hits.values()), default=0.0) < WRITTEN:  # no team is called exactly that: perhaps a player is
        club = _club_of(conn, plain, at)
        if club is not None:
            return [club]
    if not hits:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(TEAMS_SQL, {"user": user_id, "ids": list(hits), "since": at - timedelta(days=200)}).fetchall()
    if country is not None and any(t["country"] == country for t in rows):
        rows = [t for t in rows if t["country"] == country]
    home, words = HOME.get(zone or ""), set(plain.split())
    row = conn.execute(FIRST_SQL, (home,)).fetchone() if home is not None else None
    first = 99 if row is None or row[0] is None else int(row[0])
    side = " W" if women else f" U{age[1]}" if age else None

    def points(t: Mapping[str, Any]) -> float:
        called_, rest, tier = str(t["name"]), [w for w in _words(str(t["name"])) if w not in words], int(t["tier"] or 99)
        _, fits, whole = hits[int(t["id"])]
        # «Boca» is the one of Buenos Aires in Colombia too, and not the Boca Juniors de Cali of its second division
        near = 0.0 if home is None or t["country"] != home else 0.3 if whole and tier <= first else 0.05
        return (fits + (0.6 if t["followed"] else 0.0) + near + (0.1 if rest and all(w in COMMON for w in rest) else 0.0) + {1: 0.15, 2: 0.08}.get(tier, 0.0)
                + (1.0 if side is not None and called_.endswith(side) else -1.0 if SIDE.search(called_) else 0.0))

    ranked = sorted(((points(t), t) for t in rows), key=lambda x: (-x[0], len(str(x[1]["name"])), int(x[1]["id"])))
    return [Team(int(t["id"]), str(t["name"]), bool(t["national"]), t["country"]) for p, t in ranked if p >= ranked[0][0] - FAR][:OTHERS + 1]


def about(conn: psycopg.Connection[Any], q: Question, *, user_id: int | None, zone: str | None, at: datetime) -> tuple[list[Team], Team | None]:
    """Whose match a question is about: the teams it may be and, when it names two, the other one."""
    def look(name: str, *, exactly: bool = False) -> list[Team]:
        return find(conn, name, user_id=user_id, zone=zone, at=at, exactly=exactly)

    names = q.names
    if len(names) == 1 and (pair := halves(names[0])) is not None and not look(names[0], exactly=True) and all(look(n) for n in pair):
        names = pair
    found = look(names[0])
    rival = next((t for t in look(names[1]) if found and t.id != found[0].id), None) if len(names) == 2 else None
    return found, rival


def _club_of(conn: psycopg.Connection[Any], name: str, at: datetime) -> Team | None:
    """The club of the player best known by a name, where they were seen in the last months."""
    hits = {i: points for i, (_, points, _whole) in _hits(conn, name, ("player",), exactly=True).items()}
    with conn.cursor(row_factory=dict_row) as cur:
        for player in sorted(hits, key=lambda i: (-hits[i], i))[:3]:
            t = cur.execute(CLUB_OF_SQL, {"id": player, "since": at - timedelta(days=180)}).fetchone()
            if t is not None:
                return Team(int(t["id"]), str(t["name"]), bool(t["national"]), t["country"], player=str(t["player"]))
    return None


def team(conn: psycopg.Connection[Any], team_id: int) -> Team | None:
    row = conn.execute("SELECT id, name, COALESCE(is_national, false), country FROM core.teams WHERE id = %s", (team_id,)).fetchone()
    return None if row is None else Team(int(row[0]), str(row[1]), bool(row[2]), row[3])


def called(t: Team, locale: Locale) -> str:
    return push_texts.team(t.name, national=t.national, locale=locale)


def of_country(t: Team, locale: Locale) -> str:
    """A team among others of its name: «Club Nacional (Uruguay)»."""
    if t.national or not t.country:
        return called(t, locale)
    english = t.country.replace("-", " ")
    return f"{called(t, locale)} ({next((n.text for n in team_names(english) if n.language == 'es'), english) if locale == 'es' else english})"


# ── its matches ───────────────────────────────────────────────────────────────────────

Match = Mapping[str, Any]
MATCH_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, f.round, f.competition_season_id, f.venue_name, f.venue_city, th.name AS home, ta.name AS away, th.is_national AS home_national,
       ta.is_national AS away_national, r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM (SELECT x.id FROM core.fixtures x WHERE x.home_team_id = %(team)s AND x.kickoff_at > %(since)s AND x.kickoff_at <= %(until)s
        UNION SELECT x.id FROM core.fixtures x WHERE x.away_team_id = %(team)s AND x.kickoff_at > %(since)s AND x.kickoff_at <= %(until)s) mine
  JOIN core.fixtures f ON f.id = mine.id AND f.status_short = ANY(%(states)s) AND (%(rival)s::bigint IS NULL OR %(rival)s::bigint IN (f.home_team_id, f.away_team_id))
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
"""
ROUND_SQL: Final = """
SELECT count(*), count(*) FILTER (WHERE kickoff_at = %(at)s) FROM core.fixtures WHERE competition_season_id = %(season)s AND round = %(round)s
"""
TO_PLAY: Final = sorted(match_state.SCHEDULED | (match_state.IN_PLAY - {"SUSP"}))
PLAYED: Final = sorted(match_state.FINISHED)
NEAR: Final = timedelta(days=7)
"""A week before, a league has said the day and the hour of its matches."""


def next_match(conn: psycopg.Connection[Any], team_id: int, *, at: datetime, rival: int | None = None) -> Match | None:
    """The one being played or, if none is, the first of the ones to come."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(f"{MATCH_SQL} ORDER BY f.kickoff_at, f.id LIMIT 1", {"team": team_id, "rival": rival, "since": at - LASTS, "until": at + timedelta(days=400),
                                                                                "states": TO_PLAY}).fetchone()


def last_match(conn: psycopg.Connection[Any], team_id: int, *, at: datetime, rival: int | None = None) -> Match | None:
    """The last one that was played to its end and whose score is known."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(f"{MATCH_SQL} WHERE r.goals_home IS NOT NULL ORDER BY f.kickoff_at DESC, f.id LIMIT 1",
                           {"team": team_id, "rival": rival, "since": at - timedelta(days=400), "until": at, "states": PLAYED}).fetchone()


def _unsaid(conn: psycopg.Connection[Any], m: Match, at: datetime) -> bool:
    """Whether the league has not said yet when it is played: more than a week ahead, a whole round written at the same hour is a day to begin with. On 28-dic-2026 the
    ten matches of the first round of the Liga BetPlay were all on 23 January at four in the afternoon."""
    if m["kickoff_at"] - at <= NEAR or m["round"] is None:
        return False
    row = conn.execute(ROUND_SQL, {"at": m["kickoff_at"], "season": m["competition_season_id"], "round": m["round"]}).fetchone()
    return row is not None and int(row[0]) >= 4 and int(row[0]) == int(row[1])


WEEKDAYS: Final[dict[Locale, tuple[str, ...]]] = {
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}


def day_words(moment: datetime, at: datetime, locale: Locale) -> str:
    """A day as it is said today, both in the reader's time: «hoy», «mañana», «ayer», «el sábado 23 de enero»."""
    day, away = moment.date(), (moment.date() - at.date()).days
    es = locale == "es"
    near = {0: "hoy", 1: "mañana", -1: "ayer"} if es else {0: "today", 1: "tomorrow", -1: "yesterday"}
    if away in near:
        return near[away]
    month, name = MONTHS[locale][day.month - 1], WEEKDAYS[locale][day.weekday()]
    return f"el {name} {day.day} de {month}" if es else f"on {name} {day.day} {month}"


def sides(m: Match, locale: Locale) -> tuple[str, str]:
    return (push_texts.team(str(m["home"]), national=bool(m["home_national"]), locale=locale), push_texts.team(str(m["away"]), national=bool(m["away_national"]), locale=locale))


def versus(m: Match, locale: Locale) -> str:
    return f" {DASH} ".join(sides(m, locale))


def score(m: Match, t: Mapping[str, str], locale: Locale) -> str:
    home, away = sides(m, locale)
    said = f"{home} {m['goals_home']}{DASH}{m['goals_away']} {away}"
    if m["status_short"] == "PEN" and m["pen_home"] is not None and m["pen_away"] is not None:
        said += f" ({t['e_pens'].format(home=m['pen_home'], away=m['pen_away'])})"
    return said


@dataclass(frozen=True, slots=True)
class Card:
    """The answer: what is asked, in bold; the rest; and the match its button opens."""

    title: str
    lines: tuple[str, ...]
    match_id: int | None


def card(conn: psycopg.Connection[Any], who: Team, t: Mapping[str, str], *, locale: Locale, zone: Any, form: TimeFormat, zone_name: str | None, at: datetime,
         q: Question | None = None, rival: Team | None = None) -> Card:
    """When a team plays and how its last match ended, the one that was asked for first; with ``rival``, of the two of them."""
    here = at.astimezone(zone)
    ahead, before = (f(conn, who.id, at=at, rival=rival.id if rival else None) for f in (next_match, last_match))
    name = called(who, locale) if rival is None else f"{called(who, locale)} {DASH} {called(rival, locale)}"
    two = "" if rival is None else "_two"
    whose = [t["e_player"].format(player=who.player)] if who.player else []

    def day(m: Match) -> str:
        return day_words(m["kickoff_at"].astimezone(zone), here, locale)

    def hour(m: Match) -> str:
        return push_texts.at_words(m["kickoff_at"], zone_name, form, locale)

    unsaid = ahead is not None and _unsaid(conn, ahead, at)
    known = ahead is not None and not unsaid and ahead["status_short"] != "TBD"
    if q is not None and q.last and before is not None and (ahead is None or ahead["kickoff_at"] > at):
        when = "" if ahead is None else f"{day(ahead)} {hour(ahead)}" if known else t["e_around"].format(day=day(ahead)) if unsaid else day(ahead)
        coming = [] if ahead is None else [t["e_then"].format(match=versus(ahead, locale), day=when)]
        return Card(score(before, t, locale), (t["e_was"].format(day=day(before)), *whose, *coming), int(before["id"]))
    played = [] if before is None else [t["e_last"].format(score=score(before, t, locale), day=day(before))]
    if ahead is None:
        return Card(t[f"e_none{two}"].format(team=name), (*whose, *played), None if before is None else int(before["id"]))
    match = versus(ahead, locale)
    still = t["e_unsaid"] if unsaid else None if known else t["e_no_hour"]
    if ahead["status_short"] in match_state.IN_PLAY or ahead["kickoff_at"] <= at:
        title, still = t[f"e_now{two}" if ahead["status_short"] in match_state.IN_PLAY else f"e_began{two}"].format(team=name, at=hour(ahead)), None
    else:
        title = t[f"e_about{two}" if unsaid else f"e_next{two}" if known else f"e_day{two}"].format(team=name, day=day(ahead), at=hour(ahead))
    line = [match] if rival is None or match != name else []
    place = ", ".join(x for x in (ahead["venue_name"], ahead["venue_city"]) if x)
    where = [t["e_where"].format(place=place)] if q is not None and q.where and place else []
    lines = [". ".join([*line, still]) if still else match] if line or still else []
    return Card(title, (*lines, *where, *whose, *played), int(ahead["id"]))


# ── a day's matches ───────────────────────────────────────────────────────────────────

DAY_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national,
       count(*) OVER () AS total
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id AND c.is_tracked
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.kickoff_at >= %(first)s AND f.kickoff_at < %(until)s AND NOT f.status_short = ANY(%(off)s) AND (f.kickoff_at >= %(since)s OR f.status_short = ANY(%(playing)s))
 ORDER BY EXISTS (SELECT 1 FROM customer.favorites v WHERE v.user_id = %(user)s AND v.kind = 'team' AND v.team_id IN (f.home_team_id, f.away_team_id)) DESC,
          array_position(%(leagues)s::int[], c.provider_league_id) NULLS LAST,
          (SELECT count(*) FROM customer.favorites v WHERE v.kind = 'team' AND v.team_id IN (f.home_team_id, f.away_team_id)) DESC, f.kickoff_at, f.id
 LIMIT %(limit)s
"""
"""The matches of a day that begin from a moment on, and the ones being played then, the ones that matter most first: the reader's own, the leagues they know (``fbi.core.suggestions``) and the teams more readers follow (how
many, never who). The messenger reads it too, for the group, with its own permissions: neither a score nor what a competition is worth."""
OFF: Final = sorted(match_state.CANCELLED | match_state.ABANDONED | match_state.NOT_PLAYED | match_state.POSTPONED)


PLAYING: Final = sorted(match_state.IN_PLAY)


def day_matches(conn: psycopg.Connection[Any], since: datetime, until: datetime, *, limit: int, user_id: int | None = None, playing: bool = False) -> list[dict[str, Any]]:
    """``total`` of each one is how many there are in all. ``playing``: the ones that began before ``since`` and are being played, too."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(DAY_SQL, {"first": since - LASTS if playing else since, "since": since, "until": until, "off": OFF, "playing": PLAYING,
                                     "leagues": list(KNOWN_LEAGUES), "limit": limit, "user": user_id}).fetchall()
