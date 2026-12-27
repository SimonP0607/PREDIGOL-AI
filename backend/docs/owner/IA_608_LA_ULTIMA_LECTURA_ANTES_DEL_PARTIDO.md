# IA-608 · Una búsqueda de noticias dos horas antes del partido

**Estado (27-dic-2026): escrito, probado y medido con 25 partidos del día. Nace apagado: `FBI_AI_LAST_NEWS`.**

Responde a su pedido del eje 5: «noticias de última hora».

## El problema

Un partido se busca dos veces: al abrir el día y desde seis horas antes. La última pasada, con las alineaciones, no lee la web. Medido el 24-dic-2026, la última búsqueda tenía **5,7 horas** cuando el partido empezaba. Lo que un club decía esa tarde no llegaba a nadie.

## Qué cambia

- Los partidos de más interés (nivel A: las ligas y los clubes que más se siguen) se buscan **una vez más, entre dos horas y media y una hora y cuarenta antes de empezar**. Solo lo publicado en el último día.
- Lo que se encuentra sale en Noticias en ese momento, y la última pasada ya lo sabe: la crónica final lo cuenta.
- Todo pasa por lo mismo de siempre: las mismas fuentes, los mismos dos lectores, el mismo nivel de confirmación y la hora en que se leyó.

## Qué trajo la prueba (27-dic-2026)

Una búsqueda más en partidos de ese día, comparada con la hoja oficial donde la hubo (20 de 25).

| Antes de empezar | Partidos | Con algo nuevo sobre quién juega | Bajas nuevas | De ellas, ciertas | Regresos nuevos | De ellos, ciertos |
|---|---:|---:|---:|---:|---:|---:|
| 2 h 15 min | 18 | 9 | 5 | 5 | 7 | 5 |
| 1 h | 24 | 11 | 18 | 18 | 9 | 6 |

Once de las 18 bajas de una hora antes son de un solo partido (Pyramids – Zamalek). Baja cierta: el jugador no salió en la hoja. Regreso cierto: salió, de titular o en el banco.

Se eligió la lectura de unas dos horas antes porque llega antes que la hoja oficial. A una hora, la hoja ya dice quién falta.

## Lo que cuesta

US$ 0,0084 por partido. Son unos 110 partidos de nivel A por semana: **unos US$ 4 al mes**, dentro del sobre de Exa que ya hay. Si un día el dinero va justo, esta lectura es la primera que se pierde: deja intacta la parte que necesitan los partidos por leer.

## Lo que no hace

- No decide picks ni cambia probabilidades.
- No borra ni corrige nada: suma lo nuevo con su hora. Lo leído después de un pick no cuenta como si el pick lo hubiera sabido.

## Cómo se enciende

```
predigolctl switch set FBI_AI_LAST_NEWS=on --why "..."
predigolctl switch set FBI_AI_LAST_NEWS=off --why "..."   # vuelve a las dos búsquedas de siempre
```

Lo que trae queda marcado (`attributes.query_bucket = 'last'`): así se mide, semana a semana, si sigue valiendo lo que cuesta.

## Dónde está

`fbi/ai/last_news.py` (el trabajo, cada diez minutos), `fbi/ai/collectors.py` (`last=True`). Pruebas: `test_last_news_ia608.py`, con y sin base de datos.
