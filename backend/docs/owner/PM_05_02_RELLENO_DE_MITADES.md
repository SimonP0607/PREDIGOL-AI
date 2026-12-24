# PM-05-02 · Relleno nocturno de las mitades de 2024 a 2026 (guía de seguimiento)

Plan Maestro PM, ola 3. Código del relleno: BE-098 (`scripts/period_backfill.py`); endurecimiento y seguimiento: OPS-027.
Interruptor: `FBI_STATS_BY_PERIOD_FILL` (encendido el 25-nov-2026 12:00 UTC con el kit `pm-switch-20261124`).

## Qué es

Un proceso aparte (`python -m scripts.period_backfill run --scheduled`) que lanza el planificador del worker. Pide
`GET /fixtures/statistics?fixture=&half=true` una vez por partido terminado desde el 1-ene-2024 de las competiciones que la matriz de
disponibilidad gradúa A o B en córners (de una copa, también las fases que lo son: BE-148), los más nuevos primero, a 1,5 s entre peticiones (≈ 28 al minuto medidas), y guarda las cuatro
filas por partido (`core.fixture_team_stats_period`) y su fila de pregunta (`core.fixture_period_asks`, canal `backfill`). Lo ya pedido
no se vuelve a pedir: el relleno **se reanuda solo** donde quedó, también tras un reinicio del worker.

## Cómo está contenido (todo medido)

| Qué | Valor | Dónde |
| --- | --- | --- |
| Memoria del proceso | tope de espacio de direcciones 384 MiB, `oom_score_adj` 1000 (el núcleo lo mata a él primero), `nice` 10, un hilo de BLAS, 2 arenas de `malloc`; pico medido 61,7 MiB | `cap_memory` |
| Margen que pide el worker para arrancarlo | 128 MiB libres en el contenedor (el doble del pico) | `period_stats.FILL_HEADROOM_MIB` |
| Tiempo en la base de datos | `statement_timeout` 60 s (300 s en `plan` y `report`) | `main` |
| Horario | 22:30 a 03:25 UTC; nunca 03:30–05:00 (copias a las 03:50) | `Guard` |
| Tope de la noche | 5.000 peticiones desde las 22:30, sumando todos los arranques | `night_room` |
| Tope del día UTC | 5.000 (`raw.provider_endpoint_usage`, job `period_backfill`) | `Guard` |
| Presupuesto del proveedor | para al 60 % del presupuesto interno (36.000 de 60.000) o al llegar a la reserva de emergencia (7.000), lo que ocurra antes | `Guard.total_limit` |
| Carril `historicos` (8.000) | para a 100 del techo; los lunes deja a la ronda semanal de jugadores (`historical_backfill`, desde las 00:10 UTC; 6.616 el 23-nov) sus 6.700, así que el lunes el relleno pide como mucho 1.200 | `Guard.lane_reserve` |
| Orden de parada | archivo `PARAR_period_backfill` o `SIGTERM` (ver abajo) | `Guard.stop_ordered` |
| Reintentos | a las 22:30, a las :10 de las 23, 0, 1 y 2, y 4 minutos después de cada arranque del worker dentro del horario; uno a la vez | `scheduler` |

El carril `ampliacion` (sondas de ligas nuevas, 5.000) y `historicos` pausan los dos al 60 % del presupuesto: si el día se acerca a ese
punto se detienen juntos y la reserva de emergencia queda para las vitales.

## Orden de parada (sin reiniciar nada)

```
docker exec predigol-worker touch /app/data/raw/PARAR_period_backfill     # para en la siguiente petición; los arranques siguientes no hacen nada
docker exec predigol-worker rm /app/data/raw/PARAR_period_backfill          # lo deja seguir en el siguiente arranque
docker exec predigol-worker pkill -TERM -f scripts.period_backfill           # lo mismo, por señal: termina la petición en curso y cierra su fila
```

Lo ya guardado se conserva. Apagar `FBI_STATS_BY_PERIOD_FILL` (y `predigolctl up`) lo detiene también, pero recrea el worker.

## Seguimiento (solo lectura)

```
docker exec predigol-worker python -m scripts.period_backfill plan      # lo que queda, noches y fecha de fin estimada
docker exec predigol-worker python -m scripts.period_backfill report    # por competición: pedidos, con las dos mitades, % de éxito, % ya pedido
```

Cada noche: la fila `period_backfill` de `raw.ingestion_runs` (`params.report`, `memory_peak_mib`, `seconds`, `guard` con el motivo de
parada), el total del día en `raw.provider_quota`, el carril en `raw.provider_endpoint_usage` y la memoria del contenedor.

## Criterios de la ficha

* Relleno terminado: `plan` da `left = 0` (o solo las temporadas «cerradas» por la regla DM-13).
* Porcentaje de éxito por competición, publicado en la matriz: `report`, y desde BE-139 la consola de la matriz (Competiciones, detalle
  de una competición; C-16 1.3.0, `halves`).
* Cierre: siete noches medidas con duración y `memory.peak`, sin incidentes.

## Resultado (medido el 24-dic-2026, 08:06 UTC, solo lectura)

* **Terminado:** `plan` da `left = 0`. Acabó la noche del 5 al 6-dic y desde entonces solo pide lo que entra nuevo.
* **47.843 partidos pedidos** de 87 competiciones; 44.360 traen las dos mitades (92,7 %). En 64 de las 87 el éxito es del 90 % o más; en
  ninguna baja del 50 %.
* **Doce noches medidas** (25-nov a 6-dic): entre 674 y 5.000 peticiones por noche, de 0,8 a 2,8 horas, con un pico de memoria de 60,7 a
  64,3 MiB y 0 pasadas fallidas. Las que figuran `aborted` llegaron a su tope de peticiones u hora; las `interrupted`, a un despliegue: la
  siguiente siguió donde quedó.

## Corrección (BE-143, 24-dic-2026)

El `left = 0` de arriba escondía un fallo de la propia regla. El 90 % se medía sobre **todos** los partidos pedidos de una competición, y el
relleno pide desde el 1-ene-2024, es decir, también la segunda mitad de la temporada 2023, de la que casi ninguna liga tiene las mitades (0 de
100 en la Premier League, 0 de 101 en La Liga, 0 de 150 en el Championship). Esos ceros bajaron del 90 % la cuota de 47 competiciones cuyas
temporadas 2024, 2025 y 2026 las traen casi enteras (380 de 380). Desde el 6-dic la regla las daba por «cerradas», con dos consecuencias:

* sus partidos nuevos dejaron de pedirse: de 148 peticiones el sábado 28-nov a 11 el sábado 19-dic;
* el Match Center dejó de enseñar en ellas «1.er tiempo · 2.º tiempo».

Desde BE-143 cada **temporada** se decide con sus propios partidos, con la misma regla (90 % de al menos 5, sin rebaja); mientras tiene menos de
5 pedidos, manda la temporada anterior. Medido en seco sobre los datos del 24-dic, 17:21 UTC: las competiciones con los córners por mitad
«construidos» en su última temporada pasan de 33 a 80 de 87. Quedan por pedir 772 partidos de las temporadas actuales (263 son de los últimos
siete días: los toma el pase de cierre) y, como mucho, 3.165 de temporadas anteriores: una noche del relleno.
