# IA-414 · El cara a cara contado como racha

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

## Despliegue

Sin interruptor ni migración. Las crónicas a la vista se repasan en la siguiente vuelta del trabajo, sin modelo (el repaso de IA-335 a IA-341): una frase que ya no pasa se quita, con el rescate de IA-264.
