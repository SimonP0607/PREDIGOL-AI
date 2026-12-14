# IA-374 · La crónica cuenta la zona de la siguiente fase del torneo

**Estado (14-dic): probado en local y medido en producción, en solo lectura.**

## Qué pasa

IA-368 (#838, desplegado el 13-dic) llevó a la lectura la zona de la siguiente fase del propio torneo: la fase de liga de las copas europeas, la Champions femenina, la Champions africana, la A-League o la Superliga india. La web la escribe «zona de clasificación a la siguiente fase». La crónica no la contaba todavía: de un equipo de esas tablas decía solo el puesto y que «pelea por un puesto en la siguiente fase del torneo», y la frase de lo que cambia el partido no la nombraba. La lectura y la crónica no daban lo mismo.

Importa esta semana. El 16 y el 17-dic se juega la última jornada de la fase de liga de la Champions femenina y de la Conference League, y en esos partidos lo que está en juego es esa zona.

## Qué hace ahora

- La frase de tabla cuenta esa zona con las palabras de la web, como cualquier otra:
  - «Paris Saint Germain W es 11.º, en zona de clasificación a la siguiente fase.»
  - «Häcken W es 16.º en la tabla, a 3 puntos de la zona de clasificación a la siguiente fase.»
- Si se dice la distancia, ya no se añade «pelea por un puesto en la siguiente fase del torneo»: la distancia ya lo dice. Sin distancia, la frase sigue como antes.
- Los dos tramos de una fase de liga (del 1.º al 8.º a octavos, del 9.º al 24.º a la eliminatoria previa) son una sola zona, y stakes-v6 los llama a los dos «playoff». Por eso no se cuenta la distancia de un tramo a otro: decir «a 1 punto de la zona de clasificación» de un equipo que ya está en ella sería falso.
- Lo que cambia el partido (IA-354) también la nombra, con las mismas reglas de siempre:
  - una subida, con su condición: «Con los demás equipos en sus puntos de hoy, Køge W entraría en zona de clasificación a la siguiente fase si gana»;
  - una caída, solo si es segura hagan lo que hagan los demás: «Kerala Blasters saldría de la zona de clasificación a la siguiente fase si pierde».

Ningún modelo recibe nada nuevo: la tabla la escribe el código desde IA-351. La crónica ya a la vista se conserva sin llamar al modelo y recibe las frases nuevas en la siguiente vuelta del trabajo (IA-353). La ficha de la web no cambia. Sin interruptor ni migración.

## Comprobado

- Pruebas: las de IA-368 que fijaban que la crónica no cambiaba pasan a fijar lo que dice ahora. Son la Conference League en sus dos tramos, fuera de la zona a 1 y a 2 puntos, y el 36.º, que ya no puede llegar. Cada caso, con `on` y con `shadow`.
- Una prueba de IA-351 y otra de IA-354 esperaban que no se dijera nada de esa zona; se actualizaron. Por ejemplo, la liguilla de la Liga MX: el 7.º entraría si gana y el 6.º saldría si pierde.
- La frase pasa todos los controles de una frase de tabla de un modelo (la prueba de IA-351 que recorre todas las palabras de `TABLE_ZONES`).
- 505 pruebas de crónica, historia, crónica básica, v4, lectura y movimientos. `ruff` y `mypy`, limpios.
- **Medido en producción el 14-dic a las 00:30 UTC**, en solo lectura, con `main` (`6dc6faee`) y con la rama, con `on` y con `shadow`. Muestra: 226 partidos de los cinco días siguientes, 367 equipos.
  - **Cambian 67 frases de tabla, y las 67 son de esa zona:** 35 de la Conference League, 17 de la Champions femenina, 7 de la Superliga india, 4 de la A-League y 4 de la Champions africana. Las 300 restantes salen iguales. Leí las 67. Las distancias se comprobaron una por una contra la tabla con la cuenta independiente del guion (`arithmetic: ok`).
  - **14 frases de movimiento nuevas, todas de esa zona:** 13 subidas con su condición y 1 caída, la del Kerala Blasters frente al Minerva Punjab, 1 punto por debajo. Las 20 que ya había salen iguales. Los 39 hechos se volvieron a contar con las filas de la tabla, sin el código que se comprueba: los 39 salen bien.
  - Lo mismo con `on` y con `shadow`.

## Riesgo y vuelta atrás

- Una frase distinta en la entradilla de los partidos de esas competiciones, y alguna de movimiento más.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño.
- Vuelta atrás: revertir el commit.
