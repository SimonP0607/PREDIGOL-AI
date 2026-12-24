# IA-552 · El resumen de una noticia, sin números internos ni «el texto no indica»

**Estado (24-dic-2026): construido, probado en local y ensayado con las noticias reales de 14 días. Sin interruptor ni migración. No cambia la instrucción de ningún modelo.**

Quinto eje del dueño: «Noticias, investigación y fuentes». Es el primer paso: lo que el lector ya ve mal hoy.

## Qué pasaba

Quien lee las páginas que encuentra la búsqueda las recibe numeradas (R1, R2…) y escribe una frase por cada dato. Leído en producción el 24-dic-2026, sobre las noticias de 14 días:

| Lo que se leía en la tarjeta de una noticia | El problema | Cuántas |
|---|---|---|
| «Según R4, Fuat Bavuk está en tratamiento por lesión.» | «R4» es un número interno de una búsqueda: el lector no puede saber qué es. La tarjeta ya nombra el medio y enlaza a él | 1.710 de 10.641 resúmenes |
| «According to R2, Tristan Do received a red card…» | Lo mismo, en el resumen en inglés | 1.222 de 9.726 |
| «…aparece entre los lesionados; el texto no precisa si se perderá el partido.» | Es una nota de quien leyó la página sobre lo que la página no dice. No es algo que haya pasado | 412 |
| «…contradice R1, que lo sitúa como suplente.» | Compara dos páginas con sus números. Si dos fuentes se contradicen lo decide el servidor con sus reglas, y la tarjeta lo dice con su estado | dentro de las 1.710 |

## Qué hace ahora

| Qué | Cómo | Ejemplo |
|---|---|---|
| El número que abre la frase | Se quita la atribución; queda el hecho | «Según R4, Fuat Bavuk está en tratamiento» → «Fuat Bavuk está en tratamiento» |
| El número como sujeto | «La fuente» | «R4 lista a Tristan Do en la alineación prevista» → «La fuente lista a Tristan Do…» |
| Una frase posterior que compara páginas | Se quita entera | «…está lesionado; R2 lo describe como…» → «…está lesionado.» |
| El final de la frase que lleva a un número | Se corta en «aunque», «pese a que», «lo que», «según» | «…como defensor del Auckland, pese a que R4 lo marca como no disponible» → «…como defensor del Auckland.» |
| El número entre paréntesis | Se quita; lo demás del paréntesis queda | «(R6, publicado el 19 dic 2026)» → «(publicado el 19 dic 2026)» |
| Lo que la página «no dice» | Se quita esa parte | «…por lesión; la fuente no indica fecha exacta de la baja» → «…por lesión.» |
| «El texto indica que…», «según el texto» | Se quita el marco; queda el hecho | «El artículo indica que Jesper Hansen sigue ausente, sin detallar la causa» → «Jesper Hansen sigue ausente.» |
| Al guardar un dato nuevo | El servidor sabe de qué página viene cada dato: guarda la frase ya limpia y, al lado, la frase tal como se escribió | — |
| Un dato guardado antes | Se arregla al mostrarlo. La fila no se toca: el contenido de un dato guardado no cambia nunca | — |
| Una frase que no se puede arreglar | No se muestra su resumen; la tarjeta se dice con su tipo, jugador y equipo, como ya pasa con un resumen que no está en español | Dos números dentro del hecho, o uno enfrentado a otro («contradice R2») |

## Lo que no cambia

- Una duda sobre el hecho se queda: «no es una alineación confirmada», «puede cambiar», «no se confirma su ausencia».
- Una frase que no tiene nada de esto se guarda y se muestra letra por letra, como siempre.
- El estado de la noticia (confirmada, probable, rumor…), su fuente y su enlace.
- No se añade ninguna palabra que la frase no tuviera, salvo «la fuente» y «otra(s) fuente(s)».
- No se muestra nada que antes no se mostrara: el idioma de la frase se sigue juzgando sobre lo que se escribió.
- La instrucción del modelo que lee las páginas. Que escriba mejor (siempre en español, sin notas sobre el texto) es el paso 4 del eje, con laboratorio y muestra.

## Medido con las noticias reales (24-dic-2026, 5:33 p. m.)

Ensayo de solo lectura con este código sobre los 15.019 datos de 14 días:

| | Antes | Ahora |
|---|---|---|
| Resúmenes que se muestran | 10.641 | 10.630 |
| Con un número interno | 1.710 | 0 |
| Con «el texto no indica…» y parecidos | 412 | 96 |
| Resúmenes que cambian | — | 2.434 |
| Dejan de mostrarse | — | 11 (2 de noticias firmes) |
| Se muestran y antes no | — | 0 |
| Resúmenes en inglés con un número | 1.222 | 0 (1.287 cambian; 98 dejan de mostrarse) |
| Titulares con un número (no se muestran) | 33 en español, 33 en inglés | 0 |

Leídos a mano los 45 cambios de la muestra al azar y los 11 resúmenes que dejan de mostrarse: ninguno cambia el hecho.

## Dónde está

- `backend/src/fbi/ai/claim_text.py`: `tidy`, `tidy_en`, `names_result`.
- `backend/src/fbi/ai/collectors.py`: `said` (al guardar); la frase original queda en `attributes.claim_as_written`; la pasada cuenta `web_tidied`.
- `backend/src/fbi/api/services/news.py`: `own_summary`, el resumen en inglés y los titulares (al mostrar). Las tarjetas de un pick pasan por la misma puerta.
- Pruebas: `tests/unit/test_claim_text_ia552.py`, `tests/integration/test_claim_text_stored_ia552.py`.
- Revisión del eje: `claude/REVISION_EJE_5_NOTICIAS_20261224.md` (proyecto).
