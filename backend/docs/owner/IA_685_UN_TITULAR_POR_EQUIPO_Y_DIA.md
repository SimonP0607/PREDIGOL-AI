# IA-685 · Un titular por equipo y día

**Estado (31-dic-2026): construido, sin desplegar. Migración 0220 (una tabla nueva). Sin interruptor: se escribe tras cada barrido de noticias generales
(`FBI_NEWS_SWEEP`) y nadie lo lee hasta que UX envíe el aviso.**

El dueño dijo que sí el 30-dic-2026 a «Noticias de tu equipo, una al día» en el teléfono. UX pidió el titular ya listo: el equipo, el día, el texto en español y en
inglés y la página que abre.

## De dónde sale

De las noticias que ya enseña la portada de Noticias: titular propio, bien llamativas, leídas dos veces y con al menos un medio que se puede enlazar. Si ese día no
hay ninguna de un equipo, ese equipo no tiene titular. Nada más pequeño ocupa su sitio.

| Regla | Cómo |
|---|---|
| De qué equipo es | Del primero que nombra la noticia, si el titular o su frase también lo nombran, o si el titular habla de un hombre suyo. Un fichaje, también de los otros clubes que diga el titular: quien sigue al Tottenham quiere saber quién se va. El rival de un partido que alguien se pierde, no |
| Qué no es titular nunca | Un rumor · una acusación de un delito · lo que se contó por primera vez hace más de 24 horas · uno de más de 90 letras (no se corta) |
| Cuántos | Uno por equipo y día, el más grande: portada del mundo, después confirmado, después el que más medios cuentan. En el mismo día solo lo cambia uno más grande |
| Cuántas veces | Cada noticia se cuenta una vez a cada equipo. Otra vez, otro día, solo si era probable y se confirma |
| Si la noticia se retira | Deja de salir en ese momento, sin esperar a otra pasada |

Probado el 31 de diciembre con las noticias de la última semana: de 32 con titular salían 23 avisos en cinco días para 17 equipos. Dos iban a quien no era: uno a la selección de Estados Unidos, por una noticia de Pochettino en el Manchester United, y otro a Tigres, por una norma de la FIFA para todos los clubes. De ahí la condición de la primera fila.

No usa ningún modelo ni busca nada. No mira quién sigue a quién: se escribe para todos los equipos de los que hay noticia.

## Para quien lo envía

```python
from fbi.newsdesk import team_headline

team_headline.standing(conn, equipos, since=desde, until=ahora)   # los que siguen en pie, uno por equipo y día
```

Cada uno trae `team_id`, `day` (de Bogotá), `at`, `es`, `en` (vacío si no cabe o no lo hay), `news_id` (abre `/news/{news_id}`), `kind`, `certainty` (`CONFIRMED` o
`PROBABLE`), `source`, `outlets` y `front_page`. Con `since` puesto en la noche anterior, un aviso de la mañana encuentra lo que se contó después del último.

El mensajero necesita dos líneas en su bloque de `deploy/vps/db/grants.sql`, y nada más de las noticias:

```
'news.team_headlines: SELECT',
'news.stories: SELECT (story_key, version, status, headline_es, level)',
```

Van en el PR del aviso, que es quien las usa.

## Dónde está

`fbi/news/team_headline.py` (la regla y cómo se escribe), `fbi/newsdesk/team_headline.py` (la forma y cómo se lee), `tests/unit/test_team_headline_ia685.py`,
`tests/integration/test_team_headline_db_ia685.py`.
