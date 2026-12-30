# IA-585 · Noticias generales y de última hora

**Estado (27-dic-2026): construido. Interruptor `FBI_NEWS_SWEEP`, apagado por defecto. Sin migración. Ningún lector lo ve hasta que se encienda también `FBI_NEWS_V2`.**

Quinto eje del dueño, paso 6: «noticias de última hora, noticias que le están dando la vuelta prácticamente al mundo, y eso es lo que quiero mostrar en Predigol». Muestra 3 (26-dic-2026): 79 noticias en 48 horas, 23 contadas por dos medios o más. Su respuesta ese día: «Sí apruebo las noticias generales pero que sean bien llamativas y no cualquier noticia básica de fútbol».

## Qué hace

Cada tres horas, dentro de la pasada de noticias:

| Paso | Qué pasa |
|---|---|
| 1. Busca | Ocho búsquedas. Seis siempre: última hora, breaking, fichajes, bajas, Colombia y las grandes ligas. Dos por turnos: bombazos y colombianos en el exterior; sanciones y escándalos, en español y en inglés. Ocho resultados cada una, de las últimas 24 horas |
| 2. Aparta sin leer | Sitios excluidos o que reservan su texto; páginas que ellas mismas dicen que son viejas (ver «Una noticia vieja con fecha de hoy»); páginas que firma una máquina; sitios desconocidos cuya fecha viene sin hora; directos, agendas y fantasy, por el título |
| 3. Lee | Un modelo pequeño dice de qué deporte es la página, si cuenta una noticia, y la escribe con palabras de PrediGol: un titular y una frase, en español de Colombia (técnico, arquero, nómina, banca) y en inglés |
| 4. Comprueba | La noticia se cae si trae un número o un nombre que la página no dice, si es de otros días, si no está en español, o si es un rumor sobre la salud de alguien. Si la frase se parece demasiado a la del medio, la página cuenta como medio, pero sus palabras no se enseñan nunca: salen las de otra página |
| 5. Segunda mirada | Un modelo mejor compara con su página cada titular que podría salir, y dice por su cuenta cuánto llama (ver abajo). Sin esa mirada no se enseña ninguno. Desde IA-611, solo se mira la página cuya noticia ya puede salir |
| 6. Reconoce a quién nombra | Enlaza cada equipo y cada jugador con los de PrediGol (ver «Dos equipos con el mismo nombre»). Una baja cuyo jugador no está en la nómina de ninguno de los equipos que nombra se descarta |
| 7. Junta | Las páginas que hablan de la misma persona y del mismo tipo de noticia, en 72 horas, son una sola noticia con varios medios |
| 8. Clasifica | Tipo, certeza y nivel, con reglas; nunca lo decide el modelo |
| 9. Elige | Solo sale lo llamativo (ver abajo). Lo demás se guarda sin titular y no aparece en ninguna lista |
| 10. La lleva al partido | Si uno de los equipos juega en 7 días, la declaración, el fichaje o el cambio de técnico entra también en las noticias de ese partido, aunque sea rutina: a su afición le interesa |

## Qué es llamativo

Dos modelos, cada uno por su lado y con la misma definición, dicen cuánto pararía a leerla un aficionado de Colombia que no es de esos clubes. Manda el que menos se impresiona:

| Gancho | Qué es | Sale |
|---|---|---|
| Portada | Una estrella, un club gigante o una selección en algo fuera de lo común: fichaje hecho o sobre la mesa, ruptura con su club, lesión de la figura, destitución, título, descenso, sanción, escándalo, récord. También los grandes nombres de Colombia y las historias raras que cualquiera contaría | Si la cuenta un medio de nuestro directorio, si la cuentan dos cualesquiera, o si es de Colombia |
| Llamativa | Grande para un país o para la afición de un club grande: fichaje o salida del primer equipo, técnico nuevo, crítica fuerte de alguien famoso. En Colombia: una figura de Nacional, Millonarios, América, Junior, Santa Fe, Cali o Medellín que llega, sale o se queda, y un colombiano en el exterior al que busca un club grande | Si la cuentan dos medios, o si es de Colombia y un medio de nuestro directorio la da como hecho |
| Rutina | Tratamientos, partes médicos de quien no es estrella, renovaciones, cesiones de suplentes, frases de compromiso, rumores de poco conocidos | Nunca, aunque la repitan cinco medios |

Dos reglas más: un título, un ascenso o un descenso ya decidido sube un escalón (son los que usted nombró: «títulos, campeonatos, descensos de último momento»), y el titular de un fichaje o de una baja dice de quién: «un mundialista colombiano» no sale.

El titular también cambia: abre con lo más fuerte (el nombre, el giro, la cifra), con verbo vivo, sin «oficializa» ni «confirma». Sin preguntas, exclamaciones, comillas ni «bombazo»: no promete nada que la noticia no diga.

*Desde IA-611 sale también una noticia de otro tipo si es de Colombia y la cuentan dos medios, y la de un jugador colombiano es de Colombia, juegue donde juegue.*

*Desde IA-626 (28-dic-2026), una página que nuestra propia frase cuenta en condicional («usaría la 10», «habría presentado una oferta») cuenta como rumor, la llame como la llame el lector: con ella no se llega a «Confirmado». El primer día, «James Rodríguez heredaría la 10 de Nacional» salió «Confirmado» porque dos páginas la daban como dicha, y una de ellas en condicional. Solo se mira la frase principal: «fue operado, por lo que no llegaría al debut» sigue siendo un hecho. La certeza de las historias abiertas se revisa en cada barrido, como su titular. Y desde IA-625 el jugador de una noticia tiene que serlo también por el nombre de pila: Johan Rojas no es Simon Rojas.*

## La segunda mirada

*Desde IA-596 escribe primero qué deja abierto la página, y nunca nombra a una persona privada.*

Leí a mano los 85 titulares que podían salir, cada uno contra su página. Cuatro decían algo falso, dos eran noticias viejas y dieciocho contaban un rumor como si fuera un hecho. Por eso:

| Problema | Qué hace ahora |
|---|---|
| El titular dice lo que la página no dice («cierra la puerta», cuando el club no la cierra) | Un modelo mejor lo compara con la página: lo corrige o no sale |
| La noticia es vieja o de otro deporte | Se descarta |
| Un rumor contado como hecho | El titular lleva quién lo cuenta: «…, según Sky Sports». Lo pone el código, no el modelo |
| Lo que parecía llamativo es rutina | Baja un escalón y no sale: el parte médico de un suplente, una frase de compromiso, un rumor de alguien poco conocido |
| Dos medios cuentan lo contrario («la UEFA descarta expulsar al Barcelona», «la UEFA abre la puerta a expulsarlo») | La noticia no se enseña a nadie, y sale de la lista si ya estaba, hasta que hable el club, la liga o la federación |

Medido con las 298 páginas de la muestra (24 al 26 de diciembre):

| Qué | Cuántas |
|---|---|
| Páginas que ni se dan a leer | 86 |
| Páginas que cuentan una noticia, de las 212 que se leen | 147 |
| Páginas que pasan por la segunda mirada | 85: 69 quedan igual, 14 se corrigen y 2 se quedan sin titular. A 19 les baja el gancho |
| Noticias distintas | 77 |
| Noticias que salen | 16. Leí las 16 contra su página: las 16 dicen lo que la página dice |

De las 79 noticias de la Muestra 3 salen 14.

## Una noticia vieja con fecha de hoy

El buscador da a cada página una fecha, y a veces es la del día en que alguien la copió. Una decía «Messi, lesionado», con fecha y hora de esa mañana; la propia página ponía «11 Feb». Ahora se lee la fecha que la página lleva escrita arriba, y si es vieja no se lee más. De las 298 páginas de la muestra, 21 dicen ellas mismas que son viejas, y las 21 lo son.

## Dos equipos con el mismo nombre

«Barcelona» son tres equipos en nuestra base: el de España, el femenino y el de Guayaquil. Al principio, con dos posibles no se enlazaba ninguno, y así se perdían justo los más grandes: Barcelona, Real Madrid, Liverpool, Tottenham. Ahora se decide, en este orden: por el equipo que dice el nombre (el primero, salvo que diga «femenino» o «sub-20»), por el jugador que nombra la noticia, por el país, por los otros equipos de la página y, al final, por ser el único que se llama así y juega en una liga grande. De los 248 equipos que nombra la muestra se enlazan 243; antes, 169. Los cinco que faltan no son equipos de nuestra base.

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
| Alta | Cambio de técnico, sanción, aplazamiento, título o descenso; baja de un titular habitual |
| Media | Fichaje confirmado; baja de un jugador que no se pudo identificar |
| Baja | Declaraciones, asuntos del club, baja de un suplente y cualquier rumor |
| Sin efecto | Opiniones |

El nivel ordena y etiqueta. No mueve probabilidades ni picks.

La portada ordena por lo que más se está contando: cuántos medios, cuánto de seguro es, si es de portada, si uno de sus equipos juega en 72 horas y cuánto hace de la última página. Un rumor o un solo medio nunca van de noticia principal. Una noticia sin titular propio no sale en ninguna lista.

**Qué tipos salen.** Todos, desde la lectura a mano del 27-dic (IA-596). Las sanciones, los asuntos del club, las críticas y los cambios de calendario, solo si hablan de un equipo o un jugador que PrediGol conoce; un cambio de calendario, solo si el partido está en nuestro calendario.

## En el próximo partido de su equipo

La noticia entra en el partido con la misma forma que las que encuentra la búsqueda de ese partido. Si las dos encuentran lo mismo, es una sola noticia con los medios de ambas. Desde ahí sigue las reglas de siempre:

| Dónde | Cuándo |
|---|---|
| Pestaña Noticias del partido | Siempre |
| Crónica | Si la noticia es confirmada o probable y puede pesar en el partido: un cambio de técnico, un fichaje hecho |

Quién juega no se lleva así: lo busca y lo comprueba la investigación de cada partido. Ningún pick ni ninguna probabilidad lee estas noticias. Una noticia que usted retira sale también del partido.

## Derechos

La regla de las noticias de cada partido: frase propia, nombre del medio y enlace. Nunca el texto, el título, el autor ni la imagen de un tercero. El día que usted firme la regla estricta (`FBI_SOURCE_POLICY=enforce`), los sitios que nadie ha revisado dejan de verse solos. Una noticia se puede retirar desde la consola de moderación y no vuelve aunque otro medio la cuente.

Desde IA-621 (28-dic-2026), cada noticia general guarda al lado los permisos de uso de su fuente, como ya hacían las de un partido: estado en el directorio, si está firmada, qué se puede guardar y qué se puede mostrar. Es la copia del momento en que se escribió; lo que se enseña pregunta siempre a la política vigente. `python -m scripts.ia_team_bank provenance --days 1` las cuenta en su propia columna.

## Dinero

| Concepto | Cifra |
|---|---|
| Búsquedas | 8 cada tres horas a US$0,007: unos US$13,4 al mes. Tope: US$15 |
| Lectura y segunda mirada | US$0,00026 por página leída y US$0,007 por página con segunda mirada: unos US$8 al mes, de los US$200 de Claude (IA-611). Tope: US$9 |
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

Si al leer una noticia contra sus páginas se ve que dice otra cosa (IA-616), se quita de la vista con una orden y queda en su cola de moderación, donde usted la devuelve o la retira:

```
python -m scripts.ia_general_news hold st-gen-…  --why "los cuatro años son una oferta"           # dice qué haría
python -m scripts.ia_general_news hold st-gen-…  --why "los cuatro años son una oferta" --apply   # la quita
```

Ningún barrido posterior la vuelve a enseñar.

## Límites

- Si dos medios se contradicen, sale una sola noticia, con la versión de quien la da por más firme.
- Una baja contada en general no entra sola en el partido: la confirma la investigación de ese partido.
- Un equipo se enlaza solo si está en una competición que seguimos y su nombre no se confunde con otro.

## Dónde está

`src/fbi/news/general.py` (el lector, la segunda mirada y las reglas, sin base de datos), `src/fbi/news/page_dates.py` (la fecha que la página lleva escrita), `src/fbi/news/sweep.py` (el barrido y el paso al partido, `tell_match`), `src/fbi/newsdesk/front.py` (el orden de la portada), `src/fbi/api/services/news_v2.py`, `scripts/ia_general_news.py`. Pruebas: `tests/unit/test_news_general_ia585.py`, `tests/unit/test_page_dates_ia585.py`, `tests/integration/test_news_sweep_ia585.py`.
