# IA-596 · Lo leído a mano en las noticias generales y en las crónicas

**Estado (27-dic-2026): construido. Sin migración y sin interruptor nuevo. En las noticias generales cambia lo que hace `FBI_NEWS_SWEEP`, que guarda desde el 27-dic y nadie ve mientras `FBI_NEWS_V2` esté apagado. En las crónicas cambia al desplegar.**

Quinto eje del dueño. Antes de abrir las noticias generales a los lectores se lee a mano lo guardado, y cada tipo debe acertar 9 de cada 10. Esto es lo que salió de esa lectura, el 27-dic.

## Los titulares

De las 35 noticias de los dos primeros barridos salían cuatro. Comparadas con su página, dos decían de más:

| Titular | Qué dice la página |
|---|---|
| «Néstor Lorenzo sigue en la Selección Colombia cuatro años más» | La Federación lo ratifica y le **ofrece** otros cuatro años. No dice que él haya aceptado |
| «Falcao podría volver a Millonarios en un tercer ciclo, sin negociación» | Hay tres puertas abiertas: jugar, despedirse o trabajar con el cuerpo técnico |

La segunda mirada (`news-general-check-v2`) escribe ahora, antes de juzgar el titular, qué deja abierto la página: lo ofrecido, lo pedido, lo que está en conversaciones o es una opción entre varias. Nada de eso puede contarse como hecho.

Medido con las mismas 85 páginas de la muestra del 24 al 26-dic:

| Qué | Antes | Ahora |
|---|---|---|
| Titulares que dicen de más y se daban por buenos | 5 | 0 |
| Titulares corregidos | 14 | 14 |
| Titulares que no se enseñan | 2 | 5 |

Los cinco eran De Bruyne («da el sí» por un principio de acuerdo), Camilo Durán («envía ojeadores» por «habría enviado»), Peralta («llega» sin haber firmado), Joan García («llegará al derbi» por «debería llegar») y Endrick. Cuesta lo mismo: US$0,005 por página con segunda mirada.

## Las personas

| Regla | Por qué |
|---|---|
| Nunca se escribe el nombre de quien está en la noticia por otra persona o contra su voluntad: una pareja, un familiar, una víctima, un menor | Una de las 35 nombraba a la mujer que denunció a un jugador |
| Que a alguien lo acusan de un delito solo sale si lo dice el club, la liga o la justicia en su propia página, o dos medios que no dependen uno del otro | Un solo medio no basta para decir eso de una persona |
| Esas noticias no entran en la pestaña de un partido | No son del partido |

## Los cuatro tipos que esperaban

Decisiones de federación, problemas del club, críticas de la afición y cambios de calendario. Dos tomas, 34 búsquedas, 272 resultados: 52 noticias de estos tipos, leídas una por una.

| Tipo | Leídas | Bien | De un equipo que PrediGol conoce | Bien |
|---|---|---|---|---|
| Decisiones de federación | 20 | 17 | 16 | 16 |
| Problemas del club | 10 | 10 | 7 | 7 |
| Críticas de la afición | 12 | 12 | 11 | 11 |
| Cambios de calendario | 10 | 7 | 8 | 6 |

Los fallos: dos veces un club mal escrito desde el árabe, un titular que exageraba y tres partidos de otros años en páginas con fecha de hoy. De ahí las dos reglas:

- Los cuatro tipos salen solo si hablan de un equipo o un jugador que PrediGol conoce.
- Un cambio de calendario sale solo si el partido está en nuestro calendario: en los próximos 21 días, o aplazado. Los dos que fallaban no estaban.

Con ellas entran los cuatro. También en la pestaña Noticias del próximo partido de su equipo; un cambio de calendario, solo en su partido. Una crítica no llega a la crónica: no tiene efecto en el partido.

## Una noticia de otra temporada

«Stefano Pioli deja la Fiorentina» llegó el 24-dic con fecha de ese día. Es de abril de 2019, y ni el lector ni la segunda mirada lo vieron: la página no lo dice. Ahora se compara con las alineaciones oficiales de los últimos 200 días:

| La página dice | Nuestras alineaciones | Qué pasa |
|---|---|---|
| Un técnico deja un equipo | No aparece en ninguna | Se descarta |
| Un técnico llega a un equipo | Lo dirige hace más de 30 días | Se descarta |
| Cualquiera de las dos | Menos de tres partidos con técnico | No se dice nada: la noticia sigue |

## Las crónicas

De las 915 crónicas que escribió el modelo del 13 al 27-dic (10.543 frases) se leyó a mano lo que cuentan de las noticias: los rumores, lo «probable» y las declaraciones. Lo que un lector encontraba:

| Lo que decía la crónica | Cuántas | Ahora |
|---|---|---|
| «La información que sitúa a Leiston en el puesto 16… es un rumor sin confirmar» | 28 de 168 el 26 y el 27-dic contaban un rumor, casi nunca de una baja | El modelo solo recibe como rumor una lesión, una sanción o una duda |
| «Tutino sería titular en ataque, aunque la información es probable» | 24 de 168 | «Según Il Secolo XIX, Tutino sería titular en ataque.» «Según una información probable» lleva el nombre del medio |
| «Dominic Iorfa es duda tras salir al descanso con problema de espalda» no salía: la frase no decía quién lo cuenta y los controles la quitaban | 54 partidos en 60 horas; cinco se quedaron sin la crónica del modelo | El código escribe el medio al final: «…, según bbc.com» |
| «Max Watters también se perderá el partido», «no es seguro que Gattoni juegue», «Arteta aseguró que…» se quitaban por parecer una promesa | 29 frases y titulares en 84 horas | Salen: faltar a un partido o decir que algo no es seguro no promete nada |
| Una lista de siete bajas se quitaba entera por citar siete noticias | 7 partidos en 84 horas | Sale, hasta doce |
| «Pochettino dijo que Lisandro Martínez está cerca de volver…» dos frases después de «Según Pochettino, Lisandro Martínez… está descartado» | Tres partidos de los 17 leídos el 27-dic | Se cuenta una vez |
| Dos declaraciones del mismo técnico sobre el mismo jugador («Smith Rowe», «Emile Smith Rowe») | 21 parejas más en seis días | Se cuenta una |
| «Nathan Jones habló en la previa del duelo de Boxing Day» | 12 de 402 declaraciones | No sale: no dice qué dijo. Tampoco en la pestaña Noticias |
| «Según pisanews.net, Se informa de que el Pisa busca…» | — | «Según pisanews.net, el Pisa busca…» |
| «El onze probable», «una preview», «los diffidati» | 20 de 915 | En español |

«Probable» es la palabra con la que PrediGol llama por dentro a lo que cuenta un solo medio. De una noticia no significa nada para un lector: se le dice quién lo cuenta o, si no se sabe, «sin confirmar». De un once, de un titular o de un resultado, sí, y ahí se queda. Ningún dato, nombre ni número cambia, y una frase que se quedaría sin decir quién lo cuenta se deja como estaba.

## Límites

- La muestra de cada tipo es pequeña. Se vuelve a leer con lo guardado el 29-dic, en el cierre del eje 5.
- Un fichaje de otra temporada no se detecta todavía por nuestros datos; sí por la fecha que la página lleva escrita (IA-585).
- El lector de cada partido (`extract-v5`) sigue guardando solo declaraciones, fichajes y cambios de técnico: en sus páginas, los otros tipos aciertan menos de 9 de cada 10.
- La lista de niveles de los medios sigue esperando el sí del dueño. De los 1.335 rumores de sitios sin nivel de esos 14 días, 387 eran de prensa conocida (Milliyet, DH, Voetbalzone, The Press and Journal).

## Dónde está

En las crónicas: `src/fbi/narrative/level_words.py`, y en `src/fbi/narrative/job.py` `tellable`, `with_its_outlet`, `same_matter` y `said_by_the_writer`; `claim_text.only_spoke`. Pruebas: `tests/unit/test_chronicles_read_by_hand_ia596.py`. En las noticias generales: `src/fbi/news/general.py` (`CHECK_SYSTEM`, `after_look`, `is_wrong`, `names_somebody_private`, `speaks_of_a_crime`, `NEEDS_A_SUBJECT`, `worth_a_headline`), `src/fbi/news/sweep.py` (`meeting`, `of_another_time`, `for_match`, `tell_match`). Pruebas: `tests/unit/test_news_read_by_hand_ia596.py`, `tests/integration/test_news_read_by_hand_ia596.py`.
