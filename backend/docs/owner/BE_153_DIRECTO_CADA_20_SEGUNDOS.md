# El directo, cada 20 segundos (BE-153, `FBI_LIVE_SCORE`)

Orden del dueño del 28-dic-2026, para aprovechar las peticiones que la fuente nos deja cada día. Apagado por defecto.

## Qué cambia

| | Apagado (como hasta ahora) | Encendido |
|---|---|---|
| Cada cuánto se mira lo que está en juego | 60 segundos | 20 segundos |
| Un gol, una tarjeta, un cambio o el final | hasta 60 segundos en guardarse | hasta 20 |
| Estadísticas, alineaciones y jugadores | una vez por minuto | igual, y además cuando algo se mueve |
| Peticiones al día | una por cada 20 partidos y minuto | esas, más 3 por minuto mientras haya algo en juego y una por cada 20 partidos en que algo se movió: de 3.000 a 5.000 más |

El mismo trabajo (`live_match`) despierta cada 20 segundos y empieza con **una sola petición**, `/fixtures?live=all`: el estado, el marcador y los
eventos de todo lo que se juega en el mundo. La compara con lo que tenemos y lee solo los partidos en que algo cambió. Una vez por minuto los lee
todos enteros, como siempre. La lista no se guarda ni se escribe nada con ella: lo que se guarda sale de la lectura de siempre
(`/fixtures?ids=`) y pasa por los mismos escritores.

## Una lectura de antes no quita un gol

La fuente responde desde varias copias que no van siempre a la vez. El 28-dic-2026, en una prueba de seis peticiones, un partido dijo 1-1 y, 25
segundos después, 0-0 otra vez, mientras la lista decía 1-1 las dos veces. En los 30 días anteriores el marcador guardado retrocedió 772 veces; en
218 de ellas (3.190 partidos) el gol estaba de vuelta antes de cinco minutos, dos de media: el lector veía desaparecer un gol y volver.

Con el interruptor encendido, una lectura con menos goles que los que la lista dice en ese mismo momento se descarta y se repite 20 segundos después.
Un gol anulado de verdad se cree cuando la lista lo dice en dos respuestas seguidas, y una lectura que contradice a la lista tres veces seguidas se
cree también: ninguna de las dos se queda sin resolver.

**Dos respuestas, y no la misma dos veces (BE-157).** Con 40 partidos en juego, cuatro de cada diez miradas reciben la misma respuesta de la vez anterior,
letra por letra. El 29-dic-2026 a las 20:30 UTC una atrasada llegó dos veces y quitó dos goles durante 20 segundos. Ahora la segunda no cuenta: hace falta
otra respuesta, o tres miradas (en un descanso puede no cambiar nada en minutos).

## Dónde se ve

* Las lecturas de «solo lo que se movió» son el trabajo `live_score` («Goles y tarjetas al momento»); las del minuto siguen siendo `live_match_capture`.
* Las notas de cada ejecución dicen cuántas lecturas de antes se descartaron.

```sql
SELECT job_type, count(*), sum(api_calls), count(*) FILTER (WHERE notes LIKE '%from before declined%') AS con_lecturas_de_antes
  FROM raw.ingestion_runs WHERE job_type IN ('live_score', 'live_match_capture') AND started_at > now() - interval '1 day' GROUP BY 1;
```

## Vuelta atrás

Apagarlo: el trabajo vuelve a despertar cada minuto y a leer como antes. No hay datos que deshacer ni migración.
