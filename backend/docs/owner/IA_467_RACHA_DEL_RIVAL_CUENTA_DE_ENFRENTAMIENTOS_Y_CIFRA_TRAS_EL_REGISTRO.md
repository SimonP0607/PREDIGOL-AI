# IA-467 a IA-469 · La racha del rival sin nombre, más enfrentamientos de los que hay y una cifra unida al registro de un campo

*Intelligence, 17-dic-2026. Salen de la lectura a mano del laboratorio de IA-463 (#909): los 24 partidos de la decimocuarta tanda escritos otra vez con su código, 21 aceptadas. Las cuatro frases falsas de la tanda ya no estaban, pero quedaban 3 de otros tipos. Son controles comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **«Frente a un equipo que no pierde en sus últimos tres partidos» (IA-467).** «El partido medirá si Kyoto Sanga, con cuatro partidos sin ganar, puede convertir su registro en casa en un resultado frente a un equipo que no pierde en sus últimos tres partidos.» El equipo es Fagiano Okayama, que perdió 0-3 hace dos partidos. IA-385 e IA-427 no juzgan la racha de «un equipo que…», porque no es del último equipo nombrado.
- **«En sus últimos 3 enfrentamientos» (IA-468).** «En sus últimos 3 enfrentamientos, Gyori ETO FC ganó 3-2 en su propio campo a Budapest Honved, hace 3 meses en la NB I.» Solo tienen un enfrentamiento. El 3 sale de «hace 3 meses», así que el control de números lo dejaba pasar, e IA-381 lee «se han enfrentado N veces», no «en sus últimos N».
- **«…en sus últimos cinco partidos en casa y una media de 2,05 goles esperados en contra» (IA-469).** «El partido pondrá a prueba la solidez de ST Mirren en casa, con una sola victoria en sus últimos cinco partidos en casa y una media de 2,05 goles esperados en contra.» El 2,05 es de sus diez partidos con estadísticas, en cualquier campo. IA-419 lee una cifra colgada del registro con «, con»; aquí el «con» cuelga el propio registro, y la cifra va unida a él con «y».

## Qué hace

- **IA-467:** cuando la frase dice a quién se enfrenta («frente a / ante / contra / recibe a / visita a un equipo que…», "against / facing / hosting a side that…") y solo nombra a uno de los dos equipos de hoy, la racha es del otro, y se juzga con su forma, sus resultados o su racha citados, como cualquier racha. Solo si la frase cita la forma o los resultados del otro equipo: si no, lo que dice puede ser cierto y nada de lo citado lo contradice. «Kyoto Sanga, un equipo que…» (el mismo equipo nombrado) y una frase que nombra a los dos se quedan sin juzgar. Un equipo nombrado en medio («a Vaduz side that…») tampoco se lee como uno sin nombre.
- **IA-468:** «en sus últimos [N] enfrentamientos», "in their last [N] meetings" pasa solo si N no es mayor que el historial de la historia: su cuenta o, si no la tiene, sus enfrentamientos. Menos («sus dos últimos enfrentamientos» de ocho) es una parte del historial y se queda para los controles de lo que dice (IA-414).
- **IA-469:** una cifra de todos los partidos justo detrás de «en sus últimos [N] partidos [en casa / fuera] y…», sin cuenta propia y sin otro equipo como sujeto («…y Falkirk encaja 1,17»), se rechaza.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En el laboratorio:** con sus datos reales, en el servidor, la rama rechaza las tres frases y el código de #909 las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos; 2.070 crónicas de lectores y v4):** comparé el control completo de las 3.374 frases que estas reglas podían leer, con #909 y con la rama. No cambia ninguna.
- Las primeras versiones rechazaban 8 frases ciertas, que corregí antes del PR: IA-469 en inglés leía «in their last five matches, and they average…» sin campo (5); IA-467 tomaba «a Vaduz side that…» por un equipo sin nombre (1) y juzgaba la racha del rival sin su forma ni sus resultados citados («…ante un equipo que ha ganado sus últimos tres partidos», del Carrarese, que no se contradice con nada citado; 2, de una v4 en sombra).

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Va encima de #909.
