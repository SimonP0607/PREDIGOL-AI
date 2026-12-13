# IA-369 · El play-out de la Serie B es zona de descenso

**Estado (13-dic): probado en local; la medición en producción, en solo lectura, va en el PR. Se fusiona después de la ventana de `FBI_CONTEXT_PLACES`.**

## Qué pasa

En la Serie B, el 16.º y el 17.º juegan el play-out para no bajar, y el que pierde desciende. El proveedor lo escribe «Serie B (Play Out)». La lectura de las zonas (stakes-v5) no lo reconocía y lo tomaba como zona «other», sin tipo. Las plazas exactas (stakes-v6) ya lo llamaban `relegation_playoff` desde IA-303, pero sin una zona no llegaban a la crónica ni a la lectura.

En la medición del 13-dic, con la tabla real:

- «Arezzo es 16.º en la tabla, a 5 puntos de los puestos de playoff de ascenso y con 4 puntos de margen sobre los puestos de descenso directo». Es cierto, pero calla que el Arezzo está en el play-out.
- «Catanzaro es 14.º en la tabla, a 4 puntos de los puestos de playoff de ascenso». Calla que está a 1 punto del play-out.

## Qué hace ahora

- `fbi.ai.context._zone_kind_v5`: «Play Out» es zona de descenso, como ya lo son «Relegation Playoffs» en la Ligue 1 o «Liga Portugal (Relegation)» en Portugal.
- Con `FBI_CONTEXT_PLACES=on`, las mismas frases quedan así:
  - «Arezzo es 16.º, en puestos de playoff de permanencia, con 4 puntos de margen sobre los puestos de descenso directo».
  - «Catanzaro es 14.º en la tabla, a 4 puntos de los puestos de playoff de ascenso y con 1 punto de margen sobre los puestos de playoff de permanencia».
- Con `shadow`, las palabras son las de la zona: «Arezzo es 16.º, en zona de descenso». No se da la distancia del play-out a los puestos de descenso directo, porque son dos zonas del mismo tipo (IA-300).
- La lectura da al 16.º y al 17.º su zona de descenso y su presión («pelea por no descender»). Con `on`, también la plaza exacta y el margen sobre el descenso directo.

## Comprobado

- En los últimos 30 días, solo la Serie B usa «Play Out» entre todas las tablas del proveedor.
- Pruebas nuevas en `tests/unit/test_play_out_zone_ia369.py`, con la tabla real de la Serie B del 13-dic, en `on` y en `shadow`. Sin el cambio, fallan las cinco. La tabla de zonas reales (`test_zones_real_tables.py`) pasa a esperar `relegation` en el 16.º y el 17.º.

## Riesgo y vuelta atrás

- Cambian las frases de tabla y de movimiento de los partidos de la Serie B, y su lectura. Las crónicas afectadas se conservan sin modelo en la siguiente vuelta del trabajo, con sus frases nuevas (IA-353).
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.
