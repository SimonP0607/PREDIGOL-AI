# IA-556 · Lo que quedaba en el resumen de una noticia, y el artículo en el nombre de un club

**Estado (25-dic-2026): construido, probado en local y ensayado con las noticias reales de 14 días. Sin interruptor ni migración. No cambia la instrucción de ningún modelo.**

Quinto eje del dueño: «Noticias, investigación y fuentes». Cierra el paso 1 (IA-552) con lo que se vio al leer en producción lo escrito desde entonces.

## Qué pasaba

Leído el 25-dic-2026: de 159 noticias de quién juega escritas desde IA-552, ninguna lleva ya un número interno, pero 38 seguían nombrando al texto o anotando lo que el texto no trae. Y en las crónicas del 24 y el 25, la contracción delante de un club cuyo nombre empieza por «El».

| Lo que se leía | Ahora |
|---|---|
| «Bradley está descartado; según el artículo, se perderá el partido.» | «Bradley está descartado; se perderá el partido.» |
| «…está ultimando la alineación; el artículo dice que se mantiene el núcleo titular.» | «…está ultimando la alineación; se mantiene el núcleo titular.» |
| «Stroud está entre las bajas de Hull citadas en el artículo.» | «Stroud está entre las bajas de Hull.» |
| «…habló sobre la importancia del partido; no informa de disponibilidad.» | «…habló sobre la importancia del partido.» |
| «…la forma reciente de Pharco (…) pero no contiene información sobre bajas ni alineaciones.» | «…la forma reciente de Pharco (…).» |
| «Sports Mole lista a Mudryk como baja por lesión de pantorrilla; no hay estado de duda.» | «Sports Mole lista a Mudryk como baja por lesión de pantorrilla.» |
| «El informe de lesiones de … está reservado a suscriptores, por lo que no hay nombres disponibles.» | No se muestra: no cuenta nada que haya pasado |
| Crónica: «visitan después al El Seka El Hadid», «el delantero del El Dakhleya» | «a El Seka El Hadid», «de El Dakhleya» |

## Qué se hizo

- `fbi/ai/claim_text.py`: la atribución al texto se quita también en la segunda oración de la frase, como ya se quitaba en la primera; «la previa» y «la noticia» cuentan como texto; se quitan las notas «no informa de bajas…», «no contiene información sobre…», «no fija fecha de publicación…», «no hay estado de duda» y «…citadas en el artículo»; una frase que solo dice que su página es para suscriptores no se muestra.
- `fbi/narrative/job.py` (`tidy`): sin contracción delante de un nombre que empieza por «El» («a El Cairo», «de El Salvador»). Un nombre que empieza por «Al» se deja como lo escribe la prensa en español («al Al Hilal»).

Lo que es del HECHO se queda igual, como en IA-552: «es una alineación prevista, no confirmada», «no hay un dictamen oficial de que se pierda el partido», «el entrenador no tiene un plazo claro de regreso».

## Lo medido (25-dic-2026, 12:55 p. m. de Colombia; solo lectura, con este código sobre producción)

| Punto | Cifra |
|---|---|
| Noticias de internet de 14 días | 14.469 |
| Resúmenes que se muestran, antes y después | 10.252 y 10.249 |
| Resúmenes que pierden una nota o una atribución y conservan su hecho | 126 |
| Dejan de mostrarse | 3 (dos de una página para suscriptores; una que solo decía lo que la noticia no detalla) |
| Sin cambio | 14.340 |

Los 129 cambios se leyeron uno por uno.

## Lo que NO cambia

- Ninguna instrucción de ningún modelo. El resumen se arregla al guardarlo y al mostrarlo; de una noticia nueva, un modelo recibe la frase ya arreglada, como desde IA-552.
- La crónica: solo la contracción, después de escrita y antes de comprobarla. Ninguna crónica se vuelve a pedir por este cambio.
- La noticia en el paquete de un partido ya construido.

## Lo que queda fuera, a propósito

En el párrafo de riesgos de la crónica aparecen a veces «noticias» que solo repiten la racha o nombran un sitio de pronósticos. Eso es de lo que la crónica recibe como noticia, y se rehace con la Muestra 4 (crónicas con declaraciones y contexto), tras el sí del dueño.

Los resúmenes en inglés ya guardados no se tocan aquí: las reglas nuevas son del español, que es lo que escribe quien lee las páginas.
