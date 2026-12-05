# IA-294 e IA-295 · La jornada en palabras y el porqué en el pick del día y en cada pata

*Auditoría correctiva, 5-dic-2026. Pedidos de UX (`claude/ENTREGA_INTELLIGENCE_PM_CORRECTIVA_UX_20261205.md`, Intelligence #1 y #5).*

## IA-294 · «jornada Regular Season - 15»

La lectura del partido pasaba al lector y a la crónica la etiqueta del proveedor tal cual (`round = "Regular Season - 15"`), y salía «jornada Regular Season - 15» (Racing – Deportivo, 5-dic). Ahora el hecho `match_intro` dice:

| Etiqueta del proveedor | Parámetros |
| --- | --- |
| `Regular Season - 15` | `match_day: 15` |
| `Apertura - 7` | `match_day: 7`, `stage: "Apertura"` |
| `Group Stage - 2` | `match_day: 2`, `group_stage: true` |
| `League Stage - 6` (Champions) | `match_day: 6` (una sola tabla, no grupos) |
| `Round of 16`, `Apertura - Quarter-finals` | `round` como antes |

La crónica recibe esos parámetros y su glosario los nombra. **UX:** la plantilla de `match_intro` puede decir «Partido de {competition}, jornada {match_day}» (y «del {stage}» cuando venga); con `round` sigue como hoy.

## IA-295 · El porqué corto en el pick del día y en cada pata

`DailyItem.why` y `ParlayRecordLeg.why_short` (forma `PickWhy`, la misma de `PickCard.why`): la misma frase que la tarjeta del pick. Siguen `FBI_PICK_WHY`: nada con `off`, solo la vista previa del dueño con `shadow`, lectores con `on`. Un pick del día nunca sale de su conjunto por el porqué: el conjunto es lo que se publicó.

## IA-296 · Un hueco de datos nunca quita un pick

Antes de encender `FBI_PICK_WHY` se midió qué hay detrás de «sin respaldo» (producción, 12 h, explicaciones v2): de 1.506, **1.189** tenían estadísticas de los dos equipos y ninguna a favor de la selección (sin razón futbolística: la regla los retira), y **317** no tenían ninguna estadística utilizable (documento calculado después del corte, menos partidos que el mínimo, liga sin referencia): ahí no se juzgó nada. Desde IA-296 la regla solo retira los primeros; los segundos se quedan y su porqué lleva `no_statistics: true` (la tarjeta puede decir «datos insuficientes para explicarlo», nunca «nada lo respalda»).
