# IA-553 · El jugador de cada noticia, y su equipo

**Estado (24-dic-2026): construido, probado en local y ensayado con las noticias reales de 14 días. Sin interruptor ni migración. No cambia la instrucción de ningún modelo ni ninguna regla de estado.**

Quinto eje del dueño: «Noticias, investigación y fuentes». Paso 2: saber de quién habla cada noticia.

## Qué pasaba

Quien lee las páginas escribe el jugador como un nombre y su equipo como «local» o «visitante», y así se guardaba. Medido en producción el 24-dic-2026:

| Lo que pasaba | El problema | Cuántas |
|---|---|---|
| Ninguna baja llevaba quién es el jugador | No se podía cruzar con el parte del proveedor, con la convocatoria oficial, ni con el mismo jugador contado por otra página con otro nombre | 0 de 11.499 bajas de 14 días |
| «Neuer figura como baja del Bayern», guardada como baja del Werder Bremen | El jugador es del otro equipo del partido. El lector veía la baja en el equipo equivocado; la crónica y las noticias de un pick, también | 163 en 14 días |

## Qué hace ahora

| Qué | Cómo | Ejemplo |
|---|---|---|
| Identifica al jugador | Con las dos plantillas del partido y el enlazador de nombres que el sistema ya tenía: nombre completo, apellido distintivo o dos palabras seguidas. Si dos jugadores comparten el apellido y no hay otra señal, no se identifica a nadie | «Gerard Gumbau» y «Gumbau» son el mismo jugador |
| Guarda quién es | Su identificador queda junto a la noticia (`attributes.squad_player_id`) | — |
| Corrige el equipo | Si el jugador solo está en la plantilla del otro equipo, la noticia se guarda en su equipo. Queda anotado dónde se había escrito (`attributes.side_as_written`) | «Yannis Hör no está disponible para el Waldhof Mannheim», escrita en el Viktoria Köln → se guarda en el Waldhof Mannheim |
| No corrige si la frase nombra al equipo en el que se escribió | Puede ser un cedido o un fichaje que la plantilla todavía no recoge. No se mueve y no se identifica a nadie | «Weslley Patati (Excelsior) está de nuevo disponible», con Patati aún en la plantilla del AZ |
| No pregunta por entrenadores ni noticias generales | Solo bajas, sanciones, dudas y alineaciones: ahí el nombre es de un jugador | Un fichaje anunciado ese día sigue en la plantilla de su club anterior |

## Lo que no cambia

- Lo que dice la noticia, su estado (confirmada, probable, rumor…) y su fuente.
- Ninguna regla lee todavía el identificador. Sirve para medir qué acierta cada fuente contra la convocatoria oficial; usarlo en el estado de una noticia es el paso 3 del eje, con su muestra y el sí del dueño.
- Una noticia sin jugador, o de un partido sin plantillas guardadas, se guarda exactamente como antes.
- Las noticias ya guardadas no se tocan: el contenido de un dato guardado no cambia nunca. El arreglo vale para las que se escriben desde el despliegue.

## Medido con las noticias reales (24-dic-2026, 7:54 p. m.)

Ensayo de solo lectura con este código sobre las noticias de 14 días que hablan de bajas, sanciones, dudas y alineaciones (667 partidos; 648 con las dos plantillas):

| | Noticias |
|---|---|
| Con nombre de jugador | 13.896 |
| Jugador identificado | 11.547 (83,1 %) |
| …de ellas, llevadas al otro equipo | 163 |
| No se mueve: la frase nombra al equipo en el que se escribió | 35 |
| Nadie de las dos plantillas (nombres en otro alfabeto, jugadores que no están en la plantilla guardada) | 2.208 |
| Varios jugadores en el mismo campo | 56 |

Comprobación de las corregidas contra la convocatoria oficial, en partidos ya jugados: de 93 que decían «es baja», ningún jugador estaba en la convocatoria del equipo en el que se había escrito, y 82 tampoco estaban en la de su propio equipo: eran baja. Leídas a mano 42 corregidas: las 40 de bajas, dudas, sanciones y alineaciones estaban bien llevadas según su propia frase; las 2 que no (un entrenador y un fichaje reciente) eran noticias generales, y por eso el código no pregunta por ellas.

## 28-dic-2026 (IA-622): una letra de diferencia y el historial de clubes

El 28-dic, en Sydney – Macarthur, el lector vio la misma baja dos veces: «D. Bosnjak» en Bajas y «Dean Bosjnak» en «También dice la prensa». La web de la liga y la página que la copió lo escribieron con dos letras cambiadas, y el nombre no era de nadie. De las noticias de 14 días que hablan de quién juega (14.136), 1.873 no decían quién era el jugador.

| Qué se añade | Regla | Ejemplo |
|---|---|---|
| Un apellido con **una letra** de más, de menos, cambiada o dos seguidas al revés (`spelt`) | Solo si hay un único jugador así entre los dos equipos, es del equipo en el que se escribió, el nombre de pila es el suyo, el apellido empieza igual y tiene cinco letras o más. Nunca mueve la noticia al otro equipo | «Yehor Yarmoliuk» es Yarmolyuk; «Lucas Copaldo», Copado; «Tim Akintola», Akinola |
| Quien nuestro historial de clubes tiene hoy en el equipo (`seen`) | Una etapa sin cerrar, con una prueba de los dos últimos años. Se pregunta después de las dos plantillas | Farnham Town no tiene plantilla en el proveedor, pero sí el traspaso que llevó allí a Josh Tobin |

Medido en producción, solo lectura, con este código sobre esas 14.136 noticias:

| | Antes | Ahora |
|---|---:|---:|
| Sin saber quién es el jugador (nadie, o sin plantilla) | 1.935 | 1.827 |
| Con una letra de diferencia | — | 78 |
| Por lo que el proveedor o el historial ponen en el equipo | 465 | 495 |

- Los 54 nombres que gana la letra, leídos uno por uno: los 54 son quien dice la regla. De los que decían «es baja» en un partido con lista oficial, ninguno estaba en ella: 0 de 35 con la letra y 0 de 15 con el historial (de los que ya se sabían, 6 de cada 100).
- Con más nombres donde buscar, cinco noticias cambian de jugador (antes se quedaban con otro del mismo apellido) y cuatro dejan de decir uno porque hay dos.
- No tarda más: 125 milésimas por partido, como antes.
- **Lo que queda** son, sobre todo, nombres en otro alfabeto (787: griego, árabe, hebreo, tailandés, japonés), clubes de la sexta a la octava división inglesa, cuya plantilla no da el proveedor, y nombres de una sola palabra. Ahí la noticia sale igual, con el nombre como lo escribe la página.

## Dónde está

- `backend/src/fbi/ai/web_players.py`: `load`, `squads`, `place`.
- `backend/src/fbi/ai/collectors.py`: al guardar cada noticia; la pasada cuenta `web_identified` y `web_moved`.
- Pruebas: `tests/unit/test_web_players_ia553.py`, `tests/unit/test_web_players_ia622.py`, `tests/integration/test_web_players_stored_ia553.py`, `tests/integration/test_official_sites_ia570.py`.
- Revisión del eje: `claude/REVISION_EJE_5_NOTICIAS_20261224.md` (proyecto).
