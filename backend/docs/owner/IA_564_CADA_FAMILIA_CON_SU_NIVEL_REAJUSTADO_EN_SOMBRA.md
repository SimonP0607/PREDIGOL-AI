# IA-564 · Cada familia con su nivel reajustado cada semana, en sombra

**Estado (26-dic-2026): hecho en código y probado en local. Interruptor nuevo `FBI_FAMILY_LEVEL`, apagado por defecto: se enciende en sombra después del despliegue. Sin migración. Ningún lector ve nada nuevo y ningún pick cambia.**

Sexto eje del dueño. La pregunta que se le hizo el 26-dic-2026: «¿sí a guardar en sombra, al lado de cada familia, su versión con el nivel reajustado cada semana, con un marcador semanal que las compare? Nadie la ve y ninguna regla la lee. Con dos semanas de ese marcador le traigo, el 9-ene, la decisión de si pasa a ser la que se usa». Su respuesta: «Si acepto eso».

## Qué es

Las cuatro familias (goles de cada mitad, córners, tarjetas, amarillas) dicen cuánto esperan de cada equipo en un partido. Leídas en 12 meses de partidos que no habían visto (IA-560), se quedan un poco fuera, y siempre hacia el mismo lado:

| Familia | Lo que esperaba frente a lo que ocurrió |
|---|---|
| Tarjetas y amarillas | Un 5 % de más |
| Córners | Un 1 % de menos |
| Goles de cada mitad | Entre un 2 % y un 3 % de menos |

La versión reajustada hace una sola cosa: multiplica lo que la familia espera de cada equipo por **lo ocurrido entre lo que la familia dijo** en los 28 días anteriores a la semana. Todo lo demás es la familia tal cual: los mismos partidos, el mismo ajuste de cada equipo, el mismo árbitro en las tarjetas, la misma dispersión, los mismos mercados y las mismas líneas.

- **La semana empieza el lunes a las 00:00 UTC** (domingo, 7:00 p. m. de Colombia). El factor se mide en la primera pasada de la semana y no se mueve hasta el lunes siguiente.
- **Cada equipo por su lado**: un factor para el local y otro para el visitante.
- **Todas las competiciones juntas**: el factor es uno por familia, no uno por liga.
- **Nada del futuro**: lo que la familia dijo se lee como se mide siempre —reajustada al empezar cada una de las cuatro semanas anteriores, solo con lo que se conocía entonces—, y solo entran partidos cuyo resultado ya se conocía al empezar la semana.
- **Cuándo se deja como la familia**: con menos de 200 partidos en esos 28 días (una semana de verano), o si el cociente sale de entre 0,75 y 1,35. En las 54 semanas medidas fue de 0,81 a 1,19: algo fuera de eso es un fallo de datos, no un nivel. El registro de la semana dice por qué.

## Lo que se midió antes de construirla

Recorrido de 12 meses (18-dic-2025 a 25-dic-2026), semana a semana, cada semana solo con lo anterior a ella. Distancia media entre lo dicho y lo ocurrido en las líneas de cada mercado, en puntos:

| Familia (partidos) | Total: familia → reajustada | Local | Visitante |
|---|---|---|---|
| Córners (18.774) | 0,69 → 0,27 | 0,69 → 0,23 | 0,31 → 0,09 |
| Tarjetas (18.590) | 2,34 → 0,27 | 2,08 → 1,07 | 2,32 → 1,48 |
| Amarillas (18.590) | 2,48 → 0,48 | 2,12 → 1,34 | 2,27 → 1,79 |
| Goles de la 1.ª mitad (29.820) | 0,54 → 0,37 | 0,32 → 0,16 | 0,29 → 0,05 |
| Goles de la 2.ª mitad (29.820) | 1,19 → 0,74 | 0,73 → 0,19 | 0,58 → 0,07 |

- **La línea peor de cada total**: córners de 1,37 a 0,53 puntos; tarjetas de 3,94 a 0,67; amarillas de 4,00 a 0,83.
- **El log loss mejora un poco en todos** (córners 0,38989 → 0,38956; tarjetas 0,39342 → 0,39125; amarillas 0,41345 → 0,41112 en el total). No empeora en ninguno.
- **Lo que el nivel no arregla**: las líneas de cada equipo en tarjetas y amarillas siguen entre 1 y 1,8 puntos fuera. Eso es de la forma de la cuenta, no de su nivel, y es del paso de la incertidumbre medida (4-ene).
- **Una diferencia con lo medido, comprobada antes**: la variante de investigación vuelve a medir la dispersión con las medias corregidas; esta usa la dispersión de la familia. En los mismos 12 meses ninguna línea de córners cambia más de 0,09 puntos entre una y otra, ninguna de tarjetas más de 0,6, y las distancias y el log loss de cada mercado son iguales al segundo decimal. Así la sombra cambia una sola cosa, y el marcador lee el efecto de esa sola cosa.

## El nivel de esta semana

Medido el 26-dic-2026 en producción, solo lectura, con el código de este cambio (`python -m scripts.ia_family_level measure`). Semana del lunes 21-dic:

| Cuenta | Local | Visitante | Partidos de los 28 días anteriores |
|---|---|---|---|
| Goles de la 1.ª mitad | × 1,0409 | × 1,0523 | 2.596 |
| Goles de la 2.ª mitad | × 1,0441 | × 1,0368 | 2.596 |
| Córners | × 1,0241 | × 1,0226 | 1.732 |
| Tarjetas | × 0,9656 | × 0,9319 | 1.739 |
| Amarillas | × 0,9633 | × 0,9285 | 1.739 |

Medir el nivel de las cinco cuentas llevó unos 6 minutos en el servidor, a la hora de más carga del día (la apertura del 26-dic, con 137 partidos). Se hace una vez por semana y familia; las demás pasadas lo leen de su registro.

## Qué se guarda

| Qué | Dónde | Quién lo lee |
|---|---|---|
| Las probabilidades reajustadas de cada mercado y línea | La tabla de pronósticos, con la versión `family-level-v1` | Nadie: cada lector pide su versión por nombre (`forecast-v1`, `family-v1`) |
| El nivel de cada semana: factores, partidos y ventana | Una versión por semana y familia del modelo `family-<familia>-level` | El marcador y la propia pasada, que lo lee en vez de medirlo otra vez |

- **Solo al lado de la familia.** Una fila reajustada se escribe únicamente si la familia ya dijo ese mercado y esa línea de ese partido. Así los dos lectores que solo preguntan «¿hay pronóstico de este mercado?» encuentran lo mismo que antes.
- **Cuándo se escribe.** Con la misma regla de la familia: mercado nuevo, versión nueva o un resultado que se movió medio punto. Cada lunes cambia la versión, así que ese día se reescriben todas (unas 50.000 filas); el resto de la semana, más o menos las mismas que escribe la familia.
- **Con factor 1 las cifras son las de la familia, hasta el último dígito.** Una prueba lo mantiene.
- **No toca el código de las familias**, así que no les abre versión nueva: lo que se compara no se mueve.

## El marcador

`python -m scripts.ia_family_level score --days 14`

Compara las dos versiones **en las mismas filas**: el mismo partido, mercado, línea y selección, con la última fila que cada una guardó antes de empezar el partido. Un mercado que solo dijo una de las dos se cuenta aparte y no se califica. Por familia y por mercado dice:

- la distancia entre lo dicho y lo ocurrido, línea por línea (media y peor línea, en las líneas con 50 partidos o más);
- la diferencia de log loss, reajustada menos familia (negativo es mejor), con su error estándar agrupado por partido: las líneas de un mismo partido se mueven juntas y no cuentan como independientes.

**Veredicto, escrito antes de leer ninguna semana.** Para una familia, la reajustada «gana» si tiene 200 partidos o más, su distancia media es menor que la de la familia y su log loss no es peor en más de un error estándar. Con menos de 200 partidos dice «sin muestra», salgan las cifras que salgan.

**Lo que dos semanas pueden decir y lo que no.** Al ritmo de estos días, en dos semanas habrá unos 500 partidos por familia (unos 900 en goles por mitad). Con 500 partidos una línea se lee con unos 2 puntos de error. Eso alcanza para ver el efecto en tarjetas y amarillas (2 a 4 puntos), no el de córners y goles (menos de 1 punto). Para esos, la prueba son los 12 meses de arriba; las dos semanas comprueban que producción hace lo que se midió.

## Órdenes

| Para | Orden |
|---|---|
| Ver el nivel con que se dijo cada semana | `python -m scripts.ia_family_level levels` |
| Medir ahora el nivel de esta semana (no guarda nada) | `python -m scripts.ia_family_level measure` |
| Leer el marcador | `python -m scripts.ia_family_level score --days 14` |
| Encender la sombra | `predigolctl switch set FBI_FAMILY_LEVEL=shadow --why "…"` |
| Apagarla | `predigolctl switch off FBI_FAMILY_LEVEL --why "…"` |

Encendida, la pasada corre justo después de la de las familias (cada 3 horas), con el mismo instante. Apagada, no corre nada. Las tres órdenes de lectura abren la base en solo lectura.

## Lo que no cambia

Ninguna página, crónica, pick, parlay ni regla lee estas filas. La ficha de un partido sigue leyendo `family-v1`. La vista previa del administrador sigue enseñando la familia, entera, y ninguna cifra reajustada. Lo que un pick lea de esto es del séptimo eje, y solo si el 9-ene usted decide que pase a ser la que se usa.

## El 9-ene

Le llevo, por familia: partidos, distancia media de cada versión, log loss y veredicto, con el nivel de cada semana al lado. La decisión es una sola pregunta por familia: ¿la reajustada pasa a ser la que se usa?

## Dónde está

- `backend/src/fbi/familylevel/level.py`: la semana y el factor.
- `backend/src/fbi/familylevel/job.py`: el interruptor y la pasada.
- `backend/src/fbi/familylevel/board.py`: el marcador.
- `backend/scripts/ia_family_level.py`: las órdenes del dueño.
- `backend/apps/worker/scheduler.py`: la pasada, después de la de las familias.
- `backend/deploy/vps/switches.conf`: el interruptor, con su decisión.
- Pruebas: `backend/tests/unit/test_family_level_ia564.py` y `backend/tests/integration/test_family_level_ia564.py`.
