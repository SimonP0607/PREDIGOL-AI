# IA-282 · Las mismas bajas clave en la pestaña, la crónica y los picks (C-13, 2.ª parte)

*Segunda auditoría, 4-dic-2026. Interruptor `FBI_ABSENCE_MARKS`, apagado.*

## El problema

Dos reglas decían quién pesa entre los ausentes:

- La pestaña **Bajas** del Match Center (IA-275, desplegada, sin interruptor): portero titular, máximo goleador de los ausentes, titular habitual (≥ 50 % de los partidos empezados).
- La **lectura** del partido (hecho `key_absences`), que leen la crónica v3/v4 y el porqué de las patas de parlay: la marca `key` del paquete (`fbi.ai.context.importance`: ≥ 60 % de los minutos del más usado o ≥ 20 % de los goles y asistencias).

Así la crónica podía llamar «clave» a un jugador que la pestaña no marca, y al revés.

## La corrección

- `center.absence_marks(conn, fixture_id)`: las marcas de la pestaña, calculadas con el mismo código que `match_center`, por lado e id de proveedor.
- Con `FBI_ABSENCE_MARKS=on`, `key_absences` nombra a los ausentes del paquete que la pestaña marca, portero primero, luego goleador, luego titular, y añade `marks` (la primera marca de cada uno, alineada con `players`). Lo mismo en el porqué de cada pata (`leg_reasons`).
- La regla del paquete **no cambia**: sigue alimentando el peso de las bajas en el modelo. Solo cambia lo que se le dice al lector.

## Modos

| Modo | Efecto |
| --- | --- |
| `off` (por defecto) | Como hasta ahora. |
| `shadow` | La lectura no cambia; se registra `reading.absence_marks_shadow` (partido, bajas clave del paquete frente a las de la pestaña) cuando diferirían. Sirve para medir antes de encender. |
| `on` | La lectura usa las marcas de la pestaña. |

**Coste al encender.** `on` cambia los hechos de la lectura de todo partido con bajas marcadas, y con ellos su huella: la crónica de lectores de esos partidos se escribe otra vez (una vez). Antes de `on`, medir en `shadow` cuántos partidos cambiarían y comprobar el presupuesto de lectores.

## Pruebas

`tests/unit/test_reading_absence_marks.py` (orden de marcas, modo apagado igual que antes, la pata lee las mismas marcas) y `tests/integration/test_review_p1_center.py` (las marcas de la lectura son las de la pestaña).
