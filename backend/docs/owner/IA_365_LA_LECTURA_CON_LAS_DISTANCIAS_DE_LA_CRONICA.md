# IA-365 · La lectura da solo las distancias que la crónica puede contar

**Estado (13-dic): probado en local. Va antes de la ventana de `FBI_CONTEXT_PLACES`.**

## Qué pasa

Desde UX-321 (#834, desplegado el 13-dic), la web nombra las plazas exactas de la lectura cuando `FBI_CONTEXT_PLACES` está encendido: «Sevilla (5.º) está en puestos de Europa League», «X está a 4 puntos de los puestos de playoff de ascenso».

La medición de la ventana solo leía las frases que el código escribe en la crónica. Antes de encender, leí también los hechos de la lectura, escritos como los escribe la web. Usé los mismos 505 equipos de 253 partidos de la medición del 13-dic, con las plazas encendidas. De 403 distancias, 28 no las cuenta la crónica:

- **Entre plazas internacionales, en la Ligue 1 (6):**
  - «Lyon está a 1 punto de los puestos de Champions League»: el 4.º («Qualifying») va a la previa de la Champions en 2027-28.
  - «Monaco está a 0 puntos de las plazas internacionales» y «Monaco le saca 1 punto a las plazas internacionales», del 5.º, que está en puestos de Europa League.
  - «Marseille le saca 1 punto a las plazas internacionales», del 2.º.
  - Estas cuatro engañan. Las otras dos son ciertas: «Lille está a 1 punto de los puestos de Europa League» y «Lyon le saca 0 puntos a los puestos de Europa League». Se callan igual, porque los datos no distinguen el caso de Lille (su plaza va a la Conference League) del de Lyon. Es la misma regla de la crónica (IA-363).
- **De equipos que ya no se juegan nada (18), en la última jornada de la Eliteserien:** «Tromso está a 4 puntos de los puestos de Conference League» junto a «Tromso ya no se juega nada en la tabla», con una jornada y tres puntos por jugar. Igual con Aalesund, a 5 puntos de los puestos de playoff de permanencia, que ya no puede alcanzar. Las cuentas son ciertas, pero junto a «ya no se juega nada» dicen que algo sigue abierto.
- **Del líder frente a las plazas internacionales de debajo (4):** «Union St. Gilloise le saca 4 puntos a los puestos de Champions League», del líder de Bélgica, que va a la fase liga de la Champions. Igual con el Porto. Las del Arsenal (frente a la Europa League) y el Bodø/Glimt (frente a la Conference League) son ciertas y se callan por la misma regla: la crónica nunca cuenta ese margen del líder, sino su ventaja sobre el segundo.

Lo segundo y lo tercero ya se ven hoy con las zonas, sin plazas: «Tromso está a 4 puntos de la zona de plazas internacionales», «Union St. Gilloise le saca 4 puntos a la zona de plazas internacionales».

## Qué hace ahora

`backend/src/fbi/api/services/reading.py` aplica a la lectura las reglas de la crónica (`fbi.narrative.job.side_table`):

- Un equipo sin nada en juego (`pressure: settled`) no tiene distancias.
- Con las plazas encendidas, no hay distancia entre una plaza internacional que el proveedor no nombra (`continental`) y una que sí nombra, en ningún sentido. Tampoco hay distancia hacia las no nombradas desde un equipo que ya está en una plaza internacional, salvo que esa plaza sea un playoff.
- En los dos modos, el líder (zona de título) no tiene distancia a la zona internacional de debajo. La crónica cuenta su ventaja sobre el segundo.

Solo quita hechos, nunca añade. No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. No hay migración.

## Comprobado

- Pruebas nuevas en `tests/unit/test_reading_distances_ia365.py`, con las tablas reales del 13-dic (Ligue 1, Eliteserien, Pro League belga). Sin la corrección, fallan.
  - Una de ellas compara la lectura y la crónica en cada equipo de la Ligue 1: entre plazas internacionales, una distancia está en la lectura solo si la crónica la cuenta.
- 695 pruebas unitarias y de integración de lectura, historia, zonas, plazas, tabla, movimientos y crónicas. `ruff` y `mypy`, limpios.
- Tras la corrección, las distancias con plaza que la crónica no cuenta son solo distancias ciertas que ella calla por largas (más de 9 puntos, o más de 6 hasta el descenso) o entre zonas de distinto tipo («Lille le saca 9 puntos a los puestos de playoff de permanencia»).

## Efecto

- Las lecturas que cambian se vuelven a enlazar con su crónica en la siguiente vuelta del trabajo, sin modelo (IA-353).
- Un equipo sin nada en juego y sin zona deja de contar como «algo que contar de la tabla» en la historia de la crónica, como ya pasaba con la presión `settled`. En esos pocos partidos, la crónica puede escribirse de nuevo.
