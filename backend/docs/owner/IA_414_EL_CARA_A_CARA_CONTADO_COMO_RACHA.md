# IA-414 e IA-415 · El cara a cara contado como racha, y lo de un campo contado de todos

*Intelligence, 16-dic-2026. Sale de la muestra v4 del laboratorio del 16-dic, leída a mano (`claude/MUESTRA_CRONICA_V4_LAB_20261216.md`). El control es el mismo para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

La muestra decía «Santa Fe no ha ganado a Bucaramanga en sus dos últimos enfrentamientos», y la misma crónica contaba el 2-1 de Santa Fe de hace dos meses. Ningún control lo leía: IA-385 deja fuera las rachas contra el rival, e IA-381 solo lee el total de enfrentamientos y el último.

## Qué hace

- **Una racha contra el rival de hoy** («no ha ganado a X en sus dos últimos enfrentamientos», «ganó a X en los dos últimos», "have not beaten X in their last eight meetings") se juzga con los enfrentamientos citados, del más reciente hacia atrás.
- **Si no se citan todos**, decide el balance citado de los enfrentamientos cuando alcanza: sin victorias para «no ha ganado», todas para «ha ganado sus N últimos». Lo contradice si tiene menos victorias que N, o más de las que caben dejando sin ninguna los N últimos.
- **Sin número son dos**, como en IA-412.
- **No se juzga** una cuenta («dos de los últimos tres», «una vez», "once"), ni la racha de cada equipo por su cuenta («Mardin 1969 no gana en cuatro partidos y Sarıyer no gana en sus últimos cinco»).

## Medido

**Repetición de 14 días en producción, solo lectura** (1.937 crónicas de lectores del 2 al 16-dic y las 65 v4 guardadas, con sus datos reconstruidos y sin llamar a ningún modelo):

- **18 frases de lectores** hablan de los últimos enfrentamientos con el rival. Leídas a mano, todas son ciertas y el control las deja todas: 13 rachas que los datos citados sostienen (Honved, West Brom, Everton, Betis, AVS, Al Wahda, Vasas, Iğdır, en los dos idiomas) y 5 cuentas que no se juzgan (Uxbridge, Wadi Degla, Dundee).
- **En la v4**, 2 frases (York, Chonburi): las dos pasan.
- **Ninguna frase se quita en 14 días.** El error salió en la v4; en la v3 no ha aparecido.
- **Un fallo de la primera versión, corregido antes del PR:** leía como racha contra el rival las frases con la racha de cada equipo («Mardin 1969 no gana en cuatro partidos y Sarıyer no gana en sus últimos cinco partidos como visitante»). Quitaba 5 frases ciertas. Ahora exige la preposición justo después del verbo («a», «ante», «contra») y ninguna otra oración en medio; las cinco pasan y están en las pruebas.

**La frase de la muestra v4** se quita: está en las pruebas con los enfrentamientos que la contradicen.

## IA-415 · Lo que pasó en un campo, contado de todos los partidos

La misma muestra v4 tenía otros tres errores que ningún control leía:

- «la racha sin derrotas de Chennaiyin en casa», con una derrota en sus últimos seis en casa;
- «si Häcken W evita las derrotas que ha sufrido fuera», con un registro fuera de una victoria y dos empates;
- «sus 1,36 goles esperados por partido en casa» (Lecce): el 1,36 es su media de todos sus partidos.

**Qué hace:**

- **El nombre del equipo entre la racha y el campo** («la racha sin derrotas de Chennaiyin en casa») ya no separa la racha de su campo: se juzga como IA-359, con el registro del equipo allí.
- **Derrotas, victorias o empates dichos como propios en un campo** («las derrotas que ha sufrido fuera», «sus victorias en casa») necesitan alguno en el registro citado de ese campo, o un resultado citado de ese tipo allí. Un registro sin ninguno los contradice. «Las derrotas fuera», sin «sus» ni «que ha sufrido», no se juzga, ni una frase sobre los enfrentamientos.
- **Una cifra por partido que es la de todos los partidos** (los goles esperados del equipo y sus goles por partido, que cuentan todos los campos) nunca se dice de un solo campo. Solo se juzga cuando la cifra es exactamente la citada.

**Medido** (la misma repetición de 14 días, solo lectura):

- **9 frases de lectores en 6 crónicas** decían los goles esperados de todos los partidos como de casa o de fuera. Leídas a mano, las 9 son falsas: «Fortuna Sittard ha encajado 1,73 goles esperados por partido en casa en sus últimos diez partidos», «El Athletic … promedia 1,96 goles esperados por partido como local», «Pafos ha recibido 2,88 goles esperados por partido como visitante…», y Nacional, Al Hussein y Eyüpspor.
- **En la v4**, 3 frases más: Rodina Moskva (1,4 goles esperados «en casa», en los dos idiomas) y Lorient («los 0,83 goles recibidos por partido como visitante», que son de todos sus partidos).
- **La racha con el nombre en medio y las derrotas «que ha sufrido»** no salen en 14 días de lectores: son errores de la v4.
- **Ninguna crónica se retira.**
- **Dos fallos de la primera versión, corregidos antes del PR:** leía como una sola frase «ganó 5 de sus 6 partidos como visitante y promedia 2,34 goles esperados por partido en sus últimos 10» (dos oraciones, y la cifra está dicha de todos los partidos): quitaba 10 frases ciertas. Y no reconocía «como local». Las dos cosas están en las pruebas.

## Despliegue

Sin interruptor ni migración. Las crónicas a la vista se repasan en la siguiente vuelta del trabajo, sin modelo (el repaso de IA-335 a IA-341): una frase que ya no pasa se quita, con el rescate de IA-264.
