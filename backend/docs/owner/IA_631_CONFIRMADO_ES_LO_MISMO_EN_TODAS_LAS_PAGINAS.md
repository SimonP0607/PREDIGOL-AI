# IA-631 · «Confirmado» es lo mismo en todas las páginas

Quinto eje del dueño («No confundas rumor con confirmación»). Visto el 28-dic-2026 leyendo la página como un lector: en FC Porto – Nacional, la pestaña del partido decía «Confirmado: Santiago Giménez no jugará» y la portada de Noticias, del mismo jugador, «En duda».

## Qué pasaba

| Qué | Medido en producción el 28-dic-2026 |
|---|---|
| La portada de Noticias y el resumen de Inicio tenían una regla propia, anterior a la escalera de certeza: «confirmado» solo con una fuente de nivel `official` o dos medios **a la vista** | De las 52 noticias confirmadas de los 49 partidos de las siguientes 72 horas, llamaban «Probable» a 27. Al menos 22 eran el comunicado del propio club |
| Un comunicado del propio club se contaba al lector como «por dos medios o más» | 29 de las 52 |
| Una baja que confirma la convocatoria oficial se contaba como «por dos medios» cuando guardaba al final de su motivo el estado de antes | 191 de 303 en siete días |
| La frase de una noticia hablaba del texto de donde salió: «el texto no confirma si jugará», «en el texto disponible», «según un artículo», «el texto que recibimos no indica quiénes son titulares» | 205 frases de las 15.781 de catorce días |
| Una «noticia» decía solo que existe una lista o una alineación, sin nadie dentro | 28 |
| En las noticias generales salía la dirección del medio: «Según theweek.in, caughtoffside.com, espn.co.uk» | 19 de los 67 medios de las historias guardadas no tenían nombre |

## Qué cambia

1. **Una sola regla.** El estado de una noticia es el que decide la escalera (`fbi.ai.evidence`) y es el mismo en la página del partido, en la portada y en Inicio. Se quitan `corroborated` y `for_home` de `fbi.api.services.news`.
2. **Qué la confirma, dicho como es.** `confirmed_by` contesta `official` cuando el motivo es «una fuente oficial con fecha» (el club del jugador, la competición o la federación) y `list` cuando es la convocatoria, lleve o no el estado de antes. La regla del dueño: «Comunicado oficial de un club: cuenta como fuente oficial, siempre va a ser oficial». El sitio de un club que habla de otro equipo sigue sin confirmar (IA-397).
3. **La frase habla del partido.** «El texto no confirma si jugará» pasa a «no se sabe si jugará»; «la fuente no confirma su baja», a «no se confirma su baja»; se van «en el texto disponible», «según un artículo» y «el texto se corta». Lo que no confirma un técnico o un club se cuenta como estaba.
4. **Una lista sin nadie no es noticia.** «El técnico anunció una lista de 22 jugadores» deja de salir. Si la frase nombra a alguien, se queda.
5. **Cada medio, por su nombre** también en las noticias generales (`/news/v2` y la página de una historia): los 19 nombres se leyeron en la portada de cada sitio.

Ninguna forma cambia. No cambia lo que lee un pick, ni un estado guardado, ni un nivel de fuente.

## Cómo se comprobó

- Las mismas 52 confirmadas con el código nuevo, en solo lectura: las 52 salen «Confirmado» en las tres páginas; 29 dicen `official` y 23 `media`.
- Las 15.781 frases de catorce días, antes y después: 205 cambian, 28 dejan de salir (leídas una por una), ninguna empieza a salir y ninguna se queda sin frase.

## Lo que queda apuntado

- De las 23 confirmadas «por dos medios», 2 enseñan uno solo: el otro medio quedó como noticia anterior del mismo jugador.
- Una noticia que solo informa de un jugador («trabaja en el césped») deja como anterior su baja. Medido en 1.062 partidos de 30 días contra la convocatoria oficial: afecta a 4 jugadores, y 3 de ellos faltaron. Corregirlo cambia lo que guarda el paquete del partido para las revisiones, así que va con el séptimo eje. Trabajo guardado fuera del repositorio.
