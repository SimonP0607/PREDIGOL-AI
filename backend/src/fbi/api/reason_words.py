"""Why an answer has nothing in it, in Spanish (IA-594; UX's point 24 of 26 Dec 2026: the owner's console, in Spanish, could not say why something was
missing, for the reasons of the API were English sentences).

``Envelope`` and ``Section`` carry ``reason`` as they always did and, beside it, ``reason_es``: the same in Spanish, from the one table below. A reason
that is a code («no_live_matches») has none - the web has its words -, and neither has one that is Spanish already. ``tests/unit/test_reason_words_ia594.py``
reads every reason the API writes and fails for one that is not here.

The table says what is missing and, when it helps, from when there will be something: never a command, a table's name, a switch or whose the data are."""

from __future__ import annotations

import re
from datetime import date
from typing import Final

_N: Final = r"\d+"
_ANY: Final = r".+?"

SAID: Final[tuple[tuple[str, str], ...]] = (
    # the readers and the accounts
    ("This reader has not decided anything yet.", "Este lector todavía no ha decidido nada."),
    ("Nothing has been recorded yet.", "Todavía no hay nada registrado."),
    ("No open session.", "No hay ninguna sesión abierta."),
    ("No account exists yet.", "Todavía no hay ninguna cuenta."),
    # what the AI and the notices do
    (rf"No LLM is configured on the API host \({_ANY} unset\)\. Nothing was sent anywhere\.", "La IA no está configurada aquí. No se envió nada."),
    (rf"No LLM is configured on the API host \({_ANY} unset\)\. The tools below work without one\.",
     "La IA no está configurada aquí. Las herramientas de abajo funcionan sin ella."),
    (rf"No LLM is configured on the API host \({_ANY} unset\): the daily report {_ANY}",
     "La IA no está configurada aquí: el informe del día lleva solo los datos de PrediGol, y la revisión de los picks aplica solo sus reglas."),
    (rf"(?P<why>{_ANY})\. Nothing was sent\.", "No se pudo usar la IA. No se envió nada."),
    ("The notifier has produced nothing yet: it reacts to shadow picks, settlements, the first capture and failures.",
     "Todavía no hay avisos: salen con los picks, con los resultados, con la primera captura de cuotas y con los fallos."),
    ("The job ledger is empty.", "Todavía no hay ninguna tarea registrada."),
    ("No AI run recorded yet.", "Todavía no hay ningún uso de la IA registrado."),
    (rf"No research report for (?P<day>{_ANY}) yet: it is written at 06:00 Bogotá, or on demand\.",
     "Todavía no hay informe del {day}: se escribe a las 6:00 a. m. de Colombia, o cuando se pide."),
    (rf"No {_ANY} pick set for (?P<day>{_ANY})\.", "No hay picks de esa clase para el {day}."),
    ("No flag on this set: the rules found nothing to point at, and the model has not flagged anything (or is not configured).",
     "Nada que señalar en estos picks: ni las reglas ni la IA han marcado nada."),
    ("no pass of the window ran research v2 beside v1", "En esos días, las dos investigaciones no se hicieron a la vez en ningún partido."),
    # the track record, and what readers do not see yet
    ("PrediGol's track record is not published yet: the owner reviews it first.", "El historial de PrediGol todavía no se publica: antes lo revisa el dueño."),
    ("The PrediGol forecast is not shown to users yet.", "El pronóstico de PrediGol todavía no se muestra."),
    ("The after-match summary is not shown to users yet.", "El resumen de después del partido todavía no se muestra."),
    ("The calendar of a match is not shown to users yet.", "El calendario de cada equipo todavía no se muestra."),
    ("The structured reading is not shown to users yet.", "La lectura del partido todavía no se muestra."),
    ("The news are not shown to users at the moment.", "Las noticias no se muestran en este momento."),
    ("The news store is not ready.", "Las noticias todavía no están listas."),
    ("No confirmed or probable news of the reader's matches.", "No hay noticias confirmadas ni probables de tus partidos."),
    ("No news of the matches not yet over.", "No hay noticias de los partidos por jugar."),
    ("There is no challenge today.", "Hoy no hay reto."),
    # the forecasts, the prices and the picks
    ("PrediGol shows a forecast only once it is calibrated: none of these markets is yet.",
     "PrediGol solo muestra un pronóstico cuando ha comprobado que acierta: en estos mercados todavía no."),
    ("PrediGol shows a forecast only once it is calibrated: this match's is not yet.",
     "PrediGol solo muestra un pronóstico cuando ha comprobado que acierta: el de este partido todavía no."),
    ("The families have forecast nothing for this match: they forecast the matches about to be played of the competitions whose data is fit for a model.",
     "No hay pronóstico de este partido: se hacen los de los próximos partidos, en las competiciones con datos suficientes."),
    ("The decision layer has not evaluated any price of this match: without a price there is no value.",
     "Todavía no se ha evaluado ninguna cuota de este partido, y sin cuota no hay valor que medir."),
    ("No pick was frozen for this match: a forecast, however sure, is not one.", "Este partido no tiene pick: un pronóstico, por seguro que sea, no es un pick."),
    ("The external forecast has not been read for this match (asked, nothing returned).", "Se pidió el pronóstico externo de este partido y no llegó nada."),
    (r"The external forecast has not been read for this match yet \(it is asked 48 h, 24 h and 3 h before kick-off\)\.",
     "Todavía no se ha leído el pronóstico externo de este partido: se pide 48, 24 y 3 horas antes del inicio."),
    ("No price has been captured for this match yet.", "Todavía no hay cuotas de este partido."),
    (r"No near-close capture for this fixture\. Near-close is the snapshot closest to kick-off our cadence allowed - it is not a closing line\.",
     "No hay una captura de cuotas cerca del inicio de este partido."),
    ("No de-vigged market consensus has been computed for this fixture.", "No hay consenso de las casas para este partido."),
    ("No historical price from the second source is attached to this fixture.", "Este partido no tiene cuotas históricas de la segunda fuente."),
    ("No historical odds have been imported.", "No hay cuotas históricas cargadas."),
    ("No historical odds have been imported yet.", "Todavía no hay cuotas históricas cargadas."),
    ("Movement needs both a pre-closing and a closing Pinnacle price per fixture.",
     "El movimiento de la cuota necesita dos precios de Pinnacle de cada partido: uno antes del cierre y el del cierre."),
    ("No historical market baseline has been imported yet.", "Todavía no hay cuotas históricas con las que comparar."),
    ("No live de-vigged consensus yet: it is computed from odds WE captured, and none has been captured.",
     "Todavía no hay consenso de las casas: se calcula con las cuotas que PrediGol captura, y no hay ninguna."),
    ("No captured price has been evaluated yet: candidates appear after the first odds capture.",
     "Todavía no se ha evaluado ninguna cuota: los candidatos salen después de la primera captura."),
    ("The pick engine has not produced any pick yet.", "Todavía no hay ningún pick."),
    ("No pick exists yet.", "Todavía no hay ningún pick."),
    ("Insufficient sample: no settled pick with a recorded price exists yet.", "Muestra insuficiente: todavía no hay picks con resultado y cuota guardada."),
    (rf"Insufficient sample: (?P<n>{_N}) settled pick\(s\)\.", "Muestra insuficiente: {n} picks con resultado."),
    ("No qualified pick: none has beaten the market in walk-forward testing yet.", "Ningún pick calificado: ninguno ha superado todavía a las casas en las pruebas."),
    (rf"No shadow pick yet: one needs a real-time forecast AND a price captured after it that passes {_ANY}\. Publishing is disabled; every pick is shadow\.",
     "Todavía no hay picks de prueba: hacen falta un pronóstico y una cuota capturada después que cumpla las reglas."),
    # the models and their tests
    ("No walk-forward backtest has been stored yet.", "Todavía no hay ninguna prueba con partidos ya jugados."),
    ("Market baselines are scored as part of a backtest session; none exists yet.", "Las casas se miden dentro de una prueba, y todavía no hay ninguna."),
    ("The session priced no fixture with a historical market.", "En esa prueba ningún partido tenía cuotas históricas."),
    ("No model has been trained and registered yet.", "Todavía no hay ningún modelo entrenado."),
    (r"No experiment has been recorded yet \(python -m scripts\.run_backtest --apply\)\.", "Todavía no hay ningún experimento registrado."),
    (r"no research-V2 run has been stored yet \(python -m scripts\.research_v2 --apply\)", "Todavía no hay ninguna prueba guardada."),
    (r"No Elo history has been computed: run scripts\.build_features --apply\.", "Todavía no se ha calculado la historia de la fuerza de los equipos."),
    # the matches, the teams and the competitions
    ("No competition matches these filters.", "Ninguna competición cumple esos filtros."),
    ("The catalogue is empty.", "El catálogo está vacío."),
    ("No team matches these filters.", "Ningún equipo cumple esos filtros."),
    ("No teams have been ingested yet.", "Todavía no hay equipos cargados."),
    ("No such national side.", "No hay ninguna selección con esos nombres."),
    ("No fixtures have been ingested yet.", "Todavía no hay partidos cargados."),
    (rf"No fixture {_ANY} is stored\.", "Ese partido no está en PrediGol."),
    (rf"No player {_ANY} is stored\.", "Ese jugador no está en PrediGol."),
    ("Neither team has a finished match with a result before this one.", "Ninguno de los dos equipos tiene un partido terminado antes de este."),
    ("Neither team has a finished match stored before this one.", "Ninguno de los dos equipos tiene un partido terminado antes de este."),
    ("No recorded result for this team yet.", "Este equipo todavía no tiene resultados."),
    ("No tracked match is in play right now.", "Ahora no se juega ningún partido de los que seguimos."),
    ("No match of the followed competitions in the last 48 hours or the next 36.",
     "No hay partidos de las competiciones que seguimos en las últimas 48 horas ni en las próximas 36."),
    ("No season is stored for this competition.", "Esta competición todavía no tiene temporadas cargadas."),
    ("This competition has no season stored.", "Esta competición todavía no tiene temporadas cargadas."),
    (rf"No season (?P<season>{_ANY}) is stored for this competition\.", "La temporada {season} de esta competición no está cargada."),
    (rf"No match of season (?P<season>{_ANY}) is stored\.", "No hay partidos de la temporada {season}."),
    (rf"No league table is stored for this competition(?: in {_ANY})? \(cups and friendlies usually have none\)\.",
     "Esta competición no tiene tabla: en las copas y los amistosos es lo normal."),
    (rf"PrediGol computes no season table for this competition: {_ANY}", "PrediGol no calcula la tabla de la temporada de esta competición."),
    ("No current league season is tracked.", "No seguimos ninguna liga con la temporada en marcha."),
    ("No competition is tracked with a current season.", "No seguimos ninguna competición con la temporada en marcha."),
    ("No match in the memory matches these filters.", "Ningún partido guardado cumple esos filtros."),
    (rf"Nothing matches (?P<what>{_ANY})\.", "Nada coincide con {what}."),
    ("No fixtures match these filters.", "Ningún partido cumple esos filtros."),
    ("No recorded result for this team yet: a record needs played matches with scores.", "Este equipo todavía no tiene partidos con resultado."),
    ("No squad is stored for this team, nor an appearance in the last 400 days.",
     "No tenemos la nómina de este equipo ni partidos suyos en los últimos 400 días."),
    # the page of a match
    ("No detail payload for this match yet: it arrives while the match is played (live follow) or with the post-match detail backfill.",
     "Todavía no hay detalle de este partido: llega mientras se juega o después del final."),
    ("The match has not started: nothing of this kind exists before kick-off.", "El partido no ha empezado: esto no existe antes del inicio."),
    ("No event recorded.", "No hay goles, tarjetas ni cambios registrados."),
    ("The line-ups have not been published yet.", "Todavía no se han publicado las alineaciones."),
    ("No line-up was published for this match.", "De este partido no se publicaron alineaciones."),
    ("Line-ups are usually published about an hour before kick-off.", "Las alineaciones suelen publicarse una hora antes del inicio."),
    ("No injury or suspension report is stored for this match. That is not the same as nobody being absent.",
     "No tenemos parte de lesiones ni sanciones de este partido. Eso no quiere decir que no falte nadie."),
    ("No row for either team in the table of this match's stage.", "Ninguno de los dos equipos está en la tabla de esta fase."),
    (rf"No stored table ranks this match's stage \({_ANY}\): each phase and group has its own, and none of them covers this round\. {_ANY}",
     "Ninguna tabla cubre esta fase: cada fase y cada grupo tiene la suya, y no se muestra la de otra en su lugar."),
    ("No league table is stored for this competition-season (cups often have none).", "Esta competición no tiene tabla esta temporada: en las copas es lo normal."),
    ("No previous meeting with a result is stored.", "No hay enfrentamientos anteriores con resultado."),
    ("No in-play state was captured for this match.", "De este partido no se guardó el minuto a minuto."),
    ("In-play prices are shown only while the match is being played, and only some matches have them. They are not kept after the match.",
     "Las cuotas en vivo solo se muestran mientras se juega, y solo en algunos partidos. Después no se guardan."),
    ("No in-play price has moved in this match's current book. Movement is shown while the match is played and not kept afterwards.",
     "Ninguna cuota en vivo de este partido se ha movido. El movimiento se muestra mientras se juega y después no se guarda."),
    ("No captured market data yet.", "Todavía no hay cuotas de este partido."),
    ("No model has produced a prediction for this match yet.", "Todavía no hay pronóstico de este partido."),
    ("PrediGol has no forecast for this match yet.", "PrediGol todavía no tiene pronóstico de este partido."),
    ("PrediGol does not forecast this competition: its data is not fit for a model yet.",
     "PrediGol no hace pronósticos de esta competición: sus datos todavía no alcanzan."),
    ("PrediGol made no forecast: the data of this match is under review.", "PrediGol no hizo pronóstico: los datos de este partido están en revisión."),
    ("PrediGol has not put this match together yet.", "PrediGol todavía no ha preparado el resumen de este partido."),
    ("The match is not over: PrediGol puts a match together once it has finished.", "El partido no ha terminado: el resumen se prepara después del final."),
    ("PrediGol does not follow this competition.", "PrediGol no sigue esta competición."),
    ("The match is over, but PrediGol waits for the provider's last look at the result before putting it together.",
     "El partido terminó: PrediGol espera la última comprobación del resultado antes de preparar el resumen."),
    ("No news relevant to this match.", "No hay noticias de este partido."),
    ("This match has not been searched for news yet.", "Todavía no se han buscado noticias de este partido."),
    ("The web was searched for this match and no relevant news was found.", "Se buscaron noticias de este partido y no se encontró ninguna que importe."),
    ("The provider's newest answer before kick-off came back empty: no price is in force.", "La última lectura antes del inicio llegó sin cuotas: no hay ninguna vigente."),
    ("The provider's answers for this match are not structured yet.", "Las cuotas de este partido todavía no están ordenadas."),
    ("No pre-match price was asked for this match in the 4 days before kick-off.", "No se pidieron cuotas de este partido en los 4 días anteriores al inicio."),
    ("No price in force in the structured markets.", "No hay ninguna cuota vigente en estos mercados."),
    ("No odds snapshot has been captured yet. The capturer records prices only inside real pre-match windows; none has coincided with a tracked fixture so far.",
     "Todavía no se ha capturado ninguna cuota: se capturan en los días anteriores a cada partido."),
    # the page of a player
    (rf"No stored player matches “(?P<what>{_ANY})”\.", "Ningún jugador coincide con «{what}»."),
    ("No player statistics were stored for matches in the last 30 days.", "No hay estadísticas de jugadores en los últimos 30 días."),
    ("No match of this player is stored with his statistics or his side's line-up.",
     "No hay partidos de este jugador con sus estadísticas ni con la alineación de su equipo."),
    ("No injury or suspension is recorded for this player.", "De este jugador no hay lesiones ni sanciones registradas."),
    ("No season aggregate is recorded for this player (they are read weekly for the current seasons of tracked competitions).",
     "No hay totales por temporada de este jugador: se leen cada semana, en las competiciones que seguimos."),
    ("No club streak is built for this player yet (the history is rebuilt every few hours from squad sheets, statistics and transfers).",
     "Todavía no está hecha la historia de este jugador en sus clubes: se rehace cada pocas horas."),
    ("No match of a senior national team carries this player in its squad sheet.", "Este jugador no está en la lista de ningún partido de su selección mayor."),
    ("No transfer is recorded for this player.", "De este jugador no hay traspasos registrados."),
    ("No period out is recorded for this player.", "De este jugador no hay bajas registradas."),
    ("No trophy is recorded for this player.", "De este jugador no hay títulos registrados."),
    ("No team is recorded for this player.", "De este jugador no hay equipos registrados."),
    (rf"No {_ANY} is recorded for this player\.", "No hay nada registrado aquí de este jugador."),
    ("This player's transfers have not been read yet.", "Todavía no se han leído los traspasos de este jugador."),
    ("This player's periods out have not been read yet.", "Todavía no se han leído las bajas de este jugador."),
    ("This player's trophies have not been read yet.", "Todavía no se han leído los títulos de este jugador."),
    ("This player's teams have not been read yet.", "Todavía no se han leído los equipos de este jugador."),
    (rf"This player's {_ANY} have not been read yet\.", "Todavía no se ha leído esta lista del jugador."),
    # a season, and what each reader has saved
    ("The matches of this season do not record who scored, assisted or was booked in full, so it has no list.",
     "Los partidos de esta temporada no dicen completo quién marcó, quién asistió ni quién vio tarjeta, y por eso no hay lista."),
    ("The round calendar has not been read for this season yet.", "Todavía no se ha leído el calendario de fechas de esta temporada."),
    ("You have not saved a pick yet.", "Todavía no has guardado ningún pick."),
    ("No saved pick matches this filter.", "Ningún pick guardado cumple ese filtro."),
    ("No more picks after this one.", "No hay más picks después de este."),
    ("PrediGol has not published a pick yet.", "PrediGol todavía no ha publicado ningún pick."),
    ("You have not built a parlay yet.", "Todavía no has armado ningún parlay."),
    ("None of your parlays is in this status.", "Ninguno de tus parlays está en ese estado."),
    ("No more parlays after this one.", "No hay más parlays después de este."),
    # the closing of the day
    ("No day has been closed yet: the first close is at 23:59 Bogotá.", "Todavía no se ha cerrado ningún día: el primer cierre es a las 11:59 p. m. de Colombia."),
    (r"(?P<day>\S+) has not been closed yet\.", "El {day} todavía no se ha cerrado."),
    # the state of the data
    ("No failed, partial, aborted or interrupted run in the last 72 hours.", "Ninguna tarea ha fallado ni se ha interrumpido en las últimas 72 horas."),
    ("No backfill task was ever seeded.", "Nunca se ha pedido una carga de historia."),
    (rf"No backup file found in {_ANY}\.", "No se encontró ninguna copia de seguridad."),
    ("No ingestion run has been recorded yet.", "Todavía no hay ninguna carga de datos registrada."),
    ("No data-quality issue detected.", "No se ha detectado ningún problema en los datos."),
    (r"No data-quality issue has been recorded yet\. Run scripts\.quality_sweep\.", "Todavía no hay problemas de datos registrados."),
    ("No open data-quality issues.", "No hay problemas de datos abiertos."),
    ("No data-quality check has run yet.", "Todavía no se han revisado los datos."),
    ("No migration unit has been seeded yet.", "Todavía no hay nada que mostrar aquí."),
    (rf"Audit {_ANY} does not exist\.", "Esa revisión no existe."),
    (r"No truth audit has been run yet \(python -m scripts\.truth_audit\)\.", "Todavía no se ha hecho ninguna revisión de los datos."),
    (r"No data truth audit V2 has run yet \(python -m scripts\.audit_standings \.\.\.\)\.", "Todavía no se ha hecho la segunda revisión de los datos."),
    ("No findings match this selection.", "Ningún hallazgo cumple esos filtros."),
    (rf"No tracked fixture kicks off in the next (?P<n>{_N}) hours\.", "No empieza ningún partido de los que seguimos en las próximas {n} horas."),
    ("No stored value has been repaired.", "No se ha corregido ningún dato guardado."),
    ("No played match of a tracked competition in the window yet.", "Todavía no hay partidos jugados de las competiciones que seguimos en esos días."),
    (r"Historical validation has not run yet \(python -m scripts\.validate_history\)\.", "Todavía no se ha comprobado la historia."),
    ("No competition-season matches this selection.", "No hay ninguna temporada que cumpla esos filtros."),
    ("No quarantined match.", "No hay partidos en cuarentena."),
    (rf"No evidence entry {_ANY}\.", "Esa prueba no está en la lista."),
    (r"The storage report is not configured here \(FBI_STORAGE_REPORT_DIR is not set\)\.", "El informe del espacio no está configurado aquí."),
    (r"No storage report has been written yet \(bin/storage-report\.sh runs four times a day on the server\)\.",
     "Todavía no hay informe del espacio: se hace cuatro veces al día."),
    ("The storage report has no readable disk size.", "El informe del espacio no dice cuánto cabe en el disco."),
    (r"The last storage report is older than eight hours: a run of bin/storage-report\.sh was missed\.",
     "El último informe del espacio tiene más de ocho horas: faltó uno."),
)
"""The reason as the API writes it -> what it says in Spanish. One with ``(`` and a group is a pattern (``_pattern``); the rest are the sentence itself."""


def _pattern(written: str) -> re.Pattern[str]:
    as_it_is = not re.search(r"\\|\(\?P<|\.\+\?", written)
    return re.compile(re.escape(written) if as_it_is else written)


_TABLE: Final[tuple[tuple[re.Pattern[str], str], ...]] = tuple((_pattern(en), es) for en, es in SAID)


_MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _said(value: str) -> str:
    """What varies in a sentence: a day as a person says it («27 de diciembre de 2026»), anything else as it is."""
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{day.day} de {_MONTHS[day.month - 1]} de {day.year}"


def in_spanish(reason: str | None) -> str | None:
    """The reason in Spanish, or None: there is none, it is a code, or it is Spanish already. Pure."""
    if not reason:
        return None
    for pattern, es in _TABLE:
        m = pattern.fullmatch(reason)
        if m is not None:
            return es.format(**{k: _said(v) for k, v in m.groupdict().items()})
    return None


__all__ = ["SAID", "in_spanish"]
