# IA-572 · «Sin noticia nueva» en las noticias de un partido

**Estado (26-dic-2026): construido y probado. Interruptor nuevo `FBI_NEWS_CARRIED`, apagado por defecto. Sin migración. La API ya lo manda; falta que UX lo dibuje.**

Quinto eje del dueño. Su sí del 26-dic-2026 a la muestra del banco del equipo (IA-561): «3. Si».

## Qué ve el lector

En la pestaña Noticias del partido, aparte de las noticias de cada equipo:

> **Sin noticia nueva** · Delantero Uno
> Fue baja por lesión el 19 de diciembre. Desde entonces no figura en ninguna de las 2 convocatorias conocidas de su equipo y no hay noticia nueva sobre su estado.

Con las fuentes que lo dijeron aquel día y su enlace, como en las demás noticias.

| Regla | |
|---|---|
| Quién sale | Jugadores que su equipo venía convocando y que fueron baja en un partido ya jugado. Hasta 6 por equipo, primero los más habituales |
| Quién no | Sancionados de otro partido; jugadores que el equipo no venía convocando |
| Cuándo desaparece | Cuando una convocatoria lo nombra, cuando alguien vuelve a hablar de él, o cuando empieza el partido |
| Etiqueta | «Sin noticia nueva». Nunca Confirmado, Probable ni Rumor |

No dice «es baja»: medido en 3.001 casos, cuatro de cada cinco siguen fuera, y siete de cada diez entre los que venían jugando.

## Para UX

`GET /api/v1/matches/{id}/news` añade `carried`, opcional:

| Valor | Qué significa |
|---|---|
| Ausente o `null` | Apagado, partido empezado o no se pudo leer: no se dibuja nada |
| `[]` | No hay nadie: no se dibuja nada |
| Lista | Un bloque aparte de las noticias, también cuando no hay noticias (`status: "empty"`: el cuerpo llega igual) |

Cada elemento: `team` (con `side`), `player`, `kind` (`injury` o `doubtful`), `last_word_on` (día), `rival`, `missed_squads`, `sources` (la misma forma que en las noticias; vacía: no se dice nada de la fuente), `text_es` y `text_en` (las dos frases ya escritas). Tipos en `web/src/lib/api/v1/types_news.ts` (`CarriedAbsence`).

## Encender y apagar

```
predigolctl switch set FBI_NEWS_CARRIED=on --why "…"
predigolctl switch off FBI_NEWS_CARRIED
```

Encenderlo antes de la vista de UX no cambia nada en pantalla.

## Dónde está

`fbi.ai.team_bank.unheard` (quién se arrastra: la misma regla de la crónica, IA-569) · `fbi.api.services.news` (`carried_text`, `carried_absences`) · `fbi.api.contracts.news.CarriedAbsence`.
