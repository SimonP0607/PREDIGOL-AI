# IA-257 · Laboratorio permanente de parlays (primer tramo: generador y registro, en sombra)

Encargo del dueño del 2-dic-2026. Este primer tramo registra cada día muchas combinaciones candidatas **tal como eran antes del partido**, las liquida después y guarda el resultado. Es interno y en sombra: nada se publica, no hay dinero, y el «retorno» es por una unidad nominal e hipotético (no cambia la decisión D8).

## Qué hace

Cada seis horas del día de producto (Bogotá 00, 06, 12 y 18) el trabajo `parlay_lab`:

1. toma las **selecciones con probabilidad y precio** de los partidos que aún no empezaron (a más de 30 minutos): las mismas que ve el constructor del producto, más las que están en sombra (en un día de 2-dic: unas 665 selecciones de 89 partidos);
2. dibuja hasta **1.000 combinaciones** de 2 a 5 patas con presupuesto duro: ≤ 800 selecciones, ≤ 15 segundos de un hilo, sin modelo y sin gasto. Un día cualquiera tiene millones de combinaciones posibles; por eso se muestrea con cuotas por estrato: número de patas (35 % 2, 35 % 3, 20 % 4, 10 % 5), franja de cuota combinada (< 2,5, 2,5–5, 5–10, 10–25, ≥ 25), estructura (partidos distintos, o dos patas de un mismo partido: el 10 %) y alcance (un día o varios, según lo que salga). La semilla sale de la ola y del estrato: el mismo conjunto y la misma ola dan las mismas combinaciones;
3. guarda cada una en `ai.parlay_lab_combos` y `ai.parlay_lab_legs` (migración 0189, solo añade): la **clave reproducible** (hash de patas y cuotas, así que una cuota nueva es otra combinación y la misma no se guarda dos veces), cuota combinada, probabilidad conjunta y cómo se obtuvo, si cumple las reglas estructurales del producto o es **exploratoria** (con las razones), la dependencia por pares y el estrato que llenó;
4. después de los partidos, **liquida** cada combinación con sus cuotas congeladas y las reglas de liquidación del producto (medias ganancias y devoluciones incluidas), solo cuando todas las patas tienen resultado final. Sin resultado no se adivina nada.

## Dependencia: no se supone independencia que no se pueda defender

- **Partidos distintos entre equipos distintos:** la conjunta es el producto de las probabilidades, y se dice que es un **supuesto** (`product_independent`). Si dos patas son de la misma competición y día, el par queda marcado.
- **Dos patas de un mismo partido, o un equipo en dos patas:** la conjunta **no se calcula** (`not_computed`): multiplicarla sería falso. Se guardan para medir su frecuencia real, marcadas como exploratorias.
- `eligible` significa solo que cumpliría las reglas estructurales del parlay del producto (partidos distintos, ningún equipo repetido, tres casas o más, intervalo ≤ 40 puntos, cuota ≤ 3,00, valor esperado positivo al precio, sin líneas de cuarto). **No es una recomendación** y no dice nada de la revisión de Intelligence. Las exploratorias y las elegibles se cuentan por separado.

## Qué NO hace

No toca picks, parlays del producto, decisiones, probabilidades ni precios; no publica ni aconseja; no llama a ningún modelo; no gasta. Una combinación nunca se modifica ni se borra (la tabla rechaza UPDATE y DELETE), y una pata posterior a su partido no puede existir. Los resultados no se usan para cambiar cuotas ni selecciones.

## Interruptor

`FBI_PARLAY_LAB=off` (por defecto) | `shadow`. Con `off` no se lee ni se escribe nada. `FBI_PARLAY_LAB_MINUTES` (30 por defecto, 10 como mínimo) fija cada cuánto mira. Vuelta atrás: poner `off`; la migración solo crea tablas vacías.

## Presupuesto medido (a verificar tras el encendido)

Una ola de 1.000 combinaciones ≈ 3.500 filas (combinaciones y patas): unos 2 MB; tres o cuatro olas al día ≈ 8 MB/día, 240 MB al mes. Si el pico de memoria del trabajador o el almacenamiento se acercan al límite, se reduce `max_combos` o se archiva con la firma del dueño.

## Lo que viene (siguientes tramos)

Evaluador diario con indicadores (acierto frente a probabilidad conjunta, Brier, retorno hipotético por estrato con intervalos y tamaños), detección de patrones con la escalera científica (observación → hipótesis → experimento preinscrito → evaluación prospectiva → muestra suficiente → promover o descartar), módulo «Inteligencia → Parlays» del administrador con contratos versionados, y las explicaciones de parlays guardadas.
