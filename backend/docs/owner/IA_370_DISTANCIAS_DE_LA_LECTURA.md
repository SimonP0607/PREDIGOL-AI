# IA-370 · La lectura da las mismas distancias que la crónica

**Estado (13-dic): probado en local y medido en producción, en solo lectura.**

## Qué pasa

UX lo comprobó en producción con `FBI_CONTEXT_PLACES=on` (13-dic, 19:35–19:45 UTC). En la lectura del Gaziantep FK salía:

- «Gaziantep FK (17.º) está en puestos de descenso directo.»
- «Gaziantep FK está a 21 puntos de los puestos de Conference League.»

Las dos frases son ciertas. Pero en las cifras clave, «21 a Conference League» era su única distancia a una zona, como si un equipo en descenso estuviera peleando una plaza internacional. La crónica no cuenta esa distancia; la lectura sí. IA-365 ya alineó la lectura con la crónica en tres reglas (sin distancias de un equipo que no se juega nada, del título a las plazas internacionales, ni entre una plaza internacional sin nombre y una nombrada). Faltaban las demás.

## Qué hace ahora

`fbi.api.services.reading._untold_distance` aplica a la lectura las reglas de la frase de tabla de la crónica (`fbi.narrative.job.side_table`):

- Como mucho 9 puntos (`MAX_GAP`, el mismo de la crónica; una prueba los mantiene iguales).
- Nunca de un lado a otro de la tabla. Un equipo en una zona solo tiene la distancia a otra plaza de su mismo tipo (del playoff al ascenso directo, del descenso directo al playoff de permanencia). Un equipo sin zona tiene la distancia hacia arriba (ascenso, plazas internacionales o la siguiente fase del torneo, IA-368) y, hacia abajo, solo el margen sobre el descenso, hasta 6 puntos (`NEAR_MARGIN`).
- A la zona de título, solo la distancia al líder que es segura: la del 2.º, o la que da stakes-v6.
- Por debajo de la zona de título, nada.

Solo se quitan hechos de distancia. La zona, el puesto y lo que pelea cada equipo siguen. **La crónica no cambia**: todo lo que cuenta sigue en la lectura.

## Comprobado

- Pruebas nuevas en `tests/unit/test_reading_told_distances_ia370.py`, con una tabla con la forma de la Süper Lig del 13-dic, en `on` y en `shadow`. Una de ellas comprueba en los 18 puestos que la frase de la crónica se escribe igual. Dos pruebas anteriores esperaban un margen de un lado a otro de la tabla (IA-352 e IA-365) y se actualizaron.
- 521 pruebas unitarias y 416 de integración de lectura, historia, tabla, movimientos y crónicas. `ruff` y `mypy`, limpios.
- **Medido en producción el 13-dic a las 21:20 UTC**, en solo lectura, con el código de la rama y el de su base (`main`, `06cdccaf`), con `on` y con `shadow` solo en la medición: 238 partidos de los cinco días siguientes y 385 equipos.
  - La frase de tabla de la crónica y las de lo que cambia el partido son **iguales en todos**, en los dos modos.
  - La lectura pierde 132 hechos de distancia en cada modo y no gana ninguno. Con `on`: 92 de más de 9 puntos (por ejemplo, «Real Madrid le saca 11 puntos a los puestos de Europa League»), 18 márgenes de más de 6 puntos sobre el descenso de equipos sin zona y 22 de un lado a otro de la tabla, entre ellos el del Gaziantep FK y «Beşiktaş le saca 16 puntos a los puestos de descenso directo». Con `shadow`, además, 4 distancias a la zona de título de equipos que no son 2.º (en `shadow` no hay `leader_gap`).

## Riesgo y vuelta atrás

- Menos cifras en la lectura: las distancias largas o de un lado a otro de la tabla, que la crónica tampoco cuenta.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.
