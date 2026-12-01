# IA-254 · La explicación de un pick, guardada al elegirlo (en sombra, apagada)

Cuarto tramo de la corrección de explicaciones (encargo del 1-dic-2026, apartado 7: conservar la evidencia original anterior al partido). Medición que lo motiva: `claude/ESTADO_CRONICAS_EXPLICACIONES_20261201.md`.

## Por qué

La primera lectura de IA-251 en producción pudo reconstruir 1 de 50 picks de parlays. Los documentos de estadísticas se reemplazan cada noche y los precios vigentes son los de hoy, así que **lo que PrediGol sabía de un pick antes del partido solo se conserva si se escribe en ese momento y no se reescribe después**.

## Qué hace

Un trabajo del worker, `pick_explanations`, **apagado de nacimiento**: solo con `FBI_PICK_EXPLANATIONS=shadow` (cualquier otra palabra es apagado). Cada 15 minutos (`FBI_PICK_EXPLANATIONS_MINUTES`, mínimo 5) toma, como mucho 40 por pasada y los más nuevos primero, los picks que entraron en un parlay en el último día o que están calificados, cuyo partido aún no empezó y que no tienen explicación guardada. Para cada uno construye:

1. la explicación en seis partes (IA-251), con el plan de seis preguntas **al momento del pick**;
2. la crónica estadística básica del partido (IA-252), en los dos idiomas, con lo que halló su propio control.

Y los guarda en `ai.pick_explanations` (migración 0188): **una fila por pick** (`UNIQUE (pick_id)`: la primera copia es la original y nunca se reemplaza), solo añadir (`ai.refuse_change()`), y la tabla **rechaza una fila construida después del inicio del partido**.

Un pick cuyas estadísticas de ese momento ya no se pueden leer también se guarda, con `rebuildable = false`: dejar constancia de lo que faltaba es evidencia.

## Lo que NO hace

No llama a ningún modelo ni gasta nada: toda frase es de plantilla. No toca paquetes, estado, decisiones, picks ni probabilidades. Solo escribe `ai.pick_explanations`. Nadie la lee: no hay ruta ni contrato. Los picks de evaluación sueltos (miles por hora) no se guardan: solo los que un lector podría llegar a ver.

## Cómo se prueba / se mide

- Unidad: nace apagado, solo `shadow` lo enciende, intervalo mínimo, registrado en el planificador, el vigilante, el mapa de etapas y `flowStages.ts` (la línea acordada para un trabajo nuevo, única edición de `web/`), sin modelo ni gasto, sin UPDATE/DELETE. Migración 0188 leída con un grabador.
- Con base real: apagado no guarda nada; cada pick de un parlay o calificado se guarda una vez, antes de su partido, con la crónica en los dos idiomas (11 secciones); una segunda pasada no vuelve a guardar; la fila no se puede cambiar; un partido ya empezado no se toma.
- Medición cuando se encienda (decisión del dueño, con el kit de uno en uno): a las 24 h, cuántos picks nuevos tienen fila, qué parte es `rebuildable`, el veredicto de cada uno (`ia_pick_explanations`, que aprenderá a leer lo guardado) y cuánto tarda cada pasada.

## Vuelta atrás

Apagar la palabra (`off`) detiene el trabajo; revertir el PR quita el código y la migración solo crea una tabla vacía (su `downgrade` la quita).
