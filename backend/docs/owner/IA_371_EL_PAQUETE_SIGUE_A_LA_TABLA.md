# IA-371 · El paquete de un partido se rehace cuando cambia la tabla de su liga

**Estado (13-dic): probado en local y medido en producción, en solo lectura.**

## Qué pasa

La lectura del partido y la frase de tabla de la crónica salen del paquete guardado del partido, no de la tabla de ese momento. El ciclo de la IA (cada 15 minutos) rehace el paquete de un partido sin selecciones cada tres horas si falta más de un día para el partido, y cada hora si se juega en el día. Si en medio termina otro partido de la liga, el lector sigue viendo el puesto y las distancias de antes hasta que toque rehacerlo.

**Medido en producción el 13-dic a las 22:11 UTC**, en solo lectura, con las tablas guardadas con partidos nuevos entre 24 y 3 horas antes (38 ligas, 126 partidos por jugar con paquete):

- El paquete tardó de media **49 minutos** en tomar la tabla nueva. La mediana fue de 32, el 90 % tardó menos de 109 y el que más, 184.
- Los partidos a más de un día tardaron 88 minutos de media, y los del día, 32.
- 88 de los 164 casos pasaron más de 30 minutos con la tabla de antes, y 50 más de una hora.
- En total, unas 133 horas-partido al día con el puesto y las distancias de antes de los resultados.

Ya se había visto en la medición de las 18:11: 8 de 312 equipos con paquete llevaban un puesto anterior a los resultados del día (J1, Bundesliga, Eredivisie, 1. Lig y Superliga india), con `on` y con `shadow` igual.

## Qué hace ahora

`fbi.ai.cycle` mira en cada ciclo, para los partidos que trata, qué tabla usó su paquete más reciente (la que nombra su fuente `standings`) y cuál es la tabla más reciente guardada de su temporada. Si hay una más nueva, el paquete se rehace en ese ciclo aunque no le toque por su cadencia.

- Una tabla se cuenta una sola vez por partido (`_table_seen`). Si la tabla nueva no cambia las filas del partido, el paquete rehecho es el ya guardado (`FBI_PACKET_STORE_STABLE`), que sigue nombrando la tabla anterior, y no se vuelve a pedir en cada ciclo.
- Un paquete hecho sin tabla (ninguna encaja con el partido) sigue con su cadencia.
- Si la consulta falla, el ciclo sigue como antes, con la cadencia de siempre, y lo apunta (`ai.cycle.tables_failed`). Va en un punto de guardado, así que no deshace nada del ciclo.
- El informe del ciclo cuenta `packets_table_moved`: los paquetes rehechos por la tabla dentro de su cadencia.

Sin interruptor, sin migración y sin cambio en la ficha de la web, en los modelos ni en las reglas de picks.

## Qué ve el lector

- **El puesto y las distancias nuevos llegan en el ciclo siguiente** a que se guarde la tabla (15 minutos como mucho), en lugar de a la hora o a las tres horas.
- La crónica cuya historia solo cambia en la tabla se conserva sin llamar al modelo en la siguiente vuelta de su trabajo, diez minutos como mucho, con la frase de tabla nueva (IA-353). Mientras tanto, como hoy, llega `narrative: null` con `narrative_state: "pending"`. Lo que cambia es cuándo: justo después del resultado y no a la hora del paquete. En una tarde con varios resultados de la misma liga separados por menos de una hora, un partido puede pasar por ese intervalo una vez más que hoy.

## Coste

Solo construcciones de paquetes, sin modelo ni búsquedas. En las 24 horas medidas se guardaron 172 tablas de 71 temporadas (105 con partidos nuevos). Como mucho piden 326 paquetes más al día, frente a los 2.703 que se guardaron ese día. La consulta nueva lee el paquete más reciente de cada partido del ciclo y la fecha de la tabla más reciente de cada temporada (`core.standings` tiene 183.876 filas).

## Comprobado

- Pruebas nuevas en `tests/integration/test_packet_follows_the_table_ia371.py`. Comprueban qué tabla lee el ciclo y que no cuenta una guardada después de su momento. Un paquete cuya tabla cambió se rehace a mitad de su cadencia y una sola vez por tabla; con otra tabla más nueva, otra vez; pasada la cadencia, como antes y sin contarlo. Un paquete sin tabla sigue su cadencia. Unas fuentes guardadas que no son una lista no paran el ciclo, y una consulta que falla no deshace nada.
- 389 pruebas de integración y unitarias del ciclo, de los paquetes y de las ejecuciones. `ruff` y `mypy`, limpios.

## Después del despliegue

- Contar `packets_table_moved` y los paquetes guardados al día, y comparar la duración del ciclo.
- Repetir la medición del retraso: debería quedar por debajo de 15 minutos.

## Riesgo y vuelta atrás

- Más construcciones de paquetes después de cada resultado.
- Vuelta atrás: revertir el commit.
