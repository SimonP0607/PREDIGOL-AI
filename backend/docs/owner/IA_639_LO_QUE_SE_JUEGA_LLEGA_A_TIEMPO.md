# IA-639 · Lo que se juega cada equipo llega antes del saque

El motor de escenarios lee cada hora qué necesita cada equipo: «A Millonarios le basta un empate», o la tabla de combinaciones cuando decide también otro partido. Esa lectura solo se cuenta si está hecha de la temporada como está. Si acababa de entrar un resultado de la liga, la ficha del partido siguiente se quedaba sin esas frases y sin esa tabla hasta la próxima lectura: justo antes del saque, cuando más se lee. UX pidió que no le pase a ningún partido (su punto 12, para antes del 20 de enero).

## Qué cambia

| Antes | Ahora |
|---|---|
| Entra un resultado y los demás partidos de la liga pierden lo que se juegan, hasta una hora | Al armar la ficha del partido se vuelve a leer la temporada en ese momento, solo lo que está demostrado. Los demás partidos de esa liga lo encuentran hecho |
| La ficha de un partido que empieza en una hora podía pedir el resultado de otro que ya había terminado | Si empieza en menos de tres horas y a uno de los dos le quedan tres partidos o menos en su tabla, su ficha se rehace en cuanto entra un resultado de su liga |
| Cada lectura del motor, aunque dijera lo mismo, hacía guardar otra vez la ficha de todos los partidos de esa liga | Si lo demostrado es lo mismo, vale la ficha que ya estaba guardada |
| El motor corría dentro del worker. El 28-dic, con 47 partidos en juego, una pasada de 212 segundos dejó el directo entre 9 y 33 segundos por vuelta (lo midió PM; lo normal son 2,4) | Corre en un proceso aparte, con menos prioridad y su propio tope de memoria |

## Qué no cambia

- **Nada se cuenta sin demostrar.** La lectura rápida es la del motor, sin el modelo ni las 2.000 temporadas simuladas, que solo dan probabilidades y no las ve ningún lector.
- **Quien mira las probabilidades no la ve:** la ficha privada del dueño, la crónica v4 (en sombra) y su revisión siguen con la lectura completa de cada hora (`proofs_only` la distingue).
- Una eliminatoria no está en ninguna tabla: no se lee nada.
- Sin interruptor nuevo ni migración. Con `FBI_SCENARIOS=off` no hay lecturas, como hasta ahora.

## Cuánto cuesta

Solo cálculo: ni peticiones ni modelo. Con temporadas inventadas y reglamentos reales, leer lo demostrado de una liga tarda menos de una décima de segundo en sus últimas seis fechas y de uno a cuatro segundos a mitad de una temporada larga. La más lenta, los 36 clubes de la Champions con tres fechas por jugar, diez. Un ciclo gasta 45 segundos como mucho; si se acaban, los partidos que falten van como hasta ahora y el ciclo siguiente empieza de cero.

## Dónde está

- `fbi/competitions/scenario_store.py`: `prepare_proofs`, `proofs_now`, `PROOFS_ONLY`.
- `fbi/ai/match_stakes_store.py`: `Budget` (lo lleva solo el ciclo de la IA) y cuándo se lee.
- `fbi/ai/cycle.py`: `RESULTS_SQL`; el informe del ciclo cuenta `stakes_read` (temporadas leídas) y `packets_result_entered` (fichas rehechas por un resultado).
- `fbi/ai/packet.py`: `AGE_FIELDS`, con qué se compara una ficha con la guardada.
- `apps/worker/scheduler.py` y `scripts/ia_scenarios.py run`: el proceso aparte.
- Pruebas: `tests/integration/test_stakes_on_time_ia639.py` y `tests/unit/test_scenarios_process_ia639.py`.

## Al desplegar

1. Mirar en un día con partidos `stakes_read` y `packets_result_entered` de los ciclos, y cuánto dura el ciclo.
2. Mirar en el libro de corridas que `scenarios_shadow` termina bien, con su memoria (`memory_peak_mib`), y pedir a PM las vueltas del directo mientras corre.
3. Contar las fichas guardadas al día antes y después: deben ser menos.

Vuelta atrás: revertir.
