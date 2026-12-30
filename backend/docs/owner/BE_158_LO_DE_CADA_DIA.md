# Lo de cada día no se pierde en un reinicio (BE-158)

Lo pidió UX el 28-dic-2026: el repaso diario de los jugadores, a las 10:00 UTC, no se hizo.

## Qué pasaba

El worker guarda en memoria cuándo toca cada trabajo. Cada despliegue y cada encendido lo paran de dos a cuatro minutos, hasta diez veces al día. Lo que
corre cada pocos minutos empieza otra vez al arrancar. Lo que tiene una hora fija, si caía en esos minutos, no se hacía hasta el día siguiente: el 28-dic el
worker paró a las 10:11 y a las 10:18, y el repaso de los jugadores se quedó sin hacer.

## Qué hace ahora

1. El worker ya escribía cada cinco minutos cuándo toca cada trabajo (`raw.worker_heartbeats.jobs`). Ahora lo escribe también al parar.
2. El que arranca lo lee antes de escribir el suyo. Un trabajo diario que tocaba antes de ahora y que acaba de quedar para otro día se hace: a los 20 minutos de
   arrancar, para no juntarse con las primeras pasadas, y de uno en uno, cada 4.
3. Si llega otro reinicio antes de su turno, sigue pendiente, con su hora de siempre. Uno que se cortó a la mitad también se repite.
4. Solo si no han pasado más horas que las que su propio reloj permite: 6 los diarios y 12 los semanales.

## Cuáles

Los repasos de todo (la estructura de las competiciones, los árbitros, los jugadores y la memoria de los partidos), el ajuste diario de los calibradores, el
aprendizaje de la IA y de Intelligence, el inicio del día de la IA, el vigilante de la investigación, la cobertura de las crónicas y los informes al dueño. La lista
es cerrada: `JOBS`, en `fbi/ops/made_up.py`.

No están los que ya tienen su manera (las estadísticas de cada temporada, la cobertura de datos, las mitades, los mercados de predicción) ni el cierre del día,
que cierra el día en que corre: el de ayer lo escribe ya `ai_day_follow` si falta.

**Un informe no se repite.** Si el servidor se apaga de golpe, el plan escrito puede ser de hasta cinco minutos antes. Por eso, antes de repetir un informe se mira en
el libro de ejecuciones si ya salió.

## Verlo

En el registro del worker, `worker.made_up` dice qué se hace, a qué hora tocaba y cuándo se hará.

## Vuelta atrás

No tiene interruptor ni migración. Quitar un trabajo de `JOBS` lo deja como estaba.
