# IA-258 · El laboratorio de parlays en la consola (solo lectura, solo dueño) y su evaluador

Segundo tramo del laboratorio (IA-257). Da a «Inteligencia → Parlays» las rutas de solo lectura de sus vistas, el evaluador diario con sus tamaños de muestra, y datos de ejemplo sintéticos para el lienzo. No cambia nada que vea un lector, no escribe y no tiene interruptor: mientras `FBI_PARLAY_LAB` esté apagado, las rutas dicen «sin dato».

## Contrato `parlay-lab-read-v1` (SUPER_ADMIN; un lector recibe 403)

Todas bajo `GET /api/v1/admin/intelligence/parlay-lab/…`. Cada respuesta lleva `version`, `available` y, si no hay nada, `no_data: "sin dato"` con su causa (`reason`).

| Vista del encargo | Ruta | Qué trae |
|---|---|---|
| Resumen del laboratorio | `/summary` | interruptor y versiones; olas, combinaciones, **elegibles y exploratorias por separado**, sin conjunta calculada, liquidadas, pendientes y vencidas sin liquidar |
| Generación diaria | `/generation?day=` | cada ola: selecciones del conjunto, presupuestos, segundos, por qué paró (`quota` o `time`) y lo que llenó cada estrato |
| Resultados | `/results?from&to&n_legs&structure&scope&band&eligible&market&competition&by=` | la evaluación `parlay-lab-eval-v1` por grupos (patas, estructura, alcance, franja, elegible): generadas, liquidadas, acierto con intervalo de Wilson, probabilidad conjunta media frente a lo ocurrido, Brier, retorno hipotético por unidad nominal con su intervalo, **cada grupo con su muestra** |
| Análisis individual | `/combos` (lista con filtros y cursor) y `/combos/{id}` | la combinación tal como se registró antes de los partidos: patas con cuota y probabilidades, dependencia por pares, razones por las que es exploratoria, y su liquidación |
| Calibración y riesgo | `/calibration?from&to&eligible` | la conjunta dada frente a lo ocurrido por tramos con su muestra, el optimismo en puntos frente al criterio del plan (máx. 2), Brier y retorno hipotético con su intervalo |
| Salud y recursos | `/health` | interruptor, olas de la última semana (tiempo medio y máximo, paradas por tiempo), liquidaciones vencidas, y el espacio que ocupan las tablas |
| Estrategias y patrones · Experimentos · Aprendizaje | `/patterns`, `/experiments`, `/learning` | hoy `available: false` con `reason: aun_no_hay_hipotesis_registradas`: necesitan las hipótesis preinscritas del siguiente tramo; se dice, no se maqueta |

## Cómo se lee sin engañarse

- Un grupo con **menos de 100 combinaciones liquidadas** sale como `muestra_insuficiente`: es una observación, no un hallazgo. Ninguna vista ordena, promueve ni publica.
- Se informa cuántos grupos se compararon (`comparisons`): con muchos, algunos parecerán buenos por azar.
- Las **exploratorias** (`eligible: false`) y las **elegibles** no se mezclan salvo que se pida. Una combinación sin conjunta (`p_joint_method: not_computed`) no entra en la calibración y se cuenta aparte; sí entra en el retorno hipotético.
- El retorno es por unidad nominal e hipotético: no es dinero ganado ni cambia la decisión D8.
- La liquidación usa las cuotas congeladas de cada pata, nunca las de después.

## Datos de ejemplo para el lienzo

`backend/docs/owner/ejemplos_laboratorio_parlays/`: `summary`, `generation`, `results`, `combos`, `combo`, `calibration`, `health` y `patterns` (el estado «aún no»). Cada archivo está marcado `synthetic: true` con su etiqueta bilingüe y es **lo que responden las rutas reales** sobre un escenario inventado (dos partidos, cuatro combinaciones, tres liquidadas) con los identificadores renumerados; una prueba falla si una ruta cambia de forma y no se regeneran (`FBI_UPDATE_EXAMPLES=1`).

## Cómo se prueba

9 pruebas de integración de las rutas con base real (sin datos, resumen, generación, lista y filtros, detalle, resultados con muestra, liquidada en resultados y calibración sin conclusión, salud, vistas «aún no», 403 y solo lectura), la de ejemplos, y 8 unitarias del evaluador (Wilson conocido, optimismo, Brier, retorno, anulada, parcial pagada, sin conjunta, muestra mínima, elegibles y exploratorias separadas, periodo vacío).
