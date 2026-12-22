# IA-372 · La crónica dice cuándo es el último partido de la fase

**Estado (13-dic): probado en local y medido en producción, en solo lectura.**

## Qué pasa

PM preguntó (PM-05-08, «la importancia del partido») si la crónica decía las jornadas que quedan. No las decía. El paquete ya cuenta los partidos que le quedan a cada equipo en su fase y si el calendario con que los cuenta es la fase entera (IA-347), pero nada de eso llegaba al lector.

El 13-dic, los 27 partidos de la última jornada de la fase de liga de la Conference League y de la Champions femenina tenían un solo partido por jugar para los dos equipos: este.

## Qué hace ahora

La historia de la crónica guarda un hecho que solo escribe el código (`fbi.api.services.story.last_facts`). Se cumple cuando:

- a los dos equipos les queda un solo partido de la fase, este (`remaining`: sus partidos de la fase desde este, contados también los aplazados);
- el calendario con que se cuentan es la fase entera (IA-347: el proveedor tenía 16 de las 30 jornadas de la Division 1 de EAU el 11-dic, y eso también se habría leído como «queda uno»);
- se sabe cómo se llama la fase: fase de liga, fase de grupos, fase regular, Apertura o Clausura. Con otro nombre («Championship Round», «1st Phase») no se dice: las palabras serían una suposición.

El código lo escribe después de la frase de tabla, antes de lo que cambia el partido y de la eliminatoria:

- «Es el último partido de los dos equipos en la fase de liga.»
- "It is both sides' last match of the league phase."

Es un partido, no una jornada: otro equipo de la tabla puede tener un partido aplazado. O de los dos equipos o de ninguno, porque la frase es del partido.

Ningún modelo recibe el hecho, así que lo que se le envía al modelo no cambia. La crónica ya a la vista se conserva sin llamar al modelo y recibe la frase en la siguiente vuelta del trabajo, diez minutos como mucho (IA-353). La crónica básica y la v4 la escriben igual (`job.code_told`). La ficha de la web no recibe ningún hecho nuevo. Sin interruptor ni migración.

## Comprobado

- Pruebas nuevas en `tests/unit/test_last_match_of_the_stage_ia372.py`:
  - las palabras de cada fase, y que no se dice en las demás;
  - que no se dice si a un equipo le queda otro partido, si no se sabe que el calendario es entero, en una eliminatoria o si un equipo todavía no ha jugado;
  - las dos lenguas y el orden en la entradilla;
  - que el modelo no lo recibe y que la crónica se conserva;
  - que la frase pasa todos los controles de una frase de un modelo, con las mismas cifras en las dos lenguas.
- Una prueba anterior fijaba los hechos que solo escribe el código y se actualizó.
- 452 pruebas de crónica, historia, crónica básica, v4 y lectura. `ruff` y `mypy`, limpios.
- **Medido en producción el 13-dic a las 22:34 UTC**, en solo lectura, con el código de la rama, con `on` y con `shadow` (230 partidos de los cinco días siguientes y los empezados hace menos de dos horas; 186 con tabla):
  - **27 partidos con la frase**: los 9 de la última jornada de la fase de liga de la Champions femenina (16-dic) y los 18 de la Conference League (17-dic).
  - En los 27, contado otra vez con el calendario y sin el código que se comprueba, a cada equipo le queda un solo partido de la fase y la jornada es la última de la fase (la 6 de 6).
  - Otros 2 partidos con un equipo al que le queda un partido no la llevan: su fase se llama «Championship Group» y no se sabe si su calendario es entero.
- Las frases de tabla y de lo que cambia el partido no leen el hecho nuevo, así que no cambian (lo comprueban las pruebas de IA-351 e IA-354, que pasan igual).

## Riesgo y vuelta atrás

- Una frase más en la entradilla de esos partidos.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño.
- Vuelta atrás: revertir el commit.
