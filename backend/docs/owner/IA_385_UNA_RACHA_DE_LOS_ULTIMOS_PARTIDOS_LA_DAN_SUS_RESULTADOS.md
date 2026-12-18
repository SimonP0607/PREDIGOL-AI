# IA-385 · Una racha de los últimos partidos la dan sus resultados

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

IA-330 compara con la forma citada una cuenta («ha ganado cuatro de sus últimos seis»). Una **racha** («ha ganado sus últimos cinco», «no gana en sus últimos cuatro», «empató sus dos últimos») no la comprobaba nadie, salvo que dijera las palabras de racha de IA-359 («victorias seguidas», «sin ganar»). En los últimos 14 días, por ejemplo:

- «Racing Santander ha ganado sus últimos cinco partidos». Su forma termina en «…WLWWW»: perdió uno de esos cinco.
- «El Getafe ha perdido sus últimos cinco partidos». Su forma termina en «…LLDLL».
- «Melbourne Victory empató sus últimos seis partidos». Su forma es «LDDDDD».
- «Millwall have not won in their last five matches». Su último partido fue una victoria.
- «Hull City empató sus dos últimos partidos, 1-1 … y 2-2 …». Los dos empates eran su primer y su quinto resultado.
- «El Inter ha ganado sus últimos cinco partidos: 1-0…, 4-0…, 2-0…, un empate 4-4…». La propia frase cuenta un empate.

## Qué hace ahora

Una racha de los últimos M partidos en cualquier campo pasa solo si la da alguna de estas cosas:

- **La forma citada del equipo**, o **sus resultados citados del 1 al M**, leídos en orden y sin huecos (`_last_results`, el mismo lector de IA-330).
- Para «sin perder» o «sin ganar», **su racha citada de ese tipo**, de al menos M partidos (`streak_unbeaten` o `streak_winless`).

Si la frase no pasa, se quita como cualquier frase que no pasa un control, con el mismo rescate de siempre. Al escribir una crónica nueva, el modelo recibe el motivo en su segundo intento. Las crónicas a la vista también se repasan en cada vuelta del trabajo (IA-340), sin llamar a ningún modelo.

No se juzga:

- una racha en un campo, que es de IA-384;
- una racha en una competición o de un tipo de partido («sus dos últimos partidos de Süper Lig», "their last two European competition matches");
- una racha contra el rival;
- una racha de «un equipo que…», que habla del otro;
- una racha con el campo dicho antes («como visitante no ganó en sus últimos cuatro»);
- una racha con infinitivo («sin perder en sus últimos cinco», «no ha conseguido ganar…»);
- una frase que cita un cara a cara.

## Comprobado

- **En local:**
  - Prueba unitaria con las frases publicadas, en los dos idiomas.
    - Rechaza las de Racing, Getafe, Millwall, Melbourne Victory, Al Wakrah, Freiburg y Al Ahli Tripoli.
    - Deja pasar las rachas que dan la forma, los resultados o la racha de su tipo, y todos los casos que no se juzgan.
  - Una comprobación de que el control está conectado al de cada frase.
  - Pasan las 1.009 pruebas de crónicas, lectura e historia. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura, sin llamar a ningún modelo y con el código de esta rama.
  - Repasé las 1.845 crónicas de lectores aceptadas del 30-nov al 14-dic, con sus datos reconstruidos desde el mismo paquete. Hay 975 frases con una racha, en 531 crónicas.
  - **Rechaza 57 frases de 34 crónicas** como primer motivo, y otras 4 que ya rechazaba otro control. Las leí todas.
    - Unas 40 son falsas: su forma o sus resultados dicen otra cosa.
    - Unas 17 no las da ningún dato citado. Por ejemplo, «ha ganado sus últimos cinco» citando solo una racha sin derrotas, que no dice que fueran victorias. Es el mismo criterio que sigue IA-330 con una cuenta.
    - Ninguna es cierta con lo que cita.
  - Ninguna crónica pierde un párrafo ni se retira.
- **Un fallo encontrado al medir y corregido antes de abrir el PR.** La primera versión rechazaba «Trabzonspor lost their last two European competition matches», que habla de una competición. Ahora una racha con palabras de competición en su propia parte de la frase no se juzga.

## Coste

En las crónicas ya publicadas no cuesta nada: el repaso no llama a ningún modelo. En las nuevas, una frase rechazada pide el segundo intento que ya existe (dos llamadas como mucho por crónica). Con el 2 % de las crónicas, serían unas 2 o 3 llamadas más al día, dentro del presupuesto de lectores.

## Lo que no hace

- No comprueba una racha en un campo: es de IA-384.
- No comprueba una racha que nombra a un equipo distinto del que cita.
- No cambia lo que se le dice al modelo: las frases rechazadas le llegan como motivo en el segundo intento.
