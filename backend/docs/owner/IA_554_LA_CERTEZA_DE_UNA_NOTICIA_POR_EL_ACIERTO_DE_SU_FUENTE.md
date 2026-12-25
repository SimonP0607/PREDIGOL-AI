# IA-554 · La certeza de una noticia de quién juega, por el acierto medido de su fuente

**Estado (24-dic-2026, 10:15 p. m. de Colombia): construido, probado en local y ensayado con las noticias reales de 14 días. Sin interruptor ni migración. No cambia la instrucción de ningún modelo. Sí del dueño: 24-dic-2026, 8:27 p. m.**

Quinto eje del dueño: «Noticias, investigación y fuentes». Paso 3: saber clasificar cuánto se puede creer una noticia.

## Qué pasaba

La certeza de una noticia salía de la lista en la que estaba su fuente: un medio conocido era «Probable»; un sitio que nadie había clasificado, «Rumor». Medido en producción el 24-dic-2026, con cada «es baja» de internet de 14 días contra la convocatoria oficial de su partido (titulares y banquillo; 5.354 noticias):

| Lo que decía la etiqueta | Se cumplió |
|---|---|
| «Probable» (medio conocido) | 93,2 % |
| «Rumor» (sitio sin clasificar) | 93,5 % |
| Un medio conocido cuyas páginas copian la lista de lesionados de un directo | 52,3 % (68 de 130) |

La etiqueta no distinguía: más de la mitad de las noticias salían como rumor y se cumplían igual que las probables, y una fuente que fallaba la mitad de las veces salía como probable.

## La regla

Solo para noticias de quién juega (bajas, sanciones, dudas y alineaciones) contadas por internet.

| Certeza | Antes | Ahora |
|---|---|---|
| Confirmado | Fuente oficial con fecha, alineación confirmada o dos medios independientes | Igual. Una fuente que falla no cuenta como uno de los dos medios |
| Probable | Un medio o periodista conocido | Cualquier fuente que no falla: con buen historial o sin historial todavía |
| Rumor | Agregadores, redes sociales y sitios sin clasificar | Solo la fuente que falla (20 o más noticias comprobadas en 30 días y menos del 80 % cumplidas, aunque sea un medio conocido) y las redes sociales |

Y la convocatoria oficial manda cuando sale:

| El jugador de la noticia «es baja»… | La noticia queda |
|---|---|
| Está convocado (titular o banquillo) | Desactualizada |
| No está en una convocatoria completa (18 o más nombres) | Confirmada, la haya contado quien la haya contado |
| La convocatoria solo trae el once | Como estaba: sin banquillo no se sabe si está |

Una noticia que dice que el jugador **vuelve** nunca se marca desactualizada por estar convocado.

## De dónde sale el historial de una fuente

| Qué | Cómo |
|---|---|
| Qué se comprueba | Cada noticia de internet que dice «es baja» (lesión o sanción), leída antes del partido, cuyo jugador se pudo identificar (IA-553) |
| Contra qué | La convocatoria oficial del partido, cuando las dos convocatorias están completas |
| «Se cumplió» | El jugador no estuvo convocado. No comprueba el motivo |
| Cuánto cuenta cada una | Un partido, un jugador y una fuente cuentan una vez |
| Ventana | Los partidos de los 30 días anteriores, jugados hace 3 horas o más. Nunca el partido que se está preparando |
| Cuándo falla una fuente | 20 o más comprobadas y menos del 80 % cumplidas. Con menos de 20 no tiene historial, y no tener historial no es fallar |
| Dónde se guarda | En ningún sitio: se vuelve a leer de las noticias y las convocatorias, que no cambian nunca. El historial de cualquier momento pasado se puede volver a leer igual |
| La semilla | Las noticias anteriores a IA-553 no llevan el jugador. Para que una fuente que falla hoy salga como tal desde el primer día, un archivo del código (`source_record_seed.json`) trae, por día y fuente, lo comprobado por nombre hasta el corte (24-dic-2026, 7:08 p. m.: 9.461 noticias de 30 días, 93,6 % cumplidas). A los 30 días ya no cuenta y se puede borrar |

## Qué ve cada quién

| Dónde | Qué certeza usa |
|---|---|
| Noticias del partido, portada de Noticias, Inicio | La nueva |
| Tarjeta de un pick (las noticias que enseña) | La nueva |
| Texto de la crónica | La nueva, desde la siguiente vez que se escribe |
| «Rumores» que cuenta la lectura del partido | La nueva |
| Revisiones de picks, decisión de Intelligence, pick del día por argumento | **La de antes**, hasta el eje 7 |

## Por qué los picks no cambian

Las revisiones y el pick del día por argumento cuentan una baja «probable» y no un rumor. Con la regla nueva, 2.242 de 5.354 bajas pasan de rumor a probable en 14 días: los picks pasarían a contar muchas más noticias en contra sin que nadie lo haya medido. Qué debe leer un pick de esto es el séptimo eje del dueño.

Hasta entonces, cada noticia guarda al lado de su certeza la que tenía con la regla anterior, y eso es lo que lee todo lo que va hacia un pick.

Una sola cosa sí llega a los picks: **la baja que la convocatoria oficial desmiente desaparece para todos**. Un jugador convocado no es baja para nadie. La baja que la convocatoria confirma se le dice al lector como confirmada, y para un pick sigue siendo lo que era.

## Lo que no cambia

- Entrenadores, fichajes y declaraciones: siguen con la regla de antes. Nada los mide todavía.
- El parte de bajas del proveedor: «Probable», como siempre. Lo único nuevo: un jugador del parte que está en el banquillo ya no sale como «baja confirmada».
- Qué crónica se enseña: una crónica se sigue enseñando mientras su historia sea la del partido. Ni el día de este cambio, ni una fuente que empieza a fallar, ni la convocatoria que confirma una baja una hora antes ocultan una crónica. Solo una noticia nueva, o una que la convocatoria desmintió.
- Las noticias de partidos ya jugados: quedan con la certeza que tenían.

## Medido (repetición de solo lectura, 24-dic-2026, 8:14 p. m.)

Novedades: el jugador venía de estar convocado (1.281 en 14 días).

| Certeza | Con la regla de antes | Se cumplió | Con la regla nueva | Se cumpliría |
|---|---|---|---|---|
| Confirmado | 407 | 98,5 % | 407 | 98,5 % |
| Probable | 304 | 86,2 % | 773 | 92,2 % |
| Rumor | 508 | 89,8 % | 39 | 12,8 % |

- Fuentes que fallan ese día: footmercato.net 52,3 % (130), wmrtips.com 70,8 % (72), squadmind.ai 57,7 % (26), dailyil.com 79,6 % (54). Con buen historial: 78. Sin historial todavía: 1.264.
- Convocatoria oficial: de 5.105 «es baja» que seguían en pantalla al empezar el partido, 259 eran de jugadores convocados (92 titulares). Las otras 4.846 no estaban en la lista.

La repetición trató cada noticia por separado. En producción decide la historia entera: si la misma baja la cuentan una fuente que falla y otra que no, es «Probable».

## Ensayo con el código de producción (24-dic-2026, 10:05 p. m.)

Solo lectura, con el código de este cambio: los 693 partidos jugados de 14 días, decididos otra vez tres horas antes de cada partido con el historial de cada fuente a esa fecha.

Noticias de quién juega (14.029):

| Certeza | Con la regla de antes | Con la regla nueva |
|---|---|---|
| Confirmado | 2.635 | 2.614 |
| Probable | 3.166 | 10.039 |
| Rumor | 7.011 | 159 |
| Contradictorio | 31 | 31 |
| Desactualizado | 1.186 | 1.186 |

Las «es baja» con el jugador identificado y las dos convocatorias completas, contra lo que pasó:

| Certeza | Regla de antes | Se cumplió | Regla nueva | Se cumplió |
|---|---|---|---|---|
| Confirmado | 1.701 | 98,5 % | 1.691 | 98,8 % |
| Probable | 1.299 | 93,8 % | 3.511 | 94,6 % |
| Rumor | 2.272 | 93,8 % | 70 | 45,7 % |

- **Lo que lee un pick: ningún cambio en las 14.029.** La certeza que se guarda al lado es, noticia por noticia, la de la regla de antes.
- La regla de antes, reproducida por este código, da lo guardado en producción en 14.363 de 14.386 noticias (99,8 %).
- Fuentes que fallan con la semilla: footmercato.net 53,5 % (68 de 127), squadmind.ai 57,7 % (15 de 26), wmrtips.com 73,5 % (50 de 68), mynet.com 79,4 % (50 de 63), dailyil.com 79,6 % (43 de 54). Con historial: 79. Con algo comprobado: 1.142.
- Leer el historial tarda 0,11 s hoy y 0,25 s cuando todas las noticias lleven su jugador. Se lee una vez por ciclo.
- A esa hora no había noticias de partidos por jugar (25-dic): el primer ciclo tras el despliegue no reescribe nada. La regla se nota desde las búsquedas de la víspera del 26-dic.
- La convocatoria oficial no se pudo repetir sobre lo guardado (la hora guardada de cada convocatoria es la de su última lectura, posterior al partido). Sus cifras son las de la muestra y la regla está cubierta por pruebas.

## Cómo se mira

```
python -m scripts.ia_source_record show            # el historial de cada fuente ahora, las que fallan primero
python -m scripts.ia_source_record show --source footmercato.net
python -m scripts.ia_source_record seed --out archivo.json   # la semilla: lo comprobado por nombre (solo lectura)
```

Solo lectura. La pasada del ciclo cuenta `sources_failing` cuando alguna fuente falla.

## Dónde está

- `backend/src/fbi/ai/source_record.py`: el historial (`record`, `failing`) y la semilla.
- `backend/src/fbi/ai/evidence.py`: la regla (`_base_status`, `classify`), la convocatoria (`Sheet`).
- `backend/src/fbi/ai/news_certainty.py`: la certeza de antes junto a la nueva (`before`, `marked`) y el bloque del paquete que le dice a la crónica la nueva (`news_certainty`).
- `backend/src/fbi/ai/collectors.py`: titulares y banquillo de la convocatoria; `backend/src/fbi/ai/cycle.py`: el historial se lee una vez por ciclo.
- `backend/src/fbi/ai/packet.py`: el paquete da a las revisiones la certeza de antes.
- Lo que va hacia un pick y lee la de antes: `api/services/pick_why.py` (para `picks/argued.py`), `intel/decision.py`, `picks/daily.py`, `decision/shadow.py`.
- Pruebas: `tests/unit/test_news_certainty_ia554.py`, `tests/integration/test_news_certainty_ia554.py`.
- Muestra del dueño: `claude/MUESTRA_CERTEZA_POR_ACIERTO_PARA_EL_DUENO_20261224.md` (proyecto).
