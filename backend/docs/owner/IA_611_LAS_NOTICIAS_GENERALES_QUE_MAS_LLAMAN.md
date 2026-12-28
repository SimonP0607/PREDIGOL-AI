# IA-611 · Las noticias generales que más llaman

**Estado (27-dic-2026): construido. Sin migración ni interruptor nuevo. Cambia lo que hace `FBI_NEWS_SWEEP`, que guarda desde el 27-dic y nadie ve mientras `FBI_NEWS_V2` esté apagado.**

Quinto eje del dueño: «que sean bien llamativas y no cualquier noticia básica de fútbol». Es la segunda lectura a mano, prevista para el 29-dic, antes de abrir la página. Se leyó lo guardado en día y medio: 93 páginas, 59 noticias, 9 con titular.

## Lo que se quedaba fuera

| Noticia | Por qué no salía | Ahora |
|---|---|---|
| Santos Borré podría volver al Deportivo Cali, contada por AS y El Espectador | Uno escribía «Santos Borré» y el otro «Rafael Santos Borré»: eran dos noticias de un medio | Un nombre dentro del otro es la misma persona. Un nombre de pila solo, no: «Gabriel» no es Gabriel Jesus |
| James heredaría la 10 de Nacional, contada por tres medios | No es fichaje, ni baja, ni declaración: su tipo es «otra» | Si es de Colombia y la cuentan dos medios, sale |
| Luis Díaz cuenta que pensó en dejar el fútbol | Juega en Alemania, y la noticia contaba como alemana | La de un jugador colombiano es de Colombia, juegue donde juegue |
| Jhon Durán compra acciones del Deportivo Pereira, con Blessd | Nuestras palabras se parecían demasiado a las de la página, y así no se enseñan nunca. Pasaba en una de cada seis | Se vuelve a contar con otras palabras (ver abajo) |

Con lo guardado, de 9 noticias se pasa a 13.

## Lo que decía de más

| Titular | Frase debajo | Ahora |
|---|---|---|
| «Flick frena la salida de Balde del Barcelona en enero» | «Según Mundo Deportivo, Hansi Flick se opone…» | «…, según Mundo Deportivo» |

Diez de las 93 páginas tenían esa diferencia: la frase decía que era de otro, o lo ponía en condicional, y el titular lo daba por hecho. Lo corrige el código.

La segunda mirada también se fija en la palabra que limita: «no hay negociación **avanzada**» no es «sin negociación».

## Contarla otra vez

Cuando el titular o la frase siguen de cerca a la página, la segunda mirada los escribe de nuevo: los mismos hechos, los mismos nombres, otras palabras. Es un texto nuevo, así que se compara otra vez con la página antes de que nadie lo lea.

Medido con 517 páginas del 24 al 27-dic (LAB, US$0,99):

| Qué | Cuántas |
|---|---|
| Páginas con segunda mirada | 85 |
| Demasiado cerca de la página | 13 |
| Contadas otra vez con todas las comprobaciones | 10 |
| Las que pasan la segunda comparación | 9 |
| La que no pasa | «Garnacho **pidió** salida»; la página dice que quiere irse. No se enseña |

En el primer intento, sin esa comparación y sin exigir los nombres, dos de once decían otra cosa.

## El dinero

El barrido gastaba unos US$0,50 al día: con el tope de US$9 al mes, la página se habría quedado sin noticias nuevas hacia el día 18. De las 58 miradas pagadas, 33 eran para noticias que no podían salir, casi siempre porque solo las cuenta un medio. Ahora se mira una página cuando su noticia puede salir: si la cuenta un segundo medio, ese día.

| | Antes | Ahora |
|---|---|---|
| Miradas en día y medio | 58 | 25 |
| Al mes, con la lectura | unos US$15 | unos US$8 |

La palabra de una página sin mirar cuenta como medio que la cuenta, y nunca se enseña.

## Las de estos días también

Cada barrido vuelve a decir, con las reglas de hoy, las noticias que siguen abiertas. Si nada cambia, no escribe nada.

## Límites

- Dos titulares los escribió la primera versión y siguen guardados: «Néstor Lorenzo sigue… cuatro años más» (la Federación se los **ofrece**) y el de Falcao «sin negociación». Salen de la lista solos el 31-dic. Si la página se abre antes, se retiran a mano ese día.
- Cuatro de las nueve páginas no dejan que se lean de forma automática (Marca, Estadio Deportivo, DirecTV Sports): su titular se comparó solo con lo que guardó el lector.

## Dónde está

`src/fbi/news/general.py` (`same_person`, `teller`, `shown_words`, `worth_a_headline`, `too_close`, `told_again`, `needs_a_look`; `news-general-check-v3`, `news-general-rules-v2`), `src/fbi/news/anticopy.py` (`shared_runs`), `src/fbi/news/sweep.py` (`_worth_a_look`, `_look`, `said_again`). Pruebas: `test_news_general_ia611.py` y `test_news_sweep_ia585.py`.
