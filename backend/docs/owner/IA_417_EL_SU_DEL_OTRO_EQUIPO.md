# IA-417 · El «su» que se queda con el otro equipo, y la racha colgada de un campo

*Intelligence, 16-dic-2026. Sale de la segunda muestra v4 del laboratorio del 16-dic (`claude/MUESTRA_CRONICA_V4_LAB_20261216.md`), leída a mano con IA-412 a IA-416 ya desplegados: quedaban una frase falsa y un «su» del otro equipo. Son reglas del código: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

**1. El «su» que se queda con el otro equipo.** Cuando el rescate de IA-264 quita una frase, la siguiente se queda donde estaba. Si empezaba con «Su…», ese «su» pasa a ser del último equipo nombrado antes:

- Real Sociedad II – Leganés (v4, 5-dic): se quitó la frase que nombraba al Leganés y quedó «Dani Díaz es su máximo goleador…» (de la Real Sociedad II) seguida de «**Su** último resultado fue un empate 4-4 como visitante ante el Mirandés…», que es del Leganés. El lector le da a la Real Sociedad II un resultado del Leganés.
- Pyramids – Al Hilal (laboratorio, 16-dic): lo mismo con el último resultado del Al Hilal tras una frase del Pyramids, y un «Su último resultado…» del Pyramids que se quedó como primera frase del párrafo.

IA-413 dejó fuera «su» a propósito: en el párrafo de un solo equipo (el de cada equipo en la crónica de lectores) «su» es ese equipo. El problema está en los párrafos que hablan de los dos.

**2. La racha colgada de un campo con una coma.** «…la solidez en casa del Atalanta, con ocho partidos sin perder» (laboratorio): el Atalanta tiene una derrota en su registro en casa de la misma crónica; los ocho sin perder son de todos los campos. IA-359 solo leía el campo pegado a la racha («ocho partidos sin perder en casa»), no el campo dicho antes con una coma y «con».

## Qué hace

1. **En los párrafos que hablan de los dos equipos** (todos menos «local» y «visitante» de la crónica de lectores), una frase que empieza con «Su / Sus» ("Its / Their") justo después de una quitada **se quita también**, en los dos idiomas, cuando el equipo del que habla (el de sus datos y noticias, uno solo) no es el último nombrado antes en lo que queda del párrafo, o no queda nada antes. Cuenta como quitada: vale el tercio de IA-264 y lo que queda vuelve a pasar todas las comprobaciones. No se toca:
   - «Su rival…», "Their opponents…": nombran al otro equipo con sus propias palabras.
   - Una frase de los dos equipos o de ninguno («Their most recent meeting…» al empezar el cara a cara).
2. **«(solidez, fortaleza, racha, sólido…) en casa [del X], con / donde … N partidos sin perder»** (y en inglés "solid at home, where they are unbeaten in eight") es una racha en ese campo y se juzga como IA-359: con el registro de ese campo o los resultados citados allí, en orden. Hace falta la palabra de cómo juega allí («la solidez», «una mala racha», «sólido», "form") para que «ganó 2-0 en casa, con ocho partidos sin perder» (un resultado y la racha de todos los campos) no se lea así. «En casa del X» es el campo de X si X es uno de los equipos de hoy; con otro club no hay afirmación.

## Medido (solo lectura, 14 días de crónicas guardadas, 2 a 16-dic)

- **El «su»:** en 1.968 crónicas de lectores, 82 frases con «Su/Their» justo después de una quitada: 81 en el párrafo de su propio equipo y 1 al empezar el cara a cara, de los dos; **no se quita ninguna**. En 65 crónicas v4, **1 se quita** (la del Leganés) y la crónica se conserva. En la muestra del laboratorio, las dos frases del Pyramids – Al Hilal se quitarían y la crónica se conserva (4 de 12 frases, dentro del tercio).
- **La racha colgada:** 1 frase de lectores, falsa: «Petrojet… busca salir de una mala racha en casa, con siete partidos sin ganar», con un registro en casa de 1 victoria, 3 empates y 1 derrota en 5. Y la del Atalanta en el laboratorio.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni la huella de las crónicas: nada se reescribe por esto.

- La racha colgada: las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo, como con cualquier comprobación nueva (la frase se quita con el rescate de IA-264).
- El «su»: vale desde el despliegue en cada rescate nuevo. Una crónica ya guardada en la que no falla nada más no vuelve a pasar por el rescate; en 14 días hubo una así, en la v4, que los lectores no ven.
- Para UX: nada cambia de forma; la frase quitada queda en `rejected` con «taken out (IA-417)».
