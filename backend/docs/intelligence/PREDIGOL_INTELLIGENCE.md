# PrediGol Intelligence — arquitectura, contratos y ciclo diario

Versión del documento: **pi-arch-v1.2** (22 oct 2026, plan F2: etapas y cruces; la v1.1 es de la misma fecha y la v1 del 13 oct). Estado: **SHADOW** (nada de esto publica picks ni mueve dinero).

> Documentación = código (plan F0, defecto 12): las cifras de los 10 filtros, del PICK PREMIUM, del parlay, del score, del stake, de la calibración y del presupuesto de este documento las compara con las constantes del código `tests/unit/test_docs_match_code.py`; si una cambia, el test falla hasta que el documento la diga. La sección 0 es la auditoría inicial (datos de entonces) y no se compara.

> Prioridad absoluta: una inteligencia cada día más informada y mejor calibrada, no una que produzca cada día más
> picks. «Más información ≠ más certeza».

## 0. Por qué (lo que mostró la auditoría inicial, datos reales del servidor)

| Hallazgo | Evidencia (producción, 29 sep – 12 oct) |
|---|---|
| El modelo está **sobreconfiado** en los candidatos que elige | 72.453 picks shadow liquidados: p_modelo media 0,50–0,58 frente a tasa de acierto 0,38–0,42 en todos los mercados; ECE del modelo 0,07–0,15, del mercado 0,01–0,03 |
| El mercado (Shin, sin margen) está mejor calibrado que el modelo | log loss fuera de muestra: OU modelo 0,678 / mercado 0,636; AH 0,648 / 0,613; 1X2 0,603 / 0,587; BTTS 0,732 / 0,686 |
| Ningún mercado tiene edge demostrado | ROI plano −4 % a −12 % y CLV (sin margen) −3 % a −7 % en los cinco mercados |
| Una recalibración con dos entradas (logit p_modelo, logit p_mercado) corrige casi toda la sobreconfianza | walk-forward por día: OU log loss 0,6415 y ECE 0,045; 1X2 0,5873 y 0,023 — pero sigue sin superar al mercado salvo en 1X2 (empate técnico) |
| Stakes | 79.362 picks, todos con 1 u (sin Kelly ni límites) |
| Memoria | eventos por partido, mercado, fuente, revisor; sin memoria por equipo, entrenador, árbitro, liga ni combinación equipo×mercado |
| Investigación externa | 592 de 724 evidencias web en nivel `unknown`/RUMOR (sitios de apuestas, streaming); medios reconocidos sin clasificar |
| Mercados | 338 mercados prepartido ofrecidos por API-Football, 5 modelados; sin registro ni proceso de incorporación |
| Presupuesto IA | US$22 en octubre (≈ US$4,4/día), tope configurado US$150, alertas 70/85/95/100; las respuestas inválidas no cuentan sus tokens; el analista antiguo tiene su propio tope de US$20 sobre el gasto de toda la capa |
| Hipótesis | 5 hipótesis de la IA sobre sobreconfianza en cuotas altas (#14, #21, #26, #32, #39) atascadas en PROPOSED/INVESTIGATING sin experimento |

La conclusión cuantitativa decide la arquitectura: **la capa de decisión debe trabajar con probabilidades
calibradas fuera de muestra y exigir evidencia de edge por mercado antes de aprobar nada**. Hoy eso significa
pocos o ningún pick aprobado, y es el resultado correcto mientras la evidencia no cambie.

## 1. Las cuatro capas (no se mezclan)

```
CAPA 1 · DATOS           API-Football (fixtures, odds de todas las casas, stats, eventos, alineaciones, lesiones,
                         árbitro, entrenadores) + RAW comprimido + consenso Shin. (existente: fbi.ingestion, fbi.odds,
                         fbi.market). Toda fila con su marca de tiempo de conocimiento (fetched_at / captured_at /
                         observed_at / retrieved_at / settled_at).
CAPA 2 · MODELOS         Por mercado: Poisson, Dixon-Coles (goles), Elo ordered-logit (1X2) -> P_modelo con intervalo
                         (existente: fbi.models, picks shadow-rule-v2). NUEVO: calibración por (mercado, modelo)
                         fbi.intel.calibration -> P_calibrada, versionada, champion/challenger con criterios fijos.
CAPA 3 · PREDIGOL        Contexto: paquete del partido (packet-v7 = packet-v1 + dossier-v3 + el calendario completo de cada equipo (todos los partidos que lista el proveedor, sin resultados ni rivales; con su alcance declarado y si la lista está completa) + bajas de la última respuesta a la fecha +
                         fase y cruce de la ronda, solo lo sabido antes del partido + la tabla de la etapa propia a la hora del paquete + el árbitro como persona, el que el proveedor había dado a esa hora + el pronóstico que PrediGol había dado a esa hora, solo como probabilidad: sin cuota ni ventaja), evidencia con fuente,
INTELLIGENCE             nivel y estado, brief L1 / revisión L2 / revisión L3 (existente: fbi.ai). NUEVO: dossier
                         (equipo, árbitro, entrenador, contexto competitivo, jugadores clave), fuentes clasificadas
                         (sources-v2), estado de contexto FULL / PARTIAL / LIMITED (CONTEXTO EXTERNO LIMITADO) /
                         PENDING, narrativa por secciones. La IA contextualiza: no cambia la matemática ni inventa
                         probabilidades.
CAPA 4 · DECISIÓN        NUEVO fbi.intel.decision (decision-v1): 10 filtros -> estado (RECHAZADO, INVESTIGACIÓN,
                         CAUTELA, APROBADO, PICK DEL DÍA, CANDIDATO A PARLAY, PICK PREMIUM), PrediGol Pick Score
                         (pick-score-v1), stake (stake-v1), selección del día (0-5, nunca relleno), parlays solo de
                         aprobados de competiciones distintas. Todo en intel.decisions, append-only.
```

La capa 4 solo lee de las capas 1–3; nunca escribe en ellas. La capa 3 nunca modifica una probabilidad: produce
señales de contexto que la capa 4 usa como filtro de riesgo y como componente del score.

## 2. Ciclo diario (America/Bogota)

| Hora | Trabajo | Módulo | Coste IA |
|---|---|---|---|
| continuo | captura de cuotas, fixtures, resultados, estadísticas, alineaciones | worker existente | 0 |
| cada 30 min | pronósticos y picks shadow (escaneo cuantitativo de todas las selecciones) | `pick_pipeline` | 0 |
| 23:59 | CIERRE DEL DÍA (revisiones hasta que el día queda completo) | `ai_day_close`, `ai_day_follow` | 0 |
| 00:05 | apertura del día de la IA, primera pasada (paquete, brief L1, web, revisiones) | `ai_day_start` | Nivel A/B |
| 00:10 y cada 15 min | **decisión**: candidatos de las próximas 36 h re-evaluados en sus puntos de control (T−36h al entrar en el horizonte, T−24h, T−12h, T−6h, T−3h, T−90m, T−60m, alineaciones, T−15m para los aprobados); una fila nueva si cambia el estado o —salvo en RECHAZADO, que no se repite— el punto de control, el calibrador, el estado de contexto o el precio más de un 3 % | `intel_decide` | 0 |
| 6–4 h antes | pasada `pre` (noticias, lesiones, movimientos) | `ai_cycle` | Nivel B |
| 06:00 | **PICKS DEL DÍA PI** (`daily-set-v7`, shadow): hasta 5 APROBADOS, primero los de las competiciones prioritarias del dueño (`comp-priority-v1`: Champions y ligas grandes; copas continentales e intercontinentales; torneos de selecciones y eliminatorias) y dentro de cada grupo por score, uno por partido, máx. 2 por competición; después se añaden los de partidos tardíos hasta completar 5 | `intel_decide` | 0 |
| 100–10 min antes | pasada `final` tras alineaciones; L3 solo para los mejores | `ai_cycle` | Nivel C/D |
| 07:35 | aprendizaje IA existente (el post-mortem único `pm-v6` de cada selección y de cada partido, las narrativas opcionales, notas, patrones, sombra de la IA) | `ai_learn` | bajo |
| 07:50 | **ciclo nocturno PI**: liquidación y CLV de decisiones, el mismo post-mortem `pm-v6` si `ai_learn` no lo escribió ya, memoria longitudinal `memory-v4`, calibradores (challenger nuevo + evaluación prospectiva + promoción por criterios), auditoría de fugas, DAILY LEARNING REPORT, vínculo hipótesis↔experimentos | `intel_nightly` | 0 |
| lunes 04:40 | **MARKET DISCOVERY ENGINE** (propone, nunca activa) y, como último paso y apagada por omisión (`FBI_PATTERN_SEARCH`), la **búsqueda de patrones** de las decisiones liquidadas (F12.6, `docs/owner/PATRONES_F12.md`: solo lee la base, propone hipótesis, nunca activa) | `intel_weekly` | 0 |

Nada se recalcula si sus entradas no cambiaron: el paquete y el brief se guardan por hash, las búsquedas web se
cachean, la decisión se deduplica por (selección, punto de control, hash de entradas).

## 3. Contratos de datos (migración 0076, esquema `intel`)

Todas las tablas son **append-only** (trigger `ai.refuse_change` / `intel.refuse_change`); una corrección es una
fila nueva. Nada se reescribe después del saque ni después del resultado.

| Tabla | Una fila por | Claves de reproducibilidad |
|---|---|---|
| `intel.calibrators` | ajuste de un calibrador (mercado, modelo, método, versión) | `known_at` (corte), `train_from/train_to`, `n_train`, `train_hash` (ids de los picks usados), `params`, métricas walk-forward |
| `intel.calibrator_evaluations` | evaluación prospectiva diaria de un calibrador | día, n, log loss / Brier / ECE calibrado vs crudo vs mercado, CLV de la regla |
| `intel.promotions` | cambio de rol (CHALLENGER → CHAMPION, CHAMPION → RETIRED, rollback) | criterios evaluados y sus valores, `gate_version`, quién/por qué |
| `intel.decisions` | evaluación de una selección en un punto de control | `known_at`, pick y versión de modelo, precio, casa, `price_at`, p_modelo, p_calibrada, `calibrator_id`, p_mercado, EV/edge crudos y calibrados, 10 filtros, estado, score y componentes, stake y componentes, contexto (estado, revisión, evidencias), `input_hash`, `decision_version` |
| `intel.day_selections` | pick del día / parlay elegido por la regla v6 (hasta el 5-nov-2026) o v7 | decisión(es) congeladas, rango, stake, correlación |
| `intel.decision_outcomes` | resultado de una decisión | estado del pick, P&L a la cuota de la decisión (plano y con stake), CLV contra el cierre sin margen |
| `intel.postmortems` | **el** post-mortem (`pm-v6`, plan F8) de una **selección**, con su decisión si la hubo; las filas por decisión `pm-v3` a `pm-v5` se conservan. La vista `intel.selection_postmortems` da la más reciente de cada selección | calidad del precio (CLV) separada del resultado, lo que decidió la revisión de la IA, clase de la pérdida, causas del partido, preguntas respondidas, el precio elegido y los otros dos, `clv` y `price_move` por separado, `roles` (por qué se estudió), evidencia |
| `intel.match_postmortems` (migración 0091, plan F8) | el partido como un todo, una vez por versión | marcador, la evidencia de la IA frente a las alineaciones, el pronóstico 1X2 frente al cierre del mercado |
| `ai.postmortem_narratives` (migración 0091, plan F8) | narrativa corta de un modelo de lenguaje sobre un post-mortem que importa (`pmn-v1`): aparte, opcional y de pago | texto, versión, `usage_ids` del libro de uso de la IA |
| `intel.entity_memory` | estado acumulado de una entidad × aspecto en un día, por versión de la memoria (`memory-v4`, plan F8, con `confidence` y `evidence_ref`). La vista `intel.entity_memory_latest` da la fila de la versión más nueva de cada entidad, aspecto y día | equipo, jugador, entrenador, árbitro, competición, mercado; decisiones, aciertos, CLV, errores, contexto recurrente; córners, tarjetas y goles esperados de equipos y ligas |
| `intel.daily_reports` | revisión del DAILY LEARNING REPORT de un día | contenido JSON + texto, hash |
| `intel.market_registry` | estado de un mercado del proveedor en una corrida de discovery | 10 criterios, cobertura, casas, historial, estabilidad, modelabilidad, estado (ACTIVE / RESEARCH / CANDIDATE / NOT_MODELABLE) |
| `intel.runs` | ejecución de un trabajo PI | duración, estado, conteos, errores, coste, versión de código |
| `intel.audit_checks` | comprobación de fugas de datos de un día (`leak-audit-…`) o, desde el 30-dic, lo que las partes de la página de un partido no dicen igual en una revisión (`one-account-…`, IA-650): cada lector filtra por su versión | regla, n revisadas, violaciones, ejemplos |
| `intel.context_factors` (migración 0088, plan F6) | decisión sobre un factor de contexto del paquete (cara a cara ponderado, escenarios, táctica observable, descanso y congestión) en una versión del código | factor, versión, estado (`DESCRIPTIVE` / `VALIDATED`), quién (una persona), el experimento y su resultado, cuándo, la decisión que sustituye; sin fila, el factor es `DESCRIPTIVE`. La vista `intel.context_factors_latest` da el estado vigente de cada factor y versión |
| `intel.match_knowledge` (migración 0090, plan F7) | construcción de un partido **terminado y asentado** (26 horas después del inicio): las nueve capas de lo que el partido resultó ser | `layers` (JSON: por capa, estado, `known_at`, fuentes, datos y notas), `quality`, `completeness` (`complete` / `partial` / `minimal`), `known_at`, `inputs_hash` (huella de lo que se leyó) y `content_hash` (de lo que dice), `version` (`mk-v1`) y `supersedes` (la fila que reemplaza). La vista `intel.match_knowledge_latest` da la más reciente de cada partido y versión |

Además: `ai.budget_alerts` acepta 50 %; `ai.sources` recibe la semilla `sources-v2` (medios reconocidos, oficiales,
sitios de apuestas como agregadores).

**El registro de factores de contexto (plan F6).** Un factor es algo que PrediGol dice de un partido sin que ningún experimento haya
probado que predice algo que el modelo y el mercado no digan ya. Nace `DESCRIPTIVE`: se describe (con su tamaño de muestra), ningún
modelo lo lee (`tests/unit/test_context_isolation.py`) y la IA no puede usarlo como razón de una selección ni de una probabilidad.
Pasa a `VALIDATED` solo si una persona lo decide citando el experimento y su resultado (la base de datos rechaza una fila sin las tres
cosas), y solo para **la versión del código** que el experimento midió: cambiar un peso o una regla (`h2h-v2`, `scenarios-v1`,
`tactics-v1`) lo devuelve a `DESCRIPTIVE`. Quitar una validación es una fila nueva `DESCRIPTIVE`; nada se edita ni se borra. Se
gestiona con `python -m scripts.context_factors list | history | promote | retire` (en seco hasta `--by NOMBRE --confirm`) y se ve en
la consola del administrador. Ver `docs/owner/PREPARTIDO_V3_F6.md`.

**Match Knowledge (plan F7).** Un partido terminado queda como un solo objeto, armado por reglas (sin IA ni llamadas al proveedor), en nueve
capas: resultado, estadísticas de los equipos, eventos por periodo, jugadores, táctica e historia del marcador, mercado (de la apertura al
cierre), contexto externo (apagada), picks y decisiones, y post-mortem. Es lo que el partido **resultó ser**, no algo que PrediGol dijo
antes: **ningún lector de antes del partido (modelos, pronóstico, capa de decisión, dossier, paquete de la IA) puede leerlo ni nombrar sus
tablas** (`tests/unit/test_knowledge_isolation.py`), de modo que conocer cómo terminó un partido no puede colarse en lo que se dice antes
de otro; la memoria de F8 tampoco lo lee: se arma de los datos del partido con su propia regla «a fecha». Lo acompaña `core.fixture_event_kinds` (migración 0089, derivada): qué es
cada línea de la lista de eventos del proveedor (gol, autogol, penal, lanzamiento de la tanda, segunda amarilla, decisión del VAR…) y en qué
periodo cae. Un usuario no ve nada hasta que el dueño enciende `FBI_KNOWLEDGE_USERS` y, aun entonces, solo los hechos y las probabilidades
del mercado, nunca un precio, un pick ni un post-mortem. Ver `docs/intelligence/MATCH_KNOWLEDGE.md` y `docs/owner/POSTPARTIDO_F7.md`.

## 4. Calibración (Capa 2) — `cal-logit2-v1`

* Muestra: picks shadow liquidados (win/loss; push, void y medios resultados fuera), **el último pick antes del
  saque por (partido, mercado, selección, línea, modelo)** — una observación por selección.
* Modelo: `logit p_cal = a + b·logit(p_modelo) + c·logit(p_mercado)` (Newton-Raphson, L2 = 1), por (mercado,
  modelo). Ventana: últimos 28 días con resultado conocido antes del corte. Mínimo 500 selecciones.
* Sin fuga: un calibrador ajustado en el instante T solo usa picks cuyo resultado se liquidó antes de T
  (`settled_at < T`) y cuyo partido empezó antes de T.
* Validación del **método** por walk-forward diario (ajuste con los días < D, evaluación en D).

**Criterios de CHAMPION (`calib-gate-v1`, fijados antes de ver resultados nuevos):**

1. fuera de muestra ≥ 1.500 selecciones en ≥ 5 días;
2. log loss(calibrada) ≤ log loss(modelo crudo) − 0,005;
3. ECE(calibrada) ≤ 0,03;
4. log loss(calibrada) ≤ log loss(mercado) + 0,002 (si no, el mercado solo es mejor probabilidad).

**Criterio de EDGE del mercado (`edge-gate-v1`)**, necesario para que una decisión pueda ser APROBADA: la regla
«EV calibrado ≥ 2 %» tuvo, fuera de muestra, ≥ 300 selecciones y **CLV medio ≥ 0** contra el cierre sin margen.
Mientras no se cumpla, sus candidatos quedan en INVESTIGACIÓN (se miden en shadow, no se aprueban).

El champion se reemplaza solo si un challenger cumple los criterios **y** mejora el log loss del champion en ≥ 0,002
en el mismo periodo; nunca por un resultado de un día («perdimos ayer → cambiar modelo hoy» está prohibido). Cada
promoción y cada rollback es una fila en `intel.promotions`.

## 5. Capa 4 — los 10 filtros y los estados (`decision-v1`)

| # | Filtro | Falla → |
|---|---|---|
| 1 | Calidad de datos: partido programado (ni PST, CANC, ABD, SUSP, AWD, WO ni INT), ≥ 10 min al saque, pronóstico de hace ≤ 72 h, competición con datos aptos (ni «solo producto» ni insuficientes) y partido fuera de cuarentena | RECHAZADO |
| 2 | Modelo especializado del mercado disponible (p_modelo con intervalo) | RECHAZADO |
| 3 | Mercado: precio actual de ≥ 3 casas, de ≤ 3 h, no atípico (≤ 25 % sobre el consenso) | RECHAZADO (sin precio, menos de 3 casas o atípico); precio de más de 3 h → INVESTIGACIÓN |
| 4 | Calibración: calibrador CHAMPION del (mercado, modelo) | tope INVESTIGACIÓN |
| 5 | EV: EV calibrado ≥ 2 % y edge calibrado ≥ 1 pto | RECHAZADO |
| 6 | Contexto PI: revisión combinada y evidencias. Un contexto que impide jugarlo (partido no jugable, en cuarentena o sin datos aptos) → RECHAZADO; baja clave en el lado elegido → CAUTELA si solo está reportada y RECHAZADO si las alineaciones la confirman; REJECT/DOWNGRADE de la revisión de la IA → CAUTELA; sin contexto → «CONTEXTO EXTERNO LIMITADO» (no rechaza, penaliza en el score) | CAUTELA / RECHAZADO |
| 7 | Riesgo: cuota > 3,00 (risk-v1, evidencia P5), p_calibrada < 0,30, intervalo > 0,25 | CAUTELA |
| 8 | Correlación: una selección aprobable por partido (la de mayor score); las demás del mismo partido | CAUTELA |
| 9 | Precio al final: el EV se recalcula con el mejor precio vigente en cada punto de control, y en los finales (T−90m, alineaciones, T−60m y T−15m) ese precio debe tener ≤ 30 min | CAUTELA |
| 10 | Clasificación final: APROBADO solo con edge-gate del mercado cumplido; PICK DEL DÍA (hasta 5 por score dentro del grupo de prioridad de su competición —`comp-priority-v1`, solo ordena a los ya elegibles—, uno por partido, máx. 2 por competición); PICK PREMIUM (aprobado con score ≥ 80, CLV walk-forward de la regla del mercado > 0 y CLV del tipo de pick —mercado × selección × banda de cuota, últimos 30 días— > 0); CANDIDATO A PARLAY (aprobado, cuota 1,25–2,20, p ≥ 0,5) | — |

**PrediGol Pick Score (`pick-score-v1`, 0–100, explicable):** suma ponderada de componentes en [0, 1]:
EV calibrado (15), edge calibrado (10), calidad de calibración del mercado (10), historial del modelo/mercado —
CLV walk-forward (10), calidad de datos (10), frescura del precio (5), calidad del mercado — casas y margen (10),
profundidad del contexto (10), consenso entre modelos (5), incertidumbre — ancho del intervalo (5), riesgo
contextual (5), CLV histórico del tipo de pick (5). Cada decisión guarda cada componente, su valor y su aporte.

**Stake (`stake-v1`):** Kelly fraccional ¼ sobre la probabilidad calibrada (con push), 1 u = 1 % del bankroll,
redondeo hacia abajo a 0,25 u, topes por estado: CAUTELA 0,25 u, APROBADO 1,00 u, PICK DEL DÍA 1,00 u, PREMIUM
1,50 u, parlay 0,25 u; INVESTIGACIÓN y RECHAZADO 0. Los topes se validan por simulación
(`scripts/intel_stake_sim.py`) y nunca se usa Kelly completo.

**Parlays:** hasta 2 al día, de 2 patas, de selecciones APROBADAS (con una decisión de ≤ 30 min) de partidos y
competiciones distintos y sin ningún equipo en común; solo entran los de EV ≥ 2 %, los de mayor EV primero y cada
decisión en un único parlay. La probabilidad conjunta es **el producto de las dos probabilidades calibradas**: con
una pata por competición y sin equipo compartido no hay jornada común cuya dependencia medir (la dependencia medida,
`ai.correlation_estimates` icc-v1, es por competición-día y la usa el parlay de producto `parlay-v4` —ver
`docs/ai/AI_DECISION_LAYER.md`—, no este). Cada parlay guarda cuota combinada, probabilidad estimada, EV, el método
(`correlation.method`: independiente entre competiciones), el riesgo y el stake (¼ Kelly, tope 0,25 u).

## 6. Capa 3 — dossier, investigación y narrativa

* **dossier-v4** (plan F6: `h2h` sale del cara a cara ponderado de `fbi.intel.h2h` —su tamaño efectivo incluido— y el dossier gana `tactics`, la táctica observable de
  `fbi.intel.tactics`: formaciones y cambios de once, goles por cuarto de hora y los tardíos, resultados según quién marca primero y el marcador al descanso, y el primer
  cambio según el marcador, cada cosa con el tamaño de su muestra y contando —sin adivinar— los partidos que no pudo leer; un once que el proveedor cruzó entre los dos equipos
  (202 partidos) ya no da formación al bloque `coach`. Antes, **dossier-v3** (v1 desde `packet-v2`; la v2, de `packet-v4`, saca «es la vuelta» de la estructura del cruce y no de «el último partido entre el par en 60 días»; la v3, de `packet-v5` —plan F3—, cuenta los partidos del árbitro **por persona**: bajo cualquier grafía que el proveedor usó y sin mezclar homónimos; el bloque `referee` trae `id` e `identity` (`id`, o `text` si la identidad aún no vio el partido); todo a la fecha de corte): por equipo, últimos 10 partidos en casa/fuera con goles,
  xG, tiros, a puerta, córners, faltas, tarjetas, fueras de juego, posesión, penaltis (eventos), rachas, calidad del
  rival (Elo), comportamiento según marcador (goles a favor/en contra yendo por delante/detrás); árbitro (partidos,
  amarillas, rojas, faltas, penaltis por partido, reparto local/visitante); entrenadores (formaciones, alternativas,
  rotación entre partidos, minuto medio de cambios, rendimiento casa/fuera); contexto competitivo (posición, puntos a
  título / plazas / descenso, partidos restantes, ida/vuelta, copa, final, derbi, amistoso); jugadores clave (minutos,
  goles, asistencias, rating, ausencias, carga de los últimos 14 días); H2H con peso por antigüedad (desde el plan F6, el de `fbi.intel.h2h`: recencia, competición,
  campo y entrenadores, con pesos fijos y redondos sin ajustar, el registro en 90 minutos y el tamaño efectivo). Las ausencias del
  dossier, las del paquete y las que el recolector convierte en evidencia salen de la **misma lectura**
  (`fbi.ai.absences.absences_as_of`): la última respuesta de `/injuries` a la fecha de corte, del historial
  `core.player_availability_obs` (migración 0078, plan F0 defecto 8). `core.player_absences` conserva la última
  respuesta por jugador y la leen el Centro de partido y las auditorías; nada que razone «a fecha» debe leerla.
* **Bloques descriptivos del plan F6** (`packet-v8`): `h2h` (cara a cara ponderado, `h2h-v2`), `scenarios` (qué le hace este partido solo a su tabla y a su
  eliminatoria, `scenarios-v1`: aritmética, sin simular los demás partidos y sin probabilidades), `dossier.tactics` (`tactics-v1`) y `factors` (el estado de cada factor
  en el registro, `factors-v1`). **El informe (`brief-v8`) los lee todos** y separa lo que describe de lo que una persona probó que es señal: un bloque `DESCRIPTIVE` se dice
  como un hecho del pasado con su tamaño, nunca como razón de algo, y el servidor descarta una razón de una selección (`cards[*].why`) que cite uno. **La revisión de picks
  (Sonnet / Opus) no los recibe** mientras sean descriptivos (`fbi.ai.views.review_view`): lee el paquete de antes del plan F6, con el mismo tamaño y el mismo coste, y sus afirmaciones
  se verifican contra eso; un factor `VALIDATED` se le entrega entero, con su entrada del registro.
* **Pedir investigación** (`research-v1`): el informe puede decir QUÉ falta (quién puede jugar, confirmar con fuentes oficiales, previa internacional; hasta tres
  peticiones, cada una con su razón como afirmación tipada) y de qué lado; nunca escribe una consulta. El servidor decide si la atiende y cuándo, dentro de las búsquedas
  del día y del presupuesto de siempre, y cuenta lo que hizo (`research_asked`, `research_searched`, `research_unserved`).
* **sources-v2**: oficiales (ligas, federaciones, clubes) > prensa reconocida (ESPN, TyC Sports, Win Sports, Gol
  Caracol, RCN, DirecTV Sports, BBC Sport, Sky Sports, The Athletic, Marca, AS, Mundo Deportivo, L'Équipe, Bild,
  Gazzetta y equivalentes por país) > medios locales > periodistas > secundarios/agregadores > redes solo verificadas.
  Cada evidencia guarda URL, medio, fecha, idioma, partido, equipo, jugador, tipo, confianza, resumen, relevancia y
  hora de captura (`ai.evidence`, existente).
* **Ligas de baja cobertura**: búsqueda escalonada en 6 niveles (oficial → prensa nacional → local → periodistas →
  agregadores → redes verificadas), en el idioma de la liga; si no hay nada: **CONTEXTO EXTERNO LIMITADO** (no se
  inventa, no se rechaza automáticamente).
* **Narrativa** por partido cubierto (Cómo llega el local / el visitante, Qué está en juego, Claves tácticas,
  Jugadores importantes, Riesgos, Mercados interesantes, Conclusión PrediGol Intelligence), construida solo con datos
  del dossier, evidencias citadas y decisiones; una afirmación sin dato no se escribe.

## 7. Aprender sin sobreajustar

* **El post-mortem único** (`pm-v6`, plan F8): una fila por **selección** (partido, mercado, selección, línea), armada por reglas a coste cero y
  una sola vez (un índice único), para todo lo que PrediGol miró, venga de donde venga: la última decisión de cada selección antes del inicio si
  llegó a CAUTELA o más (o es una de las 20 mejores INVESTIGACIONES de un día de Bogotá ya terminado), los picks del día y las piernas de parlay
  que vieron los usuarios, y toda selección que revisó un modelo de lenguaje o que es de un partido en que la IA trabajó ese día. Se estudia 3
  horas después del inicio y mira los últimos 7 días. Responde: la calidad del precio por CLV (BUENO / NEUTRO / MALO, ±1 %) separada del
  resultado —merecido / varianza / suerte / error / nulo / sin datos—, lo que decidió la revisión de la IA aparte (nueve valores) y nunca mezclado,
  la clase de la pérdida (datos, ejecución, contexto, mercado, modelo, varianza normal, desconocida: la primera que aplica), las causas del
  partido (roja y minuto, penaltis del partido —los de una tanda no cuentan—, gol temprano, cambios tempranos, tarjetas frente a lo esperado del
  árbitro como persona, lo que los goles esperados dicen que merecía el partido), las diez preguntas de la IA y las ocho de la capa de decisión.
  El precio es el que vio una persona, si lo hubo; si no, el que congeló la capa de decisión; si no, el que leyó el revisor (los tres se guardan en
  `evidence.prices`). El partido como un todo va en `intel.match_postmortems`. Lo leen las pantallas, el aprendizaje y los patrones por
  `intel.selection_postmortems`, y la capa 9 de Match Knowledge, que se queda con la fila más reciente de cada selección. Los dos post-mortems de la IA (`pm-v1.1` por partido y `pm-v2` por selección) están
  congelados detrás de `FBI_AI_LEGACY_POSTMORTEMS` y sus filas siguen legibles. La **narrativa** de un modelo (`pmn-v1`) existe solo para las
  pérdidas que alguien querría ver explicadas (hasta 12 por corrida, 3 con el modelo intermedio, nunca sin presupuesto ni sin modelo), es
  opcional y de pago y nada depende de ella. Un pick perdido nunca ajusta un modelo. Ver `docs/owner/POSTMORTEM_MEMORIA_F8.md`.
* **Una sola definición de CLV** (`clv-v1`, `fbi.market.closing_value`; plan F0, defecto 7): CLV es siempre
  `cuota × p_cierre − 1`, con `p_cierre` la probabilidad sin margen (Shin) de la última instantánea de consenso antes
  del inicio (`market.market_consensus.p_fair`, que es P(gana | se liquida)). Es la que escriben
  `intel.decision_outcomes.clv`, `picks.pick_line_value.lv_devigged`, la auditoría de picks, la puerta walk-forward
  y la evaluación shadow de la IA. El cociente frente al último precio de la MISMA casa
  (`cuota / cuota_cierre − 1`, `lv_raw`) se llama **movimiento de precio**: tiene el margen en ambos precios, así que
  no mide si el precio era bueno (con el margen de cierre, −3 % de movimiento son ≈ −7 % de CLV) y nunca se promedia ni
  se compara con un CLV. La calidad de un precio (GOOD / NEUTRAL / BAD, ±1 %) se juzga sobre CLV; el «mercado se movió
  en contra» del post-mortem por selección (−3 %), sobre el movimiento. El cierre es la última captura previa al inicio:
  mientras `close_minutes_to_ko` no pruebe que es el cierre, es valor frente a un precio casi de cierre. **El cierre de referencia es uno solo y
  tiene nombre** (plan F8): el último consenso sin margen capturado antes del inicio (`last-shin-consensus-before-kickoff`,
  `fbi.market.closing_reference`; mediana ≈ 175 minutos antes del inicio); cada post-mortem guarda a cuántos minutos del inicio se capturó
  (`close_minutes_to_ko`) y marca `far` si fueron más de 120. El otro candidato (el último precio del proveedor en la misma casa) no se usa
  para el CLV: `python -m scripts.postmortems closes` lo mide sobre las mismas selecciones. Cuál manda lo decide el dueño.
* **Memoria longitudinal** (`memory-v4`, plan F8): instantánea diaria por entidad × aspecto (equipo×mercado, competición×mercado, árbitro,
  entrenador, jugador-disponibilidad, mercado y, desde `memory-v4`, córners, tarjetas y goles esperados de cada equipo y de cada liga) con
  decisiones, aciertos, CLV, errores y contexto recurrente. Una racha es una señal a investigar, no una regla.
  **Confianza y evidencia** (`memory-v4`): cada fila dice cuánto fiarse (`confidence` = `n_eff / (n_eff + k)`, con `n_eff` la muestra efectiva en
  la que cada pieza de evidencia pierde la mitad de su peso tras una vida media) y en qué se apoya (`evidence_ref`: los partidos, o las
  decisiones y los post-mortems que las juzgaron; las 40 más recientes). Las vidas medias y las constantes son convenciones de la memoria y
  cambiarlas es una versión nueva:

  | Memoria | Vida media (días) | k |
  |---|---|---|
  | Decisiones de un equipo | 90 | 30 |
  | Decisiones de una competición | 90 | 60 |
  | Decisiones de un mercado | 180 | 100 |
  | Árbitro (persona) | 365 | 20 |
  | Entrenador (por id) | 365 | 10 |
  | Jugador (disponibilidad) | 120 | 5 |
  | Córners, tarjetas y goles esperados de un equipo | 180 | 15 / 38 / 10 |
  | Córners, tarjetas y goles esperados de una liga | 365 | 60 |

  Las cifras de un equipo se contraen hacia la media de su liga (`propio_contraído = confianza × propio + (1 − confianza) × liga`): la
  confianza de la fila es exactamente la parte de la cifra que es del equipo. Los tres pesos son el número de partidos que vale la media de
  la liga, **medidos** sobre los 34.611 partidos terminados de 365 días (`python -m scripts.memory priors`), no supuestos. **Su propio linaje:**
  `memory-v4` no continúa ninguna versión anterior; empieza el 13 de octubre de 2026 y se reconstruye día a día (`python -m scripts.memory
  rebuild`), y el paso nocturno no escribe nada hasta que existe. La vista `intel.entity_memory_latest` da la fila de la versión más nueva.
  La memoria no entra en ningún paquete ni en nada de antes del partido (`tests/unit/test_postmortem_isolation.py`). Ver
  `docs/owner/POSTMORTEM_MEMORIA_F8.md`.

  **Novedades tardías** (plan F0, defecto 3): un partido que se liquida, una estadística o un post-mortem que llegan
  *después* de escrita la fila del día. `memory-v1` los descartaba (`ON CONFLICT DO NOTHING`). Una fila nunca se
  reescribe, así que `memory-v2` los **anota en la fila del día en que se supieron**, en `delta.late[<día>]`: lo que los
  datos dicen hoy de ese día menos lo que ya está registrado (su fila y lo que otras filas anotaron). El estado
  acumulado de cada fila coincide con recalcular desde cero (las rachas `last10` van en el orden en que se supo), el
  estado «a fecha de» un día no incluye nada que se supo después (sin trampa de futuro) y reconciliar dos veces no
  anota nada dos veces. El ciclo nocturno construye solo la fila de ayer y mira los 3 días anteriores (`LATE_DAYS`):
  una noche perdida del worker se recupera así como novedad tardía. Para una reparación puntual de un periodo más
  largo existe `build_memory(..., late_days=N)` (operación manual). `memory-v2` continuó el estado que dejó `memory-v1` (sus filas no se
  tocan); `memory-v4`, en cambio, empieza su propio linaje.
  **Árbitros = personas** (`memory-v3`, plan F3): la entidad `referee` es la persona de `core.referees` (su `entity_id` es el id), no la
  cadena que escribió el proveedor. Las filas que `memory-v2` escribió bajo una cadena quedan como historia (nada las continúa ni las
  reconcilia, y la lista de la consola solo muestra personas); la historia de cada persona empieza el primer día que corre `memory-v3`.
  Si dos árbitros se fusionan (o uno se separa) los días que aún caen en la ventana de novedades tardías se reasignan a la persona
  correcta; el dossier, que se calcula desde los partidos, es exacto en cualquier caso.
* **DAILY LEARNING REPORT** (`learn-report-v1`): ganadas/perdidas/nulas, CLV, ROI, calibración, errores, contexto
  que funcionó y que falló, noticias, anomalías de modelo y mercado, equipos y jugadores, hipótesis nuevas,
  oportunidades (discovery). Revisiones append-only.
* **Champion/challenger** (sección 4) y **hipótesis**: las hipótesis de sobreconfianza (#14, #21, #26, #32, #39)
  quedan enlazadas al experimento de calibración con su resultado (`stage_history`, `outcome`).

## 8. Mercados — `discovery-v3` y los 10 criterios

Semanal: lee el catálogo del proveedor (`market.provider_markets`), lo visto en las cuotas reales
(`market.odds_mapping_seen`, `raw.ingestion_payloads`) y los datos de resultado disponibles (`core.fixture_team_stats`,
`core.fixture_events`). Por mercado evalúa: (1) cobertura, (2) historial, (3) precio real, (4) modelo, (5)
calibración, (6) backtest, (7) contra el mercado, (8) Shadow, (9) volumen mínimo, (10) estabilidad. Estado:
ACTIVE (los 5 modelados), RESEARCH (datos y precio suficientes, falta modelo/backtest), CANDIDATE (precio sin datos de
resultado o al revés), NOT_MODELABLE. **Nunca activa un mercado**: la activación sigue Mercado → Datos → Features →
Modelo → Calibración → Backtest → Shadow → Producción con aprobación explícita.

**Qué cuenta como «liquidable»** (plan F0, defecto 11; `discovery-v2`). El motor clasifica por el nombre de la apuesta y
mide la cobertura del dato que la liquidaría. Una apuesta sobre **una mitad** de una estadística (córners 1.ª parte, tiros
2.ª parte…) necesita esa estadística **por mitad** (`corners_by_half`…), no el total del partido: la plataforma guarda
córners, tiros, paradas, faltas y fueras de juego solo como totales del partido (`core.fixture_team_stats`), así que esas
apuestas son **NOT_MODELABLE** («sin datos por mitad: no se puede liquidar»), por muy bien cubierto que esté el total.
Las tarjetas por mitad podrían contarse desde los eventos (minuto), pero esa cobertura aún no se mide aquí: quedan
**CANDIDATE** (`cards_by_half`) hasta medirla (F9). Los goles por mitad sí se liquidan (marcador al descanso, 97,9 %).
«Yellow Over/Under (1st Half)» no lleva «card» en el nombre y caía en la regla de goles al descanso: «yellow» se lee ahora
como tarjetas. Un registro (`intel.market_registry`) ya escrito no se reescribe: la corrección aparece en la siguiente
corrida semanal, con su `version`.

**`discovery-v3` (plan F9).** La cobertura del dato que liquida una apuesta ya no se adivina: se mide sobre
`market.fixture_outcomes` (los partidos terminados de los últimos 90 días), medida por medida (`corners_ft`, `goals_1h`,
`yellow_1h`…). Las tarjetas por mitad, que v2 dejaba en CANDIDATE «hasta medirlas», se miden (se cuentan desde los eventos
clasificados). Cada apuesta se lee además con la regla que la liquidaría (`fbi.market.rules`): el criterio `settle_rule`
dice cuál es, o por qué ninguna puede (`no_period_data`, `not_understood`…), y una apuesta que ninguna regla puede
liquidar nunca pasa a RESEARCH. La matriz del plan §9 (`market.catalogue_runs`, `python -m scripts.markets matrix`) es la
vista por familia de lo mismo; ver `docs/owner/CATALOGO_MERCADOS_F9.md`.

## 9. Presupuesto IA (US$180/mes)

* Tope mensual único para toda la capa (decisión + analista): **US$180 en el servidor** (`FBI_AI_MONTHLY_BUDGET_USD=180`
  desde el 13 oct 2026). Sin esa variable el código usa **US$20** (o `FBI_ANALYST_MONTHLY_BUDGET_USD` si existe) y un
  objetivo diario de mes/30. Alertas 50/70/85/95/100 % (una vez por mes).
* Día adaptativo existente (ritmo × carga, techo 1,5×), más **reserva de prioridad**: el trabajo marginal (brief
  LLM y web de partidos sin candidatos) se detiene al 80 % del presupuesto del día o con el mes ≥ 85 %; el análisis
  de candidatos críticos (APROBADOS / mejores del día) sigue hasta el techo.
* Niveles: A escaneo (reglas + Haiku), B investigación (web + Haiku), C profundo (Sonnet), D final (Opus, solo los
  mejores del día).
* Los tokens de respuestas inválidas se cuentan. Métricas: coste por partido, candidato, pick, investigación,
  post-mortem, día y proyección mensual. Los análisis son compartidos: ningún token por usuario.

## 10. Fugas de datos (`leak-audit-v9`, diario y en tests)

Para cada decisión: `known_at` < saque; `price_at` ≤ `known_at`; pick `data_cutoff_ts` y `created_at` ≤ `known_at`;
calibrador `fitted_at` ≤ `known_at` y sus datos liquidados antes de `fitted_at`; revisión y paquete ≤ `known_at`;
evidencias `retrieved_at` (y `published_at` si existe) ≤ `known_at`; y (v2, plan F2, regla `tie_legs_known`) toda pata de un cruce que cite un paquete guardado
empezó antes del partido y tenía su resultado registrado a la hora del paquete; y (v3, plan F3, regla `referee_known`) todo paquete que nombra a un árbitro cita una observación del
proveedor que existe, que no es posterior a la hora del paquete y que era la más nueva a esa hora (no mira quién es hoy esa grafía: una fusión cambia a la persona,
no lo que el proveedor dijo entonces); y (v4, plan F5, regla `forecast_known`) todo paquete que cita un pronóstico de PrediGol cita un conjunto que existe
(partido, mercado, línea y modelo), que se había escrito a la hora del paquete y que era el más nuevo de ese mercado a esa hora; y (v5, plan F4, regla `calendar_known`) todo
paquete que cita el calendario de un equipo cita lecturas de la lista del proveedor que existían a la hora del paquete (sin una más nueva con más de un minuto de antelación),
una lista dada por «completa» no tenía más de 96 horas, y cada partido citado existía a esa hora con el mismo inicio (un partido seguido grabado después, o un anuncio posterior, es una
violación); y (v6, plan F6) cuatro reglas más sobre los bloques nuevos: `h2h_known` (cada cruce citado existe, es entre los dos equipos, se jugó hasta un resultado antes del partido, con su
resultado registrado a la hora del paquete, y no se dejó fuera un cruce conocido por uno más antiguo), `scenarios_known` (la tabla sobre la que se calcula existe, se tomó a tiempo y trae las filas
que el bloque cita, y el global de una vuelta es el del bloque `phase` del propio paquete), `tactics_known` (cada partido de la muestra existe, es del equipo, está dentro de la ventana y tenía su
resultado, sus eventos y su hoja registrados a la hora del paquete -una fila que el trabajo posterior al partido volvió a escribir después, en un partido ya liquidado a esa hora y desde una lectura que ese trabajo pidió, es una relectura y cuenta como ya registrada-; la muestra son los últimos `N` conocidos y los goles contados son los de los 90 minutos) y `factors_known` (el estado que
dice el paquete de cada factor, la decisión que cita y el experimento son los de la última decisión de esa versión tomada a esa hora); y (v7, Plan Maestro IA, fase 1) `slice_known` (cada estado de un partido de `ai.match_runs` que nombra un paquete `mcp-v1` salió de un paquete guardado del mismo partido,
construido antes de escribirse la fila, con su `as_of` igual al `known_at` de la fila y anterior al saque; y el paquete y cada una de sus porciones, derivados de nuevo desde ese paquete con
el código de hoy, tienen byte por byte el hash que la fila anotó -así una porción es parte del paquete, el paquete es parte del paquete guardado y ninguno lleva un momento posterior a la
pasada-; una versión de paquete que el código no sabe derivar de nuevo es una violación). Es la única regla que no es una sola sentencia: lee uno a uno los paquetes de las filas del día.
(v9, IA-026) Los pronósticos de conteos de la porción `stats` se leen a la hora del paquete, y las familias estampan cada conjunto con el INICIO de su pase y lo confirman al FINAL: un
paquete construido durante ese pase leyó el conjunto anterior y la auditoría, que mira después, ve uno estampado antes que el paquete. Cuando la derivación simple difiere, la fila se deriva
otra vez sin los conjuntos cuyo pase (la primera ejecución de `family_forecasts` en el libro que terminó en o después del sello) terminó después de construirse el paquete, y solo es honrada
si esa derivación es byte por byte la de la fila. Nada posterior al momento del paquete puede entrar; un conjunto sin fila en el libro nunca se aparta (casos reales: 31-oct y 7-nov de 2026).
Y (Plan Maestro IA, fase 3, la sombra del Orchestrator) dos reglas más de código: `agent_known` (cada ejecución de un agente de `ai.agent_runs` del día, salvo la batería: su `known_at` no es posterior a su comienzo ni al saque; el paquete que nombra es de ese partido y de ese momento, de un paquete guardado antes de que empezara; cada evidencia que cita -`evidence_ids`, los `E:<n>` de `data_refs` y los de su salida- existe y estaba recuperada, y publicada si tiene fecha, a ese momento; y la ejecución que lee, `parent_run_id` -la evaluación que lee el Council-, es del mismo partido y había terminado antes de que empezara esta) y `shadow_review_known` (cada revisión de `ma-v1`, `ma-v1-h` y `cs-v1` del día nombra un paquete guardado del mismo partido, con momento y guardado no posteriores a la revisión, la revisión es anterior al saque y solo cita evidencias que existían a la hora de su paquete). `review_known` no filtra por motor pero solo lee la revisión que enlaza una decisión, y la sombra no llega a ninguna: por eso existe la segunda. Es la única regla cuyo silencio importa: la puerta B exige n > 0, y la regla devuelve 0 cuando no hay filas (no es una violación) y deja ese 0 en `n_checked` de `intel.audit_checks`, que es lo que lee la puerta (`leakage.shadow_review_known_has_data` y `leakage.passes_gate`).
Toda violación queda en `intel.audit_checks`.

**Capas (v7, plan F11).** La auditoría sabe qué capa escribió cada decisión (`decision_version`). Las reglas que leen decisiones de todas las capas son `known_before_kickoff` y `price_known`
(una decisión de una familia, que no tiene pick, calibrador, revisión ni evidencias, sale de las reglas que los unen pero cuenta en esas dos); `consensus_known` lee solo la capa del pipeline
(`decision-v1`, cuyo precio sale de `market.market_consensus`); y dos reglas nuevas leen solo la capa de las familias (`decision-fam-v1`, en *shadow*, escrita por `fbi.familydecisions`).
`family_forecast_known`: el pronóstico que la decisión cita en su filtro `model` existe para ese partido, modelo, mercado, línea y selección, se había escrito y tenía sus datos cortados a la
hora de la decisión, y era el más nuevo de ese modelo para esa selección a esa hora; una decisión que no cita ninguno, o que cita algo que no es un número, es una violación (y no detiene la
auditoría). `family_price_known`: la casa que la decisión nombra había cotizado exactamente ese precio, para esa selección y línea y antes del partido, a la hora de la decisión. Esa regla
no pide que siguiera siendo el precio vigente de la casa: un cuerpo del proveedor leído otra vez por un extractor más nuevo escribe sus cotizaciones con la hora en que se pidió, así que puede
aparecer una cotización para un momento que la decisión no podía conocer, y tomar un precio más viejo es retraso, no fuga. Son 19 reglas; una prueba de escala (5.000 decisiones de un día) mide
las dos nuevas en una fracción de segundo.

## 11. Autonomía controlada

Automático: investigación, recopilación, memoria, post-mortems, ajuste de challengers, backtests, hipótesis,
evaluación y promoción **dentro de shadow** con criterios fijos y rollback. Requiere decisión explícita del dueño:
publicar picks a usuarios, activar un mercado, cambiar la regla que ven los usuarios (daily-set-v5 sigue siendo la
de usuarios hasta que v6 cumpla su propio criterio de promoción: ≥ 30 días, CLV ≥ v5 y ≥ 0, sin regresión de
calibración).

## 12. Lo que no se afirma

No se afirma rentabilidad. La calibración corrige la sobreconfianza; no crea edge. Con la evidencia de hoy el
número esperado de picks APROBADOS es bajo o cero y así se mostrará.

## 13. Primer día en producción (13 oct 2026, datos reales del servidor)

**Despliegue.** Backend `cc4eff3`, web `de5d976`, migración 0076. Copia `pre-pi-0076` (787 MB, sha256 `a9261997…`)
con prueba de restauración aprobada (401 s, contenedor desechable) antes de migrar, y la copia `pre-deploy` del propio
despliegue (`1be22877…`) también restaurada con éxito (406 s). Presupuesto en el servidor: US$180/mes, objetivo diario
US$6,00 (copia fechada de `app.env`; solo cambiaron esas tres líneas).

**Incidente del primer intento (06:59 UTC), corregido.** La migración esperó el bloqueo de `ai.budget_alerts` detrás
de la transacción del notificador mientras ya tenía los de las claves foráneas sobre `core.fixtures` y `picks.picks`;
una escritura del worker quedó en cola. Se detuvo el despliegue antes de tocar los servicios y la migración se deshizo
entera (revisión 0075, sin esquema `intel`, 0 bloqueos en espera). Causa raíz: el notificador re-redactaba cada pick
shadow de la semana en cada pasada (137.974 borradores cada 10 min, 7–9 min de cada 10 dentro de una transacción) y
dejaba 132.082 mensajes en cola por delante de cualquier alerta. Arreglos con test de regresión: 0076 toma primero el
único bloqueo exclusivo y falla entera si espera más de 10 s; el notificador redacta solo lo no registrado (149
borradores en 5 s tras el despliegue) y envía primero lo operativo (presupuesto, worker, fallos). En el segundo
intento el primer `alembic upgrade` falló por el tope de 10 s, el despliegue reintentó y aplicó 0076 completa.

**Primeras ejecuciones.** `decide` cada 15 min (0,7–3,4 s): 611–635 selecciones en las próximas 36 h; con los
calibradores CHALLENGER del primer `nightly`, 562 RECHAZADO / 49 INVESTIGACIÓN / 0 aprobadas → 0 picks del día v6 y 0
parlays. La calibración encoge el EV crudo del modelo: AH +20 % → −14 %, OU +30 % → −6,5 %, BTTS +22 % → −9,5 %, 1X2
+24 % → −6,5 % (medias de las rechazadas). `nightly` (5,9 s): 24 ajustes, 0 campeones, 8 mercados×modelo con edge
NOT_VALIDATED, memoria 965 filas, informes de 11 y 12 oct, 8 hipótesis enlazadas. `weekly` (36,8 s): 338 mercados,
5 ACTIVE, 28 RESEARCH, 199 CANDIDATE, 106 NOT_MODELABLE.

| Calibrador (logit2) | n fuera de muestra | días | ECE | vs crudo | vs mercado | CLV regla EV≥2 % (n) | Falla |
|---|---|---|---|---|---|---|---|
| AH / Poisson | 2.695 | 6 | 0,017 | −0,032 | +0,005 | −0,8 % (462) | vs_market, edge |
| AH / Dixon-Coles | 2.688 | 6 | 0,029 | −0,032 | +0,006 | −1,0 % (440) | vs_market, edge |
| OU / Dixon-Coles | 2.805 | 6 | 0,034 | −0,048 | +0,002 | −2,9 % (1.125) | ECE, edge |
| OU / Poisson | 2.847 | 6 | 0,043 | −0,047 | +0,0025 | −2,9 % (1.548) | ECE, vs_market, edge |
| 1X2 / Elo | 205 | 2 | 0,061 | −0,011 | −0,004 | −1,0 % (100) | n, días, ECE, edge |
| 1X2 / Dixon-Coles · Poisson | 222 · 47 | 2 · 1 | 0,057 · 0,146 | | | | n, días, ECE, edge |
| BTTS / Poisson | 0 (505 para ajustar, ningún día con 500 previos) | 0 | | | | | n, días |
| DC | <500 | | | | | | sin ajuste |

Sin calibrar (identidad), el modelo tiene ECE 0,11–0,13 en AH y OU y la regla «EV ≥ 2 %» pierde 4,6–6,5 % de CLV;
calibrada pierde 0,8–2,9 %: la calibración corrige la sobreconfianza, no crea edge.

**Stakes (`scripts/intel_stake_sim.py`, 60 días, apuestas fuera de muestra con EV calibrado ≥ 2 %).** En el mundo
«calibración correcta» el cuarto de Kelly con tope 1 u tiene las menores caídas (mediana 8–19 %, P(caída ≥ 30 %) ≤ 7 %);
medio Kelly 63–100 % y Kelly completo ≈ 100 %. En el mundo real (los resultados que ocurrieron) todas las políticas
pierden en AH y OU — no hay edge — y el cuarto de Kelly pierde menos que la apuesta plana en los cuatro grupos (93,7
frente a 92,6; 83,6 / 79,4; 80,3 / 75,8; 94,8 / 90,8 sobre 100) con menor caída máxima; medio Kelly termina en 5–25 y
Kelly completo en ruina. stake-v1 se mantiene; con edge NOT_VALIDATED el stake de todo es 0.

**Observaciones para decision-v2 (no se cambian sin evidencia).** El filtro de riesgo marca el 97 % de las
selecciones, casi siempre por la anchura del intervalo del modelo (> 25 puntos en 525 de 611; mediana 0,37): hay que
medir en shadow si la anchura predice CLV antes de mover el umbral. El 41 % tiene precio de más de 3 h (lejos del
saque): normal en T−24/T−12. La narrativa LLM (brief-v4) usó bien el dossier pero leyó «presión de descenso» como
«están en zona de descenso»: stakes-v2 (presión solo a ≤ 2 victorias, con los huecos y el nombre de cada zona) y
brief-v5 lo corrigen. El criterio «historial» de discovery leía la fecha de carga del catálogo (29 sep) para los 338
mercados: ahora cuenta el historial con precio de los mercados activos (desde 2022).

**Disco: la prueba de restauración dejaba cada copia restaurada (corregido).** `restore-test.sh` (y el simulacro de
R2) borraban el contenedor desechable con `docker rm -f`, que conserva el volumen anónimo de datos de la imagen de
PostgreSQL: 7 volúmenes huérfanos, 78 GB, el 40 % del disco del servidor entre el 9 y el 13 de octubre, camino de
llenar el disco bajo la base viva. Ahora `docker rm -f -v` (test de regresión). Se borraron solo los dos volúmenes de
las pruebas de hoy (copias restauradas de los volcados de las 06:37 y las 07:17 UTC; el de las 07:17, el estado exacto
anterior a la migración, sigue en `backups/db`); los cinco anteriores (9–12 oct, ≈ 54 GB) quedan para que el dueño
confirme que no los necesita antes de borrarlos.

**Rotación de copias (corregido).** Se conservaban los 3 volcados más nuevos fueran del día que fueran: los tres
despliegues de esta mañana dejaron fuera los volcados del 12 oct y el diario del 13 (quedaron el del 11 oct y los tres
de hoy). `bin/rotate-dumps.sh` conserva además el más nuevo de cada uno de los últimos 3 días (test de regresión que
reproduce exactamente lo ocurrido). Las copias siguen sin salir del servidor (`BACKUP_RCLONE_REMOTE` +
`BACKUP_AGE_RECIPIENT` sin configurar).
