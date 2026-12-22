# IA-368 · La lectura nombra la zona de la siguiente fase del torneo

**Estado (13-dic): probado en local y medido en producción, en solo lectura. Se fusiona después de la ventana de `FBI_CONTEXT_PLACES`.**

## Qué pasa

En la fase liga de la Champions, la Europa League y la Conference League, en la Champions femenina, en la A-League, en la Superliga india, en la liguilla de la Liga MX o en los cuadrangulares de Colombia, lo principal de la tabla es quién pasa a la siguiente fase. La lectura no lo decía: el valor de zona `playoff` no llegaba en `stakes_zone` ni en las distancias. Solo llegaba la presión («pelea por clasificar a la siguiente fase»).

Intelligence lo propuso el 11-dic y UX lo aceptó en UX-321. La web ya tiene las palabras: «X (5.º) está en la zona de clasificación a la siguiente fase» y «X está a 2 puntos de la zona de clasificación a la siguiente fase».

## Qué hace ahora

- `fbi.api.services.reading.ZONES` incluye `playoff`. La lectura da el hecho de la zona y la distancia a ella.
  - Entre dos zonas de siguiente fase (en la Conference League, del 1.º al 8.º a octavos y del 9.º al 24.º a la eliminatoria previa) no hay distancia. Son del mismo tipo y nada las distingue (IA-300).
- **La crónica no cambia.** Su frase de tabla (`job.side_table`) y la de lo que cambia el partido (`story.table_moves`) leen los hechos como antes (`reading.CHRONICLE_ZONES`). Sus propias palabras para la siguiente fase se medirán aparte.

## Comprobado

- Formatos de 2026-27, leídos el 13-dic:
  - Champions femenina: UEFA, 2-dic-2026. Del 1.º al 4.º a cuartos, del 5.º al 12.º a la eliminatoria previa, y del 13.º al 18.º fuera.
  - Conference League: UEFA y Wikipedia. Del 1.º al 8.º a octavos y del 9.º al 24.º a la eliminatoria previa.
  - A-League Men: reglamento de A-Leagues (los seis primeros a las finales) y Wikipedia.
  - Superliga india: Wikipedia y ESPN (los seis primeros al playoff).
  - Las zonas del proveedor coinciden en las cuatro. La Champions africana (los dos primeros de cada grupo a cuartos) también coincide.
- **Medido en producción el 13-dic a las 16:30 UTC**, en solo lectura, con el código de la rama y `FBI_CONTEXT_PLACES=on` solo en la medición.
  - 257 partidos de los cinco días siguientes.
  - La frase de tabla de la crónica es la misma en los 435 equipos.
  - La lectura da 68 frases nuevas de siguiente fase en 5 competiciones. Las leí a mano contra su tabla y su formato: ninguna falsa.
  - Un equipo que ya no puede alcanzar la zona no tiene distancia (IA-365): KuPS en la Conference League y Austria de Viena en la Champions femenina.
- Pruebas nuevas en `tests/unit/test_next_phase_zone_ia368.py`, con las tablas reales de la Conference League y de la A-League. La prueba de IA-352 sobre la liguilla de la Liga MX ahora espera el hecho de la zona del 3.º, y nada de su presión.
- Más de 750 pruebas unitarias y de integración de lectura, historia, tabla, movimientos y crónicas. `ruff` y `mypy`, limpios.

## Riesgo y vuelta atrás

- Hechos nuevos en la lectura, ciertos y con las palabras que UX ya tiene. La crónica no cambia, pero los partidos afectados se vuelven a enlazar con su crónica en la siguiente vuelta del trabajo, sin modelo (IA-353).
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.
