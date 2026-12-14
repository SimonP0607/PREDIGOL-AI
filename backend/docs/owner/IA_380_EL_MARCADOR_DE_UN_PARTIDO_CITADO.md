# IA-380 · Un marcador contado en una crónica es el de un partido que cita

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

La crónica de lectores de Benfica – SC Braga (14-dic, publicada a las 07:29 UTC) dice en su cara a cara:

> «El último duelo, hace 7 meses en la Primeira Liga, terminó 2-2 en el campo del Benfica; hace 11 meses, en la Taça da Liga, Braga ganó 3-2 en el campo del Benfica.»

La semifinal de la Taça da Liga terminó 1-3. Así lo dicen el dato que la frase cita y la página de la competición en Wikipedia.

- El control de cifras solo pedía que cada número estuviera en lo que la frase cita: el 3 del 1-3 y el 2 del 2-2 de al lado lo estaban.
- IA-342 juzga el orden de un marcador que sí es uno de los citados, y la palabra que lo acompaña («un empate 4-1»). No miraba si el par era de algún partido.

## Qué hace ahora

- Un marcador escrito en una frase que cita al menos un partido tiene que ser el marcador de uno de los partidos que cita. Vale cualquier orden de los goles: quién ganó y dónde ya lo juzgan IA-336 e IA-342.
- Cuenta el marcador de un resultado, de un cara a cara y de la ida de una eliminatoria.
- No toma por marcador un historial de victorias, empates y derrotas («a 3-2-1 record»), una temporada («2025-26») ni un decimal.
- Si una noticia citada escribe ese marcador con sus palabras, el marcador es de la noticia.
- Si la frase no pasa, se quita, como cualquier frase que no pasa un control, con el mismo rescate de siempre. Las crónicas a la vista también se repasan en cada vuelta del trabajo (IA-340): la de Benfica – SC Braga perderá esa frase en la primera vuelta después del despliegue.

## Comprobado

- **En local:** prueba unitaria con el caso publicado. Rechaza el 3-2 en los dos idiomas y deja pasar 3-1 y 1-3. También rechaza el marcador de un partido que la frase no cita, y no toma por marcador un historial, una temporada ni lo que dice una noticia. Las pruebas de los demás controles de la crónica, sin cambios. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura y sin llamar a ningún modelo. Es una repetición de 14 días de crónicas de lectores aceptadas: 1.823 crónicas y 15.866 frases con un marcador. Cada frase se juzgó con la historia reconstruida en el momento en que se escribió.
  - Rechaza 22 frases de 12 crónicas, en español y en inglés. Las leí todas a mano.
  - **7 crónicas con un marcador falso o contradictorio:**
    - Benfica – SC Braga: 3-2 por 1-3.
    - Newport County: «perder 2-1» de un 2-3.
    - Huddersfield – Stevenage: «un empate 1-1» de un 0-0.
    - La Viena – El Mansura: «el otro terminó en empate 1-1» de un 0-0.
    - Benfica – OFI: «un empate 0-0 no registrado» que no existe.
    - Cruz Azul – Toluca: «un empate de 1-1 deja la serie igualada», cuando Toluca había ganado la ida 2-1.
    - Trabzonspor: «1-0 en casa» en español y «1-0 away» en inglés, de un partido que la frase no cita.
  - **4 crónicas con el marcador de un partido que la frase no cita** (Carrarese, LASK, Orgryte, West Ham). Probablemente son ciertos, pero la frase no los respalda con lo que cita, que es lo que se pide a cualquier cifra.
  - **1 historial contado como marcador:** Sigma Olomouc – Artis, «una ventaja de 1-0 en el registro» de su único cara a cara, que terminó 2-1. Se lee como un marcador que no fue.
  - Ninguna crónica se queda sin texto: cada una pierde una frase en cada idioma.

## Lo que no hace

- No sabe si un partido se jugó en campo neutral cuando el proveedor no lo marca. La misma semifinal se jugó en Leiria, y el proveedor la guarda como partido en casa del Benfica, sin estadio ni campo neutral. Por eso «en el campo del Benfica» sigue pasando el control de sede (IA-336). Es un dato del proveedor y queda anotado para backend.
