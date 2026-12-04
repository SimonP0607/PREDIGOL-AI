# IA-272 · La muestra del laboratorio se cuenta por grupos y días

*Plan de ejecución de la segunda auditoría, requisito C-25. 4-dic-2026.*

## Qué pasaba

El 3-dic la consola del laboratorio decía «Muestra suficiente para comparar (790 liquidadas, mínimo 100)» cuando detrás había 14 grupos independientes liquidados y un solo día. Las combinaciones comparten selecciones: mil combinaciones sobre una selección son una sola observación. IA-260 ya contaba así las hipótesis, pero la evaluación por grupos, la calibración y el resumen seguían contando combinaciones.

## Qué cambia

- `fbi.parlaylab.evaluate.sample_status(settled, grupos, días)`:
  - `muestra_insuficiente`: menos de 100 liquidadas o menos de 30 grupos independientes liquidados;
  - `exploratoria`: menos de 200 grupos o menos de 30 días con liquidadas;
  - `suficiente`: el resto. Sin grupos o sin días conocidos, nunca es suficiente.
- Cada grupo de la evaluación lleva `settled_clusters` y `days_settled`; su `sample` sale de esa regla.
- Calibración: cada franja y el criterio de 2 puntos de optimismo se juzgan con la misma regla; con muestra insuficiente o exploratoria el criterio queda `meets: null` y dice por qué.
- Resumen de la consola: `effective_sample` (liquidadas, grupos, días, estado y mínimos), calculado al pedirlo; `minimums` con los cuatro umbrales.
- Informe diario: `sample.status` y `sample.minimums` desde el próximo informe (los anteriores no se reescriben).

## Lo que no cambia

Nada se genera, liquida ni publica distinto. Sin migración ni interruptor. Los umbrales coinciden con la escalera de hipótesis (IA-260) y con los 30 días de `parlay-acceptance-v1`.

## Para UX

La tarjeta «Muestra efectiva» debe leer `effective_sample.status` (o `sample.status` del informe) en vez de comparar las liquidadas con `sample_minimum`. Mientras no lo haga, la insignia sigue el criterio viejo. Ejemplos en `ejemplos_laboratorio_parlays/`.

## Vuelta atrás

Revertir el commit.
