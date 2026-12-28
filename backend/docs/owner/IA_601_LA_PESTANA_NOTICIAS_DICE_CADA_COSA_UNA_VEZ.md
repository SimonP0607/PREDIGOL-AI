# IA-601 · La pestaña Noticias dice cada cosa una vez

**Estado (27-dic-2026): escrito y probado. Entra encendido: corrige lo que ya se enseña. Sin migración ni interruptor. No cambia lo que lee un pick.**

Sale de abrir la página de Crystal Palace – Arsenal como la vería un lector, con las bajas, las declaraciones y las fuentes de ese día.

## Qué se veía mal

| Se leía | Qué pasaba |
|---|---|
| «Chadi Riad» y «Chadi Riad Dnanou», «Jorgen» y «Jørgen Strand Larsen», dos líneas cada uno | Cada medio escribe el nombre a su manera y cada manera era otro hombre |
| «Murillo vuelve» (Confirmado) y, más abajo, «Murillo Santiago Costa dos Santos, suspendido» (Probable) | Lo mismo: nadie veía que las dos noticias se contradecían |
| La misma frase de Thomas Frank en dos tarjetas | Dos medios, dos redacciones |
| «Según Thomas Frank (23 dic 2026), …», «no tiene fecha de publicación precisa en el texto» | El resumen hablaba de su página. La tarjeta ya dice cuándo salió cada una |
| «Arsenal no tiene jugadores sancionados» con la etiqueta «Disponible tras su sanción» | La etiqueta salía del tema de la página, no de lo que dice la frase |
| Un titular previsto con el nombre solo en tailandés, árabe o japonés | El nombre en nuestras letras estaba al lado o dentro de la frase |

## Qué hace ahora

- **Un hombre es uno.** Quién es cada nombre lo dicen las dos plantillas (IA-553), nunca el parecido entre dos nombres. Se le llama como más medios lo llaman: con el nombre entero si alguno lo escribió, sin el del pasaporte si hay uno corto, y con sus letras («Jørgen»).
- **Dos medios que dicen lo mismo del mismo hombre se confirman entre sí**, aunque lo escriban distinto, y lo más nuevo deja atrás a lo más viejo. Son las reglas de siempre, sobre el hombre y no sobre el nombre.
- **Dos noticias que dicen lo mismo son una tarjeta**, con los dos medios, el estado más firme y la frase que nombra a más gente. Del mismo equipo, del mismo tipo y del mismo que habla.
- **El resumen no habla de su página**: ni la fecha entre paréntesis, ni que no la tiene, ni «El texto lista a X como lesionado» («X figura como lesionado»), ni «Out (0%)». Una fecha que es un hecho se queda: «no está disponible el día de Navidad (26 de diciembre)». Un marcador y una formación también.
- **Que nadie sea baja es noticia de la alineación**, con esa etiqueta.
- **Un nombre se lee o no se enseña**: el de nuestras letras, o la frase que lo dice; si nada lo dice, esa noticia no sale.

## Medido

Con las noticias de 166 partidos del 13 al 30 de diciembre (3.639 hechos de la web, leídos en producción), antes y después:

| | Antes | Después |
|---|---|---|
| Tarjetas de quién juega | 1.827 | 1.741 |
| Partidos en los que cambia quién juega | — | 57 |
| Tarjetas que hablan de su página | 299 | 4 (las cuatro son la fecha de un partido) |
| Nombres que un lector no puede leer | 30 | 0 |
| «Nadie es baja» con etiqueta de baja o de alta | 26 | 0 |

97 de los 1.228 hombres nombrados (7,9 %) venían escritos de dos maneras o más, sin contar las tildes, en 44 de 118 partidos.

**El estado de las noticias**, con las reglas de hoy sobre 158 partidos ya jugados: cambian 48, 28 pasan de probable a superada y 20 de probable a confirmada. De las confirmadas se sabe la verdad de cinco bajas: las cinco fueron baja.

## 28-dic-2026 (IA-627): que no falte nadie también tiene que saberse

Al abrir la portada de Noticias se leía, bajo las tres bajas del Arouca, «Previsión sin lesiones ni sanciones en el Arouca»; y, de dos equipos de la segunda división de Arabia Saudí, «Rumor · Al Jandal tiene su nómina completa», de un sitio de pronósticos.

Una noticia que dice que no falta nadie sale ahora si la da el club o la liga, o si la da un medio que conocemos y ninguna otra noticia del mismo equipo la desmiente. Lo que se compara es lo mismo: «sin sancionados» no choca con un lesionado. Que «el equipo tiene muchas lesiones, sin nombrarlas» no es de estas: sigue saliendo.

Medido en producción con 347 partidos, del 22-dic al 1-ene: de 3.466 tarjetas se van 40, leídas una por una. 36 eran de sitios que no conocemos, casi todos de pronósticos.

## Lo que no cambia

- **Lo que lee un pick.** Guarda el estado de antes al lado (IA-554): eso es del eje 7.
- Lo guardado. El hecho y su texto no se tocan; lo nuevo se guarda ya sin hablar de su página, con lo que escribió el lector de la web al lado (`claim_as_written`).
- El parte de lesiones del proveedor, que se cuenta por su número, y la web: no hay nada que tocar en ella.

## Dónde está

`fbi/ai/one_man.py` (quién es y cómo se le llama), `fbi/ai/claim_text.py` (`undated`, `says_the_same`, `nobody_misses`), `fbi/ai/evidence.py` (`classify(one_man=…)`), `fbi/api/services/news.py` (`one_man`, `told_once`, `somebody_misses`). Pruebas: `tests/unit/test_news_told_once_ia601.py`, `tests/unit/test_news_nobody_misses_ia627.py`, `tests/integration/test_news_told_once_ia601.py`.
