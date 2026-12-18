# IA-421 · «Los cuatro partidos disputados» como total, y el medio nombrado sin citar su noticia

*Intelligence, 16-dic-2026. Sale de leer a mano crónicas de lectores de hoy (Lyon W, Arsenal W) y de medir después 14 días de crónicas guardadas. Son reglas del código: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

**1. El registro en un campo contado como todos sus partidos allí, con otras palabras.**

El registro de un equipo en un campo son sus partidos allí entre sus diez últimos. IA-386 ya rechaza contarlos como el total («sus cinco partidos», «todos sus partidos»), pero no leía estas formas:

- «Como local ganó los cuatro partidos disputados» (Lyon W, hoy a las 12:47);
- «Como visitante ha perdido los cinco partidos disputados», «en casa ha ganado los cinco que ha disputado», «Como visitantes han ganado los cuatro partidos que han disputado»;
- en inglés, "At home it has won all five matches it has played there".

Y un «últimos» de **otra** cuenta de la frase dejaba pasar el total:

- «No gana en sus últimos seis partidos y ha perdido los cuatro partidos que ha jugado en casa»: el «últimos» es de la racha, no de los cuatro;
- «…en sus últimos seis, suma cuatro victorias y un empate… Como visitante ha ganado cuatro de sus cinco partidos.»: el «últimos» es de la frase anterior.

**2. Un medio nombrado sin citar ninguna noticia suya.**

- «Según diadejogo.pt, Ioannidis está fuera del partido…», citando noticias de noticiasaominuto.com y abola.pt;
- «Catley está de baja por una lesión de espalda, según la rueda de prensa del club y nowarsenal.com», citando kickjolly.com y arsenal.com (hoy);
- «Squawka y Goal.com dan a Schuster, Hickey, Collins y Wilson fuera del partido por lesión», sin citar ninguna noticia.

El medio está entre las noticias del partido, así que pasaba las demás comprobaciones. El lector lee que ese medio dijo lo que dijo otro.

## Qué hace

1. **El total con participio o sin nombre** («los cuatro partidos disputados», «los cinco que ha disputado», «que han jugado», "all four matches played") se juzga como IA-386.
2. **Lo que hace a los partidos los últimos** («últimos», «registrados», «de la muestra», «del periodo») se busca en la frase del total y en su propio predicado, desde el último «y» + verbo que hay antes.
   - Un marco al principio de la oración vale para todo lo que cuenta: «En sus últimos diez partidos ha ganado cinco y ha perdido los cuatro que ha jugado como visitante» se queda.
   - "in the record" e "in this period" valen como «en el registro» y «en ese periodo». Así se quedan 9 frases inglesas que se rechazaban mientras su español pasaba.
3. **Un medio nombrado por su dirección** («diadejogo.pt», «Sport.ua») solo se queda en una frase que cita una noticia suya, o una noticia cuya afirmación lo nombra («Un medio, citando a Sport.ua, …»).
   - Un nombre sin punto («Record», «Marca») también es una palabra, y no se lee.

## Medido (solo lectura, las 1.972 crónicas de lectores del 2 al 16-dic)

| Qué | Frases | Crónicas |
| --- | --- | --- |
| Total con participio o sin nombre | 25 | 18 |
| Total tras el «últimos» de otra cuenta (otro predicado u otra frase) | 10 | 8 |
| Medio nombrado sin su noticia | 15 | 8 |
| Ya rechazadas antes por otra comprobación | 6 | 4 |

- Leí a mano todas las frases: ninguna es cierta tal como está escrita. Una primera versión rechazaba dos frases inglesas ciertas ("…in the record", "…in this period"); se corrigió antes del PR.
- **Con el repaso:** de las 34 crónicas que pierden una frase, ninguna se retira por IA-421. Otras 10 (todas de partidos ya jugados) se retirarían con o sin este cambio.
- **v4:** 3 frases en 2 de las 65 crónicas guardadas.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo.

- Las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo, y la frase se quita con el rescate de IA-264. Hoy, Lyon W y la de Catley.
- Para UX no cambia nada de forma.
