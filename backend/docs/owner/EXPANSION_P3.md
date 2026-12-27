# P3 · +50 ligas por tandas: validación medida y tanda 1 (5 oct 2026)

Mandato: añadir las 50 ligas adicionales **solo después de validar consumo, cobertura y calidad**, de forma
progresiva. Código: backend `1d0caca` (sonda), `8a89f85` (tandas). Lista de candidatas: `config/expansion.yaml`
(las 50 del informe de capacidad, `API_CAPACITY.md`).

**Resultado medido (5 oct, 17:30 UTC):**

* **Validación previa hecha con datos reales**: consumo (el recurrente usa ~10 % del presupuesto interno), cobertura
  y calidad de las 50 candidatas con una sonda de 156 peticiones. Los datos que sirve el proveedor son **coherentes**
  en todas (0 resultados sin resolver; goles = eventos en 48 de 50), pero **41 no tienen estadísticas** de equipo ni
  de jugador y **14 no tienen alineaciones**.
* **Tanda 1 activa**: 8 de las 50 que pasan la regla de datos + la Apertura paraguaya (la otra mitad de la temporada
  de la Clausura) → **9 ligas seguidas** (124 → 133). Historia 2018–2026: 81 temporadas, **18.657 partidos
  terminados, 100 % con resultado, 18.655 aprobados** por la validación histórica; 1.807 peticiones.
* **Sin regresión**: auditoría de verdad nº 10 con la tanda dentro, **0 críticos / 0 altos**; registro **14/14
  FRESH**; los 7 partidos próximos de la tanda ya tienen cuotas.
* **Tanda 2: no hoy.** Se decide tras un día completo medido con la tanda 1 (consumo real por liga, cuotas en cada
  ventana, frescura). Las demás candidatas no pasan hoy la regla de datos o esperan a su división completa o a su
  próxima temporada (§5). Añadirlas ahora solo inflaría el número de ligas.

## 1. Consumo: hay margen

| Medida | Valor |
|---|---|
| Plan | Ultra, 75.000 peticiones/día; presupuesto interno 60.000, contado en la base de datos y compartido por todos los procesos |
| Consumo de hoy (5 oct, hasta 16:39 UTC) | 32.805, de los que ~20.000 son cargas únicas (relleno de personas 10.397, migración de historia, auditorías) |
| Recurrente medido (últimas 24 h, sin cargas únicas) | ~6.000/día: cuotas pre-partido 2.696, cuotas en vivo 1.307, seguimiento en vivo 682, calendario 306, contexto 227, resto < 100 |
| Modelo de coste (capacidad, 5 oct) | fijo 1.334 + 32,3 por liga + 12,7 por partido y día |
| +50 ligas (modelo) | ~8.300/día normal, ~11.400 en el día P95: 19 % del presupuesto interno |

La API no es el límite. Lo son la calidad de datos de las ligas menores (abajo) y el almacenamiento (`STORAGE_FORECAST.md`).

## 2. Cobertura y calidad: lo que el proveedor sirve de verdad (sonda, 156 peticiones)

`python -m scripts.probe_leagues` pidió, para la temporada actual de cada candidata, su calendario, el detalle de los
20 últimos partidos terminados y su tabla (runs 10035 y 10055; cada respuesta en RAW). Informe:
`data/expansion/20261005T165323Z-probe/PROBE.md`.

| Medida (20 últimos partidos terminados de cada una de las 50) | Resultado |
|---|---|
| Resultados sin resolver | **0** en las 50 |
| Goles de los eventos = marcador (partidos terminados en 90') | 1,0 en 48; 0,95 en 2 (Non League South, 2. SNL) |
| Eventos | ≥ 0,85 en las 50 |
| Alineaciones con 11 titulares | 1,0 en 7; ≥ 0,8 en 18; **0 en 14** |
| Estadísticas de equipo | en 9 (≥ 0,85 en 5) |
| Estadísticas de jugador | en 4 |

Además se sondearon dos "compañeras" (la otra mitad o el otro grupo de una candidata): Apertura paraguaya (250): datos
0,90; Serie C grupo B (942): alineaciones 0,55.

**Lectura:** los datos que hay son **coherentes** (0 resultados sin resolver, goles = eventos), pero **41 de las 50 no
tienen estadísticas de equipo ni de jugador**: son marcador, eventos y (a veces) alineaciones. Con la regla del propio
sistema para migrar historia (`fbi.migration.selection`: 3 temporadas con eventos, alineaciones y las dos
estadísticas) solo 2 candidatas la cumplirían. Sirven a los modelos de resultados (Elo, Poisson) y al mercado, no al
modelo de features ricas.

## 3. Regla de la tanda 1 y por qué estas ligas

Liga de clubes; en sus 20 últimos partidos: eventos, alineaciones con 11 titulares ≥ 80 %, goles = marcador ≥ 95 %,
0 resultados sin resolver; ≥ 25 partidos por jugar o temporada hasta 2027; ≥ 7 casas de media (sonda de capacidad).

| Liga | Datos | Alineaciones | Por jugar | Casas | |
|---|---:|---:|---:|---:|---|
| División Profesional Clausura (252, PAR) | 0,99 | 0,95 | 58 | 8,5 | |
| División Profesional Apertura (250, PAR) | 0,90 | 0,90 | 0 | – | la otra mitad de la temporada de 252 (el proveedor la parte en dos ids): sin ella, la historia de los clubes paraguayos tendría medio año vacío |
| Veikkausliiga (244, FIN) | 0,95 | 1,00 | 27 | 8,2 | |
| J2 League (99, JPN) | 0,50 | 1,00 | 290 | 8,9 | |
| J3 League (100, JPN) | 0,48 | 0,90 | 290 | 8,8 | |
| Championship (180, SCO) | 0,50 | 1,00 | 138 | 7,3 | |
| League One (183, SCO) | 0,49 | 0,95 | 136 | 7,0 | |
| USL Championship (255, USA) | 0,50 | 1,00 | 40 | 7,9 | |
| 2. liga (506, SVK) | 0,46 | 0,85 | 152 | 8,8 | |

De las 18 candidatas con alineaciones ≥ 80 %, quedan fuera de la tanda 1, con la razón medida: First League RUS (236)
— datos 0,71 pero 2,9 casas de media; Primera URU (268), Torneo Federal A (134), First Division IRL (358), J-League Cup
(101), Serie C BRA (75) — temporada a punto de acabar (≤ 16 partidos por jugar); Botola Pro (200) — el proveedor lista
31 partidos para una liga de 16 equipos (calendario incompleto); Serie C italiana (138) y 2. Division noruega (474) —
su grupo pasa pero el otro no (0,55 y 0,75): una división se añade entera o no se añade, porque un club que cambia de
grupo rompería su historia; Juegos Asiáticos (803) — selecciones, terminado. Las otras 32 no llegan al 80 % de
alineaciones.

## 4. Activación de la tanda 1

1. **Respaldo** `PRE_P3_BATCH1_20261005` (volcado verificado, RAW 64.039 entradas, etiquetas en ambos repositorios).
2. **Seguimiento** (`python -m scripts.expand_leagues --batch 1 --apply`, run 10063, 0 peticiones): 8 competiciones
   nuevas y 1 actualizada (USL ya estaba en el catálogo, sin seguir), 107 temporadas creadas desde el `/leagues` en
   disco; seguidas 124 → **133**; ninguna otra competición cambió de estado. Logos y banderas desde RAW (0 peticiones).
3. **Historia** como su propio nivel de migración (nivel 5): 81 temporadas, ~30.780 partidos, **1.789 peticiones**
   presupuestadas (calendarios 81, detalle 1.539, tablas 80, equipos 81, lesiones 7), 99 MB de RAW.
   Ejecutada entre 17:02 y 17:25 UTC por el motor de migración (y el job del worker en paralelo, con la cuota
   compartida): **1.807 peticiones** reales (calendarios 108, detalle 1.531, tablas 80, equipos 81, lesiones 7), 0
   rechazadas, 0 fallidas, más de 558.000 filas escritas. Una unidad (Championship escocesa 2021) quedó "running" cuando el worker
   se reinició a mitad (despliegue be-99); el motor la retomó solo (`STALE_RUNNING`): **hecha el 5 oct a las 18:22:25
   UTC** (unidad 171537, run 10340, segundo intento, 1 petición). La temporada tiene 186 partidos, todos terminados con
   resultado, eventos y alineaciones (comprobado el 6 oct tras el apagado).

| Liga | Temporadas | Partidos | Terminados | Con resultado | Con eventos | Con alineaciones | Con estadísticas |
|---|---:|---:|---:|---:|---:|---:|---:|
| J2 League (99) | 9 (2018–2026) | 3.929 | 3.639 | 3.639 | 3.636 | 3.591 | 0 |
| J3 League (100) | 9 | 2.928 | 2.638 | 2.638 | 2.624 | 2.361 | 0 |
| Championship SCO (180) | 9 | 1.605 | 1.424 | 1.424 | 1.424 | 1.424 | 0 |
| League One SCO (183) | 9 | 1.636 | 1.414 | 1.414 | 1.413 | 1.404 | 0 |
| Veikkausliiga (244) | 9 | 1.524 | 1.497 | 1.497 | 1.497 | 1.497 | 1.000 |
| Apertura PAR (250) | 9 | 1.146 | 1.145 | 1.145 | 1.145 | 1.145 | 131 |
| Clausura PAR (252) | 9 | 1.087 | 1.029 | 1.029 | 1.029 | 1.023 | 206 |
| USL Championship (255) | 9 | 4.082 | 4.034 | 4.034 | 4.034 | 4.034 | 20 |
| 2. liga SVK (506) | 9 | 1.990 | 1.837 | 1.837 | 1.652 | 1.651 | 0 |
| **Total** | **81** | **19.927** | **18.657** | **18.657 (100 %)** | | | |

4. **Validación de lo cargado (0 peticiones salvo la auditoría):**
   * Validación histórica: de los 18.657 partidos terminados, **18.655 HISTORICAL_APPROVED** y 2 en cuarentena; las
     81 temporadas quedan **PARTIAL** con una única razón: sin precios históricos (el proveedor no los da; ver §5).
   * Elo recalculado: 228.632 partidos (antes 209.997), 2 filas por partido en todas las ligas nuevas.
   * Auditoría de verdad nº 10 (17:25 UTC, 392 peticiones, 0 fallos): **0 críticos, 0 altos**; 133/133
     competiciones; calendarios de 153 temporadas 283.700/283.704 campos iguales; resultados 480.480/480.487 (las
     diferencias son las incoherencias y contradicciones del proveedor ya conocidas, una más en las ligas nuevas).
   * Registro: **14/14 datasets FRESH** con la tanda dentro.
   * Cuotas: los 7 partidos de la tanda en las próximas 72 h (Veikkausliiga 3, Clausura paraguaya 4) ya tienen precio
     capturado (7/7) en su primera ventana, sin tocar el planificador.
   * Calidad: 34.068 avisos *info* `INCOMPLETE_LINEUP` (alineaciones de ligas menores sin posición o rejilla para
     algún jugador; nada se inventa) y 35 *warning*.

## 5. Qué falta para la tanda 2

* **Trabajo de fondo que trae la tanda** (lo absorbe la asignación normal de los feeds de referencia, 300 peticiones
  cada 30 min y nunca la reserva en vivo): 2.274 perfiles de jugadores de sus alineaciones, entrenadores y
  estadísticas de temporada de sus equipos.
* **Un día completo medido** con la tanda 1 dentro: peticiones reales por liga y partido contra el modelo de coste,
  cobertura de cuotas de sus partidos (precio en cada ventana alcanzada) y frescura en el registro. Hasta entonces no
  se añade la tanda 2.
* **Candidatas para la tanda 2** (pasan la regla de datos; esperan por otra razón): Serie C italiana entera (si B y C
  suben de 0,55 en alineaciones), 2. Division noruega entera (474 + 473), First League rusa si su liquidez sube de 2,9
  casas. Las ligas que terminan ahora (Uruguay, Federal A, Irlanda, Serie C brasileña, J-League Cup) se reconsideran al
  empezar su próxima temporada, con una sonda nueva.
* **Ligas solo de resultados** (sin alineaciones ni estadísticas; 14 con alineaciones 0): no aportan al modelo de
  features ni a un pick defendible hoy. Añadirlas solo infla el número de ligas: quedan fuera mientras no cambie su
  cobertura (la sonda se puede repetir en cualquier momento por 3 peticiones por liga).
* **Precios históricos:** la historia migrada de estas ligas no tiene cuotas (el proveedor solo da ~7 días), así que
  sus temporadas pasadas quedarán PARTIAL para juzgar contra el mercado; servirán para entrenar modelos de resultados
  y, desde hoy, cada partido suyo se captura con precio. Football-Data publica cuotas históricas de tres de ellas
  (Championship y League One escocesas, Veikkausliiga): importarlas es una descarga externa que requiere tu permiso.

## 6. Tras el apagado del 5–6 oct (comprobado el 6 oct, 01:50 UTC)

El equipo estuvo apagado de 18:38 UTC del 5 oct a 01:12 UTC del 6 oct (hueco de captura de 6 h 57 min; detalle en
`OFFLINE_RECOVERY_2026-10-06.md`). Estado real de la tanda 1 después del catch-up:

* 9 ligas seguidas (nivel 5), 81 temporadas, 19.927 partidos; **0 terminados sin resultado, 0 atrasados**. Unidades
  de migración de la tanda: **1.223 hechas** (calendarios 81, equipos 81, tablas 80, lesiones 7, detalle 974), ninguna
  pendiente ni en curso; en todo el sistema, 29.554 hechas y 0 pendientes.
* Los 2 partidos de la Clausura paraguaya jugados durante el apagado tienen resultado, detalle y su último precio
  pre-partido recuperado después del partido (aparte, nunca usable por un pick); sus ventanas near-close y en vivo
  se perdieron y están marcadas.
* Validación histórica (01:46 UTC): las 81 temporadas siguen `PARTIAL` (sin cuotas históricas); 18.655 aprobados y
  2 en cuarentena, sin cambios.
* **El día completo de medición que pide la tanda 2 vuelve a empezar**: el apagado cortó el del 5 oct. Se mide desde
  el 6 oct 01:34 UTC (worker de nuevo en marcha).

## 7. Tanda 2: eliminatorias de África y Oceanía y Copa Asiática (BE-002, decidida el 5 nov 2026)

Decisión del dueño, sin sonda: seguir las eliminatorias mundialistas de las seis confederaciones (el nivel 4 ya sigue
Asia 30, CONCACAF 31, Europa 32, Sudamérica 34 y la repesca 37) y la Copa Asiática junto a la Copa África, la
Eurocopa, la Copa América y la Copa Oro. `config/expansion.yaml`, tanda 2, nivel 6:

| Id | Nombre que se espera del proveedor | País |
|---:|---|---|
| 29 | World Cup - Qualification Africa | World |
| 33 | World Cup - Qualification Oceania | World |
| 7 | Asian Cup | World |

Los ids no se pudieron comprobar contra el catálogo del proveedor dentro del repositorio (`raw.league_coverage` solo
existe en la base de datos). Por eso `scripts.expand_leagues` ahora **se niega** a seguir una liga cuyo nombre o país
en `raw.league_coverage` (temporada más reciente) no coincide con el de `config/expansion.yaml`: un id equivocado
para en la vista previa, no sigue otra competición.

**En producción, tras desplegar** (0 peticiones hasta el paso 3):

1. Vista previa: `docker exec -w /app predigol-worker python -m scripts.expand_leagues --batch 2`. Muestra, por
   liga, el nombre del proveedor, las temporadas listadas y la actual. Si dice `REFUSED`, se para y se revisa.
2. Seguimiento: la misma orden con `--apply`. Escribe 3 filas en `core.competitions` (`is_tracked = true`,
   `tier = 6`), una fila por temporada listada en `core.competition_seasons` y una corrida `league_expansion` en
   `raw.ingestion_runs`. No toca el seguimiento de ninguna otra competición.
3. Historia, como nivel propio: `python -m scripts.migration plan --tiers 6` (precio exacto, 0 peticiones), luego
   `seed --tiers 6 --yes` y `run --yes --until-done` (nunca gasta la reserva en vivo).
4. Cuando las unidades `teams_season` estén hechas: `python -m scripts.sync_teams --scopes-only` (0 peticiones). La
   Copa Asiática (Cup, World) entra catalogada como continental de clubes, igual que entraron el Mundial, la Eurocopa
   y la Copa África; este paso la pasa a selecciones con la evidencia de sus equipos. Las dos eliminatorias (League,
   World) ya entran como selecciones.

**Coste** (modelo de `API_CAPACITY.md`: 32,3 peticiones por liga y día + 12,7 por partido): ~97 al día por las tres
ligas más 12,7 por partido en los días con partido (un día de ventana FIFA con 10 partidos: ~224). Frente a 60.000
de presupuesto interno, menos del 0,5 %. La historia la pone en precio el paso 3 antes de gastar nada.

**Vuelta atrás:** dejar de seguir, nunca borrar:
`UPDATE core.competitions SET is_tracked = false, updated_at = now() WHERE provider_league_id IN (29, 33, 7);`
(debe tocar 3 filas). Partidos, temporadas e historia quedan guardados; el worker deja de pedir lo suyo.

**Aviso:** `config/competitions.yaml` es el archivo del piloto del plan gratuito (solo 39 y 141 activas).
`manage_competitions apply` con él dejaría de seguir ~130 competiciones; ahora se niega a apagar más de 5 sin
`--allow-mass-disable`. No se aplica.


## 8. Limitaciones del proveedor: lo pedido que no existe, lo descontinuado y lo cíclico (PM-03-08, DOC-010, 20-nov-2026)

Plan Maestro PM, sección 3 y tarea PM-03-08. Catálogo leído en producción el **20-nov-2026 a las 14:27 UTC** (`raw.league_coverage`,
el `/leagues` diario de `catalogue_refresh`; solo lectura, 0 peticiones): **702 competiciones** en los 28 países prioritarios (Colombia,
las internacionales y los 26 países de la sección 3), las mismas 702 del anexo A del plan (catálogo del 19-nov). La lista vive en
`config/catalogue_watch.yaml`; esta sección es su lectura.

### 8.1 Pedidas que no existen en el proveedor (11)

No figuran en `GET /leagues` de API-Football con ningún id. No se pueden seguir; quedan como limitación documentada.

| País | Pedida | Lo que sí hay |
| --- | --- | --- |
| Panamá | Segunda división (Liga Prom) | solo la Liga Panameña de Fútbol (304), candidata del lote 6 |
| Panamá | Copa | — |
| Panamá | Supercopa | — |
| Dinamarca | Supercopa | — |
| Escocia | Supercopa | — |
| Austria | Supercopa | — |
| Estados Unidos | Supercopa | — |
| Corea del Sur | Supercopa | — |
| Australia | Supercopa | — |
| Australia | Segunda división nacional | no hay liga nacional: Australian Championship (1202, lote 8) y ligas estatales |
| India | Durand Cup | solo la AIFF Super Cup (545, lote 8) |

### 8.2 Listadas sin temporada abierta (10)

| Id | Competición | Tipo | Última temporada en el proveedor | Qué se hace |
| ---: | --- | --- | ---: | --- |
| 264 | Copa MX | descontinuada | 2019 | nada hasta que liste una temporada nueva |
| 65 | Coupe de la Ligue (Francia) | descontinuada | 2019 | ídem (la competición dejó de jugarse en 2020) |
| 1032 | Copa de la Liga Profesional (Argentina) | descontinuada | 2024 | ídem |
| 808 | CONCACAF Nations League - Qualification | descontinuada | 2018 | ídem |
| 806 | OFC Nations Cup | cíclica | 2024 | alta cuando liste la edición siguiente |
| 35 | Asian Cup - Qualification | cíclica | 2024 (edición 2024-2026 terminada) | ídem |
| 960 | Euro Championship - Qualification | cíclica | 2023 | ídem (clasificación de 2028) |
| 858 | CONCACAF Gold Cup - Qualification | cíclica | 2025 | ídem |
| 548 | Super Cup (Japón) | cíclica | 2025 (feb-2025) | ídem |
| 1186 | FIFA Club World Cup - Play-In | puntual | 2025 | edición única; se vigila por si se repite |

### 8.3 La vigilancia

`fbi.catalog.watch` compara lo que lista el proveedor con la línea base del archivo **por identificador, nunca por nombre** (un cambio de
nombre no es una competición nueva). Dos avisos:

* **`nueva`**: un id de un país prioritario que no estaba el 20-nov. Es por donde aparecería una de las 11 de §8.1 si el proveedor la
  añade (no tienen id, así que se vigila el país entero).
* **`edicion`**: una temporada más nueva que la última de §8.2 (una descontinuada que vuelve o la edición siguiente de una cíclica).

Dónde corre:

* **A mano, cuando quieras** (0 peticiones, solo lectura; funciona con el interruptor apagado):
  `docker exec -w /app predigol-worker python -m scripts.catalogue_watch --limits`. Sale con 0 si no hay nada nuevo y con 3 si hay
  avisos, uno por línea.
* **Cada día**, tras el `catalogue_refresh`, solo con `FBI_CATALOGUE_WATCH=on` en `app.env` (**apagado por omisión**; se lee en cada
  refresco, sin reiniciar). Cada aviso va al registro del worker como `catalogue_watch.finding` (nivel *warning*) y a las notas de la
  fila `catalogue_refresh` de `raw.ingestion_runs` (`watch: N finding(s): …`). Si la comprobación falla, se anota `watch failed` y el
  refresco del catálogo sigue igual.

Un aviso se repite cada día hasta que un PR actualiza `config/catalogue_watch.yaml` (añade el id a `known` o mueve `last_season`): ese
PR es el acuse. Seguir la competición es el procedimiento de siempre (candidata y lote en `config/expansion.yaml`, sonda,
`scripts.expand_leagues`), nunca automático.

**Límite conocido:** el país se compara tal como lo escribe el proveedor (sin distinguir mayúsculas ni espacios). Si el proveedor
diera de alta una competición con otro nombre de país (p. ej. «Panamá» con tilde), el aviso no saltaría; la orden manual lista el
total de competiciones del proveedor para notar un salto grande.

## 9. Tandas 10 a 13: las 112 que muestran Kalshi, Polymarket o Smarkets (IA-604, 27-dic-2026)

Decisión del dueño, sin sonda: seguir, como el resto, toda competición del proveedor que muestre alguno de los tres sitios de IA-603. Muestran 268 del
proveedor; 156 ya se seguían y estas son las otras 112.

| Tanda | Nivel | Competiciones | Fecha dicha al dueño |
|---:|---:|---:|---|
| 10 | 14 | 43 | 29-dic-2026 |
| 11 | 15 | 28 | 31-dic-2026 |
| 12 | 16 | 29 | 3-ene-2027 |
| 13 | 17 | 12 | 6-ene-2027 |

La lista, con qué entra cada una y las órdenes: `IA_604_LAS_112_LIGAS_DE_LOS_MERCADOS_DE_PREDICCION.md`. La migración 0208 amplía a 99 el nivel que admite
`raw.backfill_tasks` (0178 lo dejó en 13): sin ella, el paso `seed` de la tanda 10 se niega en su primera fila.
