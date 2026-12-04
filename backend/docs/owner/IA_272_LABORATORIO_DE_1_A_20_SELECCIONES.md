# IA-272 (2.ª parte) · El laboratorio de parlays estudia de 1 a 20 selecciones

*Plan de ejecución de la segunda auditoría, requisito C-24. 4-dic-2026.*

## Qué cambia

- `FBI_PARLAY_LAB_LEGS` (apagado de nacimiento). Con `shadow`, el generador dibuja con la versión **`parlay-lab-v2`** combinaciones de **1 a 20 selecciones**, dentro del **mismo presupuesto** por oleada (1.000 combinaciones, 800 selecciones de la reserva, 15 s): 1 pata 5 % (la referencia: las selecciones solas), 2 patas 25 %, 3 patas 22 %, 4 patas 14 %, 5 patas 10 %, 6 a 10 patas 19 % entre todas y 11 a 20 patas 0,5 % cada una. Hasta 5 patas sigue el reparto por franjas de cuota; desde 6, cualquier cuota (todas son largas).
- v1 y v2 tienen claves distintas (el sorteo es determinista por versión) y se leen juntas en la evaluación.
- Una probabilidad conjunta por debajo de 10⁻⁸ (lo que el almacén guarda con ocho decimales) no se guarda como cero: queda «no calculada» con el motivo `probabilidad_conjunta_bajo_precision`.
- Migración **0192**: solo cambia el rango de las dos comprobaciones de número de patas (de 2–5 a 1–20), sin reescribir filas.
- Las rutas de consola aceptan `n_legs` de 1 a 20.

## Qué se mide en los parlays largos

Con 15 o 20 patas el acierto completo es casi imposible de observar en meses. Para esas combinaciones lo que se mide es la calibración de cada pata, el optimismo de la probabilidad conjunta y cuántas patas fallan por combinación (las tres ya salen del registro de liquidación). Ninguna conclusión se declara antes de `parlay-acceptance-v1` (≥ 30 días con liquidadas), contada por grupos independientes (IA-272, 1.ª parte).

## Vuelta atrás

`FBI_PARLAY_LAB_LEGS=off`: vuelve a v1. La migración baja solo si no hay filas fuera del rango antiguo.
