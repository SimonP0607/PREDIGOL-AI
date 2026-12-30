# Cada temporada de cada jugador (BE-152, `FBI_PLAYER_CAREERS`)

Orden del dueño del 28-dic-2026, para aprovechar las peticiones que la fuente nos deja cada día: las cifras de cada jugador en todas sus temporadas,
no solo en las competiciones que seguimos. Apagado por defecto.

## Lo que faltaba

De 36.502 jugadores sabemos en qué clubes estuvieron cada temporada. De lo que hicieron allí, solo lo de las ligas y temporadas que seguimos. El
28-dic-2026 faltaban las cifras de **314.746** jugador-club-temporada, en 50.362 temporadas de un club.

## Cómo se piden

* Un club y una temporada vienen en páginas de 20 jugadores, 2,3 páginas de media, con todas sus competiciones. Si en esa temporada faltan **tres o más**
  jugadores nuestros, se pide el club entero. Si faltan menos, se pide cada jugador (una petición trae todos sus clubes de esa temporada).
* Son unas **95.000 peticiones** en total, en vez de 224.000 jugador por jugador.
* Solo temporadas terminadas, de la más nueva a la más antigua. Las que se están jugando ya se leen cada semana.

## Cuándo

* Dentro del trabajo del histórico, una vez por hora, con lo que ese histórico no usa de sus 1.500 peticiones. Lo que alguien ponga en la cola del
  histórico va siempre delante.
* No toca las **últimas 15.000** de las 60.000 de nuestro cupo diario. El directo se para con 3.000 y las cuotas con 6.000, así que no lo notan.
* De 03:50 a 05:00 UTC espera, como los demás rellenos: es la hora de las copias del servidor.
* A ese ritmo, entre tres y cuatro días.

## Qué se guarda

`core.player_career_stats` (migración 0209): una fila por jugador, temporada, club y competición, solo de los jugadores cuya carrera conocemos y solo donde
jugó. Partidos, titularidades, minutos, goles, asistencias, tarjetas, penaltis, goles encajados, paradas y nota. Unas 570.000 filas, cerca de 100 MB, y
menos de 1 GB de respuestas en el almacén de siempre. Va aparte de `core.player_season_stats` a propósito: esa es la lectura semanal de las temporadas en juego,
y un protocolo ya firmado de Intelligence (E2) lee su última fila de cada jugador y club sin mirar la temporada.

**Una cifra que no puede ser se queda sin dato (BE-157).** La fuente dio -8, -13 y -5 minutos a tres jugadores entre 47.710 respuestas. La tabla los rechaza, y con
cada uno se perdía la página entera, hasta 20 jugadores. Ahora esa cifra va sin dato y las demás se guardan. Lo que falló tres veces se pide otra vez un día después,
cuando ya no espera nada más.

## Dónde se lee

`GET /players/{id}/career` (con `FBI_PROFILES`, como la página del jugador): una fila por temporada, club y competición, con `friendly` y `national` para
no sumar amistosos ni selección con el club, y `missing`, las temporadas de las que nadie tiene cifras todavía. En las competiciones cuyos partidos
tenemos, la fila es nuestra propia cuenta, la misma del resto de su página, siempre que conozca tantos partidos como la fuente. La web la dibuja UX.

## Seguirlo sin tocar nada

```sql
SELECT status, count(*), sum(requests_spent) AS peticiones, sum(rows_written) AS filas FROM raw.backfill_tasks WHERE kind = 'player_careers' GROUP BY 1;
SELECT season, count(*) FILTER (WHERE status = 'done') AS hechas, count(*) AS todas FROM raw.backfill_tasks WHERE kind = 'player_careers' GROUP BY 1 ORDER BY 1 DESC;
SELECT started_at, status, api_calls, notes FROM raw.ingestion_runs WHERE job_type = 'player_careers' ORDER BY started_at DESC LIMIT 5;
```

En la consola, el trabajo es «Cada temporada de cada jugador», y su avance está en «Historia».

## Vuelta atrás

Apagarlo: no se pide nada más y lo leído se queda. Lo que esperaba en la cola espera ahí; al volver a encenderlo sigue donde iba. La vuelta atrás de la
migración solo funciona con la tabla vacía: nunca borra lo reunido.

## En la misma migración: las hojas con 0 en todo (BE-155)

En algunas ligas sin estadísticas de jugadores la fuente escribió 0 en todos los contadores de 272 partidos. La migración los deja sin dato, como los guarda
ya el escritor. Los minutos, la nota, los goles, las asistencias y las tarjetas no se tocan, y `audit.settled_detail_changes` guarda cada fila como estaba.
