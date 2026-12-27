# IA-585 · Noticias generales y de última hora

**Estado (27-dic-2026): construido. Interruptor `FBI_NEWS_SWEEP`, apagado por defecto. Sin migración. Ningún lector lo ve hasta que se encienda también `FBI_NEWS_V2`.**

Quinto eje del dueño, paso 6: «noticias de última hora, noticias que le están dando la vuelta prácticamente al mundo, y eso es lo que quiero mostrar en Predigol». Muestra 3 (26-dic-2026): 79 noticias en 48 horas, 23 contadas por dos medios o más. Su respuesta ese día: «Sí apruebo las noticias generales pero que sean bien llamativas y no cualquier noticia básica de fútbol».

## Qué hace

Cada tres horas, dentro de la pasada de noticias:

| Paso | Qué pasa |
|---|---|
| 1. Busca | Las seis búsquedas medidas en la muestra: última hora, breaking, fichajes, bajas, Colombia y las grandes ligas. Ocho resultados cada una, de las últimas 24 horas |
| 2. Aparta sin leer | Sitios excluidos o que reservan su texto; sitios desconocidos cuya fecha viene sin hora (ahí estaban todas las noticias viejas con fecha de hoy); directos, agendas y fantasy, por el título |
| 3. Lee | Un modelo pequeño dice si la página cuenta una noticia de fútbol y la escribe con palabras de PrediGol: un titular y una frase, en español y en inglés |
| 4. Comprueba | La noticia se cae si trae un número, un nombre o un día que la página no dice, si no está en español, o si es un rumor sobre la salud de alguien. Si la frase se parece demasiado a la del medio, la página cuenta como medio, pero sus palabras no se enseñan nunca: salen las de otra página |
| 5. Comprueba que es fútbol | Una baja cuyo jugador no está en la plantilla del equipo que nombra se descarta (un jugador de baloncesto de un club que también tiene fútbol) |
| 6. Junta | Las páginas que hablan de la misma persona y del mismo tipo de noticia, en 72 horas, son una sola noticia con varios medios |
| 7. Clasifica | Tipo, certeza y nivel, con reglas; nunca lo decide el modelo |
| 8. Elige | Solo sale lo llamativo (ver abajo). Lo demás se guarda sin titular y no aparece en ninguna lista |
| 9. La lleva al partido | Si uno de los equipos juega en 7 días, la declaración, el fichaje o el cambio de entrenador entra también en las noticias de ese partido, aunque sea rutina: a su afición le interesa |

## Qué es llamativo

El lector dice de cada página cuánto pararía a leerla un aficionado que no es de esos clubes, y por qué:

| Gancho | Qué es | Sale |
|---|---|---|
| Portada | Una estrella, un club gigante o una selección en algo fuera de lo común: fichaje hecho o sobre la mesa, ruptura con su club, lesión de la figura, destitución, título, descenso, sanción, escándalo, récord. También los grandes nombres de Colombia y las historias raras que cualquiera contaría | Siempre |
| Llamativa | Grande para un país o para la afición de un club grande: fichaje o salida del primer equipo, entrenador nuevo, crítica fuerte de alguien famoso | Si la cuentan dos medios, o si es de Colombia y un medio la da como hecho |
| Rutina | Tratamientos, partes médicos de quien no es estrella, renovaciones, cesiones de suplentes, frases de compromiso, rumores de poco conocidos | Nunca, aunque la repitan cinco medios |

El titular también cambia: abre con lo más fuerte (el nombre, el giro, la cifra), con verbo vivo, sin «oficializa» ni «confirma». Sin preguntas, exclamaciones ni «bombazo»: no promete nada que la noticia no diga.

## Qué ve el lector

La página de Noticias que UX ya tiene hecha (portada, buscador y página de cada noticia; contrato C-06). Cada noticia lleva el titular y la frase de PrediGol, el tipo, la certeza, el nivel, los medios que la cuentan con su enlace y la hora.

| Certeza | Cuándo |
|---|---|
| Oficial | La página es del club, la liga o la federación y dice que es oficial |
| Dos orígenes | Dos medios que no dependen uno del otro lo dan como hecho. Dos que citan al mismo periodista cuentan como uno |
| Un medio | Lo cuenta un solo origen |
| Declaración | Es lo que alguien dijo |
| Rumor | Todas las páginas lo cuentan como interés o conversaciones |

| Nivel | Cuándo |
|---|---|
| Alta | Cambio de entrenador, sanción, aplazamiento, título o descenso; baja de un titular habitual |
| Media | Fichaje confirmado; baja de un jugador que no se pudo identificar |
| Baja | Declaraciones, asuntos del club, baja de un suplente y cualquier rumor |
| Sin efecto | Opiniones |

El nivel ordena y etiqueta. No mueve probabilidades ni picks.

La portada ordena por lo que más se está contando: cuántos medios, cuánto de seguro es, si es de portada, si uno de sus equipos juega en 72 horas y cuánto hace de la última página. Un rumor o un solo medio nunca van de noticia principal. Una noticia sin titular propio no sale en ninguna lista.

**Qué tipos salen.** Fichajes, bajas, declaraciones, entrenadores, sanciones, títulos y asuntos del club. Calendario y opinión se guardan y esperan su lectura a mano. Antes de abrirlo a los lectores se lee a mano lo guardado en los primeros días: cada tipo debe acertar 9 de cada 10.

## En el próximo partido de su equipo

La noticia entra en el partido con la misma forma que las que encuentra la búsqueda de ese partido. Si las dos encuentran lo mismo, es una sola noticia con los medios de ambas. Desde ahí sigue las reglas de siempre:

| Dónde | Cuándo |
|---|---|
| Pestaña Noticias del partido | Siempre |
| Crónica | Si la noticia es confirmada o probable y puede pesar en el partido: un cambio de entrenador, un fichaje hecho |

Quién juega no se lleva así: lo busca y lo comprueba la investigación de cada partido. Ningún pick ni ninguna probabilidad lee estas noticias. Una noticia que usted retira sale también del partido.

## Derechos

La regla de las noticias de cada partido: frase propia, nombre del medio y enlace. Nunca el texto, el título, el autor ni la imagen de un tercero. El día que usted firme la regla estricta (`FBI_SOURCE_POLICY=enforce`), los sitios que nadie ha revisado dejan de verse solos. Una noticia se puede retirar desde la consola de moderación y no vuelve aunque otro medio la cuente.

## Dinero

| Concepto | Cifra |
|---|---|
| Búsquedas | 6 cada tres horas a US$0,007: unos US$10,4 al mes. Tope: US$15 |
| Lectura | Unos US$0,6 al mes de Claude. Tope: US$2 |
| Si el día va justo | El barrido solo usa la mitad de lo que Exa puede gastar ese día: se para antes que la investigación de los partidos |

El mensaje de la mañana en Telegram dice cuántos barridos se hicieron, cuánto costaron y cuántos no se hicieron por presupuesto.

## Para UX

Contrato C-06 **1.2.0**, aditivo. En cada tarjeta y en cada resultado del buscador:

| Campo | Qué es |
|---|---|
| `news_type` | `transfer`, `absence`, `coach`, `discipline`, `statement`, `stakes`, `institutional`, `schedule`, `opinion`, `other`. Falta si no se conoce |
| `weight` | `alta`, `media`, `baja`, `sin_efecto`. Falta si no se conoce |
| `first_at` | Cuándo se publicó la primera vez (solo en la tarjeta) |
| `highlight` | `true`: noticia de portada, para darle más presencia |
| `entities[].image_url` | El escudo del equipo o la foto del jugador, los mismos que ya usa el resto del sitio. Falta si no hay |

`order_version` pasa a `front-v2`. Ejemplo: `backend/tests/fixtures/contracts/intelligence/C-06/portada_barrido.public.json`. Tipos en `web/src/lib/api/v1/types_stories.ts`.

## Encender y apagar

```
predigolctl switch set FBI_NEWS_SWEEP=on --why "…"     # barre y guarda; nadie lo ve mientras FBI_NEWS_V2 esté apagado
predigolctl switch set FBI_NEWS_V2=on --why "…"        # el lector lo ve (cuando UX haya revisado la página)
predigolctl switch off FBI_NEWS_SWEEP
```

Para leer lo guardado (solo lectura): `python -m scripts.ia_general_news list --hours 48 [--type coach]`. Lo gastado: `python -m scripts.ia_general_news money`.

## Límites

- Si dos medios se contradicen, sale una sola noticia, con la versión de quien la da por más firme.
- Una baja contada en general no entra sola en el partido: la confirma la investigación de ese partido.
- Un equipo se enlaza solo si está en una competición que seguimos y su nombre no se confunde con otro.

## Dónde está

`src/fbi/news/general.py` (el lector y las reglas, sin base de datos), `src/fbi/news/sweep.py` (el barrido y el paso al partido, `tell_match`), `src/fbi/newsdesk/front.py` (el orden de la portada), `src/fbi/api/services/news_v2.py`, `scripts/ia_general_news.py`. Pruebas: `tests/unit/test_news_general_ia585.py`, `tests/integration/test_news_sweep_ia585.py`.
