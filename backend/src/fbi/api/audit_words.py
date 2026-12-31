"""What the audits of the data found, said in Spanish (IA-689; UX asked for it on 31 Dec 2026).

«Auditoría de los datos» and «Calidad de los datos» show what the checks wrote: the entries of the evidence ledger, the findings of an audit, the reason of
each repair, why a model could not value a match, what blocks a dataset, the notes of the capture. They are English, and most are kept with the day they
were found, so what is stored does not change: the API says the same in Spanish beside it (``claim_es`` beside ``claim``, ``note_es`` beside ``note``), from
this one table, as ``fbi.api.reason_words`` does with ``reason_es`` (IA-594). The reader of these pages owns the product and does not read code: the Spanish
keeps the figures and leaves out the names of tables, endpoints and migrations, which stay in the English text.

A sentence is written as its writer writes it, with what varies between braces; each brace has a name and ``HOW`` says how that is told: a figure and a name
go as they are, an instant in the owner's hours, a dictionary of figures as a person would read it, and a sentence inside another with this same table. A
part with no Spanish leaves the whole sentence without it: half in each language is worse than the English one. ``tests/unit/test_audit_words_ia689.py`` reads
every sentence from the code that writes it, so a new one without its Spanish fails there and not on the owner's page.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime
from functools import lru_cache
from string import Formatter
from typing import Any, Final
from zoneinfo import ZoneInfo

from fbi.core.country_names import COUNTRY_NAMES, PROVIDER_COUNTRY

BEHIND: Final = "Nuestra última tabla es anterior al cambio de la fuente: la lectura que tocaba no la volvió a pedir después."
_LEGACY_EN: Final = (
    "NORMALIZER_BUG fixed 4 Oct 06:46 UTC (migration 0048): the old writer keyed a table row by team without its group, so a team's second table of the same "
    "season (Apertura/Clausura/annual, a third-place ranking) was dropped - this snapshot was written by it")
_LEGACY_ES: Final = (
    "Un error arreglado el 4 de octubre: al guardar la tabla no se anotaba de qué grupo era cada fila, y la segunda tabla de un equipo en la misma temporada "
    "(Apertura, Clausura, la anual o la de mejores terceros) se perdía. Esta tabla se guardó así.")

LEDGER: Final[tuple[tuple[str, str], ...]] = (
    # the tables, against the provider's and against our matches
    ("{where}: our table is behind the provider's - {a} rows behind, {b} missing, {c} ahead",
     "{where}: nuestra tabla va por detrás de la de la fuente. Filas atrasadas, {a}; que faltan, {b}; adelantadas, {c}."),
    ("our refresh reads tables only for tracked, current, league-type seasons (context_refresh: c.type = 'league'); this competition is a cup with a table "
     "(league phase / groups), so its table is never refreshed after the first load",
     "La lectura de tablas solo cubría las ligas en curso. Esta competición es una copa con tabla (fase de liga o de grupos) y la suya no se volvía a leer "
     "después de la primera vez."),
    (_LEGACY_EN, _LEGACY_ES),
    (_LEGACY_EN + "; the season has not been re-read since the fix (no core.context_checks row)", _LEGACY_ES + " La temporada no se ha vuelto a leer desde el arreglo."),
    ("our newest snapshot predates the provider's update: the due-refresh did not re-read this table after the provider changed it (see core.context_checks)", BEHIND),
    ("refresh tables for every tracked current season whose coverage has standings (cups included), hourly while matches end; product labels a table older than "
     "its last finished match as stale",
     "Volver a leer la tabla de toda temporada en curso que seguimos y que tenga tabla, también en las copas, cada hora mientras terminan partidos. La página "
     "avisa cuando una tabla es anterior a su último partido jugado."),
    ("{where}: the provider's table does not count {n} team-matches our fixtures have finished (last finished kick-off {when})",
     "{where}: la tabla de la fuente no cuenta partidos que ya terminaron (contando uno por equipo: {n}). El último empezó el {when}."),
    ("{where}: the provider's table does not count {n} team-matches our fixtures have finished (last finished kick-off {when}); {each}",
     "{where}: la tabla de la fuente no cuenta partidos que ya terminaron (contando uno por equipo: {n}). El último empezó el {when}. {each}"),
    ("the provider's table does not count fixture {id}, decided off the pitch: official {score} ({cause})",
     "La tabla de la fuente no cuenta el partido {id}, decidido fuera de la cancha, con {score} como resultado oficial. {cause}"),
    ("fixture {id}: official {score}, stored no result ({cause})", "Partido {id}: el resultado oficial es {score} y no teníamos ninguno. {cause}"),
    ("fixture {id}: official {score}, stored {was} ({cause})", "Partido {id}: el resultado oficial es {score} y teníamos {was}. {cause}"),
    ("{n} match(es) decided off the pitch (AWD/WO) counted by the table", "La tabla cuenta partidos decididos fuera de la cancha: {n}."),
    ("provider table lags its own fixtures beyond its hourly update",
     "La tabla de la fuente va más atrasada que sus propios partidos de lo que explica su actualización de cada hora."),
    ("show the table with its provider update time and a 'pending results' note; never call it current",
     "Enseñar la tabla con la hora en que la fuente la actualizó y un aviso de resultados pendientes; nunca decir que está al día."),
    ("{where}: the provider's table counts games our finished fixtures do not have ({n} rows)",
     "{where}: la tabla de la fuente cuenta partidos que no están entre los nuestros terminados (filas: {n})."),
    ("finished fixtures or their results missing in core.fixtures / core.fixture_results", "Nos faltan partidos terminados, o sus resultados."),
    ("re-sync the season's fixtures (full season list) from the provider", "Volver a leer la lista entera de partidos de la temporada."),
    ("{where}: the provider's table and its own fixtures name different teams for the same games ({each})",
     "{where}: para los mismos partidos, la tabla de la fuente y sus partidos dan equipos distintos. {each}"),
    ("the provider's table names team {id}; its fixtures name team(s) {ids} for the same games",
     "La tabla dice el equipo {id} y los partidos dicen {ids}."),
    ("provider identity: /standings and /fixtures disagree on the team id", "La fuente usa un número de equipo en la tabla y otro en los partidos."),
    ("report to the provider; keep both ids, never merge them silently; the product shows the fixtures' team and marks the table row",
     "Avisar a la fuente. Guardar los dos números y no unirlos sin decirlo: la página enseña el equipo de los partidos y marca la fila de la tabla."),
    ("{where}: same games played, but goals or results differ between the provider's table and the fixtures ({n} rows)",
     "{where}: los mismos partidos jugados, pero los goles o los resultados de la tabla de la fuente no son los de los partidos (filas: {n})."),
    ("a result differs between /standings and /fixtures, or the table uses another phase",
     "Un resultado no es el mismo en la tabla y en los partidos, o la tabla es de otra fase."),
    ("{where}: points differ from the results for {n} team(s) - a deduction or an award; to confirm with the official table",
     "{where}: los puntos no salen de los resultados (equipos: {n}). Es una sanción o son puntos dados: hay que confirmarlo con la tabla oficial."),
    ("{where}: points differ from the results for {n} team(s) - a deduction or an award; to confirm with the official table; {m} row(s) agree once results "
     "decided off the pitch are counted: {each}",
     "{where}: los puntos no salen de los resultados (equipos: {n}). Es una sanción o son puntos dados: hay que confirmarlo con la tabla oficial. Además, hay "
     "filas que sí salen al contar lo decidido fuera de la cancha ({m}). {each}"),
    ("{where}: {m} row(s) agree once results decided off the pitch are counted: {each}",
     "{where}: hay filas que salen bien al contar lo decidido fuera de la cancha ({m}). {each}"),
    ("{where}: {n} team(s) in our newest table are not in the provider's", "{where}: en nuestra última tabla hay equipos que no están en la de la fuente ({n})."),
    ("{where}: the product shows the {a} table while the current season {b} has one at the provider",
     "{where}: la página enseña la tabla de {a} cuando la fuente ya tiene la de la temporada actual, {b}."),
    ("COMPETITION_TABLE picks the newest season WITH stored standings; the current season's table was never stored",
     "La página elige la última temporada que tiene tabla guardada, y la de la temporada actual no se guardó nunca."),
    ("{where}: the provider's table differs from the official one on {a} of {n} rows (played, points)",
     "{where}: la tabla de la fuente no es igual a la oficial en {a} de {n} filas (partidos jugados y puntos)."),
    ("{where}: our newest table differs from the official one on {a} of {n} rows", "{where}: nuestra última tabla no es igual a la oficial en {a} de {n} filas."),
    # what a league or its court decided (config/truth/official_decisions.json)
    ("DFB Sports Court, 9 Jan 2025: awarded 0-2 to Bochum (lighter thrown at Bochum's goalkeeper); appeal rejected by the DFB Federal Court, 28 Feb 2025",
     "El tribunal deportivo de la federación alemana le dio el partido al Bochum por 0-2 el 9 de enero de 2025, por un encendedor lanzado a su arquero; la "
     "apelación se rechazó el 28 de febrero."),
    ("abandoned after a pitch invasion; the LFP disciplinary commission (28 May 2026) homologated the 0-0 at the interruption (the provider: AWD 0-0)",
     "Se suspendió por una invasión de la cancha, y la comisión de disciplina de la liga francesa dio por bueno el 0-0 de ese momento el 28 de mayo de 2026."),
    ("pitch invasion at Palogrande, match not completed; Dimayor sanctions; the table counts 0-3 to Alianza",
     "Hubo invasión de la cancha en Palogrande y el partido no se terminó. La Dimayor sancionó, y la tabla cuenta 0-3 para Alianza."),
    ("stopped in the 63rd minute at 0-2 (pitch invasion); Dimayor ended it for lack of security and awarded 0-3 to Pereira",
     "Se paró en el minuto 63, con 0-2, por una invasión de la cancha. La Dimayor lo dio por terminado por falta de seguridad y le dio el 0-3 al Pereira."),
    ("pitch invasion at Palmaseca; Dimayor sanction; the table counts 0-3 to Pasto",
     "Hubo invasión de la cancha en Palmaseca. La Dimayor sancionó, y la tabla cuenta 0-3 para Pasto."),
    ("stopped at 2-0 after violence in the stands; Dimayor Resolution 080 of 2024 (2 Oct 2024) awarded the match to Junior (the table counts 0-3)",
     "Se paró con 2-0 por violencia en las tribunas. La Dimayor le dio el partido a Junior con la Resolución 080 de 2024, del 2 de octubre: la tabla cuenta 0-3."),
    ("ANFP Tribunal de Disciplina: La Calera fielded more foreigners than allowed; the match awarded 3-0 to Everton (6 points taken from La Calera in two "
     "matches; ratified 8 Apr 2026; La Calera appealed to CAS, pending on 30 Sep 2026)",
     "La Calera puso más extranjeros de los permitidos y el Tribunal de Disciplina de la ANFP le dio el 3-0 a Everton. La Calera perdió 6 puntos en dos "
     "partidos, ratificado el 8 de abril de 2026; su apelación al TAS seguía pendiente el 30 de septiembre."),
    ("ANFP Tribunal de Disciplina: La Calera fielded more foreigners than allowed; the match awarded 0-3 to Cobresal (ratified 8 Apr 2026; CAS appeal pending "
     "on 30 Sep 2026)",
     "La Calera puso más extranjeros de los permitidos y el Tribunal de Disciplina de la ANFP le dio el 0-3 a Cobresal, ratificado el 8 de abril de 2026; la "
     "apelación al TAS seguía pendiente el 30 de septiembre."),
    # the phases of a competition
    ("{where}: until 4 Oct 2026 the Match Center showed {a} of {n} matches with a row from another table than the match's stage's ({b} with the two teams' rows "
     "from two different tables; {c} of them still to be played)",
     "{where}: hasta el 4 de octubre de 2026 la página enseñaba {a} de {n} partidos con una fila de otra tabla que la de su fase. Con los dos equipos en tablas "
     "distintas, {b}; por jugar, {c}."),
    ("NORMALIZER_BUG in the read path: SELECT DISTINCT ON (team_id) over every table of the season (core.standings keeps each table apart since 0048; the query "
     "did not)",
     "Un error al leer: se tomaba una fila por equipo entre todas las tablas de la temporada, sin mirar de cuál era."),
    ("4 Oct 2026 (be-51): the Match Center reads the table that ranks the match's stage (fbi.competitions.tables.match_tables); the competition page keeps each "
     "table apart",
     "Desde el 4 de octubre de 2026 la página del partido lee la tabla de su fase, y la de la competición las enseña por separado."),
    ("{where}: the Match Center now shows {n} match side(s) with a table that does not rank the match's stage",
     "{where}: la página enseña ahora equipos con una tabla que no es la de la fase de su partido ({n})."),
    ("{where}: {n} golden expectation(s) not met", "{where}: hay comprobaciones de referencia que no se cumplen ({n})."),
    ("{where}: the table {label} ({n} teams) ranks no stage the round labels name (a period or special table): shown on the competition page, never for a match",
     "{where}: la tabla {label}, de {n} equipos, no es de ninguna fase que nombren las rondas (es de un periodo, o especial). Sale en la página de la "
     "competición y nunca en un partido."),
    ("{where}: the stage {label} has finished matches but the provider's newest table answer holds no table for it (its other stages have one): its matches are "
     "shown without a table",
     "{where}: la fase {label} tiene partidos terminados, pero la última respuesta de la fuente no trae su tabla, y sí las de las otras fases. Sus partidos "
     "salen sin tabla."),
    # the competitions
    ("{n} tracked competitions: {cause}", "Competiciones que seguimos: {n}. {cause}"),
    ("we track a competition the provider no longer lists", "Seguimos una competición que la fuente ya no da."),
    ("our league/cup type differs from the provider's", "La tenemos como liga y para la fuente es copa, o al revés."),
    ("our country differs from the provider's", "El país que tenemos no es el que da la fuente."),
    ("our current season is older than the provider's: the product shows last season as current",
     "La temporada que tenemos como actual es anterior a la de la fuente: la página enseña la pasada como si fuera la de ahora."),
    ("our current season or its dates differ from the provider's", "La temporada actual, o sus fechas, no son las que da la fuente."),
    ("a season the provider has (since the migration floor) is missing", "Falta una temporada que la fuente sí tiene."),
    ("a season row exists but none of its fixtures was migrated", "La temporada está creada, pero no se trajo ninguno de sus partidos."),
    ("{n} groups of tracked competitions share a name and country", "Hay grupos de competiciones que seguimos con el mismo nombre y país ({n})."),
    # the history of a team
    ("{n} of {m} sampled thin-history teams: {cause}", "De los equipos con poca historia que se revisaron ({m}), hay {n} en este caso. {cause}"),
    ("the provider has these teams in seasons of tracked competitions that were never migrated",
     "La fuente tiene a estos equipos en temporadas que no se trajeron nunca, de competiciones que seguimos."),
    ("migrate those seasons (fixtures only)", "Traer esas temporadas, solo los partidos."),
    ("seasons we hold lack this team's matches", "En temporadas que sí tenemos faltan los partidos de estos equipos."),
    ("re-sync the full season fixture list", "Volver a leer la lista entera de partidos de la temporada."),
    ("two team rows share a name and country: the history is split between ids (or two clubs share a name)",
     "Dos equipos tienen el mismo nombre y país: la historia está repartida entre dos números, o son dos clubes que se llaman igual."),
    ("confirm against the provider's team pages; merge only through an alias map",
     "Confirmarlo con las fichas de la fuente, y unirlos solo si queda anotado que son el mismo."),
    ("the provider lists no league for these teams", "La fuente no da ninguna liga de estos equipos."),
    ("these teams play in competitions PrediGol does not track; what we hold is every match of theirs in what we track",
     "Estos equipos juegan competiciones que PrediGol no sigue. Lo que tenemos son todos sus partidos en las que sí."),
    # the reference seasons, the lists of matches and the fields
    ("{where}: golden checks below {share}: {shares}", "{where}: hay comprobaciones de referencia por debajo del {share}. Coinciden así: {shares}."),
    ("{n} {dataset} findings on {field} ({kind})", "Hallazgos en {dataset}: {n}. Dato: {field}. Caso: {kind}."),
    ("{n} provider fields that carry values are dropped useful field by our normalizers",
     "Datos que la fuente manda con valor y que no guardamos, aunque servirían: {n}."),
    ("{n} provider fields that carry values are unsupported field by our normalizers",
     "Datos que la fuente manda con valor y que no tienen dónde guardarse: {n}."),
    ("store the useful ones (new columns, from RAW, no requests)", "Guardar los que sirven, sacándolos de las respuestas que ya tenemos, sin pedir nada nuevo."),
    ("decide: store or ignore, and say why", "Decidir si se guardan o no, y decir por qué."),
    ("{n} stored fields are read by no feature, model, pick or page", "Datos guardados que no lee ninguna página, ningún modelo ni ningún pick: {n}."),
    ("{endpoint}: {n} field(s) the provider sends with values and that a page, a market or a model could use are dropped by our normalizer (or kept far less "
     "often than sent)",
     "{endpoint}: hay datos que servirían a una página, un mercado o un modelo y que no se guardan, o se guardan muchas menos veces de las que llegan ({n})."),
    ("store them from RAW (new columns or tables; no new requests) and normalize them from now on",
     "Guardarlos, sacándolos de las respuestas que ya tenemos, sin pedir nada nuevo, y seguir haciéndolo desde ahora."),
    ("{endpoint}: {n} field(s) with values have no decision (store or ignore)", "{endpoint}: hay datos con valor de los que falta decidir si se guardan o no ({n})."),
    ("{endpoint}: {n} stored field(s) are read by no page and no model yet", "{endpoint}: hay datos guardados que todavía no lee ninguna página ni ningún modelo ({n})."),
    # who is who
    ("Every entity is keyed by the provider's id column (provider_team_id, provider_player_id, ...) with one provider: correct today, but the provider is "
     "implicit - a second source would need provider + provider_id",
     "Cada equipo, jugador y partido se identifica con el número que le da la fuente. Hoy es correcto porque hay una sola; con una segunda habría que guardar "
     "también de cuál es cada número."),
    ("add a provider column to the identity keys before any second data source", "Anotar la fuente junto al número antes de sumar una segunda."),
    ("{n} team names occur twice in one country under different provider ids (a club and its namesake, or one club split in two)",
     "Nombres de equipo que salen dos veces en un mismo país con números distintos: {n}. Son dos clubes que se llaman igual, o un club partido en dos."),
    ("check each pair on the provider's team page; merge only through an alias map",
     "Revisar cada pareja en la ficha de la fuente, y unirlos solo si queda anotado que son el mismo."),
    ("{n} people (same full name and birth date) have two or more provider player ids ({m} rows): their statistics are split",
     "Personas con el mismo nombre completo y la misma fecha de nacimiento que tienen dos números o más: {n} (filas: {m}). Sus estadísticas están repartidas."),
    ("an alias table provider_player_id -> canonical id, per provider evidence",
     "Una lista que diga qué números son de la misma persona, con la prueba de la fuente."),
    ("{n} provider player ids have match rows but no core.players row", "Jugadores con cifras de partidos y sin ficha propia: {n}."),
    ("fetch their profiles (/players/profiles?player)", "Pedir sus perfiles."),
    ("/coachs returns each coach's career (team, start, end); the coachs reference feed has not asked about any team yet, so no tenure can be read from the "
     "database",
     "La fuente da la carrera de cada técnico (equipo, comienzo y final), pero todavía no se ha preguntado por ningún equipo: no se puede saber cuánto lleva "
     "cada uno."),
    ("core.coach_profiles / core.coach_careers, filled weekly per tracked team by the coachs reference feed (be-58)",
     "Guardar la ficha y la carrera de cada técnico, equipo por equipo, todas las semanas."),
    ("is_national contradicts the competitions: {a} non-national rows play national-team competitions, {b} national rows play club competitions, and "
     "core.team_kind has not been computed",
     "La marca de selección no concuerda con lo que juega cada equipo. Sin la marca y en torneos de selecciones, {a}; con ella y en torneos de clubes, {b}. "
     "Falta calcular la clasificación propia."),
    ("PrediGol's own classification contradicts its rule: {a} national sides play competitive club football, {b} clubs play only national-team competitions",
     "La clasificación de PrediGol contradice su propia regla. Selecciones que juegan torneos de clubes, {a}; clubes que solo juegan torneos de selecciones, {b}."),
    ("{a} of {n} sampled {people} differ from the provider's current record ({m} field difference(s))",
     "De los {n} {people} revisados, {a} no concuerdan con la ficha actual de la fuente (datos distintos: {m})."),
    ("the provider flags {who} as {side}; it {cause} - PrediGol treats it as {ours} (core.team_kind) and the product never shows it in the other role",
     "La fuente marca a {who} como {side}. {cause} PrediGol lo trata como {ours}, y la página nunca lo enseña como lo otro."),
    ("plays competitive club football", "Juega torneos de clubes."),
    ("plays only national-team competitions", "Solo juega torneos de selecciones."),
    ("the provider's flag", "No ha jugado nada que lo aclare: vale lo que dice la fuente."),
    ("unknown", "No se sabe qué es."),
    ("core.team_kind (migration 0060): national or club from the competitions a side plays", "Decidir si es selección o club por los torneos que juega."),
    ("one name and country, {n} provider ids {ids}: kept apart, never merged silently",
     "Un mismo nombre y país con {n} números de la fuente, {ids}: van aparte y nunca se unen sin decirlo."),
    ("{a} of {n} teams of current tracked seasons have no a logo", "De los {n} equipos de temporadas en curso, {a} no tienen escudo."),
    ("{a} of {n} teams of current tracked seasons have no a squad read in the last 14 days",
     "De los {n} equipos de temporadas en curso, {a} no tienen una nómina leída en los últimos 14 días."),
    ("{who}'s club is shown as {team}, a national side", "La página da a {team}, que es una selección, como el club de {who}."),
    ("{who}'s national team is shown as {team}, a club", "La página da a {team}, que es un club, como la selección de {who}."),
    # the figures of the players
    ("{where}: the provider counts more appearances than our match rows ({figures}); finished team matches without any player rows: {n}",
     "{where}: la fuente cuenta más partidos jugados que los nuestros ({figures}). Partidos terminados de su equipo sin cifras de ningún jugador: {n}."),
    ("per-match player statistics not fetched for some finished fixtures", "No se pidieron las cifras de los jugadores de algunos partidos terminados."),
    ("backfill /fixtures/players for the listed fixtures", "Pedir las cifras de los jugadores de esos partidos."),
    ("{where}: the provider's season figures count more than its own match data ({figures}): {n} finished match(es) of his team were fetched and came back with "
     "an empty players block",
     "{where}: en la fuente, las cifras de la temporada cuentan más que las de sus propios partidos ({figures}). Partidos terminados de su equipo que se pidieron "
     "y volvieron sin cifras de jugadores: {n}."),
    ("provider coverage: no per-match player statistics for these matches (core.fixture_detail_coverage: block present, 0 rows)",
     "La fuente no tiene las cifras de los jugadores de estos partidos."),
    ("{where}: our match rows have more appearances than the provider's season figures ({figures}); its player statistics update several times a week",
     "{where}: contamos más partidos jugados que las cifras de la temporada de la fuente ({figures}), que se actualizan varias veces por semana."),
    ("{where}: every finished match of his team has player rows, yet the provider's season figures count more appearances ({figures}) - its per-match players "
     "lists omit him where its aggregate counts him",
     "{where}: todos los partidos terminados de su equipo tienen cifras de jugadores, y aun así la fuente cuenta más en la temporada ({figures}). En la lista de "
     "algún partido no lo pone y en el total sí lo cuenta."),
    ("{where}: the provider's season figures ({figures}) disagree with its own per-match data, which our rows equal exactly (re-read today: {n} matches)",
     "{where}: en la fuente, las cifras de la temporada ({figures}) no concuerdan con las de cada partido, que son exactamente las nuestras (partidos vueltos a "
     "leer: {n})."),
    ("provider: /players (season aggregate) and /fixtures?ids (per match) disagree; ours follow the per-match data",
     "En la fuente no concuerdan el total de la temporada y la suma de los partidos. Los nuestros siguen los partidos."),
    ("{where}: our stored match rows differ from the provider's per-match data today ({totals} vs {others}): the provider corrected matches after we stored them",
     "{where}: lo que guardamos de sus partidos no es lo que la fuente dice hoy, porque los corrigió después. Nosotros: {totals}. La fuente: {others}."),
    ("per-match player rows are fetched once; later provider corrections are not re-read",
     "Las cifras de cada partido se piden una sola vez: si la fuente las corrige después, no se vuelven a leer."),
    ("re-fetch the season's match details (fixture_details units) - new rows, the old kept in RAW",
     "Volver a pedir el detalle de los partidos de la temporada. Lo anterior se conserva."),
    ("{where}: same appearances, different figures ({figures})", "{where}: los mismos partidos jugados y cifras distintas ({figures})."),
    ("the provider's season aggregate and its per-match rows disagree", "En la fuente no concuerdan el total de la temporada y las cifras de cada partido."),
    ("{where}: the product shows '{team}' (a national team) as his club; his club is unknown",
     "{where}: la página enseña a «{team}», una selección, como su club, y no se sabe cuál es."),
    ("{where}: the product shows '{team}' (a national team) as his club; his club is {club}",
     "{where}: la página enseña a «{team}», una selección, como su club, y su club es {club}."),
    ("PLAYER_AGG / PLAYERS_ACTIVE label a player with the team of his last appearance", "A cada jugador se le ponía el equipo con el que jugó la última vez."),
    ("show current_club (squad / career), national_team and last_appearance_team as three fields",
     "Enseñar por separado su club, su selección y el equipo de su último partido."),
    ("'Apps' counts every stored match row, including substitutes who never came on: {a} of {n} audited players have such rows",
     "Los partidos jugados contaban también a los suplentes que no entraron: les pasa a {a} de los {n} jugadores revisados."),
    ("count(*) over core.fixture_player_stats; unused substitutes are stored with minutes NULL",
     "Se contaban todas las filas, y la de un suplente que no entró se guarda sin minutos."),
    ("appearances = rows with minutes > 0", "Contar solo los partidos en los que tuvo minutos."),
    ("The player figures add 400 days of every competition (league, cups, continental, national team): {a} of {n} audited players mix several; the provider's "
     "figures are per team, league and season",
     "Las cifras del jugador suman 400 días de todas las competiciones (liga, copas, torneos continentales y selección): {a} de los {n} jugadores revisados "
     "mezclan varias. Las de la fuente son por equipo, liga y temporada."),
    ("aggregation scope: a rolling window with no competition or season", "Se sumaban los últimos días sin separar competición ni temporada."),
    ("per competition and season blocks (the provider's scope), the rolling total labelled as such",
     "Un bloque por competición y temporada, como hace la fuente, y el total de los últimos días con su nombre."),
    ("{n} provider blocks belong to tracked competitions whose season was never migrated (Friendlies Clubs before the current season, seasons before 2018)",
     "Bloques de la fuente que son de competiciones que seguimos y de una temporada que no se trajo nunca: {n}. Son amistosos de clubes de antes de la temporada "
     "actual y temporadas anteriores a 2018."),
    ("historical migration scope", "Es hasta donde llegó la carga de la historia."),
    ("migrate those seasons if the product should show them; otherwise say the scope",
     "Traer esas temporadas si la página las va a enseñar; si no, decir hasta dónde llega."),
    ("Starts differ by 1-2 in {n} blocks: the provider's season 'lineups' and its per-match substitute flag (which we count) disagree",
     "En {n} bloques las veces que fue titular difieren en 1 o 2: en la fuente no concuerdan las de la temporada y la marca de suplente de cada partido, que es "
     "la que contamos."),
    ("the provider sent a rating of 0 for {a} match rows with minutes ({b} matches, {c} competition seasons; {n} rows in all): a player it did not rate - and "
     "its season ratings average those zeros",
     "La fuente puso un 0 de calificación a jugadores que sí tuvieron minutos: {a} veces, en {b} partidos de {c} temporadas ({n} filas en total). Son jugadores "
     "que no calificó, y sus promedios de la temporada cuentan esos ceros."),
    ("the provider's sentinel for 'not rated' is 0 in some matches (null in most)",
     "En algunos partidos la fuente escribe un 0 cuando no calificó a un jugador; en la mayoría lo deja vacío."),
    ("stored as sent; product reads show no rating for a 0 and average only real ratings; the provider's season rating in the top lists says how many unrated "
     "matches it counts (unrated_matches)",
     "Se guarda como llega. La página no enseña calificación cuando es un 0 y promedia solo las de verdad; en las listas de los mejores, la de la temporada dice "
     "cuántos partidos sin calificar cuenta."),
    ("player {id}: the provider differs from {source} on {names}", "Jugador {id}: la fuente no concuerda con {source} en {names}."),
    # the figures of the teams
    ("/teams/statistics counts a match settled on penalties as won/lost and gives the shoot-out winner one goal; our fixtures (and football's result) keep it a "
     "draw - figures differ by definition only",
     "La fuente cuenta como ganado o perdido un partido decidido por penales y le suma un gol al que gana la tanda. Para nosotros, y para el resultado oficial, "
     "es un empate: las cifras difieren solo por definición."),
    ("provider definition", "Así lo define la fuente."),
    ("never compare those two numbers without saying which rule each uses", "No comparar nunca esos dos números sin decir qué regla sigue cada uno."),
    ("The team page's record adds every recorded result of the team in every competition and season ({a} of {n} audited teams mix several competitions); the "
     "provider's team statistics, the widget and the standings are per league and season",
     "El balance de la página del equipo suma todos sus resultados, de todas las competiciones y temporadas ({a} de los {n} equipos revisados mezclan varias). "
     "Las estadísticas de la fuente y las tablas son por liga y temporada."),
    ("aggregation scope: no league/season filter, national-team, cup and friendly results included",
     "Se sumaba sin separar liga ni temporada: entraban copas, amistosos y partidos de selecciones."),
    ("record per competition and season (default: the current domestic league), the scope written on the page; the lifetime figure only labelled as such",
     "Un balance por competición y temporada, de entrada el de la liga actual, y dicho en la página; el de toda la historia, solo con su nombre."),
    ("{where}: the provider counts {a} games, our finished fixtures {b}", "{where}: la fuente cuenta {a} partidos y nosotros tenemos {b} terminados."),
    ("finished fixtures or results missing for this league-season", "Nos faltan partidos terminados, o sus resultados, en esta liga y temporada."),
    ("re-sync the season's full fixture list", "Volver a leer la lista entera de partidos de la temporada."),
    ("{where}: our fixtures have {a} finished games, the provider's team statistics {b} (last match {when})",
     "{where}: tenemos {a} partidos terminados y las estadísticas de la fuente cuentan {b}. El último empezó el {when}."),
    ("/teams/statistics is refreshed twice a day and lags", "La fuente actualiza las estadísticas de los equipos dos veces al día, y va atrasada."),
    ("{where}: same games, different figures ({names})", "{where}: los mismos partidos y cifras distintas en {names}."),
    ("a result or a home/away side differs between /teams/statistics and /fixtures, or the provider counts a game differently (awarded, shoot-out)",
     "Un resultado, o quién era local, no es lo mismo en las estadísticas y en los partidos, o la fuente cuenta un partido de otra manera (dado por ganado, o "
     "decidido por penales)."),
    # what the provider offers and what is kept of its answers
    ("{endpoint} ({summary}) is never requested and what it serves is not obtained otherwise", "{endpoint}: no se pide nunca, y lo que da no se consigue de otra forma."),
    ("{endpoint} ({summary}) is never requested and what it serves is not obtained otherwise: {cause}",
     "{endpoint}: no se pide nunca, y lo que da no se consigue de otra forma. {cause}"),
    ("{endpoint} is partial: {each}", "{endpoint}: se pide, pero solo se aprovecha una parte. {each}"),
    ("{endpoint} is covered: {each}", "{endpoint}: lo que da ya llega con otra respuesta. {each}"),
    ("half=true (first and second half statistics, from the 2024 season) is not requested: one request per match (~200 a day); the contract probe confirmed the "
     "statistics_1h / statistics_2h blocks",
     "Las estadísticas de cada tiempo, que existen desde la temporada 2024, no se piden: costarían una petición por partido, unas 200 al día."),
    ("{endpoint}: the provider sends {a} field(s) its documentation's example does not show (in {n} stored payloads)",
     "{endpoint}: la fuente manda datos que no salen en el ejemplo de su documentación ({a}, vistos en {n} respuestas guardadas)."),
    ("{endpoint}: the integration map says it is requested, but no RAW payload of it is stored",
     "{endpoint}: consta como pedido, pero no hay ninguna respuesta suya guardada."),
    ("RAW payload {id} ({endpoint} {params}, fetched {when}) is {damage}: {size} bytes on disk, {b} recorded; {n} normalized rows name it and cannot be re-derived "
     "from it",
     "La respuesta {id}, guardada el {when}, está {damage}: {size}, y constan {b}. Las filas que salieron de ella no se pueden volver a sacar ({n})."),
    ("RAW payload {id} ({endpoint} {params}, fetched {when}) is {damage}: {size} bytes on disk, {b} recorded; {n} normalized rows name it and cannot be re-derived "
     "from it; written before the store synced its files (e4385bc, 4 Oct 2026 18:35 UTC): the cause is fixed and the damage bounded",
     "La respuesta {id}, guardada el {when}, está {damage}: {size}, y constan {b}. Las filas que salieron de ella no se pueden volver a sacar ({n}). Es de "
     "antes del arreglo del 4 de octubre de 2026: ya no puede volver a pasar."),
    ("RAW payload {id} ({endpoint} {params}, fetched {when}) is {damage}: {size} bytes on disk, {b} recorded; {n} normalized rows name it and cannot be re-derived "
     "from it; written before the store synced its files (e4385bc, 4 Oct 2026 18:35 UTC): the cause is fixed and the damage bounded, and every row naming it is "
     "in-play data no model reads",
     "La respuesta {id}, guardada el {when}, está {damage}: {size}, y constan {b}. Las filas que salieron de ella no se pueden volver a sacar ({n}), pero "
     "son de partidos en juego y no las lee ningún modelo. Es de antes del arreglo del 4 de octubre de 2026: ya no puede volver a pasar."),
    ("the payload was renamed into place before its bytes reached the disk, and the machine stopped (every damaged payload of 4 Oct 2026 was written between "
     "02:57:16 and 02:57:46 UTC)",
     "El archivo se dio por guardado antes de que sus datos llegaran al disco, y la máquina se apagó. Todos los dañados se escribieron en el mismo medio minuto "
     "del 3 de octubre de 2026, a las 9:57 p. m."),
    ("the store syncs each payload before the rename and the directory after it, and rewrites an empty file from the same body (be-58); the damaged file itself "
     "cannot be repaired - RAW is evidence - and the rows written from it at the time are kept",
     "Ahora cada archivo se asegura en el disco antes de darlo por guardado, y uno vacío se vuelve a escribir con la misma respuesta. El dañado no se arregla, "
     "porque es una prueba, y lo que se sacó de él en su momento se conserva."),
)
"""Every sentence of the evidence ledger: the claim, its cause and its fix."""

FINDINGS: Final[tuple[tuple[str, str], ...]] = (
    # the matches and their results
    ("the provider lists this fixture for a season we track; we do not have it", "La fuente da este partido en una temporada que seguimos, y no lo tenemos."),
    ("the sides of a fixture are its identity", "Los dos equipos son lo que identifica a un partido."),
    ("row last written {when}", "Se escribió por última vez el {when}."),
    ("row last written None", "No consta cuándo se escribió por última vez."),
    ("the stored group does not follow from the stored status", "El grupo guardado no corresponde al estado guardado."),
    ("the stored group does not follow from the stored status (the provider spells it {word})",
     "El grupo guardado no corresponde al estado guardado, que la fuente escribe {word}."),
    ("kicked off {when}; the provider has not updated it yet (it can take up to 48 h for some competitions)",
     "Empezó el {when}. La fuente todavía no lo ha actualizado: en algunas competiciones tarda hasta 48 horas."),
    ("played, stored as {status}", "Ya se jugó, y lo tenemos guardado como {status}."),
    ("played, stored as {status} (the provider spells it {word})", "Ya se jugó (la fuente lo escribe {word}), y lo tenemos guardado como {status}."),
    ("{now}, stored as {status}", "La fuente dice {now}, y lo tenemos guardado como {status}."),
    ("{now}, stored as {status} (the provider spells it {word})", "La fuente dice {now} (lo escribe {word}), y lo tenemos guardado como {status}."),
    ("(the provider spells it {word})", "La fuente lo escribe {word}."),
    ("the database holds a score for a match the provider says was not played to a conclusion",
     "Tenemos un marcador de un partido que, según la fuente, no llegó a terminar."),
    ("the provider's score blocks contradict each other; no result is stored rather than a wrong one",
     "Los marcadores que da la fuente se contradicen entre sí: no se guarda ninguno antes que guardar uno equivocado."),
    ("we hold a fixture the provider no longer lists for this season", "Tenemos un partido que la fuente ya no da en esta temporada."),
    ("we hold a fixture the provider no longer lists for this season (re-numbered or deleted); a scheduled one would be captured and predicted for nothing",
     "Tenemos un partido que la fuente ya no da en esta temporada: le cambió el número o lo borró. Si está programado, se leerían sus cuotas y se pronosticaría "
     "para nada."),
    ("stored in the provider's mixed-case spelling", "Está guardado con las mayúsculas y minúsculas de la fuente."),
    ("the group does not follow from the status", "El grupo no corresponde al estado."),
    ("finished, the provider's score blocks agree, and still no result: ours to fix",
     "Terminó, los marcadores de la fuente concuerdan y aun así no hay resultado: nos toca arreglarlo."),
    ("the provider's own score blocks contradict each other, so no 90-minute score can be told; the writer keeps no result rather than a wrong one, and models, "
     "ratings and settlement leave the match out",
     "Los marcadores que da la fuente se contradicen entre sí y no se puede saber cómo iba a los 90 minutos. No se guarda ninguno antes que guardar uno "
     "equivocado, y el partido queda fuera de los modelos, de la fuerza de los equipos y de lo que se liquida."),
    ("a score stored for a match not recorded as finished", "Hay un marcador guardado de un partido que no consta como terminado."),
    ("not asked again since the match should have ended", "No se ha vuelto a preguntar desde que el partido debió terminar."),
    ("not asked again since the match should have ended (last asked {when})",
     "No se ha vuelto a preguntar desde que el partido debió terminar. La última vez fue el {when}."),
    ("kicked off {when}; asked again after it should have ended and the provider still says so (a result can take up to 48 h for some competitions)",
     "Empezó el {when}. Se volvió a preguntar después de la hora en que debió terminar y la fuente sigue diciendo lo mismo: en algunas competiciones un resultado "
     "tarda hasta 48 horas."),
    ("kicked off {when}, more than 48 h ago, and the provider still has no outcome: postponed or abandoned without saying so? Pages show it as not played",
     "Empezó el {when}, hace más de 48 horas, y la fuente sigue sin dar un resultado: puede que se aplazara o se suspendiera sin decirlo. En la página sale como "
     "no jugado."),
    ("the same pairing twice within 36 hours, and nothing keeps both out of the models",
     "El mismo cruce está dos veces en 36 horas, y nada impide que los dos entren en los modelos."),
    ("the provider lists the pairing twice within 36 hours; the historical validation quarantined both, so no model, rating or backtest reads either",
     "La fuente da el mismo cruce dos veces en 36 horas. Los dos están apartados: no los leen los modelos, la fuerza de los equipos ni las pruebas con partidos "
     "pasados."),
    ("fixtures missing from our database (or a phase the table counts differently)", "Nos faltan partidos, o la tabla cuenta una fase de otra manera."),
    # the detail of a match
    ("the match detail was never fetched", "El detalle del partido no se ha pedido nunca."),
    ("detail fetched {n} min after kick-off", "El detalle se pidió {n} minutos después del inicio."),
    ("detail fetched {n} min after kick-off (before the match could end)", "El detalle se pidió {n} minutos después del inicio, antes de que el partido pudiera terminar."),
    ("detail fetched at an unknown time", "No consta a qué hora se pidió el detalle."),
    ("the provider re-numbered its substitutions after we stored them: same minute, team and player",
     "La fuente cambió la numeración de las sustituciones después de guardarlas: son el mismo minuto, el mismo equipo y el mismo jugador."),
    ("the provider revised the timeline after we stored it", "La fuente corrigió los sucesos del partido después de guardarlos."),
    # the tables
    ("the provider serves no table for this season now", "La fuente ya no da tabla para esta temporada."),
    ("taken before the last finished match ({when}) could have ended; {n} h old",
     "Es de antes de que pudiera terminar el último partido jugado, que empezó el {when}. Tiene {n} horas."),
    ("one team in two tables of the same season is stored once (the key has no group)",
     "Un equipo que sale en dos tablas de la misma temporada se guarda una sola vez."),
    ("the provider updated its table at {when}, after our last ask at {then}; the next refresh takes it",
     "La fuente actualizó su tabla el {when}, después de nuestra última lectura, del {then}: la próxima la recoge."),
    ("our table is behind the provider's", "Nuestra tabla va por detrás de la de la fuente."),
    ("home/away split, the zone description and the provider's own update time are dropped at ingestion",
     "Al guardar la tabla se pierden las cifras de local y de visitante, lo que significa cada puesto y la hora en que la fuente la actualizó."),
    ("a league with finished matches and no table", "Es una liga con partidos terminados y sin tabla."),
    ("the provider had not updated it when we last asked", "La fuente no la había actualizado la última vez que se preguntó."),
    ("not re-requested since the match ended", "No se ha vuelto a pedir desde que terminó el partido."),
    ("the table counts fewer matches than we hold (a split season, or a table behind)",
     "La tabla cuenta menos partidos de los que tenemos: es una temporada partida en dos, o una tabla atrasada."),
    # the people, the teams and the grounds
    ("the provider returned nothing for this id", "La fuente no devolvió nada para este número."),
    ("the competition scope and the rating weights read this flag", "De este dato dependen las competiciones que cuentan y el peso de cada partido."),
    ("no season profile served for this player and season", "La fuente no da el perfil de este jugador en esa temporada."),
    ("the player profile was never fetched", "El perfil del jugador no se ha pedido nunca."),
    ("current squads (shirt numbers, positions) are never fetched", "Las nóminas actuales, con número de camiseta y posición, no se piden nunca."),
    ("{n} finished with a result, not quarantined and older than the last refresh ({when}), yet unrated",
     "Partidos terminados, con resultado, sin apartar y anteriores al último cálculo ({when}) que siguen sin contar en la fuerza de los equipos: {n}."),
    ("{n} finished with a result, not quarantined and older than the last refresh (no refresh has completed), yet unrated",
     "Partidos terminados, con resultado y sin apartar que siguen sin contar en la fuerza de los equipos: {n}. Todavía no ha terminado ningún cálculo."),
    ("{n} whose profile (/players/profiles) was never read", "Jugadores con el perfil sin leer: {n}."),
    ("the provider's profile does not have it: asked, nothing to store", "El perfil de la fuente no lo trae: se preguntó, y no había nada que guardar."),
    ("two provider ids with one name and country: a duplicate, or two sides (men/women, B team)",
     "Son dos números de la fuente con el mismo nombre y país: un duplicado, o dos equipos distintos (masculino y femenino, o el equipo B)."),
    ("the ground hosts {who} home matches, but its country is neither the competition's nor the home club's ({countries})",
     "En este estadio se juegan partidos de {who}, pero su país no es el de la competición ni el del club local ({countries})."),
    ("{each}. Not corrected here (scripts.repair_venue_city)", "{each} Aquí solo se avisa: no se corrige."),
    ("the newest stored provider record of the venue ({source}) says '{city}'", "La última ficha del estadio que da la fuente dice «{city}»."),
    ("the provider's own record ({source}) says the same", "La ficha de la fuente dice lo mismo."),
    ("{a} of the {n} fixture payloads that name this ground give this city ({cities})",
     "Partidos que nombran este estadio, {n}; los que dan esta ciudad, {a} ({cities})."),
    ("no fixture payload names a city for this ground", "Ningún partido dice la ciudad de este estadio."),
    ("'{city}' is otherwise the city of grounds in {countries} only, none in {country}",
     "«{city}» solo es la ciudad de estadios de {countries}, y de ninguno de {country}."),
    ("the match page shows this fixture's own city; {n} other home matches of the club at this ground name '{city}'",
     "La página enseña la ciudad que trae este partido, y los otros partidos de local del club en este estadio ({n}) dicen «{city}»."),
    # the prices and the competitions
    ("our answer carried the provider's current update stamp, so they should be identical",
     "Nuestra respuesta traía la misma hora de actualización que da ahora la fuente: deberían ser iguales."),
    ("the provider answered with an update stamp older than the answer we captured (it caches each URL): ours is the newer price",
     "La fuente contestó con una hora de actualización más vieja que la de la respuesta que ya teníamos: la cuota más nueva es la nuestra."),
    ("a pre-match series must end at kick-off, or a backtest reads the future",
     "Las cuotas de antes del partido tienen que acabar en el inicio; si no, una prueba con partidos pasados estaría leyendo el futuro."),
    ("which season is current decides what the worker refreshes", "La temporada marcada como actual decide qué se vuelve a leer."),
    ("the provider marks no season of this competition as current", "La fuente no marca ninguna temporada de esta competición como la actual."),
    ("seen in today's sample", "Sale en la muestra de hoy."),
    ("absent from every /odds payload we stored", "No sale en ninguna respuesta de cuotas guardada."),
)
"""The note of a finding of a data truth audit (``audit.truth_findings``)."""

REPAIRS: Final[tuple[tuple[str, str], ...]] = (
    ("the provider spells some short statuses in mixed case (Canc, Abd); the group map was case-sensitive and defaulted them to scheduled",
     "La fuente escribe algunos estados con mayúsculas y minúsculas (Canc, Abd), y se tomaban por programados."),
    ("the provider moved this fixture to league {a} season {b}", "La fuente pasó este partido a la liga {a}, temporada {b}."),
    ("the provider changed the sides of this fixture", "La fuente cambió los equipos de este partido."),
    ("the provider names the teams that played it", "La fuente ya nombra a los equipos que lo jugaron."),
    ("the provider's table counts nothing though matches have been played", "La tabla de la fuente no cuenta nada, y ya se han jugado partidos."),
    ("the provider's table counts more matches than its clubs have played, without some of the clubs that have",
     "La tabla de la fuente cuenta más partidos de los que han jugado sus clubes, y le faltan algunos que sí jugaron."),
    ("the provider's table leaves out clubs that have played, and their places empty",
     "La tabla de la fuente deja fuera a clubes que ya jugaron, con su puesto vacío."),
    ("the provider's table has a club that plays no match of the season", "La tabla de la fuente tiene un club que no juega ningún partido de la temporada."),
    ("the provider's table adds the matches of the ties that follow the ranked phase",
     "La tabla de la fuente suma los partidos de las eliminatorias que siguen a la fase de tabla."),
    ("the provider's table does not count what the league decided off the pitch", "La tabla de la fuente no cuenta lo que la liga decidió fuera de la cancha."),
    ("the provider's table counts the annulled matches of a club that left the season",
     "La tabla de la fuente cuenta los partidos anulados de un club que dejó la temporada."),
    ("the provider labels {n} table label(s) twice in {where} ({labels}); the old writer merged those tables and dropped {m} row(s). New snapshot from the same "
     "payload with the fixed parser; the old snapshot is kept unchanged",
     "En {where} la fuente da dos veces el mismo nombre de tabla ({labels}), y al juntarlas se perdían filas ({m}). Se guardó una tabla nueva con la misma "
     "respuesta, bien leída; la vieja se conserva."),
    ("{column} is a signed metric; the normaliser dropped the negative value as not a statistic (fixed 5 Oct 2026); restored from the RAW payload the row was "
     "written from",
     "Es un dato que puede ser negativo, y se descartaba por serlo (arreglado el 5 de octubre de 2026). Se recuperó de la respuesta original."),
    ("the provider's venue id 0 means 'no id': it was keyed as one venue shared by 154 stadiums; the fixture keeps the venue its payload named "
     "(venue_name/venue_city)",
     "En la fuente, el estadio número 0 quiere decir que no tiene número, y se tomaba por un solo estadio que compartían 154. El partido conserva el estadio que "
     "traía."),
    ("a fixture's venue block had overwritten the venue's own name or city; restored from the payload that described the venue",
     "Un partido había cambiado el nombre o la ciudad del estadio. Se recuperó de la respuesta que lo describe."),
    ("the venue control (fbi.truth.venues) found the stored city contradicted; restored from the newest stored provider record of the venue",
     "La revisión de los estadios encontró que la ciudad guardada no concordaba. Se tomó de la última ficha del estadio que da la fuente."),
    ("the venue control (fbi.truth.venues) found this home match's city given by no other home match of the club at its ground; set to the city those matches "
     "give",
     "La revisión de los estadios encontró una ciudad que no da ningún otro partido de local del club en ese estadio. Se puso la que dan los demás."),
    ("the pre-0048 writer kept one row per team; the rows of the season's other tables were added from the same provider payload (nothing updated or deleted)",
     "Antes se guardaba una fila por equipo. Se sumaron las de las otras tablas de la temporada, de la misma respuesta, sin cambiar ni borrar nada."),
    ("table snapshot of {when} written before revision 0048 recorded the payload; traced to the /standings payload whose rows it holds value for value",
     "Es una tabla del {when}, de cuando no se anotaba de qué respuesta salía. Se encontró la respuesta que tiene sus mismas filas, valor por valor."),
)
"""The reason of a repair of what was stored (``audit.data_repairs``). The ones a person wrote by hand are his words, and are not here."""

NOW: Final[tuple[tuple[str, str], ...]] = (
    # why a model cannot value a match yet (``fbi.truth.gate``)
    ("a side has {a} scored matches in two years (needs {n})", "Un equipo tiene {a} partidos con marcador en dos años, y hacen falta {n}."),
    ("a side has no Elo rating before kick-off", "Un equipo no tiene fuerza calculada antes del inicio."),
    ("the provider publishes no match statistics here", "La fuente no da estadísticas de los partidos de esta competición."),
    ("a side has shot data for {a} matches (needs {n})", "De un equipo hay tiros de {a} partidos, y hacen falta {n}."),
    ("{n} bookmaker(s) in the newest capture", "Casas en la última lectura: {n}."),
    ("not priced yet", "Todavía no tiene cuotas."),
    ("no capture window reached yet", "Todavía no le toca ninguna lectura de cuotas."),
    ("captured at the T-{n} h window or later", "Se leyó {n} horas antes del inicio, o después."),
    ("asked; the provider had no prices", "Se preguntó, y la fuente no tenía cuotas."),
    ("not covered", "La fuente no da cuotas de esta competición."),
    ("the T-{n} h window passed and it was never asked for", "Pasó la lectura de {n} horas antes del inicio, y no se pidió."),
    ("newest price {a} h old; the T-{n} h window passed without a capture",
     "La última cuota tiene {a} horas, y la lectura de {n} horas antes del inicio pasó sin traer ninguna."),
    # what a dataset lacks (``fbi.truth.register``)
    ("{n} {things}(s) stale: the provider has newer data", "Hay {things} sin actualizar, y la fuente tiene datos más nuevos ({n})."),
    ("{n} {things}(s) never read", "Hay {things} sin leer nunca ({n})."),
    ("{n} open critical/high finding(s) at PrediGol's fault (evidence ledger)", "Hay hallazgos críticos o altos sin cerrar que son de PrediGol ({n})."),
    ("nothing to measure right now", "Ahora mismo no hay nada que medir."),
    ("the provider has no data for {share} of the {things}s (its coverage flag or its lag)",
     "La fuente no tiene datos del {share} de los casos ({things}), porque no los cubre o porque va atrasada."),
    ("no model reads it (product and reference only)", "Ningún modelo lo lee: es para la página y de consulta."),
    ("no dataset version is MODEL_READY (the newest, {version}, is {status}): models may not train",
     "Ninguna versión de los datos está lista para los modelos: no se pueden entrenar."),
    ("the dataset is {klass}", "El dato está {klass}."),
    ("required input, fresh, in a MODEL_READY dataset version", "Es un dato que los modelos necesitan, y está al día."),
    ("optional input, fresh, in a MODEL_READY dataset version", "Es un dato que los modelos usan si está, y está al día."),
    # the prices nobody asked for in time (``fbi.market.coverage``)
    ("{where}: {n} match(es) not asked for while the worker was running", "{where}: hay partidos sin pedir con el motor en marcha ({n})."),
    # the notes of the capture (``fbi.quality.metrics``)
    ("{n} request(s) recorded by runs were never billed to the daily counter: something is reaching the provider outside the quota",
     "Hay peticiones hechas que no están en la cuenta del día ({n}): algo está pidiendo datos por fuera del cupo."),
    ("{n} request(s) today belong to no closed run, and {m} run(s) are open past their deadline: likely a crash (the run watchdog closes them)",
     "Hay peticiones de hoy que no son de ninguna tarea cerrada ({n}), y tareas abiertas más allá de su plazo ({m}): lo probable es que alguna se cayera. El "
     "vigilante las cierra."),
    ("{n} fixture(s) kicked off but are still recorded as not started; {m} of them were asked again after the match should have ended and the provider still has "
     "no outcome (its lag, up to 48 h for some competitions)",
     "Hay partidos que ya empezaron y siguen como no empezados ({n}). De esos, {m} se volvieron a preguntar después de la hora en que debían terminar y la fuente "
     "todavía no tiene resultado: en algunas competiciones tarda hasta 48 horas."),
    ("{n} priced fixture(s) passed a capture window without a price and {m} hold a price older than their last window, with /odds not asked since: ours to catch "
     "up",
     "Hay partidos con cuotas que pasaron una lectura sin traerlas ({n}) y otros con una cuota anterior a su última lectura ({m}), y no se han vuelto a pedir: nos "
     "toca ponernos al día."),
    ("no scheduled fixtures for active competitions in the horizon: coverage ratios are null, not zero",
     "No hay partidos programados de las competiciones activas en ese plazo: la cobertura queda vacía, que no es lo mismo que cero."),
    ("no snapshots in the last 24 h", "No se ha guardado ninguna cuota en las últimas 24 horas."),
    # the examples of what is behind (``fbi.truth.freshness``)
    ("fixture {id} {status} since {when}", "Partido {id}: sigue en {status} desde el {when}."),
    ("fixture {id} {status}, read {n} min ago", "Partido {id}, en {status}: se leyó hace {n} minutos."),
    ("fixture {id}: never read", "Partido {id}: sin leer nunca."),
    ("fixture {id}: read before kick-off only", "Partido {id}: solo se leyó antes del inicio."),
    ("fixture {id}: detail never read", "Partido {id}: el detalle no se ha leído nunca."),
    ("fixture {id}: detail read {hour}, before the end", "Partido {id}: el detalle se leyó antes del final."),
    ("fixture {id}: {cause}", "Partido {id}. {cause}"),
    ("team {id}: never read", "Equipo {id}: sin leer nunca."),
    ("team {id}: read {n} days ago", "Equipo {id}: se leyó hace {n} días."),
    ("team {id}: asked {n} days ago, the provider has no squad", "Equipo {id}: se preguntó hace {n} días, y la fuente no tiene su nómina."),
    ("{n} profiles older than 45 days", "Perfiles de hace más de 45 días: {n}."),
    ("{n} asked by id: the provider has no profile for them", "Personas por las que se preguntó y de las que la fuente no tiene perfil: {n}."),
    ("{n} without a profile, not asked by id yet ({m} not even an identity row)",
     "Personas sin perfil por las que todavía no se ha preguntado: {n}. De esas, sin ningún dato: {m}."),
    ("{where}: fixture {id} has no stored score", "{where}: el partido {id} no tiene marcador guardado."),
    ("{where}: fixture {id} unrated", "{where}: el partido {id} no cuenta todavía en la fuerza de los equipos."),
    ("{where}: never read", "{where}: sin leer nunca."),
    ("{where}: read {n} h ago", "{where}: se leyó hace {n} horas."),
    ("{where}: read {n} days ago", "{where}: se leyó hace {n} días."),
    ("{where}: {cause}", "{where}. {cause}"),
    ("the provider publishes no table for this season", "La fuente no da tabla para esta temporada."),
    ("no table stored", "No hay ninguna tabla guardada."),
    ("no match has been played yet", "Todavía no se ha jugado ningún partido."),
    ("the table reflects the last match played", "La tabla cuenta ya el último partido jugado."),
    ("asked {hour} UTC, after the last match; the provider had not updated its table yet",
     "Se preguntó después del último partido, y la fuente todavía no había actualizado su tabla."),
    ("table from {hour} UTC, last match {last} UTC; not asked since it ended", "La tabla es de antes del último partido, y no se ha vuelto a preguntar desde que terminó."),
)
"""What is written on the spot each time a page is asked for."""

KEPT: Final[tuple[tuple[str, str], ...]] = (
    ("season profiles (/players) were never fetched", "Las cifras de temporada de los jugadores no se habían pedido nunca."),
    ("captured after the provider's last update, so they should be identical", "Se leyó después del último cambio de la fuente: deberían ser iguales."),
    # who is who
    ("{where}: the product shows '{team}' (his last appearance, a national team) as his team; his club is unknown",
     "{where}: la página enseñaba a «{team}», la selección con la que jugó la última vez, como su equipo, y no se sabía cuál era su club."),
    ("{where}: the product shows '{team}' (his last appearance, a national team) as his team; his club is {club}",
     "{where}: la página enseñaba a «{team}», la selección con la que jugó la última vez, como su equipo, y su club es {club}."),
    ("club (newest club squad, else last club appearance), national team and last appearance are three fields - c65d8af / f753b28; the audit reads the product's own "
     "SQL",
     "El club (el de la nómina más reciente o, si no hay, el de su último partido con un club), la selección y el último partido ya son tres datos aparte. La "
     "revisión lee lo mismo que la página."),
    ("{team} is a national side not flagged national: it plays {torneos}", "La revisión tomó a {team} por una selección sin marcar. Juega estos torneos: {torneos}."),
    ("is_national contradicts the competitions: {a} non-national rows play national-team competitions, {b} national rows play club competitions",
     "La marca de selección no concuerda con lo que juega cada equipo. Sin la marca y en torneos de selecciones, {a}; con ella y en torneos de clubes, {b}."),
    ("determined 5 Oct 2026 from /teams?id (4 requests, RAW 78bba8e24fe5, 67f67a4397f2, e36f5f02ece8, 9674aeb2bf58): both pairs are ONE club each, split by the "
     "provider into two ids - Nyasa Big Bullets 4596 (CAF CL 2019) and 4599 (CAF CL 2021-2024), same name, country and venue (Kamuzu Stadium 1048); St Blazey 12112 "
     "(FA Cup 2023-2025) and 28344 'St. Blazey' (FA Cup 2026, no venue). The provider's fault; not merged: an alias in the team alias map (Elo continuity for 12 and "
     "5 matches) is the owner's call",
     "Comprobado el 5 de octubre de 2026: cada pareja es un solo club que la fuente lleva con dos números. Nyasa Big Bullets, 4596 (Liga de Campeones de África de "
     "2019) y 4599 (de 2021 a 2024), con el mismo nombre, país y estadio; St Blazey, 12112 (Copa de Inglaterra de 2023 a 2025) y 28344 (la de 2026). El fallo es "
     "de la fuente. No se han unido: tratarlos como un solo equipo es decisión del dueño."),
    # the coaches and the figures
    ("/coachs returns each coach's career (team, start, end); PrediGol keeps only the person - a coach's tenure at a team cannot be read from the database",
     "La fuente da la carrera de cada técnico (equipo, comienzo y final) y PrediGol solo guardaba a la persona: no se podía saber cuánto llevaba en un equipo."),
    ("store the career as dated rows (coach, team, start, end, payload hash)", "Guardar la carrera de cada técnico con sus fechas: equipo, comienzo y final."),
    ("the team page's headline record is one competition and season (domestic league; national side: latest competition), the campaign per competition, the lifetime "
     "figure labelled apart - c65d8af / f753b28; the audit now reads the page through its own service",
     "El balance principal de la página de un equipo es el de una competición y una temporada: su liga o, si es una selección, la última que jugó. La campaña va "
     "por competición, y el total de siempre va aparte y con su nombre. La revisión lee la misma página."),
    ("appearances = match rows with minutes > 0 everywhere (list, profile, squad, season table) - c65d8af",
     "Un partido jugado es uno con minutos, y se cuenta igual en la lista, la ficha, la nómina y la tabla de la temporada."),
    ("{where}: every finished match of his team has player rows, yet the provider's season figures count more appearances ({{}}) - its per-match players lists omit him "
     "where its aggregate counts him",
     "{where}: todos los partidos terminados de su equipo tienen cifras de jugadores, y aun así la fuente cuenta más en la temporada. En la lista de algún partido "
     "no lo pone y en el total sí lo cuenta."),
    ("{where}: the provider's season figures ({{}}) disagree with its own per-match data, which our rows equal exactly (re-read today: {n} matches)",
     "{where}: en la fuente, las cifras de la temporada no concuerdan con las de cada partido, que son exactamente las nuestras (partidos vueltos a leer: {n})."),
    ("{where}: same appearances, different figures ({{}})", "{where}: los mismos partidos jugados y cifras distintas."),
    # the tables and the matches
    ("labelled_rows (parser + audit) and refresh_tables --relabel (see E-779)",
     "Las tablas que se llaman igual llevan un número para no mezclarse, al leerlas y al revisarlas. Es el mismo arreglo del hallazgo E-779."),
    ("labelled_rows (parser + audit): the n-th table with a repeated label is '<label> #n'; refresh_tables --relabel rebuilt 16 seasons as NEW snapshots from their "
     "own payloads (audit.data_repairs standings_group_label_collision)",
     "Las tablas de una temporada que se llaman igual llevan un número para no mezclarse. Se rehicieron 16 temporadas con lo que la fuente ya había mandado, sin "
     "borrar las tablas de antes."),
    ("the provider labels {n} table label(s) twice in {where} (); the old writer merged those tables and dropped {m} row(s). New snapshot from the same payload with "
     "the fixed parser; the old snapshot is kept unchanged",
     "En {where} la fuente da dos veces el mismo nombre de tabla, y al juntarlas se perdían filas ({m}). Se guardó una tabla nueva con la misma respuesta de la "
     "fuente; la de antes se conserva."),
    ("the provider moved fixture 1632353 (Panama v New Zealand, 1 Oct 2026) from Friendlies (league 10) to Kirin Cup 2026 Semi-finals (league 916, not tracked); the "
     "fixtures writer never moves a stored fixture to another competition season, so it stays under Friendlies",
     "La fuente pasó el partido 1632353 (Panamá - Nueva Zelanda, 1 de octubre de 2026) de los amistosos a las semifinales de la Copa Kirin, que no seguimos. Un "
     "partido guardado no se cambiaba de competición, y por eso sigue entre los amistosos."),
    ("code 2739b21 (be-94): the fixture writer now follows a provider move to another tracked competition season (audit.data_repairs fixture_competition) and flags a "
     "held fixture the provider lists under an untracked competition (quality issue STALE_DATA, field competition) instead of ignoring it. This fixture stays under "
     "Friendlies: the Kirin Cup (916) is not tracked and no season row is invented - tracking it or accepting the move is the owner's decision",
     "Desde entonces, si la fuente pasa un partido a otra competición que seguimos, el nuestro también cambia; si lo pasa a una que no seguimos, queda un aviso "
     "abierto. Este sigue entre los amistosos porque la Copa Kirin no se sigue: seguirla o aceptar el cambio es decisión del dueño."),
    # what the provider has and we do not use
    ("Round labels arrive with every fixture (league.round); the current round and the dates of each round (dates=true) would let the phase calendar be known before "
     "the fixtures of a later phase exist.",
     "El nombre de la ronda llega con cada partido. La ronda en curso y las fechas de cada una dejarían conocer el calendario de una fase antes de que existan sus "
     "partidos."),
    ("The provider's own forecast (Poisson, form, comparison). Wanted only as an auxiliary, labelled source next to PrediGol's models and the market - never as a "
     "model input or a pick.",
     "Es el pronóstico propio de la fuente. Solo serviría como referencia aparte y con su nombre, al lado de los modelos de PrediGol y del mercado; nunca para "
     "alimentar un modelo ni para dar un pick."),
    ("Which fixtures have pre-match odds: would let the capture skip fixtures without any instead of asking for them.",
     "Dice qué partidos tienen cuotas antes de empezar: la captura se ahorraría preguntar por los que no tienen."),
    ("Long-term absence history per player (type, start, end); /injuries only says who misses a given match.",
     "Es el historial de ausencias largas de cada jugador, con su comienzo y su final. Lo que ya se lee solo dice quién se pierde un partido."),
    ("Computable from our player season stats; the provider's list applies its own tie-breaks (documented).",
     "Se puede calcular con nuestras cifras de cada jugador; la lista de la fuente desempata con sus propias reglas."),
    ("Dated club changes: would date a player's current club instead of inferring it from squads and the last appearance.",
     "Son los cambios de club con su fecha: dirían desde cuándo está un jugador en su club, en vez de deducirlo de las nóminas y de su último partido."),
    ("the product's player pages still show PrediGol's own aggregate of the per-match statistics; the provider's (with its rating) is stored and audited, not yet "
     "displayed",
     "Las páginas de los jugadores enseñan la suma que hace PrediGol partido a partido. La de la fuente, con su calificación, se guarda y se revisa, y todavía no se "
     "enseña."),
    ("the rating is the provider's own metric: kept labelled, never re-derived", "La calificación es una medida de la fuente: se guarda con su nombre y nunca se recalcula."),
    ("read from a saved catalogue file, not re-requested on a schedule", "Se lee de un catálogo guardado y no se vuelve a pedir cada cierto tiempo."),
    ("capacity, surface, address and image only for venues met through /teams",
     "La capacidad, el césped, la dirección y la foto solo están en los estadios que llegaron con un equipo."),
    ("not stored as data: PrediGol computes its own team records from fixtures and uses the provider's only to check them",
     "No se guarda como dato: PrediGol calcula el balance de cada equipo con sus partidos y usa el de la fuente solo para comprobarlo."),
    ("careers, photos, birth and nationality from /coachs not stored", "De los técnicos no se guardaban la carrera, la foto, el nacimiento ni la nacionalidad."),
    ("a player's clubs and national teams by season not stored: the club / national-team split is computed from squads and appearances",
     "No se guardan los clubes y las selecciones de un jugador por temporada: cuál es su club y cuál su selección se saca de las nóminas y de sus partidos."),
    ("not yet read by the odds capture planner (it still asks for every tracked fixture in its windows)",
     "La captura de cuotas todavía no lo usa: sigue preguntando por todos los partidos que seguimos."),
    # three repairs of the stadiums, written without accents
    ("Revision de estadios 9-nov-2026 (REVISION_ESTADIOS_DUDOSOS_20261109): el estadio Raiffeisen Arena del LASK 2019-2022 es el de Pasching y el Estadio Banco "
     "Guayaquil de Independiente del Valle esta en Sangolqui; la regla fixture_venue_city los habia movido a Linz y Quito. Autorizado por el duenyo.",
     "Revisión de estadios del 9 de noviembre de 2026. El Raiffeisen Arena del LASK de 2019 a 2022 es el de Pasching, y el estadio Banco Guayaquil de Independiente "
     "del Valle está en Sangolquí; una regla automática los había pasado a Linz y a Quito. Autorizado por el dueño."),
    ("Revision de estadios 9-nov-2026 (REVISION_ESTADIOS_DUDOSOS_20261109): el proveedor guarda bajo un mismo id de estadio (143) la Raiffeisen Arena de Linz (2023) y "
     "el estadio del LASK en Pasching hasta 2022; 88 partidos de liga de 2019-2022 (51 del LASK y 37 del LASK Juniors) colgaban del estadio de Linz y la pagina del "
     "partido mostraba su capacidad y su direccion. Se reasocian al estadio de Pasching que ya existe (core.venues 9875). Autorizado por el duenyo el 10-nov-2026.",
     "Revisión de estadios del 9 de noviembre de 2026. La fuente lleva con un mismo número el Raiffeisen Arena de Linz (2023) y el estadio del LASK en Pasching "
     "(hasta 2022). Por eso 88 partidos de liga de 2019 a 2022, 51 del LASK y 37 del LASK Juniors, salían en el de Linz, con su capacidad y su dirección. Se pasaron "
     "al de Pasching. Autorizado por el dueño el 10 de noviembre de 2026."),
    ("Revision de estadios 9-nov-2026 (REVISION_ESTADIOS_DUDOSOS_20261109): los 3 partidos del Chennaiyin FC de enero-febrero 2022 (ISL 2021-22, disputada entera en "
     "Goa) se jugaron en el Jawaharlal Nehru Stadium de Margao (Fatorda), Goa, no en Chennai; la regla fixture_venue_city los habia movido a Chennai porque el "
     "proveedor reutiliza el id de estadio 2276 para los dos estadios. Autorizado por el duenyo.",
     "Revisión de estadios del 9 de noviembre de 2026. Los 3 partidos del Chennaiyin FC de enero y febrero de 2022, en una liga que se jugó entera en Goa, fueron en el "
     "estadio Jawaharlal Nehru de Margao y no en Chennai; una regla automática los había pasado a Chennai porque la fuente usa un mismo número para los dos estadios. "
     "Autorizado por el dueño."),
)
"""What the ledger and the repairs still have and no code writes any more: read from production itself on 31 December 2026."""

SAID: Final[tuple[tuple[str, str], ...]] = (*LEDGER, *FINDINGS, *REPAIRS, *NOW, *KEPT)
"""The sentence as its writer writes it -> what it says in Spanish. The first that fits speaks, so one that says more comes before the one that says less
only when both would fit; ``test_audit_words_ia689`` holds that each is reached."""

BOGOTA: Final = ZoneInfo("America/Bogota")
_MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")

FIGURES: Final[Mapping[str, str]] = {
    "appearances": "partidos jugados", "lineups": "veces titular", "goals": "goles", "assists": "asistencias", "yellow": "amarillas", "red": "rojas",
    "minutes": "minutos", "played": "partidos jugados", "wins": "ganados", "draws": "empatados", "loses": "perdidos", "goals_for": "goles a favor",
    "goals_against": "goles en contra", "expected_goals": "goles esperados", "goals_prevented": "goles evitados", "rating": "calificación",
    "fixtures": "partidos", "results": "resultados", "table": "tabla", "external": "otra fuente", "points": "puntos", "rank": "puesto"}
SIDES: Final[Mapping[str, str]] = {"home": "de local", "away": "de visitante", "total": "en total"}
WORDS: Final[Mapping[str, Mapping[str, str]]] = {
    "dataset": {"fixtures": "los partidos", "results": "los resultados"},
    "kind": {"mismatch": "no coincide", "missing_in_db": "nos falta", "missing_in_api": "la fuente ya no lo da", "not_stored": "no se guarda",
             "stale": "está sin actualizar", "provider_lag": "la fuente va atrasada", "inconsistent": "se contradice con otro nuestro",
             "provider_contradiction": "la fuente se contradice"},
    "field": {"fixture": "el partido", "teams": "los equipos", "competition": "la competición", "kickoff_at": "la hora de inicio", "status_short": "el estado",
              "status_group": "el grupo del estado", "round": "la ronda", "venue": "el estadio", "result": "el resultado", "final": "el marcador final",
              "halftime": "el marcador al descanso", "fulltime": "el marcador a los 90 minutos", "extratime": "el marcador del tiempo extra",
              "penalty": "la tanda de penales"},
    "people": {"teams": "equipos", "players": "jugadores", "coaches": "técnicos", "venues": "estadios"},
    "side": {"a club": "club", "national": "selección", "neither (not told)": "algo sin aclarar"},
    "ours": {"a club": "un club", "a national side": "una selección"},
    "damage": {"empty": "vacía", "missing": "perdida", "unreadable": "dañada", "hash mismatch": "cambiada", "size recorded differs": "con otro tamaño"},
    "things": {"competition-season": "temporadas", "fixture": "partidos", "team": "equipos", "person": "personas", "entity": "datos"},
    "klass": {"STALE": "sin actualizar", "INCOMPLETE": "incompleto", "INVALID": "mal, con un hallazgo sin cerrar", "UNKNOWN": "sin medir", "FRESH": "al día"}}
"""The words of a closed list, by the name of the brace they fill."""


def _when(value: str) -> str | None:
    """«2 de octubre de 2026, 9:57 p. m.»: the instants of these sentences are UTC and the reader lives in Colombia. A day alone stays a day."""
    try:
        at = datetime.fromisoformat(value.strip().removesuffix("Z"))
    except ValueError:
        return None
    if len(value.strip()) <= 10:
        return f"{at.day} de {_MONTHS[at.month - 1]} de {at.year}"
    at = (at if at.tzinfo is not None else at.replace(tzinfo=UTC)).astimezone(BOGOTA)
    return f"{at.day} de {_MONTHS[at.month - 1]} de {at.year}, {at.hour % 12 or 12}:{at.minute:02d} {'a. m.' if at.hour < 12 else 'p. m.'}"


def _where(value: str) -> str:
    """Whose it is: «K. Miller (1234) - Arsenal in Premier League 2026» and «Arsenal (42) in league 39 2026», with their joins in Spanish."""
    if (m := re.fullmatch(r"(.+ \(\d+\)) in league (\d+) (\d{4})", value)) is not None:
        return f"{m[1]} en la liga {m[2]}, temporada {m[3]}"
    if (m := re.fullmatch(r"(.+ \(\d+\)) - (.+) in (.+) (\d{4})", value)) is not None:
        return f"{m[1]}, {m[2]}, {m[3]} {m[4]}"
    return value


def _figure(name: str) -> str | None:
    """«goles a favor de local»: a figure by its name in the audit, ``goals_for.home``."""
    what, _, side = name.strip().partition(".")
    if what not in FIGURES or (side and side not in SIDES):
        return None
    return f"{FIGURES[what]} {SIDES[side]}" if side else FIGURES[what]


def _names(value: str) -> str | None:
    said = [_figure(x) for x in value.split(",")]
    return None if None in said else ", ".join(x for x in said if x)


def _read(value: str) -> dict[str, Any] | None:
    """The dictionary a sentence carries as Python writes it."""
    try:
        found = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None
    return found if isinstance(found, dict) else None


def _number(value: Any) -> str:
    return "sin dato" if value is None else str(value).replace(".", ",")


def _count(value: str) -> str:
    """«12.345» and «3,5»: a figure as it is written in Spanish. What is not one stays as it is."""
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", value):
        return value.replace(",", ".")
    return value.replace(".", ",") if re.fullmatch(r"\d+\.\d+", value) else value


def _size(value: str) -> str:
    return "no está en el disco" if value == "None" else f"ocupa {value} bytes"


def _country(value: str) -> str:
    """«Costa Rica» from «Costa-Rica», as the provider writes it. A name nobody has said in Spanish stays as it is."""
    names = COUNTRY_NAMES.get(PROVIDER_COUNTRY.get(value.strip(), PROVIDER_COUNTRY.get(value.strip().replace("-", " "), "")))
    return names[0][0] if names else "sin país" if value.strip() == "unknown" else value.strip()


def _countries(value: str) -> str:
    return ", ".join(_country(x) for x in value.split(","))


def _cities(value: str) -> str:
    """«Valencia» 17, «Valdivia» 1: how many matches give each city, from ``'Valencia' x17, 'Valdivia' x1``."""
    return re.sub(r"'(.*?)' x(\d+)", r"«\1» \2", value)


def _figures(value: str) -> str | None:
    """«goles, 3 allí y 2 aquí»: the provider's figure and ours, from ``{'goals': [3, 2]}``."""
    if value == "no rows at all":
        return "no tenemos ninguno"
    found = _read(value)
    if not found:
        return None
    out = []
    for name, pair in found.items():
        said = _figure(str(name))
        if said is None or not isinstance(pair, list | tuple) or len(pair) != 2:
            return None
        out.append(f"{said}, {_number(pair[0])} allí y {_number(pair[1])} aquí")
    return "; ".join(out)


def _totals(value: str) -> str | None:
    """«partidos jugados, 10; goles, 3»: one side's figures, from ``{'appearances': 10, 'goals': 3}``."""
    found = _read(value)
    if not found:
        return None
    said = {_figure(str(k)): v for k, v in found.items()}
    return None if None in said else "; ".join(f"{k}, {_number(v)}" for k, v in said.items())


def _shares(value: str) -> str | None:
    """«partidos, 99,5 %; tabla, 95 %; otra fuente, sin dato»: how much of each part agrees, from ``{'fixtures': 0.995, 'table': 0.95}``."""
    found = _read(value)
    if not found:
        return None
    said = {_figure(str(k)): v for k, v in found.items()}
    if None in said:
        return None
    return "; ".join(f"{k}, {'sin dato' if v is None else _percent(f'{float(v) * 100:.1f}%')}" for k, v in said.items())


def _percent(value: str) -> str | None:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)%", value)
    return None if m is None else f"{m[1].removesuffix('.0').replace('.', ',')} %"


def _each(value: str) -> str | None:
    """Several sentences one after another, told each: they come joined by «; », and one may have a «; » of its own."""
    parts = value.split("; ")
    told: list[str | None] = [""] + [None] * len(parts)
    for end in range(1, len(parts) + 1):
        for start in range(end):
            before = told[start]
            if before is None or told[end] is not None:
                continue
            said = in_spanish("; ".join(parts[start:end]))
            if said is not None:
                told[end] = f"{before} {said}".strip()
    return told[-1]


def in_spanish(text: str | None) -> str | None:
    """What an audit wrote, in Spanish; None when there is nothing, or when nobody has said it in Spanish yet. Pure."""
    return None if not text else _told(text)


def fix_in_spanish(text: str | None) -> str | None:
    """The fix of an entry of the ledger. What the owner adds when he decides on it comes after a « | » (``services.truth.decide_evidence``) and is his."""
    fix, *his = (text or "").split(" | ")
    said = in_spanish(fix)
    return None if said is None else " | ".join((said, *his))


def reasons_in_spanish(text: str | None) -> str | None:
    """The reason of a repair, or several joined by «; » (``fbi.ingestion.own_table``)."""
    return None if not text else _each(text)


def each_in_spanish(texts: Iterable[str]) -> list[str | None]:
    """A list of sentences, each in Spanish or None, in the same places."""
    return [in_spanish(x) for x in texts]


HOW: Final[Mapping[str, Callable[[str], str | None]]] = {
    "when": _when, "then": _when, "where": _where, "names": _names, "figures": _figures, "totals": _totals, "others": _totals, "shares": _shares,
    "share": _percent, "size": _size, "country": _country, "countries": _countries, "cities": _cities, "each": _each, "cause": in_spanish,
    **dict.fromkeys(("n", "m", "a", "b", "c"), _count)}
"""How what fills a brace is told, by the brace's name. The names of ``WORDS`` are looked up there, and any other goes as it is."""


_WORD: Final = r"\S+?"
_DICTIONARY: Final = r"\{.*?\}"
_INSTANT: Final = r"\d{4}-\d\d-\d\d[\d:.+TZ ]*?"
SHAPES: Final[Mapping[str, str]] = {
    **dict.fromkeys(("n", "m", "a", "b", "c", "id", "size", "status", "now", "word"), _WORD), **dict.fromkeys(("when", "then"), _INSTANT),
    **dict.fromkeys(("totals", "others", "shares"), _DICTIONARY), "figures": rf"{_DICTIONARY}|no rows at all", "share": r"[\d.]+%", "ids": r"\[[^\]]*\]",
    "score": r"\d+-\d+", "was": r"\d+-\d+", **{name: "|".join(map(re.escape, words)) for name, words in WORDS.items()}}
"""What may fill a brace, by its name, so that no part swallows the words of the next one. A name that is not here takes any text."""


def _compiled(written: str) -> tuple[str, re.Pattern[str]]:
    """The longest piece of the sentence that never varies, and its pattern."""
    pieces = [(literal, name) for literal, name, _spec, _conversion in Formatter().parse(written)]
    pattern = "".join(re.escape(literal) + ("" if name is None else f"(?P<{name}>{SHAPES.get(name, '.+?')})") for literal, name in pieces)
    return max((literal for literal, _name in pieces), key=len), re.compile(pattern, re.S)


_TABLE: Final = tuple((*_compiled(en), es) for en, es in SAID)


@lru_cache(maxsize=4096)
def _told(text: str) -> str | None:
    for anchor, pattern, es in _TABLE:
        if anchor not in text or (m := pattern.fullmatch(text)) is None:
            continue
        said: dict[str, str] = {}
        for name, value in m.groupdict().items():
            one = WORDS[name].get(value) if name in WORDS else HOW[name](value) if name in HOW else value
            if one is None:
                break
            said[name] = one
        else:
            return es.format(**said).replace(" m..", " m.")  # an hour ends in its own point, and a sentence after it has one
    return None


__all__ = ["FIGURES", "FINDINGS", "HOW", "KEPT", "LEDGER", "NOW", "REPAIRS", "SAID", "WORDS", "each_in_spanish", "fix_in_spanish", "in_spanish", "reasons_in_spanish"]
