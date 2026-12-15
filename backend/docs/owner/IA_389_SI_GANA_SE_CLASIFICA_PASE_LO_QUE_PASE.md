# IA-389 · «Si gana, se clasifica pase lo que pase»: lo que necesita un equipo en su último partido

**Estado (15-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración. Es una frase que escribe el código, como la tabla (IA-351) o «ya está clasificado» (IA-376).**

## Qué faltaba

- La víspera de la última jornada de la fase de liga de la Champions femenina (16-dic) y de la Conference League (17-dic), la crónica ya decía quién estaba clasificado (IA-376), el puesto de cada equipo y lo que el partido cambia en la tabla con los demás en sus puntos de hoy (IA-354).
- Faltaba lo primero que busca un lector en una última jornada: **qué le basta a cada equipo**, haga lo que haga el resto.
- Es parte de «la importancia del partido» de PM (PM-05-08) y del punto 2.3 del plan (los escenarios probados en la crónica).

## Qué hace ahora

Para cada equipo que juega su último partido de la fase y no está clasificado todavía, el código escribe, después de los ya clasificados:

- «Si gana, Paris FC W se clasifica para la siguiente fase del torneo, pase lo que pase en los demás partidos.»
- «A Roma W le basta un empate para clasificarse para la siguiente fase del torneo, pase lo que pase en los demás partidos.»

**Se dice solo lo que está demostrado** (`fbi.ai.context.next_phase_with`, el mismo método que IA-376 con el resultado de este partido fijado):

- El equipo suma los puntos de ese resultado, y su rival, los suyos de este partido (ninguno si pierde, uno si empata) más tres por cada otro partido que le quede.
- Todos los demás ganan todo lo que les queda, también los que se enfrentan entre sí. Así la cuenta nunca es menor que la de ningún resultado real.
- Un empate a puntos cuenta en contra: no hace falta saber el desempate.
- El resultado basta cuando, aun así, el equipo queda dentro de los puestos de la siguiente fase.
- Solo con el calendario de la fase completo y de acuerdo con la tabla para todos los equipos, en una tabla de tres puntos por victoria y con los puestos de la siguiente fase desde el primero hacia abajo.

**Nunca dice que un equipo «depende de otros resultados».** Eso es otra afirmación: haría falta un resultado real de los demás partidos que lo deje fuera, y aquí no se demuestra. Si la prueba no sale, no se dice nada.

Como las otras frases del código, ningún modelo recibe el dato, la lectura estructurada no gana ningún hecho, y una crónica ya escrita se conserva sin llamar al modelo cuando su paquete trae el dato nuevo (IA-353).

## Medido en producción (15-dic, en solo lectura, con el código de la rama sobre el paquete desplegado)

- **Próximos 5 días:** 453 partidos, 392 con tabla, 54 equipos que juegan su último partido de la fase.
- **Frase en 9 partidos, para 10 equipos:** 4 con «le basta un empate» y 6 con «si gana».
  - Champions femenina (16-dic): Paris Saint-Germain, Roma, Benfica y Paris FC.
  - Conference League (17-dic): SC Braga, Midtjylland, Hajduk Split, Kairat Almaty, Mjallby y Jablonec.
- **Contados otra vez con otro código** (filas de la tabla en `core.standings`, partidos por jugar en `core.fixtures`, puestos de la siguiente fase por sus palabras): los 10, correctos.
- **Leídos a mano** con su tabla: Roma, Benfica, Paris FC y Paris Saint-Germain (Champions femenina: pasan 12 de 18), Midtjylland y Hajduk Split (Conference League: pasan 24 de 36). Por ejemplo, Midtjylland, 21.º con 7 puntos: con un empate llega a 8; solo pueden igualarlo o superarlo los 20 de arriba, Jablonec y Kairat, y queda 23.º como mucho.

## Lo que no hace

- No dice nada de un equipo al que le quedan dos partidos o más de la fase.
- No dice nada de un equipo al que ningún resultado le basta por sí solo.
- No cambia ningún pick, probabilidad ni texto de un modelo.
